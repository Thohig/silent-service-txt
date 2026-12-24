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
  En spelare har en båt i världen åt gången (H2): har han en i ett annat hav är svaret `{"error": …, "har": {"omrade",
  "bat", "pavag"}}`, och klienten går in igen med `"lamna": ["<området>"]` om han lämnar den. Har han fler (från före H2)
  frågas han om en i taget, och listan växer. `"igen": true`: klienten återansluter efter ett avbrott och följer sin båt om den
  gått på en överfart; utan det har spelaren valt havet i menyn och frågas. `"erbjud"`: det starpom inte erbjudit spelaren
  förut (`rundtur`, `manöverprov`); klienten minns det.
  `"area": "staben"` (IN1, `server/intradet.py`): staben väljer havet. `"ny"`: spelaren har aldrig haft en båt, `"senast"`: havet
  där den förra var (klienten minns båda), `"forslag"`: havet menyn visade. Gick det inte står det i hälsningens `"bytt"`.
  Har spelarens plats gått till en annan kapten medan han var borta (7.10, `server/overgivna.py`) är svaret en gång
  `{"error": …, "borta": {"omrade", "bat"}}`, och han väljer hav igen.
  `"kort"` är namnet på områdets fasta kort om klienten hämtat det från Pages (`sim/chartfile.py`, 7.5): är det
  havets kort står det i hälsningen, och land, djupkurvor och fyrar skickas inte.
  Sändningarna är numrerade och orderna kvitteras, och en order som legat i en död förbindelse kastas
  (`server/forbindelse.py`: `nr`, `forb`, `kvitto`, `kastade`; från klienten `sedd`, `lop` och `ersatter`).
- `/k114/omraden`: världens områden som menyn visar dem innan man går in (`Areas.status`, planens 5.6): epoken, om
  världen börjar om, havets datum och kaptenerna inne; läsbar från `origins` (CORS). Inga spelare.
- `/k114/halsa`: `{"rum": …, "spelare": …, "alla_rum": …, "omraden": …, "i_omraden": …, "tillstand": …, "las": …, "proto": …}`
  (`proto`: `sim.remote.PROTOCOL`; `tillstand`: servern har en datamapp den kan skriva i, `las`: den håller låset
  där; provet efter utläggningen läser dem, U2; `caddy/installera.sh` i serverrepot och `deploy/k114-byt` väntar på `"alla_rum": 0`, med mellanslag som `json.dumps` skriver det: också rum
  där starpom väntar på en kapten, och öppna områden).

Bara `Origin` i `origins` (`https://thohig.github.io`) får öppna en websocket. Kommer anslutningen från
127.0.0.1 (Caddy) gäller adressen i `X-Forwarded-For`, annars aldrig. Adressen görs genast om till en saltad hash
(`server/granser.py`, planens A1) och räknas, sparas och loggas aldrig i klartext; gränserna mot missbruk (order per
sekund, meddelandets storlek och form, anslutningar per minut, nya spelarnycklar och `fel` per timme, två båtar per
adress) står där.

