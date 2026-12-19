"""Websocket-servern för den gemensamma servern hos Hetzner (`docs/SERVER.md`): lobbyn, rummen och klockan.

Vägar (bakom Caddys `handle /k114*`):
- `/k114`: websocket. Första meddelandet är `{"op": "create", "room": "duell-ovning"}` (nytt rum, koden kommer i
  hälsningen) eller `{"op": "join", "code": "ACDE", "token": …}` (gå med; med platsens nyckel tillbaka till sin båt).
  Svaret är `{"hello": …}` och sedan sändningarna (`sim.net.Seat.push`); därefter skickar klienten bara order
  (`{"op": "command", "a": [text]}`). Ett nej är `{"error": "…"}`, på svenska, och anslutningen stängs.
- `/k114/halsa`: `{"rum": …, "spelare": …, "alla_rum": …}` (`caddy/installera.sh` i serverrepot och `deploy/k114-byt`
  väntar på `"alla_rum": 0`, med mellanslag som `json.dumps` skriver det: också rum där starpom väntar på en kapten).

Bara `Origin` i `origins` (`https://thohig.github.io`) får öppna en websocket. Kommer anslutningen från
127.0.0.1 (Caddy) gäller adressen i `X-Forwarded-For`, annars aldrig.
"""
from __future__ import annotations

import asyncio
import json
import time
from collections import deque
from http import HTTPStatus

from websockets.asyncio.server import ServerConnection, serve as ws_serve
from websockets.extensions.permessage_deflate import ServerPerMessageDeflateFactory
from websockets.exceptions import ConnectionClosed

from sim.net import Clock, Seat

from .lobby import Lobby, LobbyError

PREFIX = "/k114"
ORIGINS = ["https://thohig.github.io"]
HELLO_TIMEOUT_S = 30           # så länge får en ny anslutning vara tyst innan den säger vad den vill
MAX_MESSAGE = 4096             # en order är en rad
MESSAGES_PER_10_S = 40         # fler än så från en anslutning: den stängs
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

    def __init__(self, lobby: Lobby | None = None, prefix: str = PREFIX) -> None:
        self.lobby = lobby or Lobby()
        self.prefix = prefix
        self.conns: dict[Seat, ServerConnection] = {}

    # ------------------------------------------------------------------ http: hälsan, fel väg
    def process_request(self, connection, request):
        if request.path == self.prefix + "/halsa":
            r = connection.respond(HTTPStatus.OK, json.dumps(self.lobby.health()) + "\n")
            r.headers["Content-Type"] = "application/json"
            return r
        if request.path != self.prefix:
            return connection.respond(HTTPStatus.NOT_FOUND, "Inte här.\n")
        return None

    # ------------------------------------------------------------------ en anslutning
    async def _send(self, ws: ServerConnection, text: str) -> None:
        await asyncio.wait_for(ws.send(text), SEND_TIMEOUT_S)

    async def _seat_for(self, ws: ServerConnection, ip: str) -> Seat:
        first = json.loads(await asyncio.wait_for(ws.recv(), HELLO_TIMEOUT_S))
        op = first.get("op") if isinstance(first, dict) else None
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
        ip = client_ip(ws)
        seat: Seat | None = None
        try:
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
            seat = await self._seat_for(ws, ip)
            self.conns[seat] = ws
            await self._send(ws, seat.hello())
            if first := seat.push():
                await self._send(ws, first)
            recent: deque[float] = deque()
            async for msg in ws:
                now = time.monotonic()
                recent.append(now)
                while recent and now - recent[0] > 10:
                    recent.popleft()
                if len(recent) > MESSAGES_PER_10_S or len(msg) > MAX_MESSAGE:
                    raise LobbyError("för många eller för långa meddelanden")
                seat.handle(msg if isinstance(msg, str) else msg.decode())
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
        finally:
            release()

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


async def run(host: str = "127.0.0.1", port: int = 8802, origins: list[str] | None = ORIGINS,
              prefix: str = PREFIX, ready=None, server: Server | None = None) -> None:
    """Kör servern tills processen avbryts. origins None: alla (bara för utveckling på den egna datorn).
    ready(port) anropas när den lyssnar."""
    srv = server or Server(prefix=prefix)
    async with ws_serve(srv.handler, host, port, origins=origins, process_request=srv.process_request,
                        max_size=MAX_MESSAGE, ping_interval=20, ping_timeout=20,
                        compression=None, extensions=[DEFLATE]) as ws_server:   # Clydes första sjökort 4,6 MB ⇒ ~210 kB
        if ready is not None:
            ready(next(iter(ws_server.sockets)).getsockname()[1])
        clock = asyncio.ensure_future(srv.clock())
        try:
            await asyncio.Future()
        finally:
            clock.cancel()
