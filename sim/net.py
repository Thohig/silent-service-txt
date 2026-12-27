"""Nätet för ett rum med flera båtar: rummet äger klockan, servern skickar, klienten frågar aldrig.

`Room` håller havet (`sim.sea.open_room`), en `Seat` per båt och klockan: `advance(dt)` stegar alla båtar i den
lägsta takt någon ansluten kapten valt (`tid 8` …), så snart en kapten är ansluten: en båt som ingen tagit än för
starpom tills dess kapten kommer, och en kapten som tappat anslutningen väntar havet in i `GRACE_S`, om han inte är i hytten.
Efter ett steg ger `Seat.push()` det som hänt för den båten: händelserna, läget och, om versionen ändrats,
alla vyer (`remote.VIEWS`; sjökortets delar som nummer, `ChartItems`). Klienten skickar bara order
(`{"op": "command", "a": [text]}`). Det första meddelandet till en ny anslutning är `{"hello": …}` (båten,
ordern, klockans start), det andra en fullständig sändning; klienten är `remote.PushGame`.

`serve` är samma rum över TCP, en JSON-rad per meddelande, för samma dator (`python -m server --tcp`, `main.py --anslut`)
och botarna: inget lösenord, ingen kryptering. Servern hos Hetzner tar samma rum över en websocket
(`docs/SERVER.md`).
"""
from __future__ import annotations

import asyncio
import dataclasses
import json
import math
import queue
import secrets
import socket
import threading
import time
from typing import Any, Callable, Iterable

from . import berattelse, chartfile, medbatar, patrullogg, wire
from .botkapten import botkapten_i
from .broadcasts import first_day
from .events import BY_ROOM, GameEnded, ReportDelivered
from .game import QUIT_CONFIRMED
from .en import Tolk, giltigt
from .remote import PROTOCOL, ChartItems, GameHost, ProfileItems, PushGame, SonarItems
from .sea import open_room
from .taktfragan import Tempo, tempo_text

DEFAULT_PORT = 8714
MAX_LINE = 64 * 1024 * 1024
FRAME_S = 0.05                 # rummets klocka ser efter så här ofta
MAX_STEPS_PER_FRAME = 40       # högsta takt: 800 spelsekunder i sekunden
MAX_ORDER_CHARS = 200          # en order är en rad, inget annat
VIEW_GAP_S = 0.25              # vyerna högst fyra gånger i sekunden (tid 10: inte varje steg); händelserna direkt
GRACE_S = 120.0                # en kapten borta så länge: havet väntar; sedan tar starpom befälet
REST_AFTER_S = 900             # starpom har haft befälet så här länge (speltid) medan andra spelar: båten vilar
SHARED_SCALE_CAP = 10          # takten på servern när flera båtar är i havet (planens beslut 5, M5.4): hyttens
                               # 60× bara för den som är ensam i havet
# platsraden i klienten (`Seat.who`, web/exportera.py): det som behöver förklaras; kapten, starpom och ledig står som de är
SEAT_WORDS = {"borta": "kaptenen borta, vi väntar", "vila": "kaptenen borta, båten vilar",
              "slut": "patrullen slut"}
STARPOM_TAKES = "starpom har befälet"
CAPTAIN_TAKES = "jag har befälet"
# Felsökningen (planens V3): kaptenen skriver `fel <kort text>` där något verkar fel, och rummet antecknar tiden, båten
# och texten (`Room.note`, bara i världens områden, som sparas: `server/omrade.py`). Svaret säger inget mer än att det
# är antecknat. Ordet och svaret går till klienten genom `web/exportera.py` (ord.json `fel`).
MARK_WORD = "fel"
MARK_WORDS = {MARK_WORD, "bug"}      # samma ord på engelska
MARK_REPLY = "Antecknat."
MARK_CHARS = 80                # så mycket av kaptenens text sparas (SP1, docs/SERVER.md § 3)
MARKS_KEPT = 100               # markeringarna i ett område (de äldsta går först)
JOURNAL_KEPT = 50_000          # rummets journal (`Room.journal`): det som ändrar havet utanför spelets egna steg
# Mot den som håller havet för de andra (planens A3, kaptenens beslut 2026-12-20), i verklig tid (`Room.real_s`):
IDLE_SCALE_S = 300.0           # en kapten utan order så länge räknas inte när takten bestäms (`Room.scale`)
HOLD_FLOOR = 5                 # ingen enskild håller havet under tid 5 …
HOLD_MAX_S = 600.0             # … i mer än 10 min när de andra kaptenerna vill högre (`Seat.lifted`)
IDLE_LEAVE_S = 1200.0          # en kapten som inte rört något så länge lämnar befälet åt starpom (`server/omrade.py`)
CABIN_LEAVE_S = 3600.0         # … och i hytten, där starpom redan har befälet, så här länge: i tid 10 är det tio timmar i havet, mer än
                               # det längsta mellan två lägesrapporter (sex), men en glömd flik håller inte platsen och havet över natten
CABIN_WAKE_S = GRACE_S         # kallas han till centralen så här länge efter att han borde ha gått får han på sig att svara
PRESENCE_OP = "narvaro"        # klientens tecken på att kaptenen är vid skärmen (en tangent, ett klick): ingen order


def order_text(line: str | bytes) -> str:
    """Ordern i ett meddelande från klienten (`{"op": "command", "a": [text]}`), eller ValueError. Bara vanlig JSON
    med en rad text: aldrig `wire.decode` (en klient ska inte kunna be servern bygga objekt), och ett meddelande som är
    för djupt för tolken (RecursionError) är bara felaktigt. Lobbyn prövar varje meddelande så innan det går till ett
    område (`server/app.py`, planens A1), och platsen igen (`Seat.handle`)."""
    if isinstance(line, (bytes, bytearray)):
        line = bytes(line).decode()                      # UnicodeDecodeError är ett ValueError
    try:
        msg = json.loads(line)
    except RecursionError:
        raise ValueError("meddelandet är för djupt") from None
    if not isinstance(msg, dict):
        raise ValueError("meddelandet är inget objekt")
    if msg.get("op") != "command":
        raise ValueError(f"okänt meddelande: {str(msg.get('op'))[:40]!r}")
    a = msg.get("a")
    if not isinstance(a, list) or not a or not isinstance(a[0], str):
        raise ValueError("ordern är ingen text")
    if len(a[0]) > MAX_ORDER_CHARS:
        raise ValueError("ordern är för lång")
    return a[0]


