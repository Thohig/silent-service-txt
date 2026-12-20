"""Websocket-servern för den gemensamma servern hos Hetzner (`docs/SERVER.md`): lobbyn, rummen och klockan.

Vägar (bakom Caddys `handle /k114*`):
- `/k114`: websocket. Första meddelandet är `{"op": "create", "room": "duell-ovning"}` (nytt rum, koden kommer i
  hälsningen) eller `{"op": "join", "code": "ACDE", "token": …}` (gå med; med platsens nyckel tillbaka till sin båt).
  Svaret är `{"hello": …}` och sedan sändningarna (`sim.net.Seat.push`); därefter skickar klienten bara order
  (`{"op": "command", "a": [text]}`). Ett nej är `{"error": "…"}`, på svenska, och anslutningen stängs.
  Världens områden: `{"op": "enter", "area": "karibien", "player": …}` går in i området (`server/omrade.py`, en process
  per område som startas här och sparas och stängs när den sista båten gått); hälsningen har då `"area"`, ingen kod och
  spelarens nyckel i `"player"` (`server/spelare.py`, M5.2: klienten skapar den och sparar den innan den går in; utan
  nyckel svarar servern `NO_KEY` och skapar ingen, så att ingen båt hör till en nyckel som webbläsaren inte har).
- `/k114/omraden`: världens områden som menyn visar dem innan man går in (`Areas.status`, planens 5.6): epoken, om
  världen börjar om, havets datum och kaptenerna inne; läsbar från `origins` (CORS). Inga spelare.
- `/k114/halsa`: `{"rum": …, "spelare": …, "alla_rum": …, "omraden": …, "i_omraden": …}` (`caddy/installera.sh` i
  serverrepot och `deploy/k114-byt` väntar på `"alla_rum": 0`, med mellanslag som `json.dumps` skriver det: också rum
  där starpom väntar på en kapten, och öppna områden).

Bara `Origin` i `origins` (`https://thohig.github.io`) får öppna en websocket. Kommer anslutningen från
127.0.0.1 (Caddy) gäller adressen i `X-Forwarded-For`, annars aldrig. Adressen görs genast om till en saltad hash
(`server/granser.py`, planens A1) och räknas, sparas och loggas aldrig i klartext; gränserna mot missbruk (order per
sekund, meddelandets storlek och form, anslutningar per minut, nya spelarnycklar och `fel` per timme, två båtar per
adress) står där.
"""
from __future__ import annotations

import asyncio
import itertools
import json
import os
import signal
import sys
import time
from http import HTTPStatus
from pathlib import Path

from websockets.asyncio.server import ServerConnection, serve as ws_serve
from websockets.extensions.permessage_deflate import ServerPerMessageDeflateFactory
from websockets.exceptions import ConnectionClosed

from sim.net import Clock, Seat, mark_text, order_text

from . import granser
from .granser import MAX_MESSAGE, TOO_FAST, Guard, load_salt
from .omrade import AreaFull, AreaProcess, Areas, data_dir, world_areas
from .spelare import NO_KEY, owner, valid_key
from .lobby import Lobby, LobbyError

PREFIX = "/k114"
ORIGINS = ["https://thohig.github.io"]
HELLO_TIMEOUT_S = 30           # så länge får en ny anslutning vara tyst innan den säger vad den vill
STATUS_CACHE_S = 1.0           # `/k114/omraden` läser filerna högst en gång i sekunden (och när någon gått in eller ut)
SEND_TIMEOUT_S = 2.0           # en klient som inte tar emot stoppar inte de andra rummen
LOCAL = ("127.0.0.1", "::1")


def client_ip(ws: ServerConnection) -> str:
    """Spelarens adress: från Caddy (127.0.0.1) den i `X-Forwarded-For`, annars anslutningens."""
    ip = ws.remote_address[0] if ws.remote_address else "?"
    forwarded = ws.request.headers.get("X-Forwarded-For") if ws.request else None
    if ip in LOCAL and forwarded:
        return forwarded.split(",")[-1].strip()
    return ip


