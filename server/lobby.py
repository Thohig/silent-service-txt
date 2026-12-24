"""Lobbyn: rummen efter kod, och gränserna som skyddar den gemensamma servern (`docs/SERVER.md` § 1 och 3).

Ett rum startas med en kod på fyra bokstäver (utan tecken som går att förväxla) och hittas med den; det finns
ingen öppen lista. Gränser per IP-adress (IPv6 per /64): anslutningar samtidigt och nya rum per timme, och
högst ett visst antal rum totalt. Ett rum där ingen kapten varit ansluten på `EMPTY_CLOSE_S` stängs, och
alla rum efter `MAX_AGE_S`. Inget sparas på disk. Lobbyn får aldrig adressen själv, bara dess saltade hash
(`server/granser.py`, `Guard.address`; `ip_key` görs på adressen innan den hashas), och den finns bara i minnet så
länge den räknas.
"""
from __future__ import annotations

import ipaddress
import random
import secrets
import time
from collections import deque
from dataclasses import dataclass, field

from sim.net import SHARED_SCALE_CAP, Room
from sim.scenario import ROOMS

CODE_CHARS = "ACDEFHJKLMNPRTUVWXY"      # inte B/8, G/6, I/1, O/0, Q, S/5, Z/2
CODE_LEN = 4
MAX_ROOMS = 20
MAX_CONNECTIONS_PER_IP = 3
MAX_NEW_ROOMS_PER_IP_HOUR = 6
EMPTY_CLOSE_S = 10 * 60
MAX_AGE_S = 3 * 3600


class LobbyError(Exception):
    """Ett nej som spelaren ska få se (på svenska)."""


def ip_key(ip: str) -> str:
    """IPv4-adressen, eller IPv6 per /64 (en anslutning har ofta hela nätet)."""
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return ip
    if a.version == 6:
        if a.ipv4_mapped is not None:
            return str(a.ipv4_mapped)
        return str(ipaddress.ip_network(f"{a}/64", strict=False))
    return str(a)


@dataclass
class Entry:
    room: Room
    created: float
    empty_since: float | None


@dataclass
class Lobby:
    clock: object = time.monotonic
    rng: random.Random = field(default_factory=lambda: random.Random(secrets.randbits(64)))
    rooms: dict[str, Entry] = field(default_factory=dict)
    broken: dict[str, Exception] = field(default_factory=dict)      # rummen som kastat och stängts, tills lobbyn sagt det
    _conns: dict[str, int] = field(default_factory=dict)
    _created: dict[str, deque] = field(default_factory=dict)

    # ------------------------------------------------------------------ anslutningar
    def connect(self, ip: str) -> None:
        k = ip_key(ip)
        if self._conns.get(k, 0) >= MAX_CONNECTIONS_PER_IP:
            raise LobbyError("för många anslutningar från samma adress")
        self._conns[k] = self._conns.get(k, 0) + 1

    def disconnect(self, ip: str) -> None:
        k = ip_key(ip)
        n = self._conns.get(k, 0) - 1
        if n > 0:
            self._conns[k] = n
        else:
            self._conns.pop(k, None)

    # ------------------------------------------------------------------ rummen
    def _code(self) -> str:
        while True:
            code = "".join(self.rng.choice(CODE_CHARS) for _ in range(CODE_LEN))
            if code not in self.rooms:
                return code

    def create(self, key: str, ip: str) -> Room:
        """Ett nytt rum (`ROOMS`); spelaren som startar det tar första platsen."""
        if key not in ROOMS:
            raise LobbyError("det finns inget sådant rum")
        now = self.clock()
        if len(self.rooms) >= MAX_ROOMS:
            raise LobbyError("servern är full, försök senare")
        made = self._created.setdefault(ip_key(ip), deque())
        while made and now - made[0] > 3600:
            made.popleft()
        if len(made) >= MAX_NEW_ROOMS_PER_IP_HOUR:
            raise LobbyError("för många nya rum från samma adress, försök om en stund")
        made.append(now)
        code = self._code()
        room = Room(key, self.rng.randrange(1_000_000), code=code, shared_cap=SHARED_SCALE_CAP)   # tid ≤ 10 på servern
        self.rooms[code] = Entry(room, now, now)
        return room

    def find(self, code: str) -> Room:
        e = self.rooms.get(str(code).strip().upper())
        if e is None:
            raise LobbyError("inget rum med den koden")
        return e.room

    def tend(self, now: float | None = None) -> list[str]:
        """Starpom i frånvarande kaptens ställe, och stäng tomma och gamla rum; koderna som stängdes."""
        now = self.clock() if now is None else now
        closed = []
        for code, e in list(self.rooms.items()):
            if not self.guarded(code, e.room.tend, now):
                continue
            if e.room.connected:
                e.empty_since = None
            elif e.empty_since is None:
                e.empty_since = now
            if (e.empty_since is not None and now - e.empty_since >= EMPTY_CLOSE_S) or now - e.created >= MAX_AGE_S:
                del self.rooms[code]
                closed.append(code)
        for k in [k for k, d in self._created.items() if not d or now - d[-1] > 3600]:
            del self._created[k]
        return closed

    def guarded(self, code: str, step, *args) -> bool:
        """Kör ett rums steg. Kastar det stängs bara det rummet (`broken`), och de andra går vidare; sant om det gick."""
        try:
            step(*args)
        except Exception as e:
            self.fail(code, e)
            return False
        return True

    def fail(self, code: str, error: Exception) -> None:
        """Rummet är trasigt: ut ur lobbyn, och lobbyn säger det till kaptenerna (`Server.step`)."""
        if self.rooms.pop(code, None) is not None:
            self.broken[code] = error

    def health(self) -> dict:
        """Hälsan: rum med någon kapten ansluten, och kaptenerna (starpom räknas inte)."""
        return {"rum": sum(1 for e in self.rooms.values() if e.room.connected),
                "spelare": sum(e.room.connected for e in self.rooms.values()),
                "alla_rum": len(self.rooms)}