def is_presence(line: str | bytes) -> bool:
    """Meddelandet är klientens närvaro (`{"op": "narvaro"}`, högst en i minuten): kaptenen har rört något utan att ge
    en order (planens A3). Inget annat i meddelandet läses."""
    if isinstance(line, (bytes, bytearray)):
        try:
            line = bytes(line).decode()
        except UnicodeDecodeError:
            return False
    if len(line) > 64:
        return False
    try:
        msg = json.loads(line)
    except (ValueError, RecursionError):
        return False
    return isinstance(msg, dict) and msg.get("op") == PRESENCE_OP


def languages(journal: Any) -> dict[int, str]:
    """Språket kaptenen på varje plats valt senast ("en", "sv"), ur journalen."""
    return {n: value for _, _, n, kind, value in journal if kind == "sprak"}


def mark_text(order: str) -> str | None:
    """Texten i `fel <text>` (tom med bara `fel`), eller None: ingen markering."""
    t = order.strip()
    word, _, rest = t.partition(" ")
    return rest.strip() if word.lower() in MARK_WORDS else None


class Seat:
    """En båts plats i rummet: dess värd, vad dess anslutning redan har fått, och vem som för befälet.

    `token` är platsens nyckel: den som fick den i hälsningen kan ta tillbaka båten efter en tappad anslutning
    (ingen annan). `claimed`: någon har haft platsen. `left_t`: när kaptenen försvann; efter `GRACE_S` tar
    starpom befälet (spelets egen överlämning, `stations/starpom.py`) och havet går vidare. Har starpom haft befälet
    `REST_AFTER_S` spelsekunder (`starpom_t`) medan andra spelar går båten till vila (`Sea.rest`, `docs/historik/VARLDEN.md`
    § 7): den tas ur havet tills kaptenen kommer tillbaka, och han får då lägesrapporten av starpom.

    Planens A3, i rummets verkliga tid (`Room.real_s`): `order_real` är när kaptenen senast gav en order (eller kom in),
    `touch_real` när han senast rörde något (en order, `fel` eller klientens närvaro, `touch`). `hold_since` och
    `lifted`: kaptenen håller ensam havet under `HOLD_FLOOR` medan de andra vill högre, och har gjort det i
    `HOLD_MAX_S` (`Room._judge`). `scale_seen`: båtens takt när rummet senast tittade (ett larm som sänker den räknas
    som en order)."""

    def __init__(self, room: Room, n: int) -> None:
        self.room, self.n = room, n
        self.host = GameHost(room.games[n])
        self.token = secrets.token_urlsafe(12)
        self.claimed = False
        self.connected = False
        self.left_t: float | None = None
        self.starpom = False
        self.left_cabin = False             # han var i hytten, med starpom i befälet, när anslutningen försvann (`Room.release`)
        self.starpom_t: int | None = None   # speltiden när starpom tog befälet (båten som kaptenen lämnat)
        self._sent_v: list | None = None
        self._sent_seats: list | None = None
        self._sent_takt: dict = {}
        self._sent_map = None                   # världskartan som den senast skickades (V3)
        # loggen från före anslutningen, i nästa sändning (LB1), och telegrammen som inte står i den (SM1)
        self._log: list = []
        self._telegrams: tuple = ()
        self._views_t = -1e9
        self.tolk: Tolk | None = None       # kaptenen har valt engelska (`speak`, sim/en/)
        self.fixed: chartfile.FixedChart | None = None      # områdets fasta kort som anslutningen redan har (7.5)
        self._items = ChartItems()
        self._sonar = SonarItems()
        self._profile = ProfileItems()
        self.noted = 0                      # markeringar sedan förra sändningen (`MARK_REPLY` i nästa)
        self.order_real = self.touch_real = room.real_s
        self.hold_since: float | None = None
        self.lifted = False
        self.cabin_real = -math.inf         # när kaptenen senast var i hytten (`gone_idle`), i `Room.real_s`
        self.cabin_seen = False             # var han i hytten när rummet senast såg honom (`Room._judge`)?
        self.scale_seen = room.games[n].time_scale  # båtens takt när rummet senast såg den (ett larm som sänker den)

    def hello(self) -> str:
        g = self.room.games[self.n]
        kort = {} if self.fixed is None else {"kort": self.fixed.name}      # filens delar har redan sina nummer
        return json.dumps({"hello": {
            "proto": PROTOCOL, "boat": self.n, "name": g.scenario.boat_name, "room": self.room.key,
            "seed": self.room.seed, "boats": len(self.room.games), "secret_order": g.secret_order,
            "start_clock": g.start_clock, "token": self.token, "code": self.room.code, **kort}})

    @property
    def name(self) -> str:
        return self.room.games[self.n].scenario.boat_name

    @property
    def resting(self) -> bool:
        """Båten vilar: ur havet (`Sea.rest`)."""
        return self.n in self.room.games[self.n].sea.resting

    @property
    def staffed(self) -> bool:
        """En medbåt (M10.2, `sim/medbatar.py`): under stabens befäl, aldrig en spelares."""
        return self.n in self.room.bots

    @property
    def who(self) -> str:
        """Vem som för båten: kapten, vila (ur havet), starpom, borta (havet väntar på kaptenen, `Room.manned`), ledig (ingen har
        kommit), staben (en medbåt, M10.2: datorn för den) eller slut (patrullen är slut och båten ur havet, `Sea.retire`)."""
        if self.connected:
            return "kapten"
        if self.staffed:
            return "staben"                 # också när den är slut: platsraden visar den aldrig (`skarm.ts`)
        if self.resting:                    # en ledig båt i ett område väntar i vila tills någon tar den (M5.4)
            return "slut" if self.room.games[self.n].over else "vila" if self.claimed else "ledig"
        if self.starpom or self.claimed and (self.room.games[self.n].over or self.covered):    # en förlorad båt väntar ingen på
            return "starpom"
        return "borta" if self.claimed else "ledig"

    @property
    def covered(self) -> bool:
        """Kaptenen tappade nätet i hytten och starpom har befälet som förut (UT11): havet väntar inte på honom, och kommer han
        inom `GRACE_S` är han kvar i hytten. Kallas han till centralen under tiden tar starpom båten i nästa `Room.tend`; ropet kommer
        mitt i ett steg, så fram till dess gäller detta ändå, annars läser de andra "borta" i en sändning."""
        return self.left_cabin and not self.connected

    @property
    def looks(self) -> str:
        """`who` för de andra kaptenerna om en förlorad båt som staben inte saknat än (KM1): starpom tar den när kaptenen gått
        och den går till vila, som vilken båt som helst. Aldrig "borta": havet väntar inte på den. "Slut" utan ett telegram sade att den var förlorad."""
        if self.connected or self.staffed or not self.claimed:
            return self.who
        if not self.starpom or self.starpom_t is None:
            return "starpom"
        return "vila" if self.room.games[self.n].world.time - self.starpom_t >= REST_AFTER_S else "starpom"

    def hand_over(self) -> None:
        """Starpom tar befälet (kaptenen har gått, eller ingen har kommit); hade kaptenen redan lämnat över (han
        är i hytten) behåller starpom det, och kaptenen får det tillbaka när han kommer."""
        self.room.record(self.n, "starpom")
        self.starpom = True
        game = self.room.games[self.n]
        self.starpom_t = game.now
        if not game.over:       # också när starpom redan har det: den som loggar ut i hytten går inte bara igenom den
            game.command(STARPOM_TAKES, by=BY_ROOM)     # tyst: kaptenen är inte där och hör det inte

    def connect(self, chart: str | None = None) -> None:
        """En ny anslutning: allt skickas på nytt (den har inga vyer och ingen sjökortstabell), och kaptenen tar
        tillbaka befälet från starpom. En båt som vilat läggs tillbaka i havet först (`Sea.wake`); starpoms
        överlämning är lägesrapporten (`xo.handback`). `chart`: namnet på det fasta kort klienten hämtat
        (`sim/chartfile.py`, 7.5); är det båtens skickas dess delar inte."""
        self.room.record(self.n, "in")
        fresh = not self.claimed
        self.claimed = self.connected = True
        self.left_t, self.left_cabin = None, False
        self.order_real = self.touch_real = self.room.real_s
        self.hold_since, self.lifted = None, False
        self.scale_seen = self.room.games[self.n].time_scale
        game = self.room.games[self.n]
        if self.resting and not game.over:
            game.sea.wake(self.n, fresh=fresh)      # en ledig båt i ett område går in nu (M5.4)
        if self.starpom:
            self.starpom = False
            self.starpom_t = None
            if not game.over:
                word = game.last_word_t
                game.command(CAPTAIN_TAKES)
                game.last_word_t = word         # rummets ord, inte hans: en omladdad sida är inget svar på starpoms fråga (TK1)
        self._sent_v = self._sent_seats = self._sent_map = None
        self._views_t = -1e9
        self.fixed = chartfile.for_game(chart, game)
        self._items = ChartItems(self.fixed)
        self._sonar = SonarItems()
        self._profile = ProfileItems()
        self.host.drain()
        # sidan kan vara omladdad, och loggen bor i den: båtens logg kommer tillbaka. Inte åt den som nyss fick båten, om hon inte har
        # den med sig från ett annat hav (LB3)
        self._log = [] if fresh and game.scenario.arrival is None else game.patrol_log()
        self._telegrams = () if fresh else patrullogg.not_in(game.telegrams(), self._log)

    def speak(self, sprak: object) -> None:
        """Språket kaptenen valt (`sprak` i klientens första meddelande); okänt eller inget är svenska. Rör bara
        texten på väg till klienten."""
        self.tolk = Tolk(self.host) if giltigt(sprak) == "en" else None
        valt = "en" if self.tolk is not None else "sv"
        self.host.game.registry.engelska = valt == "en"         # gissningen är spelets: uppspelningen behöver veta det
        if valt != languages(self.room.journal or ()).get(self.n, "sv"):
            self.room.record(self.n, "sprak", valt)

    def handle(self, line: str) -> None:
        """Ett meddelande från klienten. Bara order: klockan och vyerna är rummets."""
        text = order_text(line)
        note = mark_text(text)
        self.touch_real = self.room.real_s
        if (tempo := tempo_text(text)) is not None:     # tiden i havet (KM4): till rummet, aldrig till båten
            self.room.tempo.order(self.n, tempo)
            return
        if note is None or self.room.marks is None:     # en order till båten (inte en markering)
            self.order_real = self.room.real_s
        if note is not None and self.room.marks is not None:
            self.room.note(self.n, note)
            self.noted += 1
            return
        self.room.record(self.n, "order", self.host.game.registry.readable(text))
        self.host.game.command(text)

    def touch(self) -> None:
        """Klientens närvaro (`PRESENCE_OP`): kaptenen är vid skärmen, men har inte gett någon order."""
        self.touch_real = self.room.real_s

    @property
    def untouched_s(self) -> float:
        """Verkliga sekunder sedan kaptenen senast rörde något."""
        return self.room.real_s - self.touch_real

    @property
    def in_cabin(self) -> bool:
        """Kaptenen har lämnat över befälet och är i hytten."""
        from .stations.starpom import FirstOfficer
        game = self.room.games[self.n]
        if game.over:
            return False
        xo = game.station(FirstOfficer)
        return xo.in_command and xo.captain_at == "cabin"

    @property
    def dozing(self) -> bool:
        """Han är kvar bara för att han är i hytten (UT2): en annan hade fått lämna plats. Han räknas då inte när takten bestäms,
        varken som den som håller havet eller som den som vill fortare (`Room._live`)."""
        return self.untouched_s >= IDLE_LEAVE_S and self.in_cabin

    def gone_idle(self, crowded: bool = False) -> bool:
        """Har kaptenen varit borta så länge att han lämnar plats (planens A3, UT2)? Efter `IDLE_LEAVE_S`; i hytten först efter
        `CABIN_LEAVE_S`, om inte någon kan behöva platsen (`crowded`). Väcks han ur hytten till centralen, med befälet, har han
        `CABIN_WAKE_S` på sig, också när timmen går ut under tiden: annars togs han till menyn i samma ögonblick som högtalaren
        ropade. Bara `crowded` går före."""
        if self.in_cabin:
            self.cabin_real = self.room.real_s
        if self.untouched_s < IDLE_LEAVE_S:
            return False
        if crowded:
            return True
        if self.in_cabin:
            return self.untouched_s >= CABIN_LEAVE_S
        return self.room.real_s - self.cabin_real >= CABIN_WAKE_S

    def push(self, min_gap: float = 0.0) -> str | None:
        """Det som hänt sedan förra sändningen, eller None om inget hänt. Vyerna följer med när versionen
        ändrats, men högst var `min_gap` sekund; de som väntar kommer med en senare sändning."""
        v = self.host.version()
        events = self.host.drain()
        if self.tolk is not None:
            events = [self.tolk.event(e) for e in events]
        events = [self._with_story(e) if isinstance(e, GameEnded) and e.outcome != "transferred" else e for e in events]
        seats = self.room.seats_for(self.n)
        takt = self.room.tempo.view(self.n)
        now = time.monotonic()
        send_views = v != self._sent_v and now - self._views_t >= min_gap
        if not send_views and not events and seats == self._sent_seats and takt == self._sent_takt and not self.noted:
            return None
        self._sent_seats, self._sent_takt = seats, takt
        views: dict[str, Any] = {}
        if send_views:
            views = self.host.views()
            if self.tolk is not None:
                views = self.tolk.vyer(views)
            views["chart"] = self._items.pack(views["chart"])
            views["sonar"] = self._sonar.pack(views["sonar"])
            views["profile"] = self._profile.pack(views["profile"])
            # världskartan (V3) ändras sällan: med bara när den gjort det, och aldrig utanför världen. Som ren JSON: en sida
            # som laddades före den känner inte klassen, och PROTOCOL står
            world = views.pop("world_map")
            if world is not None and world != self._sent_map:
                self._sent_map = world
                views["world_map"] = dataclasses.asdict(world)
            self._sent_v, self._views_t = v, now
        if self._telegrams:             # en gång, och ren JSON: en äldre sida känner inte klassen och låter dem vara
            tr = self.tolk.text if self.tolk is not None else str
            views["telegrams"] = [{**dataclasses.asdict(m), "text": tr(m.text)} for m in self._telegrams]
            self._telegrams = ()
        if self._log:                   # likaså
            views["log"] = patrullogg.for_client(self._log, None if self.tolk is None else self._in_english,
                                                  self.host.game.logbook.log.seas)
            self._log = []
        state = {**self.host.state(), "room_scale": self.room.scale(), "seats": seats,
                 **({"tak": self.room.world_cap} if self.room.world_cap is not None else {}),
                 **({"takt": takt} if takt else {})}
        push: dict[str, Any] = {"ev": events, "s": state, "views": views}
        if self.noted:
            push["noted"], self.noted = self.noted, 0
        return wire.dumps({"push": push})

    def _with_story(self, e: GameEnded) -> GameEnded:
        """Slutet med patrullen dag för dag (LB2). Bara i sändningen: `Game.ending` sparas, och raderna står redan i loggboken."""
        return dataclasses.replace(e, summary={**e.summary, "days": days_of(self.host.game, e.t, None if self.tolk is None else self._in_english)})

    def _in_english(self, t: int, r) -> Any:
        """En rad ur loggen på engelska, som när den sades."""
        return self.tolk.event(ReportDelivered(t, r)).report


