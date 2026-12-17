"""Nätet för ett rum med flera båtar: rummet äger klockan, servern skickar, klienten frågar aldrig.

`Room` håller havet (`sim.sea.open_room`), en `Seat` per båt och klockan: `advance(dt)` stegar alla båtar i den
lägsta takt någon kapten valt (`tid 8` …), och bara när varje båt har en kapten ansluten (annars står havet).
Efter ett steg ger `Seat.push()` det som hänt för den båten: händelserna, läget och, om versionen ändrats,
alla vyer (`remote.VIEWS`; sjökortets delar som nummer, `ChartItems`). Klienten skickar bara order
(`{"op": "command", "a": [text]}`). Det första meddelandet till en ny anslutning är `{"hello": …}` (båten,
ordern, klockans start), det andra en fullständig sändning; klienten är `remote.PushGame`.

`serve` är samma rum över TCP, en JSON-rad per meddelande, för samma dator (`server.py`, `main.py --anslut`)
och botarna: inget lösenord, ingen kryptering. Servern hos Hetzner tar samma rum över en websocket
(`docs/SERVER.md`).
"""
from __future__ import annotations

import asyncio
import json
import queue
import socket
import threading
import time
from typing import Any

from . import wire
from .remote import PROTOCOL, ChartItems, GameHost, PushGame
from .sea import open_room

DEFAULT_PORT = 8714
MAX_LINE = 64 * 1024 * 1024
FRAME_S = 0.05                 # rummets klocka ser efter så här ofta
MAX_STEPS_PER_FRAME = 40       # högsta takt: 800 spelsekunder i sekunden
MAX_ORDER_CHARS = 200          # en order är en rad, inget annat
VIEW_GAP_S = 0.25              # vyerna högst fyra gånger i sekunden (tid 10: inte varje steg); händelserna direkt


class Seat:
    """En båts plats i rummet: dess värd, och vad dess anslutning redan har fått."""

    def __init__(self, room: Room, n: int) -> None:
        self.room, self.n = room, n
        self.host = GameHost(room.games[n])
        self.taken = False
        self._sent_v: list | None = None
        self._views_t = -1e9
        self._items = ChartItems()

    def hello(self) -> str:
        g = self.room.games[self.n]
        return json.dumps({"hello": {
            "proto": PROTOCOL, "boat": self.n, "name": g.scenario.boat_name, "room": self.room.key,
            "seed": self.room.seed, "boats": len(self.room.games), "secret_order": g.secret_order,
            "start_clock": g.start_clock}})

    def connect(self) -> None:
        """En ny anslutning: allt skickas på nytt (den har inga vyer och ingen sjökortstabell)."""
        self.taken = True
        self._sent_v = None
        self._views_t = -1e9
        self._items = ChartItems()
        self.host.drain()

    def handle(self, line: str) -> None:
        """Ett meddelande från klienten. Bara order: klockan och vyerna är rummets."""
        msg = json.loads(line)
        if msg.get("op") != "command":
            raise ValueError(f"okänt meddelande: {msg.get('op')!r}")
        text = wire.decode(msg.get("a", []))[0]
        if not isinstance(text, str) or len(text) > MAX_ORDER_CHARS:
            raise ValueError("ordern är för lång")
        self.host.game.command(text)

    def push(self, min_gap: float = 0.0) -> str | None:
        """Det som hänt sedan förra sändningen, eller None om inget hänt. Vyerna följer med när versionen
        ändrats, men högst var `min_gap` sekund; de som väntar kommer med en senare sändning."""
        v = self.host.version()
        events = self.host.drain()
        now = time.monotonic()
        send_views = v != self._sent_v and now - self._views_t >= min_gap
        if not send_views and not events:
            return None
        views: dict[str, Any] = {}
        if send_views:
            views = self.host.views()
            views["chart"] = self._items.pack(views["chart"])
            self._sent_v, self._views_t = v, now
        state = {**self.host.state(), "room_scale": self.room.scale()}
        return wire.dumps({"push": {"ev": events, "s": state, "views": views}})


class Room:
    """Havet, en plats per båt och klockan."""

    def __init__(self, key: str, seed: int) -> None:
        self.key, self.seed = key, seed
        self.games = open_room(key, seed)
        self.seats = [Seat(self, n) for n in range(len(self.games))]
        self._acc = 0.0

    def take(self) -> Seat | None:
        seat = next((s for s in self.seats if not s.taken), None)
        if seat is not None:
            seat.connect()
        return seat

    def release(self, seat: Seat) -> None:
        seat.taken = False

    @property
    def manned(self) -> bool:
        """Varje båt har en kapten ansluten."""
        return all(s.taken for s in self.seats)

    @property
    def over(self) -> bool:
        return all(g.over for g in self.games)

    def scale(self) -> int:
        """Takten: den lägsta någon kapten valt (larm sänker den egna båtens till 1)."""
        live = [g.time_scale for g in self.games if not g.over]
        return min(live) if live else 1

    def advance(self, dt: float) -> int:
        """Så här många verkliga sekunder har gått: stega havet; antalet spelsekunder."""
        if not self.manned or self.over:
            self._acc = 0.0
            return 0
        self._acc += dt * self.scale()
        n = 0
        while self._acc >= 1.0 and n < MAX_STEPS_PER_FRAME:
            before = self.scale()
            for g in self.games:
                if not g.over:
                    g.tick()            # låstakten: havet går när alla bett om sekunden (`Sea.request`)
            self._acc -= 1.0
            n += 1
            if self.scale() < before:
                self._acc = 0.0         # larm: släpp resten av den komprimerade tiden
                break
        self._acc = min(self._acc, 2.0)
        return n