class Server:
    """Lobbyn och anslutningarna: en klocka för alla rum, en uppgift per anslutning."""

    def __init__(self, lobby: Lobby | None = None, prefix: str = PREFIX, data: Path | None = None,
                 origins: list[str] | None = ORIGINS, salt: bytes | None = None) -> None:
        """data: mappen där världens områden sparas (`area.data_dir()` som standard). origins: sidorna som får läsa
        områdenas läge (`/k114/omraden`) och öppna en websocket; None: alla (utvecklingen). salt: adressernas salt
        (`granser.load_salt`: i `data`, eller på servern i `STATE_DIRECTORY`; annars ett för processens livstid)."""
        self.lobby = lobby or Lobby()
        self.prefix = prefix
        self.origins = origins
        self.conns: dict[Seat, ServerConnection] = {}
        root = data if data is not None else data_dir()
        self.areas = Areas(root, self._deliver)
        self.area_conns: dict[int, ServerConnection] = {}
        self._ids = itertools.count(1)
        if salt is None:
            persisted = data is not None or os.environ.get("STATE_DIRECTORY")
            salt = load_salt(root) if persisted else os.urandom(granser.SALT_BYTES)
        self.guard = Guard(salt)
        self._status: tuple[float, tuple, str] | None = None

    def health(self) -> dict:
        """Rummen (`Lobby.health`) och områdena; `alla_rum` räknar också öppna områden (bytet väntar på dem)."""
        h = {**self.lobby.health(), **self.areas.health()}
        h["alla_rum"] += h["omraden"]
        return h

    # ------------------------------------------------------------------ http: hälsan, fel väg
    def process_request(self, connection, request):
        if request.path == self.prefix + "/halsa":
            r = connection.respond(HTTPStatus.OK, json.dumps(self.health()) + "\n")
            r.headers["Content-Type"] = "application/json"
            return r
        if request.path == self.prefix + "/omraden":
            now, inne = time.monotonic(), (self.areas.boats(), tuple(sorted(self.areas.open)))
            if self._status is None or now - self._status[0] >= STATUS_CACHE_S or self._status[1] != inne:
                self._status = (now, inne, json.dumps(self.areas.status(), ensure_ascii=False) + "\n")
            r = connection.respond(HTTPStatus.OK, self._status[2])
            r.headers["Content-Type"] = "application/json; charset=utf-8"
            r.headers["Cache-Control"] = "no-store"
            origin = request.headers.get("Origin")
            if self.origins is None:
                r.headers["Access-Control-Allow-Origin"] = "*"
            elif origin in self.origins:
                r.headers["Access-Control-Allow-Origin"] = origin
                r.headers["Vary"] = "Origin"
            return r
        if request.path != self.prefix:
            return connection.respond(HTTPStatus.NOT_FOUND, "Inte här.\n")
        return None

    # ------------------------------------------------------------------ en anslutning
    async def _send(self, ws: ServerConnection, text: str) -> None:
        await asyncio.wait_for(ws.send(text), SEND_TIMEOUT_S)

    def _seat_for(self, first: dict, ip: str) -> Seat:
        op = first.get("op")
        if op == "create":
            room = self.lobby.create(str(first.get("room", "duell-ovning")), ip)
            seat = room.take()
        elif op == "join":
            room = self.lobby.find(str(first.get("code", "")))
            token = first.get("token")
            seat = room.take(token=str(token)) if token else room.take()
            if seat is None:
                raise LobbyError("båten har redan en kapten" if token else "rummet är fullt")
        else:
            raise LobbyError("okänt meddelande")
        assert seat is not None
        return seat

    async def handler(self, ws: ServerConnection) -> None:
        real_ip = client_ip(ws)
        ip = self.guard.address(real_ip)            # bara hashen: adressen själv räknas och sparas aldrig
        net = self.guard.network(real_ip)
        seat: Seat | None = None
        try:
            self.guard.connection(ip)
            self.lobby.connect(ip)
        except LobbyError as e:
            await ws.close(1008, str(e)[:120])
            return
        released = False

        def release() -> None:
            # Före felmeddelandet: klienten ser felet och kan ansluta igen innan stängningen här är klar
            # (i Actions räknades en avvisad anslutning ännu när testet öppnade nästa, "för många anslutningar").
            nonlocal released
            if released:
                return
            released = True
            if seat is not None:
                self.conns.pop(seat, None)
                seat.room.release(seat)
            self.lobby.disconnect(ip)

        try:
            raw = await asyncio.wait_for(ws.recv(), HELLO_TIMEOUT_S)
            try:
                first = json.loads(raw)
            except RecursionError:
                raise ValueError("för djupt") from None
            if not isinstance(first, dict):
                raise LobbyError("okänt meddelande")
            if first.get("op") == "enter":
                await self._in_area(ws, first, ip, net)
                return
            seat = self._seat_for(first, ip)
            self.conns[seat] = ws
            await self._send(ws, seat.hello())
            if out := seat.push():
                await self._send(ws, out)
            bucket = self.guard.orders()
            async for msg in ws:
                self._limit(bucket, msg)
                seat.handle(msg)
                if out := seat.push():              # "Jest …" direkt
                    await self._send(ws, out)
        except LobbyError as e:
            release()
            await self._error(ws, str(e))
        except (ValueError, KeyError, IndexError, TypeError):
            release()
            await self._error(ws, "felaktigt meddelande")
        except (ConnectionClosed, asyncio.TimeoutError):
            pass
        except Exception as e:                      # ett fel i servern: syns i loggen, stänger bara den anslutningen
            print(f"anslutning: {type(e).__name__}: {str(e)[:200]}", file=sys.stderr, flush=True)
            release()
            await self._error(ws, "felaktigt meddelande")
        finally:
            release()

    def _limit(self, bucket: granser.Bucket, msg) -> str:
        """Ordern i meddelandet (`sim.net.order_text`), eller LobbyError/ValueError: anslutningen stängs. Hinken först,
        så att en ström av skräp kostar lika lite som en ström av order."""
        if not bucket.take(time.monotonic()):
            raise LobbyError(TOO_FAST)
        if len(msg) > MAX_MESSAGE:
            raise ValueError("för långt")
        return order_text(msg)

    # ------------------------------------------------------------------ världens områden
    async def _in_area(self, ws: ServerConnection, first: dict, addr: str, net: str | None = None) -> None:
        """En båt i ett område: orderna går till områdets process, och det den skickar kommer genom `_deliver`.
        addr: adressens hash (`Guard.address`), net nätets (`Guard.network`, nycklarna per nät). Till processen går bara order som lobbyn läst (`_limit`), skrivna om
        av lobbyn: ett trasigt meddelande stänger anslutningen här och når aldrig området."""
        key = str(first.get("area", ""))
        if key not in world_areas():
            raise LobbyError("det finns inget sådant område")
        player = valid_key(first.get("player"))          # klienten skapar och sparar nyckeln innan den går in
        if player is None:
            raise LobbyError(NO_KEY)
        self.guard.player(addr, owner(player), net)
        self.guard.boat_in(addr)
        c = next(self._ids)
        self.area_conns[c] = ws
        area: AreaProcess | None = None
        since = time.monotonic()
        try:
            try:
                area = await self.areas.enter(key, c, player)
            except AreaFull as e:                       # den nionde båten (M5.4)
                raise LobbyError(str(e)) from None
            bucket = self.guard.orders()
            async for msg in ws:
                text = self._limit(bucket, msg)
                if mark_text(text) is not None and not self.guard.mark(addr):
                    continue                            # för många `fel` från adressen: går inte till området
                area.message(c, json.dumps({"op": "command", "a": [text]}, ensure_ascii=False))
        finally:
            self.guard.boat_out(addr)
            self.area_conns.pop(c, None)
            if area is not None:
                await self.areas.leave(area, c, self._grace(area, c, player, time.monotonic() - since))

    def _grace(self, area: AreaProcess, c: int, player: str, connected_s: float) -> bool:
        """Ska havet vänta på kaptenen vars anslutning `c` just bröts (`Guard.grace`)? Frågan ställs bara när väntan
        ges, alltså när andra är kvar i området (annars tar starpom befälet ändå, `Area.leave`), och per nyckel:
        två spelare i ett hem har var sin väntan, och en utloggning med området tomt tar ingen."""
        return bool(area.conns - {c}) and self.guard.grace(owner(player), connected_s)

    async def _deliver(self, c: int, kind: str, text: str) -> None:
        ws = self.area_conns.get(c)
        if ws is None:
            return
        if kind == "e":
            await self._error(ws, text)
            return
        try:
            await self._send(ws, text)
        except (ConnectionClosed, asyncio.TimeoutError):
            asyncio.ensure_future(ws.close())

    async def _error(self, ws: ServerConnection, text: str) -> None:
        try:
            await self._send(ws, json.dumps({"error": text}))
            await ws.close(1008, text[:120])
        except (ConnectionClosed, asyncio.TimeoutError):
            pass

    # ------------------------------------------------------------------ klockan
    def step(self, dt: float, now: float | None = None) -> None:
        """Lobbyns tillsyn och alla rummens klocka (utan nätet: testerna)."""
        closed = self.lobby.tend(now)
        self.guard.tend()
        if closed:
            for seat, ws in list(self.conns.items()):
                if seat.room.code in closed:
                    asyncio.ensure_future(self._error(ws, "rummet är stängt"))
        for e in self.lobby.rooms.values():
            e.room.advance(dt)

    async def clock(self) -> None:
        """Klockan (`sim.net.Clock`, delad med workern i webbläsaren) för alla rum, och sändningarna."""
        async def send(seat: Seat, out: str) -> None:
            ws = self.conns.get(seat)
            if ws is None:
                return
            try:
                await self._send(ws, out)
            except (ConnectionClosed, asyncio.TimeoutError):
                asyncio.ensure_future(ws.close())
        await Clock(self.step, self.conns.keys).run(send)