def days_of(g, end: int, render=None) -> list[dict[str, Any]]:
    """Patrullen dag för dag ur båtens logg (`berattelse.days`). `end`: när den slutade. `render`: engelskan."""
    log = g.logbook.log
    return berattelse.days(g.patrol_log(), log.marks, first=first_day(g.scenario) if g.scenario is not None else None,
                           start_clock=g.start_clock, seas=log.seas, end=end, render=render)


class Room:
    """Havet, en plats per båt och klockan."""

    def __init__(self, key: str, seed: int, code: str = "", games: list | None = None,
                 shared_cap: int | None = None) -> None:
        """games: båtarnas spel, redan skapade (`scenario`); utan: rummet `key` ur `ROOMS` (`open_room`).
        shared_cap: takten högst så här när mer än en båt är i havet (servern: `SHARED_SCALE_CAP`)."""
        self.key, self.seed, self.code = key, seed, code
        self.shared_cap = shared_cap
        self.tempo = Tempo(self)                # varför takten är som den är, och frågan om fortare tid (KM4)
        self.world_cap: int | None = None       # det främsta havet i världen (V2, `omrade.Area.pace`): takten högst så här
        self.games = games if games is not None else open_room(key, seed)
        # verkliga sekunder som rummets klocka gått (summan av `advance`:s dt): kaptenernas order och närvaro räknas
        # i den (planens A3), inte i speltid, som går tio gånger fortare för den ene än för den andre
        self.real_s = 0.0
        self.seats = [Seat(self, n) for n in range(len(self.games))]
        self._acc = 0.0
        # Världens områden (`server/omrade.py`) slår på dem; andra rum sparas inte och har dem inte (None).
        # `journal`: allt som ändrar havet utöver spelens egna steg, i ordning, med världens tid: kaptenens order,
        # kaptenen in och ut, starpom, vilan, en ny båt och havets takt. `kalibrering/spela_upp.py` spelar upp ett
        # område ur en sparfil med den, som servern spelade det. `marks`: kaptenernas `fel` (`note`).
        self.journal: list[list] | None = None
        self.journal_seq = 0
        self.marks: list[dict] | None = None
        self._scale_said: int | None = None
        # medbåtarna (M10.2): platsen → botkaptenen, som sparas med sitt spel. Servern för in dem (`staff_in`)
        self.bots = {n: bot for n, g in enumerate(self.games) if (bot := botkapten_i(g)) is not None}

    @classmethod
    def scenario(cls, key: str, seed: int, truth_log=None) -> Room:
        """Ett rum med ett scenario ur menyn (`SCENARIOS`) och en båt: ensamspelet i webbläsarens worker. Vakten före
        kaptenen (`Scenario.warmup`) körs inte här: den som öppnar rummet kör `Game.warm_up_steps` innan en kapten
        tar platsen (`take` tömmer vaktens händelser)."""
        import random

        from .game import Game
        from .scenario import build_scenario
        game = Game(build_scenario(key, random.Random(seed)), seed=seed, truth_log=truth_log, warm_up=False)
        return cls(key, seed, games=[game])

    def record(self, n: int, kind: str, value: Any = None) -> None:
        """En rad i journalen (om rummet för en): [löpnummer, världens tid, plats (-1: rummet), slag, värde].
        Löpnumret (`journal_seq`, det senaste) räknas genom hela havet: en sparfil vet vilka rader den redan har med.
        En order står som `CommandRegistry.readable` skriver den, och bara så länge en uppspelning kan behöva den: sedan är
        värdet None (`forget_orders`)."""
        if self.journal is None:
            return
        self.journal_seq += 1
        self.journal.append([self.journal_seq, self.games[0].world.time, n, kind, value])
        if len(self.journal) > JOURNAL_KEPT:
            del self.journal[:len(self.journal) - JOURNAL_KEPT]

    def forget_orders(self, seq: int) -> None:
        """Texten i orderna till och med rad `seq` stryks (SP1): ingen sparad fil är så gammal att uppspelningen behöver
        dem. Raderna står kvar, så att den ser att de saknas."""
        for row in self.journal or ():
            if row[0] > seq:
                break
            if row[3] == "order":
                row[4] = None

    def note(self, n: int, text: str) -> dict:
        """Kaptenen på plats n skrev `fel <text>`: tiden, båten och texten (och var båten låg, för den som spelar upp
        området: följer uppspelningen sparfilen?). Säger inget till spelet."""
        text = text[:MARK_CHARS]
        g = self.games[n]
        b = g.boat.state
        mark = {"t": g.world.time, "boat": n, "id": g.boat.id, "clock": g.clock_str(), "text": text,
                "pos": [round(b.x, 6), round(b.y, 6), round(b.depth, 2)]}
        assert self.marks is not None
        self.marks.append(mark)
        del self.marks[:-MARKS_KEPT]
        self.record(n, "fel", text)
        return mark

    def renew(self, n: int, game, bag: dict | None = None) -> Seat:
        """Plats n har ett nytt spel (en ny båt efter en som slutat, `Sea.renew`): en ny plats som ingen haft. `bag`:
        packningen om båten kom från ett annat område (7.7), i journalen så att uppspelningen får samma båt."""
        if self.seats[n].connected:
            raise ValueError("platsen har en kapten")
        from .scenario.inpassering import without_log
        self.record(n, "ny", without_log(bag))
        self.bots.pop(n, None)
        self.games[n] = game
        self.seats[n] = Seat(self, n)
        return self.seats[n]

    def seats_for(self, n: int) -> list[list[str]]:
        """Platsraden för kaptenen på plats n: båtarna och vem som för dem, som kaptenen får veta det (`Seat.looks`)."""
        lost = getattr(self.games[n].scenario.theatre, "unheard_boats", None)
        quiet = lost(self.games[n].world) if lost is not None else ()
        return [[s.name, s.looks if s.n != n and self.games[s.n].boat.id in quiet else s.who] for s in self.seats]

    def extend(self, game) -> Seat:
        """En plats till, åt en medbåt (`Sea.extend`, M10.2), i journalen."""
        n = len(self.seats)
        self.record(n, "medbat_plats")
        if len(self.games) == n:            # `Sea.games` är ofta samma lista
            self.games.append(game)
        self.seats.append(Seat(self, n))
        return self.seats[n]

    def captain(self, n: int, who: str) -> None:
        """Vem som är kapten på plats n för världens epok (7.8, `sim/epok.py`: två kaptener tippar läget, en ensam inte så
        lätt): serverns nummer på spelaren, aldrig nyckeln eller adressen. I journalen, så att uppspelningen räknar lika."""
        if (epoch := self.games[0].world.epoch) is not None:
            self.record(n, "kapten", who)
            epoch.captains[self.games[n].boat.id] = who

    def avoid(self, n: int, at: list[float]) -> None:
        """Båten på plats n går in långt från `at` (x, y), där kaptenens förra båt slutade (SF1, `server/nybat.py`). I journalen:
        uppspelningen väljer samma plats."""
        self.record(n, "undvik", at)
        self.games[n].world.mission.setdefault("avoid", {})[self.games[n].boat.id] = at

    # --- två som seglar ihop (BK1): servern (`server/inbjudan.py`) säger vilka, i journalen så att uppspelningen gör detsamma
    def beside(self, n: int, host: int) -> None:
        """Den nya båten på plats n går in bredvid den på plats `host`, vars kapten bjöd in (`entry.place_beside`)."""
        self.record(n, "bredvid", host)
        self.games[n].world.mission.setdefault("beside", {})[self.games[n].boat.id] = self.games[host].boat.id

    def pair(self, host: int, guest: int, new: bool) -> str | None:
        """De två på platserna `host` och `guest` seglar ihop från och med nu (`paret.sail_together`); None, eller varför det inte går. `new`:
        kamraten är ny. Bara när det gick står det i journalen."""
        from .paret import sail_together
        a, b = self.games[host], self.games[guest]
        why = sail_together(a.scenario.theatre, a.world, a.boat.id, b.boat.id, (b.boat.id,) if new else ())
        if why is None:
            self.record(guest, "par", [host, new])
        return why

    def ask_area(self, n: int, area: str) -> None:
        """Kaptenen på plats n har sagt ja till att gå till `area`, där den som bjöd in är: som när han själv begärt det (`begär …`),
        men staben svarar med ordern genast på långvåg: kamraten väntar."""
        self.record(n, "begaran", area)
        w = self.games[n].world
        w.mission.setdefault("area_requests", []).append({"boat": self.games[n].boat.id, "t": w.time, "area": area, "now": True})

    def comrade_word(self, n: int, what: str, boat: str, area: str) -> None:
        """Stabens ord till kaptenen på plats n om den som bjöd in honom (`paret.COMRADE_WORDS`): `boat` med sin båt i `area`."""
        from .paret import comrade_word
        self.record(n, "kamrat", [what, boat, area])
        comrade_word(self.games[n].scenario.theatre, self.games[n].boat, what, boat, area)

    def world_state(self, state: dict) -> bool:
        """Världens läge ur lobbyn (V1, `campaign.WorldTheatre.world_state`). Ändrade det havet står det i journalen, så att
        uppspelningen byter läge samtidigt."""
        theatre = self.games[0].scenario.theatre
        if theatre is None or not theatre.world_state(self.games[0].world, state):
            return False
        self.record(-1, "varlden", state)
        return True

    def end_world(self) -> None:
        """Den gemensamma världen är slut (V1), och havet med den: alla båtar kallas hem (utfallet `epoch_over`)."""
        self.record(-1, "varldsslut")
        self.games[0].world.end("epoch_over")

    def offer(self, n: int, what: list[str]) -> None:
        """Starpom får erbjuda kaptenen på plats n det klienten säger att han inte erbjudits förut (H2,
        `HarborOfficer.OFFERS`: det första uppdraget, rundturen och manöverprovet)."""
        from .stations.harbor_officer import HarborOfficer
        self.record(n, "erbjud", list(what))
        self.games[n].station(HarborOfficer).welcome(what)

    def sent_here(self, n: int, why: str) -> None:
        """Staben valde havet åt den nya båten på plats n (IN1, `server/intradet.py`): skälet står i ordern."""
        import dataclasses
        from .scenario.varld import with_reason
        self.record(n, "staben", why)
        game = self.games[n]
        game.scenario = dataclasses.replace(game.scenario, secret_order=with_reason(game.scenario.secret_order, why))
        game.secret_order = game.scenario.secret_order

    # --- omplaceringen (A4): serverns beslut (`server/omplacering.py`) når båtarna här, i journalen för uppspelningen
    def _radio(self, n: int):
        from .stations.radio import RadioStation
        return self.games[n].station(RadioStation)

    def move_rule(self, n: int, why: str) -> None:
        """Serverns besked om en begäran som kaptenen på plats n just ger: skälet till nej, eller tomt."""
        self.record(n, "omplacering", why)
        self._radio(n)._move_rule = why

    def staff_question(self, n: int, boat: str | None) -> None:
        """Staben frågar kaptenen på plats n om `boat` ska omplaceras; None: frågan är inte längre öppen."""
        self.record(n, "fraga", boat)
        self._radio(n).staff_asks(boat)

    def staff_inbox(self, n: int) -> tuple[str | None, bool | None]:
        """Det kaptenen på plats n har sänt staben sedan sist: (begäran om en båt, svaret på frågan)."""
        out = self._radio(n).staff_inbox()
        if out != (None, None):
            self.record(n, "stabspost", None)       # läst: uppspelningen tömmer den också
        return out

    def move_out(self, n: int, to: str, until: float) -> None:
        """Staben omplacerar båten på plats n till grannområdet `to`. En båt som vilar väcks först, så att den hinner ut."""
        from .stations.passage import PassageStation
        self.record(n, "omplacerad", [to, until])
        seat, game = self.seats[n], self.games[n]
        if seat.resting:
            game.sea.wake(n)
        if seat.starpom:
            seat.starpom_t = game.now           # inte till vila igen på vägen ut
        game.station(PassageStation).move_out(to, until)

    def give_up(self, n: int) -> None:
        """Kaptenen har lämnat båten på plats n för en ny i ett annat hav (H2): dess patrull är avbruten, som med ordern, och
        platsen kan få en ny båt (`renew`). I journalen, så att uppspelningen gör detsamma."""
        if self.seats[n].connected:
            raise ValueError("platsen har en kapten")
        self.record(n, "lamnad")
        self.games[n].command(QUIT_CONFIRMED, by=BY_ROOM)

    # --- medbåtarna (M10.2): servern bestämmer när (`server/medbatar.py`), rummet gör det, i journalen
    def staff_in(self, n: int, seed: str) -> None:
        """Den lediga båten på plats n går ut under stabens befäl, med en botkapten ur fröet `seed`."""
        seat = self.seats[n]
        if seat.claimed or not seat.resting or self.games[n].over or n in self.bots:
            raise ValueError("platsen är inte ledig")
        self.record(n, "medbat", seed)
        self.bots[n] = medbatar.board(self.games[n], n, seed)

    def staff_recall(self, n: int) -> None:
        """Medbåten på plats n kallas hem och går ut själv."""
        self.record(n, "medbat_hem")
        medbatar.recall(self.games[n])

    def staff_out(self, n: int) -> None:
        """Medbåten på plats n tas ur havet genast (platsen behövs): dess patrull är avbruten, som när en kapten lämnar sin."""
        self.record(n, "medbat_ut")
        self.bots[n].lamna(self.games[n])
        self.games[n].command(QUIT_CONFIRMED, by=BY_ROOM)

    def step_bots(self) -> None:
        """Botkaptenerna efter en sekund i havet, i platsernas ordning."""
        for n in sorted(self.bots):
            if not self.games[n].over and not self.seats[n].resting:
                medbatar.step(self.bots[n], self.games[n])

    def take(self, token: str | None = None, any_free: bool = False, chart: str | None = None) -> Seat | None:
        """En plats åt en ny anslutning: den med nyckeln `token`, annars nästa som ingen haft. `any_free`
        (servern på samma dator): också en plats någon lämnat. `chart`: klientens fasta kort (`Seat.connect`).
        None: ingen plats (eller båten har en kapten)."""
        if token is not None:
            seat = next((s for s in self.seats if secrets.compare_digest(s.token, token)), None)
            if seat is None or seat.connected:
                return None
        else:
            seat = next((s for s in self.seats if not s.claimed and not s.staffed), None)
            if seat is None and any_free:
                seat = next((s for s in self.seats if not s.connected and not s.staffed), None)
        if seat is not None:
            seat.connect(chart)
        return seat

    def release(self, seat: Seat, now: float | None = None) -> None:
        """Anslutningen är borta. Havet väntar `GRACE_S` på kaptenen (`tend`), men inte på den som är i hytten (`Seat.covered`)."""
        self.record(seat.n, "ut")
        seat.left_cabin = seat.in_cabin
        seat.connected = False
        seat.left_t = time.monotonic() if now is None else now

    def tend(self, now: float | None = None) -> None:
        """Starpom tar befälet på en båt vars kapten varit borta `GRACE_S`, eller genast om han tappade nätet i hytten och högtalaren
        sedan kallat honom till centralen: ingen är där, och havet har inte väntat på honom (UT11). Har han haft det `REST_AFTER_S`
        spelsekunder medan havet gått vilar båten."""
        now = time.monotonic() if now is None else now
        for s in self.seats:
            if not s.connected and not s.starpom and s.left_t is not None and \
                    (now - s.left_t >= GRACE_S or s.left_cabin and not s.in_cabin and not self.games[s.n].over):
                s.hand_over()
            game = self.games[s.n]
            if s.starpom and s.claimed and not s.connected and not s.resting and not game.over and \
                    s.starpom_t is not None and game.now - s.starpom_t >= REST_AFTER_S:
                self.rest(s.n)

    def rest(self, n: int) -> None:
        """Båten på plats n går till vila utanför havet (`Sea.rest`); i journalen, så att uppspelningen gör detsamma."""
        game = self.games[n]
        self.record(n, "vila")
        game.sea.rest(n)
        game.log("VILA: båten tas ur havet tills kaptenen kommer tillbaka")

    @property
    def connected(self) -> int:
        return sum(s.connected for s in self.seats)

    @property
    def manned(self) -> bool:
        """Havet kan gå: minst en kapten är ansluten, och varje annan båt har en kapten, starpom, eller är ledig
        (ingen har tagit den än; starpom tar den när havet börjar gå) eller är slut. En kapten som nyss försvann väntas
        in, om han inte var i hytten (`Seat.covered`)."""
        return self.connected > 0 and all(s.connected or s.starpom or not s.claimed or self.games[s.n].over or s.covered
                                          for s in self.seats)

    def _starpom_on_free_boats(self) -> None:
        """Båtarna som ingen tagit förs av starpom medan den första kaptenen spelar; kaptenen som kommer tar
        befälet (`Seat.connect`)."""
        for s in self.seats:
            if not s.claimed and not s.starpom and not s.resting and not s.staffed:     # en ledig båt i vila väntar utanför havet
                s.hand_over()

    def step(self, dt: float, now: float | None = None) -> int:
        """Ett rum ensamt i en `Clock`: starpoms tillsyn, sedan havet."""
        self.tend(now)
        return self.advance(dt)

    @property
    def over(self) -> bool:
        return all(g.over for g in self.games)

    @property
    def in_sea(self) -> int:
        """Båtarna i havet: inte slut och inte i vila (de som kostar att stega), också medbåtarna."""
        return sum(1 for s, g in zip(self.seats, self.games) if not g.over and not s.resting)

    @property
    def staff_n(self) -> int:
        """Medbåtarna i havet nu."""
        return sum(1 for n in self.bots if not self.games[n].over and not self.seats[n].resting)

    def _live(self) -> list[tuple[Seat, Any]]:
        """De anslutna kaptenerna med en båt i havet; inte de som bara är kvar för att de är i hytten (`Seat.dozing`), om det finns
        någon annan."""
        live = [(s, g) for s, g in zip(self.seats, self.games) if s.connected and not g.over and not s.resting]
        return [x for x in live if not x[0].dozing] or live

    def _captains(self) -> list[tuple[Seat, Any]]:
        """Kaptenerna som räknas när takten bestäms: de anslutna med en båt i havet, och av dem bara de som gett en
        order de senaste `IDLE_SCALE_S` (planens A3); har ingen det, alla. Ett larm som sänker båtens takt räknas som
        en order (`_judge`)."""
        live = self._live()
        fresh = [(s, g) for s, g in live if self.real_s - s.order_real < IDLE_SCALE_S]
        return fresh or live

    def _judge(self) -> None:
        """Vem håller ensam havet under `HOLD_FLOOR` medan de andra vill högre? Efter `HOLD_MAX_S` räknas han som
        `HOLD_FLOOR` (`Seat.lifted`) tills han själv vill högre eller ingen annan gör det (planens A3). Ett larm i hans
        båt (takten 1) räknas som hans önskan och som en order: en jagad kapten håller havet i tid 1 högst 10 min för
        de andra, också om han tiger. De andra är alla anslutna kaptener i havet, också de som inte gett någon order på
        `IDLE_SCALE_S`: den som tiger håller inte havet nere, men vill han högre räknas det mot den som håller det."""
        for s in self.seats:
            cabin = s.connected and s.in_cabin
            # kallad till centralen (hans egen order har redan satt `order_real`): ett larm, också om telefonen redan sänkt tiden till 1
            if s.cabin_seen and not cabin:
                s.order_real = self.real_s
            s.cabin_seen = cabin
        live = self._live()
        for s, g in live:
            if g.time_scale < s.scale_seen:         # sänkt utan hans order (ordern har redan satt `order_real`): ett larm
                s.order_real = self.real_s
            s.scale_seen = g.time_scale
        counted = self._captains()
        ids = {id(s) for s, _ in counted}
        for s in self.seats:
            if id(s) not in ids:
                s.hold_since, s.lifted = None, False
        for s, g in counted:
            others = [o.time_scale for t, o in live if t is not s]
            if g.time_scale < HOLD_FLOOR and others and min(others) > g.time_scale:
                if s.hold_since is None:
                    s.hold_since = self.real_s
                lifted = self.real_s - s.hold_since >= HOLD_MAX_S
                if lifted and not s.lifted:
                    self.record(s.n, "lyft", HOLD_FLOOR)
                s.lifted = lifted
            else:
                s.hold_since, s.lifted = None, False

    def scale(self) -> int:
        """Takten: den lägsta någon ansluten kapten valt (larm sänker den egna båtens till 1). Starpoms båtar
        räknas inte: den som spelar ensam ska kunna komprimera tiden. Med `shared_cap` och mer än en båt i havet
        (också starpoms, men inte medbåtarna) högst så mycket: hyttens 60× bara för den kapten som är ensam i havet.
        Planens A3: en kapten utan order på `IDLE_SCALE_S` räknas inte (`_captains`), och den som ensam hållit havet
        under `HOLD_FLOOR` i `HOLD_MAX_S` räknas som `HOLD_FLOOR` (`_judge`)."""
        live = [max(g.time_scale, HOLD_FLOOR) if s.lifted else g.time_scale for s, g in self._captains()]
        scale = min(live) if live else 1
        if self.shared_cap is not None and self.in_sea - self.staff_n > 1:
            scale = min(scale, self.shared_cap)
        if self.world_cap is not None:
            scale = min(scale, self.world_cap)
        return scale

    def advance(self, dt: float) -> int:
        """Så här många verkliga sekunder har gått: stega havet; antalet spelsekunder."""
        self.real_s += max(0.0, dt)
        self._judge()
        self.tempo.tend()
        if not self.manned or self.over:
            self._acc = 0.0
            return 0
        self._starpom_on_free_boats()
        self._acc += dt * self.scale()
        n = 0
        while self._acc >= 1.0 and n < MAX_STEPS_PER_FRAME:
            before = self.scale()
            if before != self._scale_said:
                self.record(-1, "takt", before)
                self._scale_said = before
            for s, g in zip(self.seats, self.games):
                if not g.over and not s.resting:
                    g.tick()            # låstakten: havet går när alla bett om sekunden (`Sea.request`)
            self.step_bots()
            self._acc -= 1.0
            n += 1
            if self.scale() < before:
                self._acc = 0.0         # larm: släpp resten av den komprimerade tiden
                break
        self._acc = min(self._acc, 2.0)
        return n