# ---------------------------------------------------------------------- TCP på samma dator
async def _client(room: Room, writers: dict, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    seat = room.take()
    if seat is None:
        writer.write((json.dumps({"error": "rummet är fullt"}) + "\n").encode())
        await writer.drain()
        writer.close()
        return
    writers[seat] = writer
    writer.write((seat.hello() + "\n").encode())
    first = seat.push()
    if first:
        writer.write(first.encode() + b"\n")
    await writer.drain()
    try:
        while line := await reader.readline():
            try:
                seat.handle(line.decode())
            except Exception as e:          # en felaktig order stänger bara den anslutningen
                writer.write((json.dumps({"error": f"{type(e).__name__}: {e}"}) + "\n").encode())
                break
            if out := seat.push():          # "Jest …" direkt, inte vid nästa steg
                writer.write(out.encode() + b"\n")
            await writer.drain()
    except (ConnectionError, asyncio.IncompleteReadError):
        pass
    finally:
        writers.pop(seat, None)
        room.release(seat)
        writer.close()


async def _clock(room: Room, writers: dict) -> None:
    last = time.monotonic()
    while True:
        await asyncio.sleep(FRAME_S)
        now = time.monotonic()
        room.advance(now - last)
        last = now
        for seat, writer in list(writers.items()):
            if out := seat.push(VIEW_GAP_S):
                try:
                    writer.write(out.encode() + b"\n")
                    await writer.drain()
                except ConnectionError:
                    pass


async def serve(key: str, seed: int, host: str = "127.0.0.1", port: int = DEFAULT_PORT,
                ready=None) -> None:
    """Kör rummet tills processen avbryts. ready(port) anropas när servern lyssnar."""
    room = Room(key, seed)
    writers: dict[Seat, asyncio.StreamWriter] = {}
    server = await asyncio.start_server(lambda r, w: _client(room, writers, r, w), host, port, limit=MAX_LINE)
    if ready is not None:
        ready(server.sockets[0].getsockname()[1])
    clock = asyncio.ensure_future(_clock(room, writers))
    try:
        async with server:
            await server.serve_forever()
    finally:
        clock.cancel()


class TcpChannel:
    """Tråden till servern för `PushGame`: en läsande tråd lägger raderna i en kö, `receive` tömmer den."""

    def __init__(self, host: str, port: int, timeout: float = 30.0) -> None:
        self.sock = socket.create_connection((host, port), timeout=timeout)
        self.sock.settimeout(None)
        self._in = self.sock.makefile("rb")
        self._q: queue.Queue[str] = queue.Queue()
        self._lock = threading.Lock()
        self.closed = False
        self._reader = threading.Thread(target=self._read, daemon=True)
        self._reader.start()

    def _read(self) -> None:
        try:
            for line in self._in:
                self._q.put(line.decode())
        except (OSError, ValueError):
            pass
        self.closed = True

    def wait(self, timeout: float) -> str:
        """Nästa rad, med väntan (hälsningen)."""
        try:
            return self._q.get(timeout=timeout)
        except queue.Empty:
            raise ConnectionError("servern svarar inte") from None

    def send(self, text: str) -> None:
        with self._lock:
            self.sock.sendall(text.encode() + b"\n")

    def receive(self) -> list[str]:
        out = []
        while True:
            try:
                out.append(self._q.get_nowait())
            except queue.Empty:
                return out

    def close(self) -> None:
        self.closed = True
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.sock.close()


def connect(address: str, timeout: float = 30.0) -> PushGame:
    """Ett `PushGame` mot servern på "värd:port" (eller bara "värd", eller ":port"), klart att visa: väntar
    på hälsningen och den första sändningen."""
    host, _, port = address.rpartition(":") if ":" in address else (address, "", "")
    ch = TcpChannel(host or "127.0.0.1", int(port) if port else DEFAULT_PORT)
    first = json.loads(ch.wait(timeout))
    if "error" in first:
        ch.close()
        raise ConnectionError(first["error"])
    if first["hello"].get("proto") != PROTOCOL:
        ch.close()
        raise ConnectionError("servern har en annan version av spelet")
    game = PushGame(first["hello"], ch)
    deadline = time.monotonic() + timeout
    while not game.ready:
        if time.monotonic() > deadline or ch.closed:
            ch.close()
            raise ConnectionError("servern skickade inget läge")
        game.poll()
        time.sleep(0.01)
    return game
