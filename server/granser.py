"""Gränserna mot missbruk (planens A1, kaptenens beslut 2026-12-20): en spelare som medvetet saboterar spelet för andra.

Adressen sparas och loggas aldrig i klartext. Lobbyn gör om den till en saltad hash (`Guard.address`: HMAC-SHA256 med
ett salt som bara finns i serverns tillstånd, `<datamapp>/salt`, skapat första gången med 32 slumpade byte och
rättigheterna 0600; aldrig i repot), och allt nedan räknar på hashen. Ingenting av det skrivs till disk: räknarna finns
i minnet så länge de räknas, och de nycklar en adress gått in med bara som nyckelns SHA-256 (`spelare.owner`).
En rad i serverns logg om en gräns (`Guard.refused`) har hashens 12 första tecken, högst en gång i timmen per adress
och gräns.

Gränserna (per adress är IPv4-adressen eller IPv6-nätet /64, `lobby.ip_key`; per nät IPv4-adressen eller IPv6-nätet
/48, `net_key`, som ett hem ofta har helt):
- **anslutningar:** högst `CONNECTIONS_PER_MIN` nya i minuten per adress (också de som får nej), och samtidigt
  `lobby.MAX_CONNECTIONS_PER_IP`;
- **order:** en hink per anslutning, `ORDERS_PER_S` i sekunden och högst `ORDER_BURST` i en följd (per adress
  följer det av de tre anslutningarna); en anslutning som tömt hinken stängs;
- **meddelandet:** högst `MAX_MESSAGE` byte (websockets stänger större med 1009), och bara en order som
  `sim.net.order_text` godtar; allt annat stänger anslutningen i lobbyn och når aldrig områdets process;
- **spelarnycklar:** högst `NEW_KEYS_PER_HOUR` olika nycklar i timmen per adress, och högst `KEYS_PER_NET` olika
  nycklar per nät som gått in de senaste `KEY_MEMORY_S` (en ny nyckel tar en ledig båt, och båten blir nyckelns tills
  patrullen är slut, havet börjar om eller nyckeln varit borta ett dygn i ett fullt område, `omrade.Area._boat_for`: utan det tog en adress som gick in och ut med en
  ny nyckel tre i timmen alla åtta båtarna i området på några timmar, och en /48 kom förbi gränsen per /64 direkt);
- **`fel`:** högst `MARKS_PER_HOUR` markeringar i timmen per adress; fler går inte vidare till området (de tar
  annars de 100 platserna i filen och sparningarna);
- **flyttkoder:** högst `CODE_TRIES` försök att lösa in en på tio minuter per adress, och `CODES_PER_HOUR` begärda i timmen (SP2);
- **båtar:** högst `BOATS_PER_ADDRESS` anslutningar till världens områden samtidigt per adress (två spelare i samma
  hem går); båtarna i världen per adress begränsas av `KEYS_PER_NET`;
- **väntan:** havet väntar `sim.net.GRACE_S` på en kapten som försvunnit (en tappad anslutning) bara om anslutningen
  varat minst `GRACE_MIN_CONNECTED_S` och spelarens nyckel inte fått havet att vänta de senaste `GRACE_EVERY_S`;
  annars tar starpom befälet genast (`Guard.grace`, `Area.leave`). Väntan räknas per nyckel (två spelare i ett hem
  har var sin) och bara när den ges: är kaptenen den siste i området tar starpom befälet ändå, och då frågas inte. Utan det höll en spelare som gick in och ut havet stilla för
  alla (fuzzprovet: 2 spelsekunder på en minut).

`lift()` tar bort gränserna för provens egen server på den egna datorn (alla botar kommer från 127.0.0.1).
"""
from __future__ import annotations

import hashlib
import hmac
import ipaddress
import os
import secrets
import sys
import time
from collections import deque
from pathlib import Path

from . import lobby as _lobby
from .lobby import LobbyError, ip_key

