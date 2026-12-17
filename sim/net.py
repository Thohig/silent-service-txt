"""Nätet för ett rum med flera båtar: en server som håller havet och en klient per båt.

Servern (`serve`) öppnar ett rum (`sim.sea.open_room`) och väntar på anslutningar; varje anslutning får
nästa lediga båt och pratar med dess `GameHost` (`sim/remote.py`), en JSON-rad per fråga och svar. Tappas en
anslutning blir båten ledig igen och nästa anslutning tar den, med det som hänt under tiden (havet väntar:
låstakten går inte utan alla båtar). Klienten är `connect`, ett `RemoteGame` över TCP.

Bara för samma dator eller ett betrott nät: inget lösenord, ingen kryptering. Webbläsaren kan inte öppna en
TCP-anslutning; webbklienten behöver en websocket (`docs/FLERSPEL.md` §4, servern hos Hetzner).
"""
from __future__ import annotations

import asyncio
import json
import socket
from typing import Any

from .remote import GameHost, RemoteGame
from .sea import open_room

DEFAULT_PORT = 8714
MAX_LINE = 64 * 1024 * 1024        # ett sjökort i Clyde är ~0,7 MB


class Room:
    """Havet och en värd per båt; vilka båtar som har en anslutning."""

    def __init__(self, key: str, seed: int) -> None:
        self.key, self.seed = key, seed
        self.games = open_room(key, seed)
        self.hosts = [GameHost(g) for g in self.games]
        self.taken: set[int] = set()

    def take(self) -> int | None:
        free = [n for n in range(len(self.games)) if n not in self.taken]
        if not free:
            return None
        self.taken.add(free[0])
        return free[0]

    def hello(self, n: int) -> dict[str, Any]:
        return {"boat": n, "name": self.games[n].scenario.boat_name, "room": self.key, "seed": self.seed,
                "boats": len(self.games)}


async def _client(room: Room, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    n = room.take()
    if n is None:
        writer.write((json.dumps({"error": "rummet är fullt"}) + "\n").encode())
        await writer.drain()
        writer.close()
        return
    writer.write((json.dumps(room.hello(n)) + "\n").encode())
    await writer.drain()
    try:
        while line := await reader.readline():
            try:
                reply = room.hosts[n].handle(line.decode())
            except Exception as e:          # en felaktig fråga stänger bara den anslutningen
                reply = json.dumps({"error": f"{type(e).__name__}: {e}"})
            writer.write(reply.encode() + b"\n")
            await writer.drain()
    except (ConnectionError, asyncio.IncompleteReadError):
        pass
    finally:
        room.taken.discard(n)
        writer.close()


async def serve(key: str, seed: int, host: str = "127.0.0.1", port: int = DEFAULT_PORT,
                ready=None) -> None:
    """Kör rummet tills processen avbryts. ready(port) anropas när servern lyssnar."""
    room = Room(key, seed)
    server = await asyncio.start_server(lambda r, w: _client(room, r, w), host, port, limit=MAX_LINE)
    if ready is not None:
        ready(server.sockets[0].getsockname()[1])
    async with server:
        await server.serve_forever()


class TcpTransport:
    """Frågorna till servern, en rad i taget (blockerande: svaret kommer på millisekunder lokalt)."""

    def __init__(self, host: str, port: int, timeout: float = 30.0) -> None:
        self.sock = socket.create_connection((host, port), timeout=timeout)
        self._f = self.sock.makefile("rwb")
        self.hello = self._read()
        if "error" in self.hello:
            raise ConnectionError(self.hello["error"])

    def _read(self) -> dict:
        line = self._f.readline()
        if not line:
            raise ConnectionError("servern stängde anslutningen")
        return json.loads(line)

    def __call__(self, request: str) -> str:
        self._f.write(request.encode() + b"\n")
        self._f.flush()
        line = self._f.readline()
        if not line:
            raise ConnectionError("servern stängde anslutningen")
        if line.startswith(b'{"error"'):
            raise RuntimeError(json.loads(line)["error"])
        return line.decode()

    def close(self) -> None:
        self._f.close()                  # filen håller annars uttaget öppet
        self.sock.close()


def connect(address: str) -> RemoteGame:
    """Ett `RemoteGame` mot servern på "värd:port" (eller bara "värd", eller ":port")."""
    host, _, port = address.rpartition(":") if ":" in address else (address, "", "")
    t = TcpTransport(host or "127.0.0.1", int(port) if port else DEFAULT_PORT)
    game = RemoteGame(t)
    game.hello = t.hello
    return game
