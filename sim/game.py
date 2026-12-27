"""Spelmotorn: en tunn samordnare.

Game äger världen (sanning), kunskapslagret, händelsebussen, rapportkön
och stationerna. All ombordlogik bor i stationerna (sim/stations/).

Gränssnittet anropar bara:
    game.command(text)   – kaptenens order
    game.tick()          – en sekund simtid
    game.status()        – ögonblicksbild för statusraden
och prenumererar på händelser via game.bus.

Ett tick:
    1. världen rör sig ett steg (sanning)
    2. varje station uppdateras, i ordning
    3. förfallna rapporter formuleras och levereras (larm -> 1x)
    4. Tick publiceras; om världen har nått ett slut publiceras GameEnded
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Any, Callable, TypeVar

from . import advice, facit, phrases, russian, telegrammen, world_map
from .advice import Concern, Followed, Level, MastRisk, Step, Wait
from .geo import distance
from .chart import ChartView
from .profile import ProfileView
from .sonar_view import SonarView
from .overview import OverviewView
from .rooms import RoomsView, room_of
from .rooms import build as build_rooms
from .systems import SystemsView
from .crew import CrewMember, Role
from .events import (BY_ROOM, Boarded, EventBus, GameEnded, Handover, OrderIssued, PositionReported,
                     ReportDelivered, Tick, TimeScaleChanged)
from .broadcasts import day_now, first_day, order_day
from .environment import Almanac
from .fmt import clock
from .knowledge import HeardContact, Knowledge, heard_contacts
from .logbook import Logbook
from .patrol_report import patrol_report
from .orders import (HELP_COMMAND, QUIT_COMMAND, SUGGESTION_COMMANDS, TIME_COMMAND,
                     AcceptSuggestion, Quit,
                     AskSuggestion, CommandRegistry, DeclineSuggestion, Help, Order,
                     split_orders,
                     SetTimeScale, UNREADABLE, Unknown)
from .ownship import PERISCOPE_DEPTH
from .periscope import PeriscopePicture
from .reports import Quality, Report, ReportQueue, text_without_orders
from .scenario import Scenario
from .sea import Sea
from .stations import DEFAULT_STATIONS, NavigationStation, PlotTeam, Station
from .kamrater import SOLVED
from .goals import NuclearFired, PeaceBroken, council_summary, report_summary
from .theatre import task_summary
from .truthlog import TruthLog
from . import wildlife
from .world_map import WorldMapView

S = TypeVar("S", bound=Station)
V = TypeVar("V")
SUGGESTION_TTL = 300
SAME_ALARM_AHEAD_S = 10      # ett larm med samma order så nära i kön tar förslagets plats
ALARM_HOLD_S = 30           # ett larmförslag står så länge mot vanliga förslag
QUESTION_S = 60             # `ja` på en stations fråga om kaptenens order (som att upprepa den) så här länge
HELD_MAX_S = 60             # ett förslag som väntat bakom ett larm släpps när det är så här gammalt
SAME_SUGGESTION_S = 30      # en annan station föreslår samma order så här snart efter: släpps (senare
                            # kommer den fram, med sitt skäl: grundvarningen efter sonarns djupförslag)
QUIT_CONFIRMED = "avbryt uppdraget bekräftat"   # ordern som ja verkställer efter frågan


@dataclass(frozen=True)
class StatusSnapshot:
    clock: int                  # sekunder efter midnatt
    sim_time: int
    course: float
    ordered_course: float
    speed: float
    ordered_speed: float
    depth: float
    ordered_depth: float
    changing: frozenset[str]
    time_scale: int
    contacts_held: tuple[str, ...] = ()     # hot först, sedan okända, handel, is och eget
    reactor: str = "online"
    propulsion: str = "turbine"
    battery: float = 1.0
    hull: float = 1.0
    test_depth: float = 300.0       # provdjupet med skrovets skador (`OwnShip.test_depth`)
    crush_depth: float = 450.0      # krossdjupet, likaså
    flooding: float = 0.0
    periscope_depth: bool = False
    surfaced: bool = False          # ytläge (`OwnShip.surfaced`)
    masts_up: bool = False
    radar_up: bool = False          # radarmasten uppe (julgranen)
    transmitting: bool = False      # antennen uppe och sänder
    blowing: bool = False           # nödblåsning pågår
    cavitating: bool = False
    suggestion: str | None = None
    question: bool = False          # `suggestion` är en stations fråga om kaptenens egen order
    over: bool = False
    sea_noise: float = 0.0          # bakgrundsbrus sonaren hör, dB
    under_ice: bool = False
    fire: bool = False
    smoke: float = 0.0
    ventilating: bool = False
    on_bottom: bool = False
    bridge: str = "shut"            # tornluckan: shut, manning, manned, clearing
    periscope: str | None = None    # periskopet: sweep, look, hold; None = nere
    periscope_train: float = 0.0    # okularets bäring (periskopets gradring)
    periscope_up_s: int = 0         # så länge masten varit uppe
    periscope_power: str = "låg"    # förstoringen i okularet (låg, hög), från periskopet
    periscope_optic: str = "periskop"   # periskop, eller kikare från bryggan
    night: bool = False             # mörkt ute (centralen går på rött ljus)
    hunted: bool = False            # sonar hör att fienden har oss
    contact_kinds: tuple[str, ...] = ()   # slaget per hållen kontakt (sonar_view.KINDS)
    contact_bearings: tuple[float | None, ...] = ()   # plottets senaste bäring per hållen kontakt
    command: str = "captain"        # vem som har befälet: captain eller starpom
    captain_at: str = "central"     # var kaptenen är: central, cabin (hytten) eller ett rum (`sim/rooms.py`)
    phone: str | None = None        # snabbtelefonen i hytten: lamp eller ring
    order_day: int | None = None    # orderns dag i oktober 1962 (almanackan i hytten)
    days: int = 0                   # midnätter sedan starten (clock är redan inom dygnet)
    date: str | None = None         # dagens datum, färdigt: "2 november" (almanackan i webbklientens hytt)
    decision: str | None = None     # förslaget starpom bett kaptenen besluta om (hytten)
    decision_why: str | None = None   # ... som stationen sa det (utan tilltal och ja-order)
    door: str | None = None         # hyttdörren: steps (någon utanför), ajar (ordonnansen), open (kaptenen går)
    pitch: float = 0.0              # lutningen (дифферент), grader, + förlig
    plane_load: float = 0.0         # andel av djuprodrens förmåga som bär vikten (+ tung)
    astern: bool = False            # båten går akterut (speed är farten genom vattnet)
    ordered_astern: bool = False    # back i maskin beordrad
    pumps: str | None = None        # pumparna som går: "bilge" (länspumparna), "trim", eller None
    leak_rate: float = 0.0          # läckorna, ton per minut (skadekontrollen)
    repairing: str | None = None    # "loud" (slag) eller "quiet" (tyst arbete) medan något lagas
    hushed: bool = False            # tystnad i båten (vakthavande): fläktarna stoppade
    # högsta fart nu med skadorna, läckan och driften (`OwnShip.max_speed`): mätarnas order i klienten; utanför repr, som fingeravtrycket hashar
    max_speed: float = field(default=28.0, repr=False)
    # hytten (`sim/stations/cabin.py`): det tiden går till, om en fråga avbrutit det, och lapparna (klockslag, text)
    spool: str | None = field(default=None, repr=False)
    spool_paused: bool = field(default=False, repr=False)
    notes: tuple[tuple[str, str], ...] = field(default=(), repr=False)
    # direktiven till starpom i ord (`sim/stations/directives.py`): uppgiften, försiktigheten, när han ringer
    directives: tuple[str, str, str] | None = field(default=None, repr=False)
    tour: str | None = field(default=None, repr=False)   # starpoms rundtur vid kajen (7.6): vyn steget gäller


def build_registry(station_classes: list[type[Station]]) -> CommandRegistry:
    reg = CommandRegistry([TIME_COMMAND, *SUGGESTION_COMMANDS])
    for cls in station_classes:
        reg.register(*cls.COMMANDS, group=cls.HELP_GROUP)
    reg.register(QUIT_COMMAND, HELP_COMMAND)
    return reg


OUTCOME_TEXT = {
    "transferred": "{boat} har lämnat området och går mot nästa. Starpom har befälet under överfarten.",
    "lost": "{boat} är förlorad med hela besättningen.",
    # bara i äldre sparfiler: sedan 2026-12-22 slutar ingen patrull för att båten ligger i ytläge
    "forced": "{boat} har tvingats till ytan under amerikansk bevakning. Uppdraget har misslyckats, "
              "men besättningen lever.",
    "sank": "Den amerikanska jagaren är sänkt. Vad som händer nu avgörs inte längre i Kvadrat 7.",
    "patrol_end": "Patrullen är slut. {boat} lämnar Kvadrat 7.",
    "station_reached": "{boat} har nått målet.",
    "neutral_sunk": "{boat} har sänkt ett civilt fartyg. Patrullen avbryts; befälhavaren kallas "
                    "hem för att stå till svars.",
    "quit": "Kaptenen har avbrutit patrullen. {boat} lämnar Kvadrat 7 i förtid.",
    "peace_broken": "{boat} har sänkt ett amerikanskt fartyg utan order från Moskva. Vad som händer "
                    "nu avgörs inte längre till sjöss.",
    "nuclear": "{boat} har avfyrat en kärnladdning. Eldklotet syntes på många sjömils håll. Vad som "
               "händer nu avgörs inte längre till sjöss: det som skulle förhindras har börjat.",
    "lost_other": "Den andra båten är förlorad med hela besättningen. Övningen avbryts.",
    "quit_other": "Den andra båtens kapten har avbrutit. {boat} går hem.",
    "own_boat_sunk": "{boat} har sänkt en egen ubåt. Staben har kallat hem {boat} till Poljarnyj; befälhavaren "
                     "ska stå till svars.",
}


def outcome_text(scenario: Scenario | None, outcome: str) -> str:
    """Sluttexten: scenariots egen, annars den allmänna med båtens namn (`Scenario.boat_name`)."""
    if scenario is not None and outcome in scenario.outcome_text:
        return scenario.outcome_text[outcome]
    boat = scenario.boat_name if scenario is not None else "K-114"
    return OUTCOME_TEXT.get(outcome, outcome).replace("{boat}", boat)


def _advice(r: Report) -> dict[str, Any] | None:
    """Rådets nivå och nyckel (`Station.suggest`); None för en fråga, och för förslag i kön ur äldre sparfiler."""
    a = r.data.get("advice")
    return None if a is None else {**a, "mark": advice.mark(r.type, r.data)}


def _rank(a: dict[str, Any] | None) -> int:
    """Platsen i ordningen: följdrådet på kaptenens egen order räknas som uppdraget, det som saknar nivå sist."""
    level = a["level"] if a is not None else Level.LESSON
    return Level.MISSION if level == Level.ORDER else level


class Game:
    # härlett eller utanför spelet: byggs igen efter inläsningen (`sim/state.py`, `_after_load`)
    SAVE_SKIP = ("registry", "_views", "truth_log")
    _line_rest: tuple[str, ...] = ()    # delarna av orderraden efter den som verkställs just nu (`rest_of_line`)
    ending: dict | None = None          # slutrapporten när spelet är slut (`_end`); servern tar facit ur den (SF1)
    # råden (`sim/advice.py`): de kaptenen följt, det senaste per axel, och vad det väntande förslaget är för ett
    # (klassens värden gäller också spel ur äldre sparfiler)
    followed: tuple[Followed, ...] = ()
    resumed_t: int = -10**9         # starpom tog upp uppdraget igen efter en fara: råden för det räknar inte sina gamla tider
    last_word_t: int | None = None          # senaste inmatning som inte bara ändrar takten (TK1; på klassen: hav sparade före fältet)
    suggestion_advice: dict[str, Any] | None = None
    _order_by: str = "captain"          # vem som gav den senaste ordern
    declined: tuple[tuple[str, str, int], ...] = ()     # råden kaptenen sagt nej till: (typ och kontakt, ordern, när)
    drives: tuple[int, ...] = ()        # när en fara drev ned oss från masterna (`advice.masts`)
    drives_at: tuple[float, float] | None = None        # … och var, enligt besticket

    def _after_load(self) -> None:
        self.registry = build_registry([type(st) for st in self.stations])
        self._views = {}
        self.truth_log = None
        # en sparfil från före B1 har loggbokens början kvar på havets, fast båten gick in senare
        if self.world.separate and (t := self.world.boarded_t(self.boat.id)):
            self.logbook.start_t = t
        if self.last_word_t is None:            # en sparfil från före TK1 vet inte vad kaptenen sade: då räknas det som ett ord, som förut
            self.last_word_t = self.last_command_t
        self._recall_world()
        self._forget_own_words()
        self._recouple()

    def _couple(self, bus: EventBus) -> None:
        """Kunskapen, stationerna och spelet självt på bussen: kunskapen före stationerna, se events.py."""
        self.knowledge.attach(bus)
        for st in self.stations:
            st.attach(bus)
        bus.subscribe(Boarded, self._on_boarded)

    def _recouple(self) -> None:
        """Bussens prenumerationer sparas som de var: det som kommit till sedan en äldre sparfil skrevs läggs sist. En ny
        prenumeration behöver alltså ingen migrering. Den som annars lyssnar (en medbåts botkapten) får också sina, men
        loggboken rörs inte: den kopplas på när kaptenen tar befälet."""
        now = EventBus()
        self._couple(now)
        for who in self.bus.listeners():
            if who is not self.logbook and hasattr(who, "attach"):
                who.attach(now)
        self.bus.add_missing(now)

    def own_words(self, text: str) -> str:
        """Ordern som spelet minns den och frågar om den: utan ord som bara är kaptenens (SP1, `CommandRegistry.own_words`)."""
        return self.registry.own_words(text, lambda name: next((p for st in self.stations if (p := st.place(name))), UNREADABLE))

    def _forget_own_words(self) -> None:
        """En sparfil från före rättelsen minns en felskriven `kurs mott <ord>` och platsen i `kurs mot`."""
        old, self.suggested_at = self.suggested_at, {}
        for order, t in old.items():
            order = self.own_words(order)
            self.suggested_at[order] = max(t, self.suggested_at.get(order, t))
        self._ordered = {kind: (order.remembered(), t) for kind, (order, t) in self._ordered.items()}
        if self.question is not None:
            self.question = (self.own_words(self.question[0]), self.question[1])
        if self.suggestion is not None:
            order, text, t = self.suggestion
            self.suggestion = (new := self.own_words(order), text.replace(order, new), t)
        # rapporterna i kön, de som just levererats (texten är färdig) och förslaget som väntar bakom ett viktigare
        for r in [*self.queue.queued(), *getattr(self, "_due_now", ()), *filter(None, (self.held,))]:
            r.text = text_without_orders(r.__dict__, self.own_words)
            if r.type == "order.did_you_mean":
                r.data["order"] = self.own_words(r.data["order"])
            for why in r.data.get("reasons", ()):       # starpom i telefonen: "ni beordrade kurs mot …"
                if "ordered" in why:
                    why["ordered"] = self.own_words(why["ordered"])

    def _recall_world(self) -> None:
        """En sparfil från före världskartan (V3): det staben redan sagt läggs in i kunskapen (båtarna som meddelats i havet,
        läget), med tiden telegrammet kom. Ett hav sparat senare har alltid läget ur ordern, och då görs inget."""
        fleet, boarded = self.knowledge.fleet, self.world.mission.get("boarded_t", {}).get(self.boat.id)
        theatre = getattr(self.scenario, "theatre", None)
        if fleet.phase is not None or boarded is None or self.world.epoch is None or not hasattr(theatre, "phase_told"):
            return
        heard = [e for e in self.knowledge.telegrams if e.kind == "telegram"]
        for name in self.knowledge.friendly_boats:
            fleet.here(max((e.t for e in heard if f"{name} HAR GÅTT IN" in e.text), default=boarded), name, True)
        fleet.phase, since = theatre.phase_told(self.world, self.boat)
        fleet.phase_t = boarded if since <= boarded else min((e.t for e in heard if e.t >= since), default=since)

    def to_state(self) -> dict:
        """Spelet som JSON-vänlig dict: hela havet, med världen och alla båtar (`Sea.to_state`)."""
        return self.sea.to_state()

    @staticmethod
    def from_state(state: dict, number: int = 0, truth_log: TruthLog | None = None) -> Game:
        """Båt `number`s spel ur `to_state`; de andra båtarna nås genom `game.sea.games`."""
        return Sea.from_state(state, truth_log).games[number]

    def __init__(self, scenario: Scenario, seed: int | None = None,
                 truth_log: TruthLog | None = None,
                 stations: list[type[Station]] | None = None, warm_up: bool = True,
                 sea: Sea | None = None):
        """sea: havet med fler båtar (`sim/sea.py`); spelet tar nästa båt i `World.boats`. Utan: ett
        eget hav med scenariots första båt."""
        self.rng = random.Random(seed)
        # en egen slumpström per station och användning (rng_for), så att en ny dragning i en
        # station inte flyttar allt annat; samma frö ⇒ samma strömmar
        self._rng_base = seed if seed is not None else self.rng.getrandbits(64)
        self._rngs: dict[str, random.Random] = {}
        self.scenario = scenario
        self.world = scenario.world
        self.sea = sea if sea is not None else Sea(self.world, truth_log)
        if self.sea.world is not self.world:
            raise ValueError("scenariot hör till ett annat hav")
        self.number = self.sea.join(self)      # båtens nummer i `World.boats`
        self.boat = self.sea.boat_for(self.number)  # den här båten (`OwnShip`): stationernas `own`
        if self.number > 0 and scenario.warmup is not None:
            raise ValueError("uppvärmning finns bara med en båt")
        if self.world.goal(NuclearFired) is None:   # i alla scenarier: kärnladdningen avslutar
            self.world.goals.append(NuclearFired())
        if not scenario.at_war and self.world.goal(PeaceBroken) is None:
            self.world.goals.append(PeaceBroken())   # fredstid: första sänkta fienden avslutar
        env = self.world.env
        first = self.number == 0 and not self.sea.renewing     # en ny båt på plats 0 (`Sea.renew`) rör inte vädret
        if first and env.weather is not None:   # vädret: egen slumpström (sim/weather.py)
            env.weather.rng = self.rng_for("weather")
        if first and env.showers is not None:   # regn och dimma: likaså
            env.showers.rng = self.rng_for("showers")
        if first:                               # djuren vid bankerna (sim/wildlife.py): likaså
            wildlife.settle(self.world, self.rng_for("wildlife"))
        if env.date is None:                 # datumet ur orderns DATUM-rad (solen och månen)
            day = order_day(scenario.secret_order or "")
            env.date = (1962, 10, day) if day and day <= 31 else (1962, 11, day - 31) if day else None
        self.crew: dict[Role, CrewMember] = scenario.crew
        self.start_clock = scenario.start_clock
        self.secret_order = scenario.secret_order
        self.truth_log = truth_log
        self.time_scale = 1
        # vyerna (sjökort, profil, sonar, systemtavla) byggs en gång per läge: läget ändras
        # av tick, order och tidsskalan (_version) och av händelser på bussen
        self._version = 0
        self._views: dict[str, tuple[tuple[int, int], Any]] = {}
        self.over = False
        self.suggestion: tuple[str, str, int] | None = None   # (order, text, t)
        self.suggestion_by = ""                                 # vem som gav förslaget
        self.suggestion_alarm = False            # det väntande förslaget är ett larm
        # ett vanligt förslag som kom medan ett larmförslag stod (ALARM_HOLD_S); det nyaste
        # vinner och levereras när larmet är besvarat eller tiden gått (_release_held)
        self.held: Report | None = None
        # senaste order av varje typ: typ -> (order, tid). Används för att inte
        # föreslå eller hålla kvar förslag om sådant kaptenen redan beslutat.
        self._ordered: dict[type[Order], tuple[Order, int]] = {}
        self.last_command_t = 0                  # senaste inmatning från kaptenen
        self.last_word_t = 0                     # … som inte bara ändrar klockans takt: `tid 5` är inget svar (TK1)
        self.last_suggestion_t = 0               # senaste levererade förslag
        self.suggested_at: dict[str, int] = {}   # order -> senast föreslagen

        self.bus = EventBus()
        self.queue = ReportQueue()
        self.knowledge = Knowledge(bathymetry=scenario.chart_seabed,
                                   tide_table=scenario.tide_table,
                                   fairway=tuple(scenario.fairway),
                                   fairway_to=scenario.fairway_to,
                                   order_tasks=frozenset(scenario.tasks),
                                   almanac=Almanac.of(self.world.env),
                                   lights=tuple(scenario.light_list))
        station_classes = stations if stations is not None else DEFAULT_STATIONS
        self.stations: list[Station] = [cls(self) for cls in station_classes]
        self._couple(self.bus)
        self.registry = build_registry(station_classes)
        for name, x, y, sigma, t, *rest in scenario.known_positions:   # (…[, (kurs, fart), uppgift])
            self.bus.publish(PositionReported(0, name, x, y, sigma, t, "order",
                                              motion=rest[0] if rest else None,
                                              task=len(rest) > 1 and bool(rest[1])))
        # loggboken börjar när kaptenen tar befälet, efter en ev. uppvärmning
        self.logbook = Logbook(self.clock_str)
        self.warmup_pending = scenario.warmup is not None
        self.warmup_running = False      # vakten kör före kaptenen (warm_up)
        self.accepting = False           # kaptenen har sagt ja: ordern är besättningens förslag
        self._order_text = ""            # ordern (en del av raden) som verkställs just nu
        self.question: tuple[str, int] | None = None   # en station frågade om kaptenens order: (ordern, t)
        if not self.warmup_pending:
            self.logbook.attach(self.bus)
        elif warm_up:
            self.warm_up()

    def _on_boarded(self, e: Boarded) -> None:
        """Båten går in i ett område som gått utan den (M5.4): tystnaden och förslagen räknas från nu."""
        self.last_command_t = self.last_suggestion_t = self.logbook.start_t = e.t
        if self.scenario.arrival is None:       # det som sades medan båten var ledig är ingen kaptens logg (LB1)
            self.logbook.log.clear()

    def warm_up(self) -> None:
        """Kör vakten före kaptenen (Scenario.warmup) och lämna över befälet.

        Gränssnittet kan skapa Game med warm_up=False och köra detta i en tråd medan
        ordern skrivs ut; det ska prenumerera på rapporterna först efteråt, så att
        vaktens rapporter inte syns. Lägesrapporten (Handover) levereras efter."""
        for _ in self.warm_up_steps():
            pass

    def warm_up_steps(self, every: int = 60):
        """Som `warm_up`, men en generator som lämnar tillbaka efter var `every`:e tick, så att
        ett gränssnitt utan trådar (webbläsaren) kan köra vakten i bitar mellan ritningarna."""
        if not self.warmup_pending:
            return
        self.warmup_pending = False
        w = self.scenario.warmup
        self.warmup_running = True
        for t in range(w.seconds):
            if w.pilot(self, t):            # vakten lämnar över tidigare
                break
            self.tick()
            if self.over:
                break
            if t % every == every - 1:
                yield t
        self.warmup_running = False
        self.suggestion = None
        self.held = None
        self.last_command_t = self.last_suggestion_t = self.now
        self.logbook.start_t = self.now
        self.logbook.attach(self.bus)
        if not self.over:
            self.bus.publish(Handover(self.now, w.seconds))

    # ------------------------------------------------------------------ åtkomst
    @property
    def now(self) -> int:
        return self.world.time

    def station(self, cls: type[S]) -> S:
        for st in self.stations:
            if isinstance(st, cls):
                return st
        raise KeyError(cls.__name__)

    def own_position_estimate(self) -> tuple[float, float]:
        try:
            return self.station(NavigationStation).position_estimate()
        except KeyError:
            s = self.boat.state
            return s.x, s.y

    @property
    def area_name(self) -> str:
        return self.scenario.area_name if self.scenario else "kvadrat 7"

    @property
    def escape_nm(self) -> float | None:
        """Om målet är att lämna området: marginalen utanför kanten (nm). Med `escape_task`
        först när ordern (kunskapen) har den uppgiften, t.ex. när staben kallat hem oss."""
        sc = self.scenario
        if sc is None:
            return None
        if sc.escape_task is not None and sc.escape_task not in self.knowledge.order_tasks:
            return None
        return sc.escape_margin_nm

    def recalled(self) -> bool:
        """Har staben kallat hem oss (`Scenario.escape_task` i ordern)? Då är vägen ut det enda
        som gäller: plottlaget föreslår inga nya ben för bättre lösningar."""
        sc = self.scenario
        return sc is not None and sc.escape_task is not None and \
            sc.escape_task in self.knowledge.order_tasks

    def escape_ready(self) -> bool:
        """Har vi det vi kom för (t.ex. fotot), så att vägen ut är det som återstår?"""
        need = self.scenario.escape_requires_photo if self.scenario else None
        best = self.knowledge.best_photo
        if self.scenario is not None and self.scenario.escape_requires_record and \
                not self.knowledge.recorded:
            return False
        return need is None or (best is not None and best >= need)

    def clock_str(self, sim_t: int | None = None) -> str:
        return clock(self.start_clock + (self.now if sim_t is None else sim_t))

    def rng_for(self, name: str) -> random.Random:
        """Slumpströmmen för `name` (t.ex. "navigation", "delay:sonar"): densamma varje gång,
        oberoende av de andra strömmarna och av PYTHONHASHSEED (strängfrö går via sha512)."""
        if name not in self._rngs:
            key = name if self.number == 0 else f"b{self.number}:{name}"   # båt 2 … egna strömmar
            self._rngs[name] = random.Random(f"{self._rng_base}:{key}")
        return self._rngs[name]

    # ------------------------------------------------------------------ rapporter
    def say(self, role: Role, type: str, data: dict[str, Any], *, kind: str = "info",
            quality: Quality | None = None, alarm: bool = False, extra_delay: int = 0) -> None:
        member = self.crew[role]
        self.queue.submit(Report(
            t_due=self.now + member.report_delay(self.rng_for(f"delay:{role.value}")) + extra_delay,
            speaker=member.callsign, type=type, data=data, role=role.value,
            quality=quality, alarm=alarm, kind=kind))

    def suggestion_redundant(self, order_text: str, made_t: int) -> bool:
        """Har kaptenen redan beslutat i frågan?

        Sant om en order av samma typ har getts sedan förslaget gjordes
        (förslaget är inaktuellt), eller om förslaget är exakt den bestående
        order som redan gäller (t.ex. "fart 6" när fart 6 är beordrad). Ett sammansatt
        förslag ("kurs 189, fart 28") är avgjort när varje del är det.
        """
        parts = split_orders(order_text)
        return bool(parts) and all(self._order_decided(p, made_t) for p in parts)

    def _order_decided(self, order_text: str, made_t: int) -> bool:
        o = self.registry.parse(order_text)
        last = self._ordered.get(type(o))
        if last is None:
            return False
        last_order, t = last
        return t >= made_t or (o.STANDING and last_order == o
                               and not any(st.order_in_force(o) is False for st in self.stations))

    def _deliver(self, r: Report) -> None:
        if r.kind == "suggest" and r.data.get("order"):
            if self._suggestion_stale(r):
                self._put_back(r)
                return
            self._note_change(r)
        phrases.render(r, self.clock_str)
        if r.kind == "suggest" and r.data.get("order"):
            self.suggestion = (r.data["order"], r.text, self.now)
            self.suggestion_by = r.speaker
            self.suggestion_alarm = r.alarm
            self.suggestion_advice = _advice(r)
            self._note_lately(r)
            r.data.pop("advice", None)          # nivån är besättningens, inte rapportens
            self.last_suggestion_t = self.now
            self.suggested_at[r.data["order"]] = self.now
        self.bus.publish(ReportDelivered(self.now, r))
        if r.kind == "suggest" and r.data.get("order") and self.suggestion is not None \
                and self.suggestion[0] == r.data["order"]:
            for st in self.stations:
                if st.on_suggestion(r):         # starpom med befälet har beslutat
                    if self.suggestion is not None and self.suggestion[0] == r.data["order"]:
                        self.suggestion = None
                    break

    def _suggestion_stale(self, r: Report) -> bool:
        """Ska förslaget inte levereras? Kaptenen har redan beslutat, någon station säger nu nej
        (läget har ändrats sedan förslaget gjordes), eller en annan station har just föreslagit
        samma sak och det står obesvarat."""
        order = r.data["order"]
        if self.suggestion_redundant(order, r.data.get("made_t", r.t_due)):
            return True
        # samma order från samma station väntar som larm strax efter: bara larmet (jagad-kort frö 4: sonars
        # "djup 120, under skiktet" och "djupändring till 120 meter, så att de tappar ekot!" samma sekund)
        if not r.alarm and any(q.kind == "suggest" and q.alarm and q.speaker == r.speaker and
                               q.data.get("order") == order and q.t_due - self.now <= SAME_ALARM_AHEAD_S
                               for q in [*self.queue.queued(), *getattr(self, "_due_now", ())] if q is not r):
            return True
        if any(st.vetoes(order) for st in self.stations) or self._waits(r) is not None:
            return True
        # samma order står obesvarad sedan nyss: från en annan station, eller från samma med ett annat
        # skäl (vakthavande: "flygradar nära", 11 s senare "radarn mycket stark", båda djup 60);
        # ett larm släpps ändå fram om det som står inte är ett
        sug = self.active_suggestion()
        if sug is not None and self.now - sug[2] < SAME_SUGGESTION_S and self._deeper_pending(order, sug[0]) and \
                (sug[0] != order or not r.alarm):   # samma order som larm: regeln nedan släpper fram larmet
            # det som står tar oss minst lika djupt: också ett larm släpps, och det som står blir ett larm
            # (kuba-kort frö 7: maskins "djup 220, turbin, fart 13" skrevs över av sonars "djup 180!")
            if r.alarm:
                self.suggestion_alarm = True
            return True
        return sug is not None and sug[0] == order and self.now - sug[2] < SAME_SUGGESTION_S and \
            (r.speaker != self.suggestion_by or not r.alarm or self.suggestion_alarm)

    def _drop_vetoed(self) -> None:
        """Det obesvarade förslaget dras tillbaka när någon station nu säger nej: läget har ändrats sedan
        det lämnades (jagad frö 61: maskin föreslog turbin, reaktorn snabbstoppade, och ja gav 'turbinen
        kan inte köras'; vakthavande säger nej till periskopdjup när jakten börjar)."""
        sug = self.active_suggestion()
        if sug is None or not (any(st.vetoes(sug[0]) for st in self.stations) or self._danger(sug[0])):
            return
        self.suggestion = None
        self.suggestion_alarm = False
        if (a := self.suggestion_advice) is not None:
            self._station_put_back(a)       # obesvarat: rådet får komma igen när det går, eller i en annan form
        self._system("order.suggestion_dropped", {"what": sug[0]})

    # ------------------------------------------------------------------ rådens ordning (`sim/advice.py`)
    def concerns(self) -> list[Concern]:
        """Det som gäller nu, enligt stationerna (`Station.concerns`)."""
        return self._view("concerns", lambda: [c for st in self.stations for c in st.concerns()])

    def step(self) -> Step | None:
        """Uppdragets pågående steg (`stations/steps.py`), eller None."""
        return next((c.step for c in self.concerns() if c.step is not None), None)

    def mission_step(self) -> Step | None:
        """Steget också när de har oss (`step` är None då): det faran tar oss från."""
        return next((s for st in self.stations if (s := st.mission_step()) is not None), None)

    def danger_now(self, deep: bool = False) -> str | None:
        """Den verkliga faran nu, eller None: det som går före uppdraget. Ett fartyg långt borta som inte har oss är ingen. deep: för den
        som håller sig på djupet: radarn från när vi var uppe räknas då inte lika länge."""
        c = min((c for c in self.concerns() if c.level <= Level.ESCAPE), key=lambda c: c.level, default=None)
        return c.why if c is not None else "ship" if self.threat_close(deep) else None

    def threat_close(self, deep: bool = False) -> bool:
        """Är ett fartyg så nära att det är en fara i sig, enligt någon station (`Station.threat_close`)?"""
        return any(st.threat_close(deep) for st in self.stations)

    def captains_own(self) -> bool:
        """Är ordern som utförs kaptenens egen, inte ett råd han sagt ja till eller starpoms beslut?"""
        return self._order_by == "captain" and not self.accepting

    def orders_are_asked(self) -> bool:
        """Prövas ordern som utförs mot stationernas frågor (`intercept`)? Bara kaptenens inmatning, inte starpoms."""
        return self._order_by == "captain"

    def _parts(self, order: str) -> list[Order]:
        return [self.registry.parse(p) for p in split_orders(order)]

    def advice_wait(self, order: str, level: Level, follows: str | tuple[str, ...] = "", deadline: int | None = None,
                    needed: bool = False, about: str = "", mark: str = "") -> Wait | None:
        """Ska rådet vänta, och på vad? En fara går före (a), eller ett råd kaptenen nyss följt står fast (c)."""
        if level in (Level.ORDER, Level.SAVE, Level.LESSON):
            return None
        parts = self._parts(order)
        depth = self.boat.state.ordered_depth
        return advice.danger(level, parts, depth, self.concerns(), follows, self.now, deadline, mark) or \
            advice.steady(level, parts, self.followed, self.concerns(), self.now, follows, deadline) or \
            advice.masts(level, parts, depth, self.mast_risks(), len(self._drives_now()), self.now, follows, deadline, needed, self._moved(), about) or \
            advice.apart(level, parts, self.lately, self.concerns(), self.now, follows, deadline, mark,
                         danger=mark == advice.EDGE and self.danger_now() is not None)

    lately: tuple[Followed, ...] = ()       # råden som nyss gavs, i världen (regel g; i klassen: ett hav sparat före 2026-12-25 har dem inte)

    def _note_lately(self, r: Report) -> None:
        """Rådet når kaptenen: ett råd åt ett annat håll väntar en stund (`advice.apart`)."""
        a = _advice(r)
        if self.world.epoch is None or a is None or a["level"] in (Level.ORDER, Level.LESSON):
            return
        new = advice.settings(self._parts(r.data["order"]))
        self.lately = (*(f for f in self.lately if f.axis not in new and self.now - f.t < advice.APART_S),
                       *(Followed(axis, v, self.now, Level(a["level"]), a["mark"]) for axis, v in new.items()))

    def _drives_now(self) -> tuple[int, ...]:
        return tuple(t for t in self.drives if self.now - t < advice.DRIVEN_MAX_S)

    def driven_lately(self) -> bool:
        """Har de drivit ned oss från masterna här (inom `DRIVEN_MAX_S`)? Då är nästa väg upp ingen kort chansning till: spaningen väntar
        som det nödvändiga."""
        return bool(self._drives_now()) and not self._moved()

    def _moved(self) -> bool:
        """Har vi flyttat oss från platsen där de senast drev ned oss?"""
        return self.drives_at is not None and distance(*self.drives_at, *self.own_position_estimate()) >= advice.MOVED_NM

    def mast_risks(self) -> list[MastRisk]:
        """Tecknen på att fienden kan se masterna här, enligt stationerna: det senaste av varje slag."""
        return self._view("mast_risks", lambda: [r for st in self.stations for r in st.mast_risks()])

    def mast_risk(self) -> MastRisk | None:
        """Risken att säga när vi ändå ska upp: det som senast drev ned eller jagade oss den senaste timmen, annars det nyaste."""
        new = [r for r in self.mast_risks() if self.now - r.t < (advice.DRIVEN_S if r.why in advice.DROVE else advice.SIGN_S)]
        return max(new, key=lambda r: (r.why in advice.DROVE, r.t), default=None)

    def driven_down(self) -> bool:
        """Är vägen upp för en vanlig fix stängd av det vi minns? Då tar navigatören bottnen."""
        return advice.masts(Level.LEARN, self._parts("periskopdjup"), advice.MASTS_M + 1, self.mast_risks(),
                            len(self._drives_now()), self.now, moved=self._moved()) is not None

    def _waits(self, r: Report) -> Wait | None:
        a = _advice(r)
        return self.advice_wait(r.data["order"], Level(a["level"]), a["follows"], a["deadline"],
                                a.get("needed", False), a.get("about", ""), a["mark"]) if a else None

    def _danger(self, order: str) -> bool:
        """Får det väntande förslaget inte stå kvar: en fara har börjat som går före?"""
        a = self.suggestion_advice
        return a is not None and advice.danger(Level(a["level"]), self._parts(order), self.boat.state.ordered_depth,
                                               self.concerns(), a["follows"], self.now, a["deadline"], a["mark"]) is not None

    def _put_back(self, r: Report) -> None:
        """Förslaget nådde aldrig kaptenen: det förbrukar ingen cooldown, utom när han själv redan beslutat i frågan
        (inte genom ett ja till ett annat råd medan det här väntade)."""
        a = _advice(r)
        if a is None:
            return
        order, made = r.data["order"], r.data.get("made_t", r.t_due)
        if self.suggestion_redundant(order, made) and \
                not any(f.t >= made and f.axis in advice.settings(self._parts(order)) for f in self.followed):
            return
        self._station_put_back(a)

    def _station_put_back(self, a: dict[str, Any]) -> None:
        for st in self.stations:
            if type(st).__name__ == a["by"]:
                st.put_back(a)

    def _note_change(self, r: Report) -> None:
        """Regel (d): vänder rådet på ett kaptenen följt säger rapporten vad som avbryts, och varför."""
        a = _advice(r)
        if a is None or a["level"] in (Level.ORDER, Level.LESSON) or a["follows"] == advice.ASKED:
            return
        # grund, land och is steg för steg: rådet säger själv varför
        broken = [f for f in advice.changed(self._parts(r.data["order"]), self.followed, self.now, a["follows"])
                  if not a["level"] == f.level == Level.SAVE]
        parts, depth = self._parts(r.data["order"]), self.boat.state.ordered_depth
        if a["level"] == Level.ESCAPE and depth <= advice.MASTS_M and "down" in advice.touches(parts, depth) and \
                not self.boat.surfaced and r.type in advice.DRIVES:
            old = self._drives_now()            # upprepat, eller ännu en fara i samma stund: samma gång
            self.drives = (*(old[:-1] if old and self.now - old[-1] < advice.HOLD_S else old), self.now)
            self.drives_at = self.own_position_estimate()
        if Level.MISSION <= a["level"] <= Level.ROUTINE and advice.goes_up(parts, depth) and r.type not in advice.TELLS_RISK \
                and (risk := self.mast_risk()) is not None and not (risk.why == "ship" and r.data.get("escort")):     # rådet säger själv vem
            r.data["mast_risk"] = {"why": risk.why, "minutes": round((self.now - risk.t) / 60)}
        if broken:
            f, level = min(broken, key=lambda f: list(advice.STEPS).index(f.axis) if f.axis in advice.STEPS else 9), \
                Level(a["level"])
            what = f.mark.split(":")[0]
            # råden om en fara säger själva vilken; samma råd igen avbryter inget
            why = advice.reason(f, level, self.concerns()) if level > Level.ESCAPE else None
            if why is None and (why := r.data.get("news")) is not None:
                what = r.type               # rådet har sitt eget skäl (sambandstiden): det räcker, och inget avbryts
            r.data["change"] = {"what": what if what != r.type else None, "axis": f.axis, "why": why}

    def _decline(self) -> None:
        """Kaptenen säger nej: samma råd kommer inte igen på en stund (`declined_wait`)."""
        a = self.suggestion_advice
        if self.active_suggestion() is not None and a is not None and Level.MISSION <= a["level"] <= Level.ROUTINE:
            self.declined = (*(d for d in self.declined if self.now - d[2] < advice.DECLINED_S),
                             (a["mark"], self.suggestion[0], self.now))

    def declined_wait(self, mark: str, order: str, level: Level) -> bool:
        """Har kaptenen nyss sagt nej till samma råd med samma order, och har inget nytt hänt som är skäl för det?"""
        if not Level.MISSION <= level <= Level.ROUTINE:
            return False
        return any(m == mark and o == order and self.now - t < advice.DECLINED_S and
                   not any(c.level <= level and c.since > t and c.new for c in self.concerns()) for m, o, t in self.declined)

    def follow(self, order: str, by: dict[str, Any] | None, type: str = "") -> None:
        """Kaptenen (eller starpom med befälet) följer rådet `by` (`Report.data["advice"]`): det står fast."""
        if by is None or by["level"] == Level.LESSON:
            return
        new = advice.settings(self._parts(order))
        self.followed = (*(f for f in self.followed if f.axis not in new and self.now - f.t < advice.HOLD_S),
                         *(Followed(axis, v, self.now, Level(by["level"]), by.get("mark", type)) for axis, v in new.items()))

    def _deeper_pending(self, order: str, pending: str) -> bool:
        """Är förslaget bara 'gå ned', och tar det obesvarade förslaget oss minst lika djupt? (konvoj-mot:
        maskins sprint till 220 m skrevs över av vakthavandes 'djup 60' 16 s senare)"""
        from .orders import split_orders
        from .stations.navigation.common import SetDepth
        parts = [self.registry.parse(p) for p in split_orders(order)]
        if len(parts) != 1 or not isinstance(parts[0], SetDepth):
            return False
        d = parts[0].depth
        if d <= self.boat.state.ordered_depth:
            return False
        return any(isinstance(o, SetDepth) and o.depth >= d
                   for o in (self.registry.parse(p) for p in split_orders(pending)))

    def _confirm_quit(self) -> None:
        """Vakthavande frågar innan uppdraget avbryts; ja verkställer."""
        officer = self.crew[Role.OFFICER]
        self._deliver(Report(self.now, officer.callsign, "off.confirm_quit",
                             {"order": QUIT_CONFIRMED}, role=Role.OFFICER.value, kind="suggest"))

    def _system(self, type: str, data: dict[str, Any]) -> None:
        self._deliver(Report(self.now, "", type, data, kind="system"))

    def log(self, text: str) -> None:
        if self.truth_log:
            self.truth_log.note(self.now, text)

    def set_time_scale(self, scale: int, reason: str = "") -> None:
        if scale != self.time_scale:
            self._version += 1
            self.time_scale = scale
            self.bus.publish(TimeScaleChanged(self.now, scale, reason))

    def _stands_before(self, r: Report) -> bool:
        """Går det obesvarade förslaget före r? Ett larm före ett vanligt (inte före ett som räddar båten), och ett på
        en högre nivå före ett lägre (`sim/advice.py`), så länge det är nyare än ALARM_HOLD_S."""
        if self.suggestion is None or self.now - self.suggestion[2] >= ALARM_HOLD_S:
            return False
        a, b = _rank(self.suggestion_advice), _rank(_advice(r))
        if r.alarm:
            return self.suggestion_alarm and a == Level.SAVE < b
        return (self.suggestion_alarm and not b == Level.SAVE < a) or a < b

    def _hold(self, r: Report) -> bool:
        """Ett förslag medan ett som går före står: vänta (det viktigaste vinner, av lika det nyaste)."""
        if r.kind != "suggest" or not r.data.get("order") or not self._stands_before(r):
            return False
        old = self.held
        if old is not None and _rank(_advice(old)) < _rank(_advice(r)):
            self._put_back(r)
            return True
        if old is not None:
            self._put_back(old)
        self.held = r
        return True

    def _release_held(self) -> Report | None:
        """Det väntande förslaget, när det som står är besvarat eller har stått ALARM_HOLD_S. Släpps om
        det blivit för gammalt eller någon station nu säger nej; redan beslutat släpper _deliver."""
        r = self.held
        if r is None or self._stands_before(r):
            return None
        self.held = None
        order = r.data["order"]
        if self.now - r.data.get("made_t", r.t_due) > HELD_MAX_S or \
                any(st.vetoes(order) for st in self.stations):
            self._put_back(r)
            return None
        self._deliver(r)
        return r

    def asked(self, text: str | None = None) -> None:
        """En station frågar om kaptenens order (\"Svara ja om vi ska skjuta\"): `ja` inom QUESTION_S
        upprepar den. `text` är ordern frågan gäller när den inte är den som verkställs just nu
        (torpedrummets skott som väntat på att båten blev rak)."""
        if text := text or self._order_text:
            self.question = (self.own_words(text), self.now)

    @property
    def order_text(self) -> str:
        """Ordern (en del av kaptenens rad) som verkställs just nu; tom mellan orderna."""
        return self._order_text

    def active_question(self) -> str | None:
        """Ordern en station just frågat om, om frågan är nyare än ett väntande förslag."""
        q = self.question
        if q is None or self.now - q[1] > QUESTION_S:
            return None
        sug = self.active_suggestion()
        return q[0] if sug is None or sug[2] <= q[1] else None

    def active_suggestion(self) -> tuple[str, str, int] | None:
        if self.suggestion and self.now - self.suggestion[2] <= SUGGESTION_TTL:
            return self.suggestion
        return None

    # ------------------------------------------------------------------ order
    def command(self, text: str, by: str = "captain") -> None:
        """Kaptenens inmatning. Flera order kan ges på en rad, åtskilda med
        komma, semikolon eller "och"; de verkställs i tur och ordning.
        by="starpom": ordern ges av den som har befälet i kaptenens ställe; by=BY_ROOM: rummet lämnar över
        när kaptenen loggat ut (ingen inmatning, ingen kvittens)."""
        parts = split_orders(text)
        try:
            if len(parts) <= 1:
                self._line_rest = ()
                self._command_one(text, by=by)
                return
            for i, part in enumerate(parts):
                self._line_rest = tuple(parts[i + 1:])
                self._command_one(part, many=True, by=by)
        finally:
            self._order_text, self._line_rest = "", ()       # en fråga senare (i update) gäller aldrig en gammal rad

    def rest_of_line(self) -> list[Order]:
        """Orderna som står efter den som verkställs nu, på samma rad: "kurs mot konvoj 1, turbin, fart 8" räknas i åtta knop."""
        return [self.registry.parse(p) for p in self._line_rest]

    def _command_one(self, text: str, many: bool = False, by: str = "captain") -> None:
        self._version += 1
        if self.over:
            return
        self._order_by = by
        if by != BY_ROOM:                   # rummets överlämning när kaptenen loggat ut är ingen inmatning
            self.last_command_t = self.now
        self._order_text = text
        order = self.registry.parse(text)
        for st in self.stations:
            order = st.resolve(order)
        if by != BY_ROOM and not isinstance(order, SetTimeScale):
            self.last_word_t = self.now
        if self.orders_are_asked() and any(st.intercept(order) for st in self.stations):
            self.log(f"ORDER {text!r} -> {order} (stoppad)")
            return
        if many and isinstance(order, Unknown):
            # säg vilken del av raden som inte gick att förstå
            order = Unknown(text, f"förstod inte \"{text}\"" + (f", {order.reason}"
                                                                   if order.reason else ""))
        self.log(f"ORDER {text!r} -> {order}" + ("" if by == "captain" else f" ({by})"))
        match order:
            case AcceptSuggestion() if (q := self.active_question()) is not None:
                # ja på en fråga om kaptenens egen order: som att upprepa den
                self.question = None
                self._system("order.executing", {"what": q})
                self.command(q)
                return
            case AcceptSuggestion():
                sug = self.active_suggestion()
                if sug is None:
                    self.say(Role.NAVIGATOR, "order.no_suggestion", {})
                    return
                self.suggestion = None
                self.follow(sug[0], self.suggestion_advice)
                self._system("order.executing", {"what": sug[0]})
                self.accepting = True           # besättningens eget förslag: ingen fråga tillbaka
                try:
                    self.command(sug[0])
                finally:
                    self.accepting = False
                return
            case DeclineSuggestion() if self.active_question() is not None:
                self.question = None
                self.say(Role.NAVIGATOR, "order.declined", {})
                return
            case DeclineSuggestion():
                self._decline()
                self.suggestion = None
                self.say(Role.NAVIGATOR, "order.declined", {})
                return
            case AskSuggestion(role=None, other=False) if self.active_suggestion():
                self._system("order.suggestion_repeat", {"text": self.active_suggestion()[1]})
                return
        if not isinstance(order, (Unknown, Help, SetTimeScale, AskSuggestion, Quit)):
            self._ordered[type(order)] = (order.remembered(), self.now)
            if by == "captain" and not self.accepting and self.followed:
                # kaptenen har själv bestämt: besättningens råd om samma sak binder ingen
                own = advice.touches([order], self.boat.state.ordered_depth)
                self.followed = tuple(f for f in self.followed if f.axis not in own)
            if self.suggestion and self.suggestion_redundant(self.suggestion[0], self.suggestion[2]):
                self.suggestion = None          # kaptenen har själv beslutat i frågan (varje del)
        self.bus.publish(OrderIssued(self.now, text, order, by))
        match order:
            case SetTimeScale(scale=n):
                self.set_time_scale(n, "order")
            case Help(group=group):
                self._system("system.help", {"text": russian.glossary() if group == "ryska" else self.registry.help_text(group)})
            case Quit(confirmed=False):
                self._confirm_quit()
            case Quit():
                self.world.end("quit", boat=self.boat.id)
                self._end()
            case Unknown(reason="") if not many and (guess := self.registry.guess(text)) is not None:
                # en felstavning: frågan "Menade ni …?" är ett förslag, så att ja verkställer det
                self.say(Role.NAVIGATOR, "order.did_you_mean", {"order": self.own_words(guess)}, kind="suggest")
            case Unknown(reason=reason):
                self.say(Role.NAVIGATOR, "order.unknown", {"reason": reason})

    # ------------------------------------------------------------------ tick
    def poll(self) -> None:
        """Gränssnittet läser det servern skickat (`remote.PushGame`); här finns spelet redan."""

    def tick(self) -> list[Report]:
        """Nästa sekund. Med flera båtar en begäran: världen går när alla bett om den (`Sea.request`),
        och svaret är båtens rapporter sedan förra gången."""
        if self.over:
            return []
        return self.sea.request(self.number)

    def _after_world(self) -> list[Report]:
        """Båtens del av en sekund, efter att världen gått ett steg (`Sea.step`)."""
        self._version += 1
        for st in self.stations:
            st.update()
        for st in self.stations:
            st.try_later()
        self._drop_vetoed()

        released = self._release_held()
        delivered = [released] if released else []
        due = self.queue.due(self.now)
        self._due_now = due
        for r in due:
            if self._hold(r):                   # i tur och ordning: ett larm i samma tick räknas
                continue
            self._deliver(r)
            delivered.append(r)
            if r.alarm and self.time_scale > 1 and \
                    not any(st.keeps_time_scale(r) for st in self.stations):
                self.set_time_scale(1, "larm")
        self.bus.publish(Tick(self.now))
        self._note_beliefs()

        if self.world.boat_outcome(self.boat.id) is not None:
            self._end()
        return delivered

    def _note_beliefs(self) -> None:
        """Facit (SF1): bredvid det som nyss hände båten, vad besättningen trodde om samma fartyg i samma sekund. Bara
        anteckningen i sanningslagret får veta det; inget härifrån når kunskapen."""
        for r in reversed(facit.rows_of(self.world, self.boat.id)):
            if r["t"] < self.now - 1:           # antecknat under sekunden som nyss gick
                break
            if "sid" not in r or "ombord" in r or r["slag"] in ("aircraft", "helicopter"):
                continue
            name = next((d for st in self.stations if (d := st.heard_as(r["sid"]))), None)
            tr = self.knowledge.track(name) if name else None
            r["ombord"] = {"som": name, "klass": tr.classification, **self._plotted(tr)} if tr is not None else {}

    def _plotted(self, tr) -> dict[str, Any]:
        """Avståndet som översikten visade just nu (`PlotTeam.shown`), framräknat till nu; annars inget, och om kontakten var tappad."""
        _, sol = PlotTeam.shown(tr, self.now)
        if sol is None:
            return {"nm": None, **({} if tr.held else {"tappad": True})}
        x, y = self.own_position_estimate()
        dt = (self.now - sol.t) / 3600.0
        return {"nm": round(math.hypot(sol.x + sol.state[2] * dt - x, sol.y + sol.state[3] * dt - y), 2), "kval": sol.quality.label}

    def outcome_key(self) -> str:
        """Utfallet för den här båten: världens, eller båtens egen del av det (`per_boat`); gäller
        utfallet en annan båt (`boat`) blir nyckeln `…_other` (t.ex. `lost_other`)."""
        o = self.world.boat_outcome(self.boat.id) or {}
        key = o.get("per_boat", {}).get(self.boat.id, o.get("outcome", ""))
        if o.get("boat") not in (None, self.boat.id):
            key = f"{key}_other"
        return key

    def _clock_at(self, t: int) -> str:
        return clock(self.start_clock + t)[:5]

    def _story(self, key: str) -> list[str]:
        """Starpoms patrullrapport, först i slutrapporten (`sim/patrol_report.py`, bara kunskap)."""
        sc = self.scenario
        start = first_day(sc) if sc is not None else None
        return patrol_report(self.logbook, self.knowledge, boat=sc.boat_name if sc is not None else "K-114",
                             area=self.area_name, now=self.now, outcome=key, depth=self.boat.state.depth,
                             day=lambda t: day_now(start, self.start_clock, t))

    def end_with_world(self) -> None:
        """Havet är slut för alla: också en båt som vilar, eller vars hav inte går mer, får sitt slut (`_after_world` når henne inte)."""
        if not self.over and self.world.outcome is not None:
            self._end()

    def _end(self) -> None:
        self.over = True
        o = self.world.boat_outcome(self.boat.id) or {}
        m = self.world.mission
        key = self.outcome_key()
        # varje båt för sig (`World.separate`, M5.4): räknarna är båtens egna (`World.tally`), inte havets
        own = self.world.separate
        c = m.get("by_boat", {}).get(self.boat.id, {}) if own else m
        boat = self.boat.id if own else None
        summary = {
            "outcome": key,
            "text": outcome_text(self.scenario, key),
            "story": self._story(key),
            "cause": o.get("cause"),
            "clock": self.clock_str(),
            "detected": c.get("enemy_contacts", 0),
            "charges": c.get("charges_exploded", 0),
            "reports_sent": c.get("reports_sent", 0),
            "torpedoes": c.get("torpedoes_fired", 0),
            "nuclear": bool(m.get("nuclear_used")) if self.world.epoch is None else self.boat.id in m.get("nuclear_by", {}),
            "hull": max(0.0, self.boat.sys.hull),
            "session": self.logbook.report(self.now, self.knowledge, lost=key == "lost"),
            "radio": report_summary(self.world, list(self.scenario.radio_windows),
                                    self.scenario.radio_window_len, boat=boat),
            "council": council_summary(self.world, boat=boat),
            "war": task_summary(self.world, boat=boat),
        }
        if self.world.epoch is not None:    # världens epok (7.8): texten efter läget nu, och vem som tippade
            summary |= self.world.epoch.debrief(self.scenario, key, o)
            theatre = self.scenario.theatre
            if key == "epoch_over" or theatre is not None and theatre.world_ending:     # epoken är slut (KM1)
                summary["fleet"] = theatre.contributions(self.world)
        done = [f"{t.get('name', 'uppdraget')}: {t['result']}" for t in (summary["war"] or {}).get("tasks", [])
                if t.get("result") in SOLVED]
        name = self.scenario.boat_name if self.scenario is not None else "K-114"
        summary["facit"] = facit.build(self.world, self.boat, name, key, o.get("cause"), self.area_name, self._clock_at, done)
        if self.world.epoch is not None and self.scenario.theatre is not None and (together := self.scenario.theatre.company_lines(self.world, self.boat.id)):
            summary["story"] = [*summary["story"], *together]       # två som seglade ihop (BK2, `paret.py`)
            if summary["facit"] is not None and key != "lost":
                summary["facit"]["ledde"] += together
        if c.get("own_boats_sunk"):         # en annan spelares båt sänkt med vår torped (7.0)
            summary["own_sunk"] = c["own_boats_sunk"]
        self.log(f"SLUT {summary}")
        self.ending = summary
        self.bus.publish(GameEnded(self.now, key, summary))
        self.sea.retire()       # varje båt för sig (`World.separate`): båten ur havet, de andra går vidare

    # ------------------------------------------------------------------ vyerna
    def _view(self, name: str, build: Callable[[], V]) -> V:
        """Samma vy tills läget ändrats (tick, order, tidsskala). Vyn är bara till läsning."""
        key = (self._version, self.bus.published)
        hit = self._views.get(name)
        if hit is None or hit[0] != key:
            hit = self._views[name] = (key, build())
        return hit[1]

    def invalidate_views(self) -> None:
        """Bygg vyerna på nytt nästa gång (efter att någon ändrat läget utan tick eller order)."""
        self._version += 1

    def chart(self) -> ChartView:
        return self._view("chart", self._build_chart)

    def profile(self) -> ProfileView:
        return self._view("profile", self._build_profile)

    def sonar(self) -> SonarView:
        return self._view("sonar", self._build_sonar)

    def systems(self) -> SystemsView:
        return self._view("systems", self._build_systems)

    def overview(self) -> OverviewView:
        return self._view("overview", self._build_overview)

    def rooms(self) -> RoomsView:
        return self._view("rooms", self._build_rooms)

    # ------------------------------------------------------------------ utsikten och ljudet
    @property
    def bridge_picture(self) -> PeriscopePicture | None:
        """Senaste bilden från bryggan (utkiken), ur kunskapen."""
        return self.knowledge.bridge

    @property
    def periscope_picture(self) -> PeriscopePicture | None:
        """Senaste bilden i periskopet (eller bryggans, om den är nyare), ur kunskapen."""
        return self.knowledge.periscope

    @property
    def periscope_blocked(self) -> tuple[int, str] | None:
        """(tid, skäl) när periskopet senast inte kom upp."""
        return self.knowledge.periscope_blocked

    def heard_contacts(self) -> tuple[HeardContact, ...]:
        """Kontakterna sonar hör nu, för bakgrundsljudet."""
        return heard_contacts(self.knowledge.tracks.values())

    # ------------------------------------------------------------------ sjökort
    def _build_chart(self) -> ChartView:
        """Sjökortet: stationernas element ur kunskapen, i beräknade koordinater."""
        view = ChartView(self.clock_str(), self.area_name, self.world.size_nm,
                         self.own_position_estimate())
        for st in self.stations:
            view.items.extend(st.chart_items())
        return view

    # ------------------------------------------------------------------ djupprofil
    def _build_profile(self) -> ProfileView:
        """Djupprofilen: stationernas element ur kunskapen, längs tidsaxeln."""
        s = self.boat.state
        view = ProfileView(self.clock_str(), self.now, self.start_clock, s.depth,
                           s.ordered_depth, s.speed, s.course, astern=s.astern)
        for st in self.stations:
            view.items.extend(st.profile_items())
        return view

    # ------------------------------------------------------------------ sonarvyn
    def _build_sonar(self) -> SonarView:
        """Sonarvyns vattenfall: stationernas element ur kunskapen, bäring mot tid."""
        view = SonarView(self.clock_str(), self.now, self.start_clock,
                         self.boat.state.course)
        for st in self.stations:
            view.items.extend(st.sonar_items())
            view.noise += st.sonar_noise()
        return view

    # ------------------------------------------------------------------ systemtavla
    def _build_systems(self) -> SystemsView:
        """Systemtavlan: stationernas element ur egna instrument."""
        view = SystemsView(self.clock_str())
        for st in self.stations:
            view.items.extend(st.system_items())
        return view

    # ------------------------------------------------------------------ översikt
    def _build_overview(self) -> OverviewView:
        """Översikten: kontakttabellen och lägesraderna, ur stationernas kunskap."""
        view = OverviewView(self.clock_str())
        for st in self.stations:
            view.items.extend(st.overview_items())
        return view

    # ------------------------------------------------------------------ avdelningarna
    def _build_rooms(self) -> RoomsView:
        """Rummet kaptenen är i och skenen på båtremsan, ur stationernas instrument och kunskap."""
        captain_at = self.status().captain_at
        at = room_of(captain_at)
        return build_rooms(captain_at, [i for st in self.stations for i in st.room_items(at)])

    # ------------------------------------------------------------------ världskartan
    def world_map(self) -> WorldMapView | None:
        """Världskartan (V3): det staben sagt om världens läge och våra andra båtar. None utanför världen."""
        theatre = self.scenario.theatre if self.scenario is not None else None
        if self.world.epoch is None or theatre is None or theatre.adef is None:
            return None
        return world_map.build(self.knowledge.fleet, theatre.adef.key, self.scenario.boat_name,
                               first_day(self.scenario), self.start_clock, self.now)

    def telegrams(self) -> tuple[telegrammen.Telegram, ...]:
        """Telegrammen radion tagit emot och radiomannen sagt till om (`sim/telegrammen.py`)."""
        return telegrammen.received(self.knowledge.telegrams, {
            r.data.get("telegram") for r in self.queue.queued() if r.data.get("telegram_kind") != "outgoing"})     # våra egna har egna nummer

    def patrol_log(self) -> list[tuple[int, Report]]:
        """Loggens rader (`sim/patrullogg.py`), för en omladdad sida och för patrullens berättelse."""
        return list(self.logbook.log.read(self.knowledge.telegrams))

    # ------------------------------------------------------------------ status
    def status(self) -> StatusSnapshot:
        """Ögonblicksbilden: egen ubåt här, resten ur stationernas `status_fields()`."""
        own = self.boat
        s, sy = own.state, own.sys
        from .acoustics import cavitation_speed
        sug = self.active_suggestion()
        return StatusSnapshot(
            clock=(self.start_clock + self.now) % 86400, sim_time=self.now,
            days=(self.start_clock + self.now) // 86400,
            course=s.course, ordered_course=s.ordered_course,
            speed=s.speed, ordered_speed=s.ordered_speed,
            astern=s.astern, ordered_astern=s.ordered_astern,
            depth=s.depth, ordered_depth=s.ordered_depth,
            changing=frozenset(s.changing()), time_scale=self.time_scale,
            reactor=sy.reactor, propulsion=sy.propulsion, battery=sy.battery,
            hull=max(0.0, sy.hull), flooding=sy.flooding,
            test_depth=own.test_depth(), crush_depth=own.crush_depth(), max_speed=own.max_speed(),
            periscope_depth=s.depth <= PERISCOPE_DEPTH, surfaced=own.surfaced,
            masts_up=own.masts_up(self.now),
            radar_up=sy.radar_until > self.now, transmitting=sy.transmit_until > self.now,
            blowing=sy.blowing,
            # i ytläge hörs skruven ändå, och kavitationen är ingen varning (övningen: 10 kn i fjorden)
            cavitating=not own.surfaced and s.speed > cavitation_speed(s.depth, s.prop_astern),
            suggestion=(q := self.active_question()) or (sug[0] if sug else None), question=q is not None,
            over=self.over,
            fire=sy.fire, smoke=sy.smoke, ventilating=sy.ventilating, on_bottom=sy.on_bottom,
            bridge=sy.bridge,
            night=not self.world.env.is_day(self.now), hunted=self.knowledge.hunted(self.now),
            **{k: v for st in self.stations for k, v in st.status_fields().items()},
        )