MAX_MESSAGE = 4096                 # en order är en rad (websockets `max_size`)
ORDERS_PER_S = 10.0
ORDER_BURST = 20
CONNECTIONS_PER_MIN = 10           # klienten försöker igen efter 1, 2, 4, 8, 15 och 30 s: sex på en minut
NEW_KEYS_PER_HOUR = 3            # en ny nyckel tar en av områdets 8 platser: två i ett hem och en till
KEYS_PER_NET = 3                   # olika nycklar (båtar) per nät som räknas samtidigt: två i ett hem och en till
KEY_MEMORY_S = 7 * 24 * 3600.0     # så länge räknas en nyckel efter att den senast gick in (havets tid före epoken, 7.8, `varld.SEA_S`)
MARKS_PER_HOUR = 5
BOATS_PER_ADDRESS = 2
CODE_TRIES = 5                     # gissade (eller rätta) flyttkoder per adress i `CODE_TRY_S` (SP2, `server/flytten.py`)
CODE_TRY_S = 600.0
CODES_PER_HOUR = 10                # begärda flyttkoder per adress
GRACE_MIN_CONNECTED_S = 60.0       # verkliga sekunder: kortare anslutningar väntas inte in
GRACE_EVERY_S = 600.0              # en väntan per adress och tio minuter
LOG_EVERY_S = 3600.0               # en rad om en gräns per adress och gräns
SALT_FILE = "salt"
SALT_BYTES = 32
HASH_CHARS = 32                    # 128 bitar räcker för att skilja adresser åt

TOO_FAST = "för många meddelanden"
TOO_MANY_CONNECTIONS = "för många anslutningar från samma adress, försök om en stund"
TOO_MANY_KEYS = "för många nya spelare från samma adress, försök senare"
TOO_MANY_BOATS = "högst två båtar från samma adress"
TOO_MANY_TRIES = "för många försök med flyttkoder från samma adress: vänta tio minuter"
TOO_MANY_CODES = "för många flyttkoder från samma adress, försök om en stund"
TOO_MANY_OWNED = "för många båtar i världen från samma adress"


def lift() -> None:
    """Inga gränser per adress (provens server på den egna datorn: alla botar från 127.0.0.1)."""
    global ORDERS_PER_S, ORDER_BURST, CONNECTIONS_PER_MIN, NEW_KEYS_PER_HOUR, MARKS_PER_HOUR, BOATS_PER_ADDRESS
    global GRACE_MIN_CONNECTED_S, GRACE_EVERY_S, KEYS_PER_NET, CODE_TRIES, CODES_PER_HOUR
    big = 10 ** 6
    ORDERS_PER_S = ORDER_BURST = CONNECTIONS_PER_MIN = NEW_KEYS_PER_HOUR = MARKS_PER_HOUR = BOATS_PER_ADDRESS = big
    KEYS_PER_NET = CODE_TRIES = CODES_PER_HOUR = big
    GRACE_MIN_CONNECTED_S = GRACE_EVERY_S = 0.0
    _lobby.MAX_CONNECTIONS_PER_IP = _lobby.MAX_NEW_ROOMS_PER_IP_HOUR = big


def net_key(ip: str) -> str:
    """Nätet som räknar nycklarna: IPv4-adressen (som `ip_key`), eller IPv6-nätet /48 (ett hem har ofta /48 eller /56,
    och var /64 i det vore annars en egen adress)."""
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return ip
    if a.version == 6 and a.ipv4_mapped is None:
        return str(ipaddress.ip_network(f"{a}/48", strict=False))
    return ip_key(ip)


def load_salt(root: Path) -> bytes:
    """Saltet i serverns tillstånd (`<datamapp>/salt`), skapat första gången; utan skrivbar mapp ett salt för
    processens livstid (hasharna räknas ändå bara i minnet)."""
    path = Path(root) / SALT_FILE
    try:
        data = bytes.fromhex(path.read_text().strip())
        if len(data) >= 16:
            return data
    except (OSError, ValueError):
        pass
    salt = secrets.token_bytes(SALT_BYTES)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(salt.hex() + "\n")
        os.replace(tmp, path)
    except OSError as e:
        print(f"saltet kunde inte sparas ({type(e).__name__}): ett nytt för den här processen", file=sys.stderr)
    return salt


class Bucket:
    """En hink: `rate` i sekunden, högst `burst` i en följd."""

    __slots__ = ("rate", "burst", "tokens", "t")

    def __init__(self, rate: float, burst: float, now: float) -> None:
        self.rate, self.burst, self.tokens, self.t = rate, burst, float(burst), now

    def take(self, now: float) -> bool:
        self.tokens = min(self.burst, self.tokens + (now - self.t) * self.rate)
        self.t = now
        if self.tokens < 1.0:
            return False
        self.tokens -= 1.0
        return True