# Komprimeringen med hela fönstret (15 bitar, 32 kB). websockets standard är 12 bitar och memLevel 5, för att spara
# minne med många anslutningar; men en sändning är ofta större än 4 kB, så den förra gick inte att återanvända, och
# på servern blev trafiken ~9 gånger större (2,4 i stället för 0,3 kB/s per spelare i tid 1; docs/SERVER.md § 6).
# Kostnaden är ~300 kB per anslutning, högst ~20 MB med 60 anslutningar.
DEFLATE = ServerPerMessageDeflateFactory(server_max_window_bits=15, compress_settings={"memLevel": 8})


def _stop(stop: asyncio.Future) -> None:
    if not stop.done():
        stop.set_result(None)


async def run(host: str = "127.0.0.1", port: int = 8802, origins: list[str] | None = ORIGINS,
              prefix: str = PREFIX, ready=None, server: Server | None = None, data: Path | None = None) -> None:
    """Kör servern tills processen avbryts. origins None: alla (bara för utveckling på den egna datorn).
    ready(port) anropas när den lyssnar."""
    srv = server or Server(prefix=prefix, data=data, origins=origins)
    async with ws_serve(srv.handler, host, port, origins=origins, process_request=srv.process_request,
                        max_size=MAX_MESSAGE, ping_interval=20, ping_timeout=20,
                        compression=None, extensions=[DEFLATE]) as ws_server:   # Clydes första sjökort 4,6 MB ⇒ ~210 kB
        if ready is not None:
            ready(next(iter(ws_server.sockets)).getsockname()[1])
        clock = asyncio.ensure_future(srv.clock())
        stop: asyncio.Future = asyncio.get_running_loop().create_future()
        try:
            asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, _stop, stop)   # systemctl stop
        except (ValueError, RuntimeError, NotImplementedError):
            pass                                    # inte i huvudtråden (testerna)
        try:
            await stop
        finally:
            clock.cancel()
            await srv.areas.close_all()             # områdena sparas innan servern går