Planens A2: spärrlistan (`server/sparrar.py`, prövad för adressen vid varje anslutning och för spelaren i världen),
lobbyns rader i händelseloggen (`server/handelser.py`, `logg/lobby.jsonl`) och `k114-admin` (`server/admin.py`), som
talar med lobbyn genom en unix-socket i datamappen (`admin.sock`, `Server.admin_op`), aldrig över nätet.
"""
from __future__ import annotations

import asyncio
import contextlib
import itertools
import json
import math
import os
import random
import signal
import sys
import time
from http import HTTPStatus
from pathlib import Path

from websockets.asyncio.server import ServerConnection, serve as ws_serve
from websockets.extensions.permessage_deflate import ServerPerMessageDeflateFactory
from websockets.exceptions import ConnectionClosed

from sim.chartfile import valid_name
from sim.net import Clock, Seat, is_presence, mark_text, order_text
from sim.en import giltigt
from sim.overfart import AREA, AREA_NAMES, DEEP, PASS_AREAS, WORLD, hours, leg
from sim.remote import PROTOCOL

from . import granser, handelser, intradet
from .flytten import BAD_CODE, CODE_S, MOVED_AWAY, NO_BOAT, NOT_SAVED, SAME_BROWSER, Codes, MovedKey, Moves, clean
from .forbindelse import LIFE_CHECK_S, Link, Links, order_fields, seen_end, seen_text
from .granser import MAX_MESSAGE, TOO_FAST, Guard, load_salt
from .handelser import EventLog, short
from .hamnen import ClosedHarbor
from .hemkallade import BAN_REASON, BAN_S, TWICE, Recalls
from .overfarter import EDGE_RETRY_S, Crossings
from .omrade import (AREA_FULL, HARBOR, HARBOR_CLOSED, IDLE_LEFT, LEFT_BOAT, MONTHS, NO_ANSWER, NO_AREA, ON_ITS_WAY, WORLD_FULL, AreaFull, NoAnswer,
                     AreaProcess, Areas, all_areas, data_dir, harbor_open, world_areas)
from .omplacering import HOUR_S
from .nybat import Ends
from .overgivna import Abandoned
from .sparande import hold_lobby_lock
from .sparrar import Ban, BanError, Bans, normalize
from .spelare import NO_KEY, owner, valid_key
from .varldslaget import WorldState
from .lobby import Lobby, LobbyError

PREFIX = "/k114"
ORIGINS = ["https://thohig.github.io"]
HELLO_TIMEOUT_S = 30           # så länge får en ny anslutning vara tyst innan den säger vad den vill
STATUS_CACHE_S = 1.0           # `/k114/omraden` läser filerna högst en gång i sekunden (och när någon gått in eller ut)
SEND_TIMEOUT_S = 2.0           # en klient som inte tar emot stoppar inte de andra rummen
LOCAL = ("127.0.0.1", "::1")
ADMIN_SOCKET = "admin.sock"    # `k114-admin` (server/admin.py) talar med lobbyn här, i datamappen, aldrig över nätet
ADMIN_MAX = 1 << 16
MOVED_REASON = "omplacerad genom omröstning"
KICKED = "servern tog er ur spelet: starpom har befälet"     # `k114-admin sparka` (klienten försöker inte igen)
SAILED = "båten har lämnat området"                          # en överfart (7.7): klienten går in i nästa område
PRUNE_LOGS_S = 3600.0          # så ofta ser lobbyn efter gamla rader i händelseloggen (`handelser.prune`)
CLEAR_S = 5.0                  # så länge väntar en flytt på att den gamla webbläsarens anslutning är borta (SP2)
NOTED_EVERY_S = 3600.0         # en rad `nekad` i händelseloggen per spärr och timme


def _when(unix: float) -> str:
    t = time.gmtime(unix)
    return f"den {t.tm_mday} {MONTHS[t.tm_mon - 1]} kl. {t.tm_hour:02d}.{t.tm_min:02d} (UTC)"


LEAVE_MAX = 8                  # `lamna` i `enter`: så många hav läses
OFFERS_MAX = 4                 # `erbjud` i `enter`: det klienten säger att starpom inte erbjudit spelaren förut


class HasBoat(LobbyError):
    """Spelaren har redan en båt i ett annat hav (H2). Klienten frågar honom en gång, och går in igen med `lamna`: området
    han lämnar den i, och de han svarat om förut."""

    def __init__(self, area: str, name: str, crossing: bool, epoch: int | None = None) -> None:
        """epoch: världen båten är i (V2): menyn minns den, och ser när den världen slutat. None: ett hav för sig."""
        super().__init__(f"ni har redan en båt i {AREA_NAMES.get(area, area)}: {name}"
                         + (", på väg dit" if crossing else ""))
        self.has = {"omrade": area, "bat": name, "pavag": crossing, **({"epok": epoch} if epoch is not None else {})}


class NotMoved(LobbyError):
    """Koden gav ingen båt, och den nya nyckeln har ingen: webbläsaren får glömma den (`nej`, SP2)."""


class LostPlace(LobbyError):
    """Spelarens plats har gått till en annan kapten medan han var borta (7.10). Han får veta det en gång, i menyn, och
    väljer hav igen."""

    def __init__(self, post: dict, closed: dict | None = None) -> None:
        """post: `overgivna.Abandoned.of`. closed: havet är stängt för honom en stund (`Server._closed_word`). Med `slut` slutade båten medan han var borta (V4): ingen har tagit den."""
        area, name, end = post["omrade"], post["bat"], post.get("slut")
        where = AREA_NAMES.get(area, area)
        self.lost = {"omrade": area, "bat": name, **({"stangt": closed} if closed else {})}
        if end is not None:
            how = "gick förlorad" if end == "forlorad" else "är hemkallad"
            away = "" if post.get("ombord") else " medan ni var borta"      # han var ombord, men läste inte klart
            self.lost["slut"] = f"{how} i {where}{away}." + (" Starpom hade befälet." if away else "")
            if post.get("facit"):
                self.lost["facit"] = post["facit"]
            super().__init__(f"{name} {how} i {where}{away}")
            return
        super().__init__(f"er plats i {where} har gått till en annan kapten: ni var borta i mer än ett "
                         f"dygn och havet var fullt. {name} är hemkallad")


SETTLE_S = 8.0          # så länge väntar den som kommer tillbaka på beskedet om båten som slutade (`Server._settled`)
# tillbaka efter ett avbrott, men båten har slutat: början är ett av klientens slutgiltiga skäl, också i de äldre klienterna
BOAT_ENDED = "servern tog er ur spelet: er båts patrull är slut"


class ClosedAfterEnd(LobbyError):
    """Spelarens båt slutade nyss här, och havet är för litet för att den nya ska gå in långt därifrån (SF1, `server/nybat.py`)."""

    def __init__(self, area: str, until: float) -> None:
        t = time.gmtime(math.ceil(until / 60) * 60)
        self.closed = {"omrade": area, "till": until}
        super().__init__(f"er förra båt slutade nyss i {AREA_NAMES.get(area, area)}, och havet är för litet för en ny på annat håll. "
                         f"Det öppnar för er kl. {t.tm_hour:02d}.{t.tm_min:02d} (UTC); de andra haven är öppna")


class Moved(LobbyError):
    """Staben har omplacerat spelaren från området (planens A4): menyn säger varifrån och när han får komma tillbaka."""

    def __init__(self, area: str, until: float, boat: str | None = None, to: str | None = None) -> None:
        t = time.gmtime(math.ceil(until / 60) * 60)
        text = f"Omplacerad från {AREA_NAMES.get(area, area)}, åter tidigast {t.tm_hour:02d}.{t.tm_min:02d} (UTC)"
        self.moved = {"omrade": area, "till": until}
        if boat is not None and to is not None:
            text += f". {boat} väntar vid kanten till {AREA_NAMES[to]} med starpom"
            self.moved |= {"bat": boat, "vart": to}
        super().__init__(text)


class BoatMoved(LobbyError):
    """Nyckeln gäller inte längre: båten har flyttats till en annan webbläsare (SP2). Menyn säger det en gång och glömmer den."""

    def __init__(self) -> None:
        super().__init__(MOVED_AWAY)


CLOSE_REASON_MAX = 123         # byte: websocketens stängningsram rymmer 125, varav koden två


def close_reason(text: str) -> str:
    """Skälet i stängningsramen: högst `CLOSE_REASON_MAX` byte (å, ä och ö är två), utan att dela ett tecken."""
    return text.encode()[:CLOSE_REASON_MAX].decode(errors="ignore")


def leave_areas(value) -> set[str]:
    """`lamna` i `enter`: haven där spelaren sagt att han lämnar sin båt, en lista (eller ett ensamt namn)."""
    names = [value] if isinstance(value, str) else value[:LEAVE_MAX] if isinstance(value, list) else []
    return {n for n in names if isinstance(n, str)}


def banned_text(ban: Ban) -> str:
    """Spelarens nej när en spärr gäller (klienten försöker inte igen: `spärrad`). Skälet bara när servern själv
    spärrat (planens A3): det administratören skriver är hans."""
    why = f": {BAN_REASON}" if ban.skal == BAN_REASON else ""
    return f"spärrad från servern till {_when(ban.till)}{why}"


def recalled_text(until: float) -> str:
    """Nejet åt en spelare som kallats hem (planens A3 och 7.8: en egen båt sänkt, skarpa skott i fred, kärnladdningen;
    klienten försöker inte igen)."""
    return (f"hemkallad till Poljarnyj för skott mot stabens order: en ny båt i världen tidigast {_when(until)}. "
            "Två gånger på ett dygn spärrar er från servern ett dygn")


def client_ip(ws: ServerConnection) -> str:
    """Spelarens adress: från Caddy (127.0.0.1) den i `X-Forwarded-For`, annars anslutningens."""
    ip = ws.remote_address[0] if ws.remote_address else "?"
    forwarded = ws.request.headers.get("X-Forwarded-For") if ws.request else None
    if ip in LOCAL and forwarded:
        return forwarded.split(",")[-1].strip()
    return ip


# inget hav tar emot en ny båt åt spelaren när staben ska välja (IN1; en av klientens slutgiltiga, `anslutning.ts`)
ALL_FULL = "inget hav har plats för en ny båt åt er just nu"


class Server:
    """Lobbyn och anslutningarna: en klocka för alla rum, en uppgift per anslutning."""

    def __init__(self, lobby: Lobby | None = None, prefix: str = PREFIX, data: Path | None = None,
                 origins: list[str] | None = ORIGINS, salt: bytes | None = None,
                 admin_socket: Path | None = None, seed: int | None = None) -> None:
        """data: mappen där världens områden sparas (`area.data_dir()` som standard). origins: sidorna som får läsa
        områdenas läge (`/k114/omraden`) och öppna en websocket; None: alla (utvecklingen). salt: adressernas salt
        (`granser.load_salt`: i `data`, eller på servern i `STATE_DIRECTORY`; annars ett för processens livstid).
        admin_socket: var `k114-admin` når lobbyn (standard `<data>/admin.sock` när `data` är given eller på servern,
        `STATE_DIRECTORY`; annars ingen); `run` öppnar den. seed: havens frön dras ur det (e2e-provet); None: slumpade."""
        self.lobby = lobby or Lobby()
        self.prefix = prefix
        self.origins = origins
        self.conns: dict[Seat, ServerConnection] = {}
        root = data if data is not None else data_dir()
        self.events = EventLog(Path(root), handelser.LOBBY)
        self.crossings = Crossings(root)            # båtarna på väg mellan områdena (7.7)
        # den gemensamma världen (V1): före haven, för första gången kopierar den undan dem och överfarterna
        self.world = WorldState(Path(root), [k for k in all_areas() if k != HARBOR], log=self.events.write,
                                crossings=self.crossings)
        self.areas = Areas(root, self._deliver, rng=random.Random(seed), recalled=self._recalled, departed=self._departed, arrived=self._arrived,
                           taken=self._taken, moved=self._moved, barred=lambda h: self.bans.moved_until(h),
                           same=lambda h: self.guard.same(h), world=self.world)
        self.ends = Ends(Path(root), world=lambda: self.world.number)       # där spelarnas båtar slutade, för nästa båt (SF1)
        self.areas.finished, self.areas.avoid = self._finished, self.ends.avoid
        self.areas.governor.log = self.events.write         # lastens tak för medbåtarna (M10.3): raden `medbat_tak`
        self.abandoned = Abandoned(root)            # de som förlorat sin plats och inte fått veta det (7.10)
        self._entering: dict[int, tuple[str, str, str | None, dict]] = {}   # anslutningen → området, nyckeln, kortet, överfarten
        self.harbor = ClosedHarbor(root)            # hamnen från 7.6, stängd utom i verkstaden (H2)
        if not harbor_open():
            self.harbor.close(self.crossings)
        # anslutningen vars båt är på väg in → överfartens nummer, området, ägaren och båtarna han lämnar när den är inne
        self._leaving: dict[int, tuple[str, str, str, list[HasBoat]]] = {}
        # en spelare åt gången väljer hav (ägaren → låset och hur många som väntar på det): samma nyckel i två flikar
        # får aldrig två båtar
        self._choosing: dict[str, list] = {}
        self._refusals: dict[int, str | None] = {}  # anslutningarna där staben väljer hav → områdets nej (`_staff_sends`)
        self.area_conns: dict[int, ServerConnection] = {}
        self.links = Links()                        # numren på sändningarna, sena order och livstecknet
        self._ids = itertools.count(1)
        if salt is None:
            persisted = data is not None or os.environ.get("STATE_DIRECTORY")
            salt = load_salt(root) if persisted else os.urandom(granser.SALT_BYTES)
        self.guard = Guard(salt)
        self.root = Path(root)
        persisted = data is not None or bool(os.environ.get("STATE_DIRECTORY"))
        # k114-admin bara där servern har sitt tillstånd (inte i provens server utan datamapp: den vore i ens hem)
        self.admin_socket = (Path(admin_socket) if admin_socket is not None
                             else self.root / ADMIN_SOCKET if persisted else None)
        self.bans = Bans(self.root)                 # spärrlistan (planens A2): överlever en omstart
        self.keys = Moves(self.root)                # nycklarna som båtar flyttats till (SP2)
        self.codes = Codes()                        # flyttkoderna, bara i minnet
        self.recalls = Recalls(self.root)           # hemkallade för en sänkt egen båt (planens A3): också
        self._area_closed: set[int] = set()         # anslutningarna i områdena som området självt stängt (A3)
        self._reading: dict[str, tuple[str, int]] = {}      # ägaren → (havet, anslutningen) där hen läser slutet just nu (`_settled`)
        self.who: dict[ServerConnection, dict] = {}  # anslutningarna: adressens hash, och i världen ägaren och området
        self._kicked: dict[int, str] = {}           # anslutningarna i områdena som lobbyn tog ut: varför (`sparkad`, `flyttad`)
        self._noted: dict[tuple[str, str], float] = {}
        self._status: tuple[float, tuple, str] | None = None
        self._pruned = -math.inf
        self.lock = None                            # låset i datamappen (`hold_lobby_lock`), medan `run` går

    def health(self) -> dict:
        """Rummen (`Lobby.health`) och områdena; `alla_rum` räknar också öppna områden (bytet väntar på dem). `tillstand` och
        `las`: sparar servern? Utan `StateDirectory` i tjänstens fil finns ingen mapp, och världen är borta vid nästa
        omstart; det gick ett dygn 2026-12-21 utan att något sade det."""
        h = {**self.lobby.health(), **self.areas.health()}
        h["alla_rum"] += h["omraden"]
        h["tillstand"] = self.root.is_dir() and os.access(self.root, os.W_OK | os.X_OK)
        h["las"] = self.lock is not None
        h["proto"] = PROTOCOL                       # provet jämför det innan dess bot tar en båt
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

    async def _say(self, ws: ServerConnection, text: str = "{}") -> None:
        """En sändning till en klient som gått in: numrerad, med kvittenserna (`server/forbindelse.py`)."""
        link = self.links.open.get(ws)
        if link is None:
            await self._send(ws, text)
            return
        out, nr = link.wrap(text), link.nr
        await self._send(ws, out)
        link.sent(nr)

    async def _life(self, ws: ServerConnection, link: Link) -> None:
        try:
            await self._say(ws)
        except (ConnectionClosed, asyncio.TimeoutError):
            asyncio.ensure_future(ws.close())
        finally:
            link.busy = False

    def life(self) -> None:
        """Livstecknet till dem som inte hört något på ett tag, och det som väntar på en sändning när havet står still."""
        self.links.tend()
        for ws, link in list(self.links.open.items()):
            if link.due:
                link.busy = True                    # en långsam klient håller inte upp de andra
                asyncio.ensure_future(self._life(ws, link))

    async def life_clock(self) -> None:
        while True:
            self.prune_logs()
            await asyncio.sleep(LIFE_CHECK_S)
            self.life()

    def prune_logs(self) -> None:
        """Händelseloggens gamla rader (SP1), högst en gång i timmen: lobbyns egen, och de områdens vars process är borta (en
        som går gallrar sin egen när den skriver). Inget område startar under tiden: lobbyn gör en sak i taget."""
        now = time.monotonic()
        if now - self._pruned < PRUNE_LOGS_S:
            return
        self._pruned = now
        names = {p.name.split(".")[0] for p in handelser.files(self.root)}
        for name in sorted(names - set(self.areas.open)):
            try:
                handelser.prune(self.root, name)
            except OSError as e:
                print(f"händelseloggen {name}: {type(e).__name__}: {e}", file=sys.stderr, flush=True)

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
        seat.speak(first.get("sprak"))
        return seat

    async def handler(self, ws: ServerConnection) -> None:
        real_ip = client_ip(ws)
        ip = self.guard.address(real_ip)            # bara hashen: adressen själv räknas och sparas aldrig
        net = self.guard.network(real_ip)
        seat: Seat | None = None
        try:
            self.guard.connection(ip)
        except LobbyError as e:
            await ws.close(1008, close_reason(str(e)))
            return
        if (ban := self.bans.match("adress", ip)) is not None:
            self._refused(ban.slag, ban.hash, ip)
            await self._error(ws, banned_text(ban))
            return
        try:
            self.lobby.connect(ip)
        except LobbyError as e:
            await ws.close(1008, close_reason(str(e)))
            return
        self.who[ws] = {"adress": ip}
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
            self.links.leave(ws)
            self.lobby.disconnect(ip)
            self.who.pop(ws, None)

        try:
            raw = await asyncio.wait_for(ws.recv(), HELLO_TIMEOUT_S)
            try:
                first = json.loads(raw)
            except RecursionError:
                raise ValueError("för djupt") from None
            if not isinstance(first, dict):
                raise LobbyError("okänt meddelande")
            if first.get("op") in ("flyttkod", "los_in"):
                try:
                    out = await (self._move_code(first, ip) if first["op"] == "flyttkod" else self._move_here(first, ip, net))
                except (LobbyError, ConnectionClosed):
                    raise
                except Exception as e:              # aldrig felets text: meddelandet har en kod och en nyckel
                    print(f"flytten: {type(e).__name__}", file=sys.stderr, flush=True)
                    raise ValueError from None
                release()
                await self._send(ws, json.dumps(out, ensure_ascii=False))
                await ws.close(1000)
                return
            if first.get("op") == "enter":
                await self._in_area(ws, first, ip, net)
                return
            if first.get("token"):
                self.links.replace(first.get("ersatter"), str(first["token"]))
            seat = self._seat_for(first, ip)
            self.conns[seat] = ws
            self.who[ws]["rum"] = seat.room.code
            link = self.links.enter(ws, seat.token)
            await self._say(ws, seat.hello())
            if out := seat.push():
                await self._say(ws, out)
            bucket = self.guard.orders()
            async for msg in ws:
                if self._presence(bucket, msg):
                    seat.touch()
                    continue
                if self._seen(bucket, msg, link):
                    continue
                text = self._limit(bucket, msg)
                sedd, lop = order_fields(msg)
                if not link.takes(sedd, lop, text):
                    continue                        # för sent: `life` säger det
                seat.handle(msg)
                link.done(lop)
                if out := seat.push():              # "Jest …" direkt
                    await self._say(ws, out)
        except LobbyError as e:
            release()
            more = {"har": e.has} if isinstance(e, HasBoat) else {"borta": e.lost} if isinstance(e, LostPlace) else \
                {"omplacerad": e.moved} if isinstance(e, Moved) else {"stangt": e.closed} if isinstance(e, ClosedAfterEnd) else \
                {"flyttad": True} if isinstance(e, BoatMoved) else {"nej": True} if isinstance(e, NotMoved) else {}
            read = await self._error(ws, str(e), **more)
            if isinstance(e, LostPlace) and read and first.get("kvitterar") is not True:
                self.abandoned.told(self.keys.mark(owner(first["player"])))     # en äldre klient; den nya säger till när han läst det (`sett`)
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

    def _presence(self, bucket: granser.Bucket, msg) -> bool:
        """Klientens närvaro (`sim.net.is_presence`, planens A3): ur samma hink som orderna."""
        if not is_presence(msg):
            return False
        if not bucket.take(time.monotonic()):
            raise LobbyError(TOO_FAST)
        return True

    def _seen(self, bucket: granser.Bucket, msg, link: Link) -> bool:
        """Klienten har visat de kastade orderna för kaptenen (`forbindelse.seen_text`): ur samma hink."""
        if (nr := seen_text(msg)) is None:
            return False
        if not bucket.take(time.monotonic()):
            raise LobbyError(TOO_FAST)
        self.links.heard(link, nr)
        return True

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
        if key not in all_areas() and key != intradet.STAFF:
            raise LobbyError(HARBOR_CLOSED if key == HARBOR else NO_AREA)
        player = valid_key(first.get("player"))          # klienten skapar och sparar nyckeln innan den går in
        if player is None:
            raise LobbyError(NO_KEY)
        me = self._me(player)
        if (ban := self.bans.match("spelare", me)) is not None:
            self._refused(ban.slag, ban.hash, addr, me, key)
            raise LobbyError(banned_text(ban))
        read = first.get("sett") is True                # han har läst beskedet om sin förra båt till sista bladet (SF1)
        if read:
            self.abandoned.told(me)
        waited = await self._settled(me, read)
        if (await self.areas.unread(me) or waited) and read:       # beskedet kom efter kvittensen: han har redan läst det
            self.abandoned.told(me)
        if (until := self.recalls.wait_until(me)) is not None:
            if (lost := self.abandoned.of(me)) is not None and lost.get("facit"):     # först vad som hände, sedan väntan
                raise self._lost(me, lost)
            self._refused("hemkallad", short(me) or "", addr, me, key)
            raise LobbyError(recalled_text(until))
        self.guard.player(addr, me, net)
        self.links.replace(first.get("ersatter"), me)
        leave = leave_areas(first.get("lamna"))         # haven där spelaren sagt att han lämnar sin båt (H2)
        offers = [str(o)[:40] for o in first["erbjud"][:OFFERS_MAX]] if isinstance(first.get("erbjud"), list) else None
        self.guard.boat_in(addr)
        c = next(self._ids)
        self.area_conns[c] = ws
        if (sprak := giltigt(first.get("sprak"))) != "sv":
            self.areas.sprak[c] = sprak
        link = self.links.enter(ws, me)
        link.alive = lambda: self.areas.alive(key)      # `key` som den är då: en båt på överfart byter område nedan
        if ws in self.who:
            self.who[ws].update(spelare=me, omrade=key, c=c, kvitterar=first.get("kvitterar") is True)
        area: AreaProcess | None = None
        since = time.monotonic()
        try:
            chart = valid_name(first.get("kort"))
            try:
                async with self._chooses(me):
                    self._me(player)                    # båten kan ha flyttats medan han väntade på låset (SP2)
                    for p in self.crossings.of(me):     # märket `full` gäller bara medan området är fullt (7.10)
                        if p.get("full") and self.areas.place_free(p["bag"]["to"]):
                            self.crossings.freed(p)
                    if key == intradet.STAFF:           # staben väljer havet (IN1), om han inte redan har en båt
                        key, area = await self._staff_sends(c, me, player, addr, chart, offers, first)
                        if ws in self.who:
                            self.who[ws]["omrade"] = key
                    elsewhere = [] if area is not None else await self._elsewhere(me, key)
                    crossing = self.crossings.find(me, key)
                    if crossing is not None and crossing["bag"]["to"] != key and first.get("igen") is not True:
                        crossing = None                 # havet båten lämnat, valt i menyn: frågan, som för de andra haven
                    if crossing is not None:            # båten är på väg (7.7): dit den ska, också från området den lämnat
                        key = crossing["bag"]["to"]
                        elsewhere = [e for e in elsewhere if e.has["omrade"] != key]
                        if ws in self.who:
                            self.who[ws]["omrade"] = key
                    if (ban := self.bans.match("spelare", me, key)) is not None:       # omplacerad härifrån (A4)
                        raise Moved(key, ban.till)
                    if area is None:
                        await self._lost_place(me, key, elsewhere)
                    if (asks := next((e for e in elsewhere if e.has["omrade"] not in leave), None)) is not None:
                        raise asks
                    if crossing is None and area is None:
                        # tillbaka efter ett avbrott, till en båt som slutat: aldrig en ny under slutrapporten
                        if first.get("igen") is True and self.ends.avoid(me, key) is not None and \
                                await self.areas.boat_of(key, me) is None:
                            raise LobbyError(BOAT_ENDED)
                        await self._closed_after_end(me, key)
                        area = await self._new_sea(key, c, player, addr, chart, offers, elsewhere, first.get("kvitterar") is True)
            except AreaFull as e:                       # den nionde i havet eller den trettonde i världen
                raise LobbyError(str(e)) from None
            if crossing is not None:
                area = await self._cross(ws, c, key, player, addr, chart, crossing, elsewhere)
                key = area.key                          # passet kan ha varit fullt (V4)
                since = time.monotonic()
            assert area is not None
            bucket = self.guard.orders()
            async for msg in ws:
                if self._presence(bucket, msg):
                    area.touch(c)
                    continue
                if self._seen(bucket, msg, link):
                    if seen_end(msg):
                        area.end_seen(c)
                        self._reading.pop(me, None)
                        if (closed := self._closed_word(me, key)) is not None:      # menyns förslag går till ett annat hav (IN1)
                            await self._say(ws, json.dumps({"stangt": closed}))
                    continue
                text = self._limit(bucket, msg)
                sedd, lop = order_fields(msg)
                if not link.takes(sedd, lop, text):
                    continue                            # för sent: når aldrig området, och `life` säger det
                if mark_text(text) is not None and not self.guard.mark(addr):
                    link.done(lop)
                    continue                            # för många `fel` från adressen: går inte till området
                area.message(c, json.dumps({"op": "command", "a": [text]}, ensure_ascii=False), lop,
                             time.monotonic() if sedd is not None else None)
        finally:
            self.guard.boat_out(addr)
            self.area_conns.pop(c, None)
            self.areas.sprak.pop(c, None)
            self._entering.pop(c, None)
            self._leaving.pop(c, None)
            kicked, closed = self._kicked.pop(c, None), c in self._area_closed
            self._area_closed.discard(c)
            if area is not None:
                if kicked == "flyttad":                 # båten har flyttats till en annan webbläsare (SP2): starpom tar befälet genast
                    await self.areas.leave(area, c, False, "flyttad")
                elif kicked:                            # `k114-admin sparka`: detsamma
                    await self.areas.leave(area, c, False, "sparkad")
                elif closed:                            # området stängde den (A3: ingen tangent på 20 min): ingen väntan
                    await self.areas.leave(area, c, False)
                else:
                    await self.areas.leave(area, c, self._grace(area, c, me, time.monotonic() - since))

    # ------------------------------------------------------------------ båten till en annan webbläsare (SP2, server/flytten.py)
    def _me(self, player: str) -> str:
        """Spelarens märke ur hans nyckel: ägaren i områdenas filer, spärrarna och loggen. BoatMoved: nyckeln gäller inte längre."""
        try:
            return self.keys.me(player)
        except MovedKey:
            raise BoatMoved from None

    def _not_banned(self, me: str, addr: str) -> None:
        if (ban := self.bans.match("spelare", me)) is not None:
            self._refused(ban.slag, ban.hash, addr, me)
            raise LobbyError(banned_text(ban))

    async def _move_code(self, first: dict, addr: str) -> dict:
        """En kod åt den som har nyckeln och en båt: `{"op": "flyttkod", "player": …}`."""
        player = valid_key(first.get("player"))
        if player is None:
            raise LobbyError(NO_KEY)
        me = self._me(player)
        self._not_banned(me, addr)
        self.guard.code_ask(addr)
        boats = await self._elsewhere(me, "")
        if not boats:
            raise LobbyError(NO_BOAT)
        self._me(player)                            # flyttad medan områdena svarade
        self.events.write("flyttkod", spelare=short(me), adress=short(addr))
        return {"flyttkod": {"kod": self.codes.issue(me), "gar_ut_s": round(CODE_S), "bat": boats[0].has["bat"]}}

    async def _move_here(self, first: dict, addr: str, net: str) -> dict:
        """Lös in en kod: `{"op": "los_in", "kod": …, "player": …}`, nyckeln ny och redan sparad i webbläsaren. `forra`: nyckeln den hade
        förut, `lamna`: båten han har med den går hem. Har nyckeln redan båten (svaret kom aldrig fram) är svaret detsamma, utan kod,
        men också då frågas han först om en båt han fått under tiden."""
        player = valid_key(first.get("player"))
        if player is None:
            raise LobbyError(NO_KEY)
        async with self._chooses(f"los_in {owner(player)}"):        # en fråga till med samma nyckel väntar tills den första är klar
            return await self._redeem(first, player, addr, net)

    async def _redeem(self, first: dict, player: str, addr: str, net: str) -> dict:
        had = valid_key(first.get("forra"))
        old = self.keys.current(had) if had is not None else None
        if (me := self.keys.moved_to(player)) is not None:          # svaret kom aldrig fram; sedan dess kan han ha fått en ny båt
            leaves = await self._leaves(old, first) if old != me else []
            out = await self._moved_here(me)
            await self._let_go(old, leaves)
            return out
        if clean(first.get("kod")) is None:         # ingen gissning: räknas inte
            raise NotMoved(BAD_CODE)
        self.guard.code_try(addr)                   # före koden prövas: en gissning kostar alltid
        me = self.codes.whose(first.get("kod"))
        if me is None or self.keys.known(player) or owner(player) == me:
            raise NotMoved(BAD_CODE)
        self._not_banned(me, addr)
        if old == me:
            raise NotMoved(SAME_BROWSER)
        leaves = await self._leaves(old, first)
        self.guard.player(addr, me, net)            # nätets båtar: hellre nej nu än när båten redan flyttats
        async with self._chooses(me):
            out = await self._moved_here(me)
            # härifrån till filen är skriven väntar inget: av två som löser in samma kod får den andra nej
            if self.codes.whose(first.get("kod")) != me:
                raise NotMoved(BAD_CODE)
            try:
                self.keys.move(me, player)
            except OSError as e:
                print(f"flytten: {type(e).__name__}", file=sys.stderr, flush=True)
                raise LobbyError(NOT_SAVED) from None
            self.codes.cancel(me)
            self.events.write("flytt", spelare=short(me), adress=short(addr))
            await self._clear(me, MOVED_AWAY, flyttad=True)
        await self._let_go(old, leaves)
        return out

    async def _leaves(self, old: str | None, first: dict) -> list[HasBoat]:
        """Båtarna som webbläsaren redan har. HasBoat: han har inte sagt att de får gå hem (`lamna`)."""
        leaves = await self._elsewhere(old, "") if old is not None else []
        if leaves and first.get("lamna") is not True:
            raise leaves[0]
        return leaves

    async def _let_go(self, old: str | None, leaves: list[HasBoat]) -> None:
        """Båtarna han sagt ja till att lämna går hem. Låset för den andra spelaren: aldrig två spelares lås på en gång."""
        if old is None or not leaves:
            return
        await self._clear(old, KICKED)
        try:
            async with self._chooses(old):
                await self._give_up(old, leaves)
        except AreaFull as e:                       # ett hav svarade inte: platsen blir ledig när någon vill in (7.10)
            print(f"flytten: en lämnad båt är kvar: {e}", file=sys.stderr, flush=True)

    async def _moved_here(self, me: str) -> dict:
        boats = await self._elsewhere(me, "")
        return {"flytt": boats[0].has if boats else {}}

    async def _clear(self, me: str, text: str, **more) -> None:
        """Spelarens anslutningar tas ut, och starpom tar befälet genast; klart när områdena släppt dem (högst `CLEAR_S`)."""
        for ws, w in list(self.who.items()):
            if w.get("spelare") == me:
                if "c" in w:
                    self._kicked[w["c"]] = "flyttad"
                asyncio.ensure_future(self._error(ws, text, **more))
        end = time.monotonic() + CLEAR_S
        while time.monotonic() < end and any(w.get("spelare") == me for w in self.who.values()):
            await asyncio.sleep(0.05)

    # ------------------------------------------------------------------ en båt i världen åt gången (H2)
    @contextlib.asynccontextmanager
    async def _chooses(self, me: str):
        """Bara en anslutning i taget väljer hav med samma nyckel: från frågan om spelaren har en båt tills området fått
        ordern att ta emot honom. Nästa fråga till området besvaras efter den (`AreaProcess.ask`)."""
        held = self._choosing.setdefault(me, [asyncio.Lock(), 0])
        held[1] += 1
        try:
            async with held[0]:
                yield
        finally:
            held[1] -= 1
            if not held[1]:
                self._choosing.pop(me, None)

    async def _elsewhere(self, me: str, key: str) -> list[HasBoat]:
        """Spelarens båtar i andra hav än `key`, också de på väg mellan två (dit de är på väg). Högst en, utom när servern
        dog mitt i ett byte eller båtarna är från före H2: då frågas han om en i taget (`lamna` är en lista)."""
        out = []
        for k in all_areas():
            if k != key and (name := await self.areas.boat_of(k, me, self.crossings)) is not None:
                out.append(HasBoat(k, name, False, self._world_number(k)))
        out += [HasBoat(p["bag"]["to"], p["bag"]["name"], True, self.world.number) for p in self.crossings.of(me) if p["bag"]["to"] != key]
        return out

    def _world_number(self, key: str) -> int | None:
        """Världen som en båt i havet hör till: den förra medan kaptenerna där spelar klart. Hamnen är ingen del av den."""
        return None if key not in self.world.areas else self.world.number - self.areas.in_old_world(key)

    async def _settled(self, me: str, read: bool = False) -> bool:
        """Laddade spelaren om sidan medan slutet visades: den gamla anslutningen går ut (den kan vara död utan att servern märkt
        det), och beskedet med facit hinner hit innan något annat svar ges. Förut kunde en snabb spelare få bara väntetiden.
        read: han har läst slutet, men kvittensen fastnade i den gamla anslutningen: området får veta det först, och har inget besked
        att lämna. Sant om det fanns något att vänta på."""
        if (reading := self._reading.get(me)) is None:
            return False
        area, c = reading
        end = time.monotonic() + SETTLE_S
        if (p := self.areas.open.get(area)) is not None:
            if read and c in p.conns:
                p.end_seen(c)
                self._reading.pop(me, None)
            await self.areas.leave(p, c, False)
        while self._reading.get(me) == reading and time.monotonic() < end:
            await asyncio.sleep(0.05)
        if self._reading.get(me) == reading:
            del self._reading[me]
        return True

    async def _lost_place(self, me: str, key: str, elsewhere: list[HasBoat]) -> None:
        """Har spelarens plats gått till en annan medan han var borta (7.10) får han veta det i stället för en ny båt. Har han
        en levande båt är beskedet gammalt (området skickade det först när det öppnades, eller en kopia med båten lades
        tillbaka): då stryks det, och han får sin båt."""
        lost = self.abandoned.of(me)
        if lost is None:
            return
        if elsewhere or self.crossings.of(me) or await self.areas.boat_of(key, me) is not None:
            self.abandoned.told(me)
            return
        raise self._lost(me, lost)

    def _lost(self, me: str, lost: dict) -> LostPlace:
        """Beskedet om den förra båten, och om havet är stängt för honom en stund: menyn väljer då ett annat."""
        return LostPlace(lost, self._closed_word(me, lost["omrade"]))

    def _closed_word(self, me: str, key: str) -> dict | None:
        until = self._closed_until(me, key)
        return {"omrade": key, "till": until} if until is not None else None

    def _closed_until(self, me: str, key: str) -> float | None:
        """Till när havet är stängt för spelaren efter att hans förra båt slutade där (SF1, `server/nybat.py`), eller None. Aldrig
        om inget annat hav är öppet och har plats åt honom: då går han in så långt bort som det går."""
        until = self.ends.closed_until(me, key)
        if until is None or self.areas.boats() >= self.areas.max_boats or not any(
                k != key and self._takes(k, me) and self.ends.closed_until(me, k) is None for k in world_areas()):
            return None
        return until

    async def _closed_after_end(self, me: str, key: str) -> None:
        """Nej till ett hav som är stängt för spelaren en stund (`_closed_until`), men aldrig om han har en båt där."""
        until = self._closed_until(me, key)
        if until is not None and await self.areas.boat_of(key, me) is None:
            raise ClosedAfterEnd(key, until)

    def _still_there(self, me: str, key: str) -> None:
        """Sista prövningen, när ordern går till området (`Areas.enter`, check): platsen kan ha gått till en annan medan
        spelaren väntade på att processen startade. Tas den ännu senare säger området det (ramen `b`)."""
        lost = self.abandoned.of(me)
        if lost is not None and lost["omrade"] == key:
            raise self._lost(me, lost)

    async def _new_sea(self, key: str, c: int, player: str, addr: str, chart: str | None, offers: list[str] | None,
                       leaves: list[HasBoat], acks: bool = False, staff: dict | None = None) -> AreaProcess:
        """In i havet. staff: staben valde det (`_staff_sends`). Lämnar spelaren en båt i ett annat hav är den kvar tills han har en här: är havet fullt har han
        inte förlorat något."""
        me = self._me(player)
        why = self.harbor.why(me)
        if why is None and not self.areas.in_old_world(key):        # hans värld är slut (V1): han får veta det med den nya båten
            why = self.world.why(me)
        area = await self.areas.enter(key, c, player, addr, chart, None, why, offers, tell=not leaves,
                                      check=None if leaves else lambda: self._still_there(me, key), me=me, staff=staff, acks=acks)
        try:
            if (leaves or why is not None) and await self.areas.boat_of(key, me) is not None:
                self.harbor.told(me)
                self.world.told(me)
                await self._give_up(me, leaves)
        except BaseException:                       # anslutningen är inne: den går ut som vanligt
            await self.areas.leave(area, c, False)
            raise
        return area

    def _shut(self, me: str, key: str) -> str | None:
        """Varför havet är stängt för just den här spelaren, så att staben aldrig väljer det (IN1), eller None. Det enda stället:
        omplaceringens spärr (A4), och havet som är stängt en stund efter att hans båt slutade där (SF1)."""
        if self.bans.match("spelare", me, key) is not None:
            return "tar inte emot er just nu"
        return "är stängt för er en stund, för er förra båt slutade där" if self._closed_until(me, key) is not None else None

    async def _staff_sends(self, c: int, me: str, player: str, addr: str, chart: str | None, offers: list[str] | None,
                           first: dict) -> tuple[str, AreaProcess | None]:
        """Staben väljer havet åt spelaren (IN1, reglerna i `intradet.py`), och han går in där. Har han redan en båt är svaret
        dess hav och None: dit går han som vanligt. Menyns förslag gäller om havet fortfarande tar emot honom; säger ett hav nej
        först när han är på väg in (två om den sista platsen) prövas nästa, och klienten får aldrig se det nejet (`_refusals`). En
        frånvarandes plats tas bara när inget av haven har en ledig (`intradet.TAKES`). Svarar havet inte alls kan han ha fått en
        båt där: då prövas inget annat hav (hellre ett nej än två båtar)."""
        if has := await self._elsewhere(me, intradet.STAFF):
            return has[0].has["omrade"], None
        if (lost := self.abandoned.of(me)) is not None:
            raise self._lost(me, lost)
        seas = world_areas()
        new, last, shown = first.get("ny") is True, first.get("senast"), first.get("forslag")
        no: dict[str, str] = {}                     # haven som sagt nej → varför
        crowded: set[str] = set()                   # haven som visade sig bara ha frånvarandes platser
        while True:
            status = self.areas.status()
            if status["kaptener"] >= status["max"]:
                raise LobbyError(WORLD_FULL)
            shut = {k: why for k in seas if (why := self._shut(me, k)) is not None} | no
            order = intradet.taken_last(status["staben"]["ny" if new else "van"], crowded)
            pick = intradet.pick(order, shown, last, shut)
            if pick is None:
                raise LobbyError(ALL_FULL)
            key, staff = pick["hav"], {"skal": pick["skal"], "ledig": pick["grupp"] != intradet.TAKES}
            if isinstance(shown, str) and shown in seas and shown != key:
                row = next(r for r in status["omraden"] if r["nyckel"] == shown)
                staff["bytt"] = intradet.changed(shown, shut.get(shown) or intradet.closed(row) or "har ingen ledig plats", key)
            self._refusals[c] = None
            area = None
            try:
                area = await self._new_sea(key, c, player, addr, chart, offers, [], first.get("kvitterar") is True, staff)
                has = await self.areas.boat_of(key, me)     # svaret kommer efter områdets ja eller nej
                refused = self._refusals.get(c)
                if refused is not None and has is not None:         # processen dog när båten redan var sparad: den är hans
                    raise NoAnswer
            except NoAnswer:
                if area is None:                    # `_new_sea` har lämnat havet
                    raise
                dead = area.done.is_set()
                await self.areas.leave(area, c, False)
                if not dead or await self.areas.boat_of(key, me) is not None:
                    raise
                no[key] = "svarar inte"
                continue
            except AreaFull as e:                   # fullt redan i lobbyn, eller processen startade inte
                no[key] = "hann bli fullt" if str(e) == AREA_FULL else "svarar inte"
                continue
            except BaseException:                   # anslutningen är inne: den går ut som vanligt
                if area is not None:
                    await self.areas.leave(area, c, False)
                raise
            finally:
                self._refusals.pop(c, None)
            if refused is None:
                return key, area
            await self.areas.leave(area, c, False)
            if refused == AREA_FULL and staff["ledig"] and key not in crowded:
                crowded.add(key)                    # kanske en frånvarandes plats, om inget annat hav har en ledig
            else:
                no[key] = "hann bli fullt" if refused == AREA_FULL else "tar inte emot er just nu"

    async def _give_up(self, me: str, leaves: list[HasBoat]) -> None:
        for b in leaves:
            if b.has["pavag"]:
                self.crossings.drop(me, b.has["omrade"])
            else:
                await self.areas.give_up(b.has["omrade"], me)

    async def _crossed(self, key: str, me: str, leaves: list[HasBoat]) -> None:
        """Båten är inne efter sin överfart: nu är de andra båtarna lämnade, om han fortfarande har den här."""
        try:
            async with self._chooses(me):
                if await self.areas.boat_of(key, me) is not None:
                    await self._give_up(me, leaves)
        except AreaFull as e:                       # ett hav svarade inte: han frågas nästa gång han byter hav
            print(f"{key}: en lämnad båt är kvar: {e}", file=sys.stderr, flush=True)

    # ------------------------------------------------------------------ överfarterna (7.7)
    async def _cross(self, ws: ServerConnection, c: int, key: str, player: str, addr: str, chart: str | None,
                     crossing: dict, leaves: list[HasBoat] | None = None) -> AreaProcess:
        """Kaptenen är i hytten medan båten är på väg: han får veta hur länge (`Crossings.message`), och när resan är slut
        går båten in i området. Är världen full väntar den vid kanten. leaves: båtarna i andra hav som han lämnar; de är
        kvar tills området har tagit emot den här (`_arrived`)."""
        me = self._me(player)
        if leaves:
            self._leaving[c] = (crossing["id"], key, me, leaves)
        await self._send(ws, self.crossings.message(crossing))
        await self._pause(ws, self.crossings.left_s(crossing))
        while True:
            if not self.areas.plays(key) and await self.areas.boat_of(key, me) is None:
                key = await self._past(ws, c, crossing)
            try:
                async with self._chooses(me):
                    self._me(player)                                    # flyttad från en annan webbläsare under resan (SP2)
                    if crossing["id"] not in self.crossings.posts:      # lämnad från en annan flik, eller redan inne
                        raise LobbyError(ON_ITS_WAY if crossing["id"] in self.crossings.done else LEFT_BOAT)
                    area = await self.areas.enter(key, c, player, addr, chart, crossing, me=me,
                                                  acks=bool(self.who.get(ws, {}).get("kvitterar")))
            except AreaFull as e:
                why = WORLD if str(e) == WORLD_FULL else AREA
                if why == AREA and key in PASS_AREAS:       # fyra kaptener är inne, och han är ingen av dem
                    key = await self._past(ws, c, crossing)
                    continue
                self.crossings.wait(crossing, why)
                await self._send(ws, self.crossings.message(crossing, why))
                await self._pause(ws, EDGE_RETRY_S)
                continue
            self._entering[c] = (key, player, chart, crossing)
            return area

    async def _past(self, ws: ServerConnection, c: int, crossing: dict) -> str:
        """Passet tar inte emot båten (V4): starpom tar den igenom, uträknat, och kaptenen är kvar i hytten tills den är framme.
        Svaret är havet den går till."""
        self.crossings.past(crossing)
        key = crossing["bag"]["to"]
        if c in self._leaving:
            self._leaving[c] = (self._leaving[c][0], key, *self._leaving[c][2:])
        if ws in self.who:
            self.who[ws]["omrade"] = key
        await self._send(ws, self.crossings.message(crossing))
        await self._pause(ws, self.crossings.left_s(crossing))
        return key

    async def _pause(self, ws: ServerConnection, seconds: float) -> None:
        """Vänta medan båten är på väg. Det kaptenen skickar under tiden gör inget; stänger han går väntan inte vidare
        (`ConnectionClosed`), och båten är kvar på sin överfart."""
        end, bucket = time.monotonic() + seconds, self.guard.orders()
        while (left := end - time.monotonic()) > 0:
            try:
                msg = await asyncio.wait_for(ws.recv(), left)
            except asyncio.TimeoutError:
                return
            if not self._presence(bucket, msg):
                self._limit(bucket, msg)

    def _departed(self, c: int, post: dict) -> bool:
        """Områdets process: en båt har lämnat det. Kaptenen (anslutningen `c`, om han är där) får veta vart den går, och
        klienten går in i nästa område."""
        kept = self.crossings.add(post)
        crossing = self.crossings.posts.get(post["id"])
        ws = self.area_conns.get(c)
        if ws is not None and crossing is not None:
            self._area_closed.add(c)                    # havet väntar inte på honom
            bag = crossing["bag"]
            if bag.get("moved") and not self._takes(bag["to"], post["owner"]):       # omplacerad, och fullt där (A4)
                self.crossings.wait(crossing, AREA)
                e = Moved(bag["from"], bag["moved"], bag["name"], bag["to"])
                asyncio.ensure_future(self._error(ws, str(e), omplacerad=e.moved))
                return kept
            asyncio.ensure_future(self._sail(ws, self.crossings.message(crossing)))
        return kept

    async def _sail(self, ws: ServerConnection, text: str) -> None:
        try:
            await self._send(ws, text)
            await ws.close(1000, SAILED)
        except (ConnectionClosed, asyncio.TimeoutError):
            pass

    def _arrived(self, id: str) -> None:
        if (post := self.crossings.posts.get(id)) is not None:
            if self.areas.in_old_world(post["bag"]["to"]):      # världen slutade medan havet lästes in: båten går med den
                self.world.lost(post["owner"])
            else:
                self.world.told(post["owner"])      # båten finns kvar, fast världen den lämnade är slut (V1)
        self.crossings.arrived(id)
        for c, (crossing, key, me, leaves) in list(self._leaving.items()):
            if crossing == id:
                del self._leaving[c]
                asyncio.ensure_future(self._crossed(key, me, leaves))

    async def _at_edge(self, c: int) -> None:
        """Området är fullt: båten väntar vid kanten med starpom, och lobbyn försöker igen om en stund."""
        ws, entering = self.area_conns.get(c), self._entering.get(c)
        if ws is None or entering is None:
            return
        key, player, chart, crossing = entering
        if key in PASS_AREAS and self.crossings.past(crossing):     # passet är fullt: uträknat, och klienten går in i nästa hav
            self._area_closed.add(c)
            await self._sail(ws, self.crossings.message(crossing))
            return
        self.crossings.wait(crossing, AREA)
        try:
            await self._send(ws, self.crossings.message(crossing, AREA))
        except (ConnectionClosed, asyncio.TimeoutError):
            return
        await asyncio.sleep(EDGE_RETRY_S)
        me = self.keys.mark(owner(player))
        async with self._chooses(me):
            if self.keys.current(player) != me:                 # flyttad medan båten väntade vid kanten (SP2)
                return
            p = self.areas.open.get(key)
            if crossing["id"] not in self.crossings.posts:      # han lämnade båten från en annan flik (H2)
                await self._error(ws, LEFT_BOAT)
            elif self._entering.get(c) is entering and p is not None and c in p.conns:
                p.enter(c, player, self.who.get(ws, {}).get("adress"), chart, crossing, me=me,
                        acks=bool(self.who.get(ws, {}).get("kvitterar")))

    def _grace(self, area: AreaProcess, c: int, me: str, connected_s: float) -> bool:
        """Ska havet vänta på kaptenen vars anslutning `c` just bröts (`Guard.grace`)? Frågan ställs bara när väntan
        ges, alltså när andra är kvar i området (annars tar starpom befälet ändå, `Area.leave`), och per nyckel:
        två spelare i ett hem har var sin väntan, och en utloggning med området tomt tar ingen."""
        return bool(area.conns - {c}) and self.guard.grace(me, connected_s)

    async def _deliver(self, c: int, kind: str, text: str) -> None:
        if kind == "s":                             # ordern låg för länge i röret: också om förbindelsen är borta nu
            late = json.loads(text)
            self.links.drop(late["spelare"], late["lop"], late["order"])
            return
        ws = self.area_conns.get(c)
        if ws is None:
            return
        if kind == "e":
            if c in self._refusals:                 # staben prövar nästa hav (IN1): klienten får inget fel
                self._refusals[c] = text
                return
            if text == IDLE_LEFT:                   # området stängde den (A3): ingen väntan; andra fel som förut
                self._area_closed.add(c)
            await self._error(ws, text)
            return
        if kind == "b":                             # platsen gick till en annan medan han var på väg in (7.10)
            self._area_closed.add(c)
            await self._say_lost(ws)
            return
        if kind == "o":                             # han är inne: ett fel härifrån är hans
            self._refusals.pop(c, None)
        if kind == "q":                             # området har verkställt ordern
            if (link := self.links.open.get(ws)) is not None:
                link.done(int(text))
            return
        if kind == "w":                             # fullt för båten som kommer från ett annat område (7.7)
            asyncio.ensure_future(self._at_edge(c))
            return
        try:
            await self._say(ws, text)
        except (ConnectionClosed, asyncio.TimeoutError):
            asyncio.ensure_future(ws.close())

    async def _say_lost(self, ws: ServerConnection) -> None:
        """Områdets nej: beskedet kom just före (ramen `t`). Finns det inte här har han fått det förut, och området vet nu
        det (kvittensen): klienten försöker igen av sig själv."""
        me = self.who.get(ws, {}).get("spelare")
        lost = self.abandoned.of(me) if me else None
        if lost is None:
            await self._error(ws, NO_ANSWER)
            return
        e = self._lost(me, lost)
        if await self._error(ws, str(e), borta=e.lost) and not self.who.get(ws, {}).get("kvitterar"):
            self.abandoned.told(me)

    async def _error(self, ws: ServerConnection, text: str, **more) -> bool:
        """Felet till klienten, och anslutningen stängs. Sant om klienten svarade på stängningen, som kommer efter felet: då
        fick den det. Att det gick att skicka säger inget: en sida som stängts läser det aldrig."""
        try:
            await self._send(ws, json.dumps({"error": text, **more}))
        except (ConnectionClosed, asyncio.TimeoutError):
            return False
        with contextlib.suppress(ConnectionClosed, asyncio.TimeoutError):
            await ws.close(1008, close_reason(text))
        return ws.close_code not in (None, 1006)

    # ------------------------------------------------------------------ spärrarna och k114-admin (planens A2)
    def _recalled(self, h: str) -> None:
        """Områdets process: ägaren `h` (SHA-256) har kallats hem för att ha sänkt en egen båt (planens A3). Han väntar
        på en ny båt (`Recalls.wait_until`); andra gången på ett dygn spärras nyckeln ett dygn. Är han kvar i området
        ser han slutet: spärren gäller nästa gång han går in."""
        n = self.recalls.add(h)
        if n >= TWICE:
            self.bans.load(keep=True)               # det som står i filen nu (`k114-admin` kan ha spärrat honom)
            held = self.bans.match("spelare", h)
            if held is not None and held.till >= self.bans.clock() + BAN_S:
                return                              # administratörens längre spärr gäller: skriv aldrig över den
            ban = self.bans.add("spelare", short(h) or h, BAN_S, BAN_REASON)     # som i loggen: hashens början
            self.events.write("sparr", sparr=ban.slag, vem=ban.hash, till=handelser.stamp(ban.till), skal=ban.skal,
                              auto=True)

    def _takes(self, key: str, h: str) -> bool:
        """Kan spelaren `h` gå in med sin båt i området nu: en plats, och ingen spärr därifrån?"""
        return self.areas.has_room(key) and self.bans.match("spelare", h, key) is None

    def _moved(self, area: str, h: str) -> tuple[str, float]:
        """Områdets process: kaptenerna har röstat för att spelaren `h` omplaceras (planens A4, `server/omplacering.py`).
        Han spärras från området i en timme, och båten går till ett grannområde (överfarterna går bara dit): det närmaste
        som har plats, annars det närmaste, där den väntar vid kanten."""
        until = self.bans.clock() + HOUR_S
        try:
            self.bans.load(keep=True)               # det som står i filen nu (`k114-admin`)
            until = self.bans.add("spelare", short(h) or h, HOUR_S, MOVED_REASON, area).till
        except (OSError, BanError) as e:            # spärren gäller i minnet, eller inte alls; båten går ändå
            print(f"{area}: spärren efter omplaceringen: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
        self.events.write("sparr", omrade=area, sparr="spelare", vem=short(h), till=handelser.stamp(until),
                          skal=MOVED_REASON, auto=True)
        near = sorted((k for k in world_areas() if k != HARBOR and leg(area, k) is not None),
                      key=lambda k: hours(leg(area, k), DEEP if leg(area, k).gate is not None else None))
        return next((k for k in near if self._takes(k, h)), near[0]), until

    def _taken(self, area: str, post: dict) -> bool:
        """Områdets process: en övergiven plats har gått till en annan (7.10), eller slutet är inte läst (SF1)."""
        if post.get("slut"):
            self._reading.pop(str(post["spelare"]), None)
        return self.abandoned.add(post["id"], post["spelare"], area, post["bat"], post.get("slut"), post.get("facit"), post.get("ombord") is True)

    def _finished(self, area: str, post: dict) -> None:
        """Områdets process: en båts patrull är slut (SF1). Var och när, för nästa båt (`server/nybat.py`)."""
        for w in self.who.values():
            if w.get("spelare") == post["spelare"] and w.get("omrade") == area and w.get("kvitterar") and "c" in w:
                self._reading[str(post["spelare"])] = (area, w["c"])
        self.ends.add(str(post["spelare"]), area, float(post["x"]), float(post["y"]), str(post["id"]), int(post["epok"]))

    def _refused(self, slag: str, h: str, addr: str, player: str | None = None, area: str | None = None) -> None:
        """En rad `nekad` i händelseloggen: högst en per spärr (eller hemkallelse) och `NOTED_EVERY_S`."""
        now = time.monotonic()
        k = (slag, h)
        if now - self._noted.get(k, -NOTED_EVERY_S) < NOTED_EVERY_S:
            return
        self._noted[k] = now
        for old in [o for o, t in self._noted.items() if now - t >= NOTED_EVERY_S]:
            del self._noted[old]
        self.events.write("nekad", omrade=area, sparr=slag, vem=h, adress=short(addr), spelare=short(player))

    def _matching(self, prefix: str, slag: str | None = None) -> list[ServerConnection]:
        """Anslutningarna vars spelare (nyckelns SHA-256) eller adress (hashen) börjar som `prefix`."""
        out = []
        for ws, w in self.who.items():
            hits = [k for k in ("spelare", "adress") if (slag is None or slag == k)
                    and isinstance(w.get(k), str) and w[k].startswith(prefix)]
            if hits:
                out.append(ws)
        return out

    def kick(self, prefix: str, slag: str | None = None, why: str = "sparkad") -> int:
        """Ta ut anslutningarna (`_matching`): i ett område tar starpom befälet genast (`Area.leave` utan väntan),
        i ett rum som när kaptenen går. Klienten får `KICKED` och försöker inte igen; hur många."""
        prefix = normalize(prefix)
        found = self._matching(prefix, slag)
        for ws in found:
            w = self.who.get(ws, {})
            if "c" in w:
                self._kicked[w["c"]] = "sparkad"
            self.events.write("sparkad", omrade=w.get("omrade"), rum=w.get("rum"), skal=why,
                              spelare=short(w.get("spelare")), adress=short(w.get("adress")))
            asyncio.ensure_future(self._error(ws, KICKED))
        return len(found)

    async def admin_op(self, req: dict) -> dict:
        """En begäran från `k114-admin` (`server/admin.py`); svaret."""
        op = req.get("op")
        try:
            if op == "batar":
                areas = {}
                for key, p in list(self.areas.open.items()):
                    areas[key] = await p.ask("batar")
                rooms = [{"kod": code, "rum": e.room.key, "kaptener": e.room.connected}
                         for code, e in self.lobby.rooms.items()]
                return {"ok": True, "omraden": areas, "rum": rooms}
            if op == "sparka":
                return {"ok": True, "sparkade": self.kick(str(req.get("vem", "")), req.get("slag"))}
            if op == "sparra":
                slag = str(req.get("slag", ""))
                ban = self.bans.add(slag, str(req.get("vem", "")), float(req.get("s", 0)), str(req.get("skal", "")))
                self.events.write("sparr", sparr=ban.slag, vem=ban.hash, till=handelser.stamp(ban.till), skal=ban.skal or None)
                n = self.kick(ban.hash, ban.slag, "sparrad")
                return {"ok": True, "sparr": ban.__dict__, "sparkade": n}
            if op == "hav":
                gone = self.bans.lift(str(req.get("vem", "")), req.get("slag"))
                for b in gone:
                    self.events.write("sparr_hav", sparr=b.slag, vem=b.hash)
                return {"ok": True, "havda": [b.__dict__ for b in gone]}
            if op == "sparrar":
                return {"ok": True, "sparrar": [b.__dict__ for b in self.bans.active()]}
            if op == "starta_om":
                key = str(req.get("omrade", ""))
                kopia = req.get("kopia")
                r = await self.areas.restart(key, str(kopia) if kopia else None)
                self.events.write("starta_om", omrade=key, kopia=r["kopia"], kaptener=r["kaptener"])
                return {"ok": True, **r}
        except (BanError, ValueError, TypeError) as e:
            return {"fel": str(e)}
        return {"fel": f"okänd begäran {op!r}"}

    async def admin_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        """En anslutning på `admin_socket`: en JSON-rad in, en ut."""
        try:
            line = await asyncio.wait_for(reader.readline(), 10)
            try:
                req = json.loads(line)
                out = await self.admin_op(req) if isinstance(req, dict) else {"fel": "okänd begäran"}
            except ValueError:
                out = {"fel": "okänd begäran"}
            writer.write((json.dumps(out, ensure_ascii=False) + "\n").encode())
            await writer.drain()
        except (asyncio.TimeoutError, ConnectionError, asyncio.LimitOverrunError):
            pass
        except Exception as e:                      # ett fel i verktyget stoppar aldrig servern
            print(f"k114-admin: {type(e).__name__}: {str(e)[:200]}", file=sys.stderr, flush=True)
        finally:
            writer.close()

    async def open_admin(self):
        """Lyssna på `admin_socket` (bara tjänstens användare: 0600); None om det inte går (servern går ändå)."""
        path = self.admin_socket
        if path is None:
            return None
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.unlink(missing_ok=True)
            old = os.umask(0o177)
            try:
                srv = await asyncio.start_unix_server(self.admin_client, path=str(path), limit=ADMIN_MAX)
            finally:
                os.umask(old)
            os.chmod(path, 0o600)
            return srv
        except (OSError, NotImplementedError) as e:
            print(f"k114-admin: ingen socket ({type(e).__name__}: {e})", file=sys.stderr, flush=True)
            return None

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
                await self._say(ws, out)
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
              prefix: str = PREFIX, ready=None, server: Server | None = None, data: Path | None = None,
              seed: int | None = None) -> None:
    """Kör servern tills processen avbryts. origins None: alla (bara för utveckling på den egna datorn).
    ready(port) anropas när den lyssnar."""
    srv = server or Server(prefix=prefix, data=data, origins=origins, seed=seed)
    async with ws_serve(srv.handler, host, port, origins=origins, process_request=srv.process_request,
                        max_size=MAX_MESSAGE, ping_interval=20, ping_timeout=20,
                        compression=None, extensions=[DEFLATE]) as ws_server:   # Clydes första sjökort 4,6 MB ⇒ ~210 kB
        srv.lock = hold_lobby_lock(srv.root)       # k114-admin ändrar inga filer under en lobby som går (också utan socket)
        if srv.lock is None:
            print(f"k114-admin: inget lås i {srv.root}", file=sys.stderr, flush=True)
        admin = await srv.open_admin()             # k114-admin, innan servern säger att den lyssnar
        if ready is not None:
            ready(next(iter(ws_server.sockets)).getsockname()[1])
        clock = asyncio.ensure_future(srv.clock())
        life = asyncio.ensure_future(srv.life_clock())
        stop: asyncio.Future = asyncio.get_running_loop().create_future()
        try:
            asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, _stop, stop)   # systemctl stop
        except (ValueError, RuntimeError, NotImplementedError):
            pass                                    # inte i huvudtråden (testerna)
        try:
            await stop
        finally:
            clock.cancel()
            life.cancel()
            if admin is not None:
                admin.close()
                with contextlib.suppress(OSError):
                    srv.admin_socket.unlink()
            await srv.areas.close_all()             # områdena sparas innan servern går
            if srv.lock is not None:
                srv.lock.close()
                srv.lock = None