def _recent(d: deque, now: float, span: float) -> deque:
    while d and now - d[0][0] >= span:
        d.popleft()
    return d


class Guard:
    """Räknarna per adresshash. Lobbyn (`server/app.py`) frågar före varje anslutning, spelare, båt och markering."""

    def __init__(self, salt: bytes, clock=time.monotonic) -> None:
        self._salt = salt
        self.clock = clock
        self._conns: dict[str, deque] = {}           # (tid,) per adress, den senaste minuten
        self._keys: dict[str, deque] = {}            # (tid, nyckelns SHA-256) per adress, den senaste timmen
        self._owned: dict[str, dict[str, float]] = {}  # nät ⇒ nyckelns SHA-256 ⇒ när den senast gick in
        self._marks: dict[str, deque] = {}           # (tid,) per adress, den senaste timmen
        self._tries: dict[str, deque] = {}           # (tid,) per adress: försöken att lösa in en flyttkod (SP2)
        self._codes: dict[str, deque] = {}           # (tid,) per adress: begärda flyttkoder, den senaste timmen
        self._boats: dict[str, int] = {}
        self._graced: dict[str, float] = {}           # när nyckeln (SHA-256) senast fick havet att vänta
        self._logged: dict[tuple[str, str], float] = {}
        self._tended = 0.0

    def address(self, ip: str) -> str:
        """Adressens saltade hash: det enda om adressen som räknas, och aldrig adressen själv."""
        return hmac.new(self._salt, ip_key(ip).encode(), hashlib.sha256).hexdigest()[:HASH_CHARS]

    def network(self, ip: str) -> str:
        """Nätets saltade hash (`net_key`): för IPv4 samma som `address`."""
        return hmac.new(self._salt, net_key(ip).encode(), hashlib.sha256).hexdigest()[:HASH_CHARS]

    def refused(self, addr: str, why: str) -> None:
        """En rad i serverns logg om en gräns, med hashens början: högst en gång i timmen per adress och gräns."""
        now = self.clock()
        k = (addr, why)
        if now - self._logged.get(k, -LOG_EVERY_S) >= LOG_EVERY_S:
            self._logged[k] = now
            print(f"gräns: {addr[:12]} {why}", file=sys.stderr, flush=True)

    def connection(self, addr: str) -> None:
        """En ny anslutning (LobbyError: för många den senaste minuten)."""
        now = self.clock()
        d = _recent(self._conns.setdefault(addr, deque()), now, 60.0)
        d.append((now,))
        if len(d) > CONNECTIONS_PER_MIN:
            self.refused(addr, "anslutningar")
            raise LobbyError(TOO_MANY_CONNECTIONS)

    def orders(self) -> Bucket:
        """Hinken för en anslutnings order."""
        return Bucket(ORDERS_PER_S, ORDER_BURST, self.clock())

    def player(self, addr: str, key_hash: str, net: str | None = None) -> None:
        """En spelarnyckel går in från adressen och nätet (`network`; utan: adressen). LobbyError: för många olika den
        senaste timmen från adressen, eller nätet har redan `KEYS_PER_NET` nycklar som gått in de senaste
        `KEY_MEMORY_S`. En nyckel som räknas går alltid in igen."""
        now = self.clock()
        net = addr if net is None else net
        owned = self._owned.setdefault(net, {})
        for h in [h for h, t in owned.items() if now - t >= KEY_MEMORY_S]:
            del owned[h]
        known = next((h for h in owned if hmac.compare_digest(h, key_hash)), None)
        d = _recent(self._keys.setdefault(addr, deque()), now, 3600.0)
        if known is None and not any(hmac.compare_digest(h, key_hash) for _, h in d):
            if len(d) >= NEW_KEYS_PER_HOUR:
                self.refused(addr, "spelarnycklar")
                raise LobbyError(TOO_MANY_KEYS)
            if len(owned) >= KEYS_PER_NET:
                self.refused(net, "båtar i världen")
                raise LobbyError(TOO_MANY_OWNED)
            d.append((now, key_hash))
        owned[known or key_hash] = now

    def same(self, key_hash: str) -> list[str]:
        """De andra nycklarna (SHA-256) som gått in från samma nät som den här de senaste `KEY_MEMORY_S`: för epoken är de
        samma kapten (7.8, `Area._captain`), också när områdets process stängt emellan."""
        return list(dict.fromkeys(h for owned in self._owned.values() if key_hash in owned
                                  for h in owned if h != key_hash))

    def boat_in(self, addr: str) -> None:
        """En båt till från adressen (LobbyError: den har redan `BOATS_PER_ADDRESS`); `boat_out` när den går."""
        n = self._boats.get(addr, 0)
        if n >= BOATS_PER_ADDRESS:
            self.refused(addr, "båtar")
            raise LobbyError(TOO_MANY_BOATS)
        self._boats[addr] = n + 1

    def boat_out(self, addr: str) -> None:
        n = self._boats.get(addr, 0) - 1
        if n > 0:
            self._boats[addr] = n
        else:
            self._boats.pop(addr, None)

    def grace(self, key_hash: str, connected_s: float) -> bool:
        """Ska havet vänta på kaptenen med nyckeln (SHA-256) vars anslutning just bröts efter `connected_s` sekunder?
        Fråga bara när väntan ges (andra är kvar i området): ett ja räknas som använt."""
        if connected_s < GRACE_MIN_CONNECTED_S:
            return False
        now = self.clock()
        last = self._graced.get(key_hash)
        if last is not None and now - last < GRACE_EVERY_S:
            return False
        self._graced[key_hash] = now
        return True

    def mark(self, addr: str) -> bool:
        """En `fel`-markering från adressen: False om den redan gjort `MARKS_PER_HOUR` den senaste timmen."""
        now = self.clock()
        d = _recent(self._marks.setdefault(addr, deque()), now, 3600.0)
        if len(d) >= MARKS_PER_HOUR:
            self.refused(addr, "fel")
            return False
        d.append((now,))
        return True

    def code_try(self, addr: str) -> None:
        """Ett försök att lösa in en flyttkod, räknat innan den prövas (LobbyError: för många). Den som nekas räknas inte till:
        tio minuter efter det första försöket går det igen."""
        now = self.clock()
        d = _recent(self._tries.setdefault(addr, deque()), now, CODE_TRY_S)
        if len(d) >= CODE_TRIES:
            self.refused(addr, "flyttkoder")
            raise LobbyError(TOO_MANY_TRIES)
        d.append((now,))

    def code_ask(self, addr: str) -> None:
        """En begärd flyttkod (LobbyError: för många den senaste timmen)."""
        now = self.clock()
        d = _recent(self._codes.setdefault(addr, deque()), now, 3600.0)
        if len(d) >= CODES_PER_HOUR:
            self.refused(addr, "begärda flyttkoder")
            raise LobbyError(TOO_MANY_CODES)
        d.append((now,))

    def tend(self, now: float | None = None) -> None:
        """Glöm det som inte räknas längre (högst en gång i minuten)."""
        now = self.clock() if now is None else now
        if now - self._tended < 60.0:
            return
        self._tended = now
        for table, span in ((self._conns, 60.0), (self._keys, 3600.0), (self._marks, 3600.0),
                            (self._tries, CODE_TRY_S), (self._codes, 3600.0)):
            for k in [k for k, d in table.items() if not _recent(d, now, span)]:
                del table[k]
        for k in [k for k, t in self._logged.items() if now - t >= LOG_EVERY_S]:
            del self._logged[k]
        for k in [k for k, t in self._graced.items() if now - t >= GRACE_EVERY_S]:
            del self._graced[k]
        for net, owned in list(self._owned.items()):
            for h in [h for h, t in owned.items() if now - t >= KEY_MEMORY_S]:
                del owned[h]
            if not owned:
                del self._owned[net]

    def size(self) -> int:
        """Adresserna som räknas (testerna: minnet växer inte utan gräns)."""
        return (len(self._tries) + len(self._codes) + len(self._conns) + len(self._keys) + len(self._marks) + len(self._boats) + len(self._logged) + len(self._graced)
                + len(self._owned))