class Clock:
    """Rummens klocka: verklig tid till steg och sändningar. Servern (`server/app.py`) och TCP-servern (`serve`) kör
    den i asyncio var `FRAME_S`, webbläsarens worker (`web/worker.py`) på `setTimeout`.

    `step(dt, now)` stegar rummen (tillsyn och `Room.advance`), `seats()` är platserna som har en anslutning.
    `broken(seat, fel)`: platsens sändning kastade; utan den faller klockan, med den går de andra vidare (lobbyn har flera rum
    i en klocka)."""

    def __init__(self, step: Callable[[float, float], None], seats: Callable[[], Iterable[Seat]],
                 now: float | None = None, broken: Callable[[Seat, Exception], None] | None = None) -> None:
        self.step, self.seats, self.broken = step, seats, broken
        self.last = time.monotonic() if now is None else now

    def frame(self, now: float | None = None) -> list[tuple[Seat, str]]:
        """En titt: stega med tiden sedan förra, och ge det som ska sändas till varje plats (vyerna högst var
        `VIEW_GAP_S`)."""
        now = time.monotonic() if now is None else now
        dt, self.last = now - self.last, now        # före steget: kastar det, räknas tiden ändå inte två gånger
        self.step(dt, now)
        return [(seat, out) for seat in list(self.seats()) if (out := self._push(seat))]

    def _push(self, seat: Seat) -> str | None:
        try:
            return seat.push(VIEW_GAP_S)
        except Exception as e:
            if self.broken is None:
                raise
            self.broken(seat, e)
            return None

    async def run(self, send) -> None:
        """Gå tills uppgiften avbryts; `send(seat, text)` är en korutin."""
        while True:
            await asyncio.sleep(FRAME_S)
            for seat, out in self.frame():
                await send(seat, out)


# ---------------------------------------------------------------------- TCP på samma dator
async def _client(room: Room, writers: dict, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    seat = room.take(any_free=True)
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
    async def send(seat: Seat, out: str) -> None:
        writer = writers.get(seat)
        if writer is None:
            return
        try:
            writer.write(out.encode() + b"\n")
            await writer.drain()
        except ConnectionError:
            pass
    await Clock(room.step, writers.keys).run(send)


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
