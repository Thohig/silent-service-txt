"""Basklass för besättningsstationer.

En station är ett system ombord med en ansvarig besättningsmedlem. Den
- registrerar sina order (COMMANDS),
- tar emot order via händelsebussen (on_order),
- uppdateras en gång per simsekund (update),
- rapporterar via say() med strukturerad data, aldrig färdig text,
- föreslår åtgärder via suggest(): en rapport med en färdig order som
  kaptenen kan godkänna med "ja",
- kan lämna förslag när kaptenen varit tyst länge (idle_proposals);
  vakthavande officer väljer det viktigaste.

Nya system (torpedrum, reaktor, radio, periskop …) läggs till som nya
stationer utan att Game behöver ändras.

Vägen till sanningen (designprincip 3): en station når `World` bara genom
- `own`: egen ubåt, dvs. egna instrument och reglage (gyro, logg, djupmätare, system),
  och `masts_free` (masterna kommer upp eller tar i isen),
- `area_nm` och `patrol_end`: kvadratens storlek och tidsgränsen, som står i ordern,
- `world`: bara i stationer med `REACHES_WORLD = True`, dvs. sensorer (sonar, periskop,
  brygga, radar, ekolod, isekolod, undervattenstelefon) och det som verkar i världen
  (torpeder, skenmål, sändningar). De skriver varför vid flaggan.
`tests/test_import_boundaries.py` underkänner `game.world` utanför denna fil och
`self.world` i stationer utan flaggan.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, ClassVar

from ..advice import ANY, ASKED, HOLD_S, Concern, Level, MastRisk, Step, Wait, mark
from ..crew import CrewMember, Role
from ..events import EventBus, OrderIssued
from ..orders import CommandSpec, Order
from ..reports import Quality

if TYPE_CHECKING:
    from ..game import Game
    from ..ownship import OwnShip
    from ..world import World

HIDE_FROM_M = 60        # råd ned undan radarn och flyget: så djupt eller djupare, och i världen under språngskiktet

# Obesvarade förslag glesas ut: får kaptenen samma förslag (nyckel) igen utan
# att ha sagt något sedan förra gången, fördubblas väntetiden för varje gång.
BACKOFF_BASE_S = 420
BACKOFF_MAX_S = 3600
ALARM_BACKOFF_MAX_S = 600   # larm som glesas ut (alarm_backoff): högst så här länge mellan upprepningarna
DROPPED_RETRY_S = 30        # ett förslag som släpptes i kön (ett annat gick före) prövas igen tidigast efter så här lång tid
LATER_EVERY_S = 10          # råden som väntar (`Station.later`) prövas så här ofta
NOTED_S = 300               # det stationen ser eller hör (`note`) gäller så länge, och är något nytt efter ett så långt uppehåll
CONFIRM_S = 60              # confirm_once: en upprepad order inom så här lång tid verkställs


@dataclass(frozen=True)
class Proposal:
    """Ett förslag en station kan ge när kaptenen varit tyst en längre stund.

    level är rådets nivå (`sim/advice.py`), priority ordningen inom nivån: 1 är viktigast. Avfyring
    får aldrig vara ett Proposal.
    """
    priority: int
    key: str
    type: str                      # frastyp
    order: str
    data: dict[str, Any] = field(default_factory=dict)
    quality: Quality | None = None
    cooldown: int = 1800
    level: Level = Level.LESSON
    needed: bool = False


class Station:
    role: ClassVar[Role]
    COMMANDS: ClassVar[list[CommandSpec]] = []
    HELP_GROUP: ClassVar[str] = "båten"       # var orderna står i `hjälp` (`orders.HELP_GROUPS`)
    REACHES_WORLD: ClassVar[bool] = False     # sensor eller vapen: får använda self.world
    # order som kräver masterna uppe: föreslås inte när kaptenen beordrat djupare än periskopdjup
    # (t.ex. ett "sänd rapport" som väntat bakom ett larm om att dyka, Game.held)
    MAST_ORDERS: ClassVar[tuple[type[Order], ...]] = ()
    # rådens ordning (`sim/advice.py`); klassens värden gäller också båtar ur äldre sparfiler
    waits: Wait | None = None                 # varför det senaste förslaget väntar, om det gör det
    _put_back: tuple[tuple[str, int], ...] = ()     # förslag som släpptes i kön: (nyckel, tidigast igen)
    _noted: tuple[tuple[str, int, int], ...] = ()   # faror stationen ser: (vad, sedan när, senast) (`note`)
    _later: tuple[tuple[str, int], ...] = ()        # råd som väntar: (metoden som prövar dem, till när)
    _replay_text: str | None = None           # kaptenens order som stationen kör om nu (frågan gäller den)

    def __init__(self, game: Game):
        self.game = game
        self._suggested: dict[str, int] = {}
        self._unanswered: dict[str, int] = {}

    # --- sparat (sim/state.py) ------------------------------------------------
    # stationens cachar, som inte sparas: namnet och värdet de börjar om med efter inläsningen
    SAVE_SKIP: ClassVar[dict[str, Any]] = {}
    confirm_type: str | None = None         # rapporten som senast frågade om kaptenens egen order (`_ask`)

    def save_state(self) -> dict[str, Any]:
        """Stationens tillstånd när spelet sparas: alla fält utom `SAVE_SKIP` (de egna uppdragen,
        förslagens spärrar, slumpströmmen, loggarna). En station vars tillstånd inte är fält, eller som
        vill spara något i en annan form, skriver över den och `load_state`; `Game` känner ingen station."""
        from ..state import fields
        return fields(self)

    def load_state(self, state: dict[str, Any]) -> None:
        """Tillbaka ur `save_state` (fälten är redan inlästa objekt; inget av dem skuggar en metod)."""
        from ..state import check_fields
        check_fields(type(self), state)
        self.__dict__.update(state)

    def _save_state(self) -> dict[str, Any]:
        return self.save_state()

    def _load_state(self, state: dict[str, Any]) -> None:
        self.load_state(state)

    # --- koppling -----------------------------------------------------------
    def attach(self, bus: EventBus) -> None:
        """Bara prenumerationer, alltid desamma: inläsningen kör om den mot en tom buss och lägger till det som en äldre
        sparfil saknar (`Game._recouple`)."""
        bus.subscribe(OrderIssued, self._on_order_issued)

    def _on_order_issued(self, e: OrderIssued) -> None:
        self.on_order(e.order)

    # --- livscykel ----------------------------------------------------------
    def on_order(self, order: Order) -> None:
        """Hantera order som tillhör stationen. Ignorera andra."""

    def update(self) -> None:
        """Anropas en gång per simsekund, efter att världen tickat."""

    def idle_proposals(self) -> list[Proposal]:
        """Förslag att ge om kaptenen varit tyst länge. Bara ur kunskap och eget läge."""
        return []

    def resolve(self, order: Order) -> Order:
        """Kaptenens order innan den prövas: stationen kan göra om en relativ order till en vanlig
        (navigatören: `babord 30` blir kursen). Standard: oförändrad."""
        return order

    def place(self, name: str) -> str | None:
        """Platsen kaptenen skrivit fritt (`kurs mot …`) som besättningen kallar den, eller None: stationen känner den inte
        (`Game.own_words`)."""
        return None

    def intercept(self, order: Order) -> bool:
        """Kaptenens order innan den verkställs: sant om stationen tar hand om den (och
        säger varför), så att den inte går vidare. T.ex. medan kaptenen är på väg."""
        return False

    def _ask(self, type: str) -> None:
        """Stationen frågar om kaptenens order (`Game.asked`) med rapporten `type`: den som verkställs, eller den
        stationen kör om senare (`_replay_text`)."""
        self.confirm_type = type
        self.game.asked(self._replay_text)

    def confirm_once(self, key: str, type: str, data: dict | None = None) -> bool:
        """För intercept: en order som bryter mot uppdraget eller saknar skäl. Första gången säger
        stationen varför och ordern stoppas (sant); upprepad inom CONFIRM_S verkställs. Ett förslag
        kaptenen sagt ja till, och vakten före överlämnandet, frågas aldrig."""
        if self.game.accepting or self.game.warmup_running:
            return False
        asked = getattr(self, "_confirm_asked", None)
        if asked is None:
            asked = self._confirm_asked = {}
        t = asked.pop(key, None)
        if t is not None and self.now - t <= CONFIRM_S:
            return False
        asked[key] = self.now
        self._ask(type)                         # ja upprepar ordern
        self.say(type, data or {}, alarm=True)
        return True

    def would_ask(self, key: str) -> bool:
        """Skulle `confirm_once` stoppa ordern nu? Frågar inget och minns inget."""
        if self.game.accepting or self.game.warmup_running:
            return False
        t = (getattr(self, "_confirm_asked", None) or {}).get(key)
        return t is None or self.now - t > CONFIRM_S

    def concerns(self) -> list[Concern]:
        """Det som gäller nu och som andras råd får vänta på, eller som är skäl att ändra ett råd
        (`sim/advice.py`): jakten, radarn, torpeden, läckan. Ur stationens kunskap och eget läge."""
        return [Concern(Level.ESCAPE, why, since) for why, since, last in self._noted if self.now - last <= NOTED_S]

    def precaution(self) -> Level:
        """Nivån för ett försiktigt råd: ett fartyg i plottet som inte har oss (skiktet, botten, smygmotorn). I en lugn patrull är det
        att undkomma. Pågår ett steg i uppdraget (`stations/steps.py`) och ingen verklig fara är det att veta mer: uppdraget går före."""
        return Level.LEARN if self.game.step() is not None and self.game.danger_now() is None else Level.ESCAPE

    def mission_step(self) -> Step | None:
        """Steget i uppdraget som väntar, också medan de jagar oss: det starpom lämnar för faran och tar upp igen."""
        return None

    def threat_close(self, deep: bool = False) -> bool:
        """Vet stationen att ett fartyg är så nära att det är en fara i sig, fast det inte har oss? deep: för den som håller sig på djupet."""
        return False

    def mast_risks(self) -> list[MastRisk]:
        """De senaste tecknen, som stationen vet dem, på att fienden kan se eller höra oss vid ytan här: vägen upp till
        masterna får vänta tills det varit tyst (`sim/advice.py`, regel e)."""
        return []

    def note(self, why: str) -> None:
        """Stationen ser en fara nu ("air" flygplan, "close" ett fartyg nära): ett skäl att ändra ett råd."""
        since = next((s for w, s, last in self._noted if w == why and self.now - last <= NOTED_S), self.now)
        self._noted = (*(x for x in self._noted if x[0] != why and self.now - x[2] <= NOTED_S), (why, since, self.now))
        self.game.invalidate_views()

    def on_suggestion(self, report) -> bool:
        """Ett förslag har levererats. Sant om stationen beslutat i frågan (starpom
        med befälet); förslaget väntar då inte längre på kaptenen."""
        return False

    def keeps_time_scale(self, report) -> bool:
        """Ett larm har levererats under tidskomprimering: sant om stationen tar hand om det
        och tiden inte ska sänkas av sig själv (starpom med befälet, för det som bara tänder
        lampan)."""
        return False

    def status_fields(self) -> dict:
        """Fält till StatusSnapshot ur stationens eget läge och kunskap (aldrig ur World).
        Game känner inga enskilda stationer: det stationen visar i statusraden lämnas här."""
        return {}

    def order_in_force(self, order: Order) -> bool | None:
        """Gäller en bestående order (STANDING) fortfarande, så som stationen ser det? None: inte
        stationens order. Game frågar innan ett förslag om samma order släpps som redundant: en
        uppgift (vaken, botten, styrningen) kan ha ändrat läget utan att kaptenen sagt något."""
        return None

    def vetoes(self, order: str) -> bool:
        """Får inte ett förslag med denna order ges (t.ex. dykning där ordern förbjuder det)?
        Grunden: en mastorder (MAST_ORDERS) när det beordrade djupet är under periskopdjup."""
        from ..ownship import PERISCOPE_DEPTH
        return bool(self.MAST_ORDERS) and self.own.state.ordered_depth > PERISCOPE_DEPTH and \
            isinstance(self.game.registry.parse(order), self.MAST_ORDERS)

    def dive_depth(self, want: int) -> int | None:
        """Djupet att föreslå när vi ska ned: want, men aldrig djupare än navigatören går med på här
        (kortet framåt, en färsk lodning). None om det inte går att komma under periskopdjup."""
        from ..ownship import PERISCOPE_DEPTH
        from .navigation import NavigationStation
        try:
            limit = self.game.station(NavigationStation).depth_limit()
        except KeyError:
            limit = None
        depth = int(want if limit is None else min(want, limit))
        depth = min(depth, self.hull_depth())
        return depth if depth > PERISCOPE_DEPTH else None

    def down_depth(self, want: int) -> int | None:
        """Som `dive_depth`, för ett förslag att gå ned undan något: None också när vi redan är på väg ned djupare än så
        (kaptenen har sagt 120 meter, och "djup 60" hade stannat båten i skiktet). I världen under språngskiktet (`hiding_depth`)."""
        depth, st = self.hiding_depth(want), self.own.state
        return None if depth is not None and st.depth < st.ordered_depth and depth < st.ordered_depth else depth

    def hiding_depth(self, want: int) -> int | None:
        """Som `dive_depth`, men i världens hav så djupt att vi också är under språngskiktet som sonar mätt det: på natten ligger det
        djupare än 60 meter, och där hörs vi. Grundare än `HIDE_FROM_M` har rådet ett eget skäl till djupet (inspelningen), och går det inte
        att komma under skiktet här gäller `want`."""
        if self.in_world and want >= HIDE_FROM_M:
            from .layer import below
            from .sonar_room import SonarRoom
            try:
                layer = self.game.station(SonarRoom).layer_reach()
            except KeyError:
                layer = None
            if layer is not None and (depth := self.dive_depth(below(layer, want))) is not None and depth > layer:
                return depth
        return self.dive_depth(want)

    def hull_depth(self) -> int:
        """Djupaste besättningen föreslår med skrovet som det är: provdjupet (sänkt av skadorna) − 20 m."""
        return int((self.own.test_depth() - 20) // 10 * 10)

    def chart_items(self) -> list:
        """Sjökortselement (sim.chart) ur stationens kunskap. Aldrig ur World."""
        return []

    def profile_items(self) -> list:
        """Djupprofilens element (sim.profile) ur stationens kunskap. Aldrig ur World."""
        return []

    def sonar_items(self) -> list:
        """Sonarvyns element (sim.sonar_view) ur stationens kunskap. Aldrig ur World."""
        return []

    def sonar_noise(self) -> tuple:
        """Bruset i vattenfallet (`SonarView.noise`), ur sonarrummets egen logg."""
        return ()

    def system_items(self) -> list:
        """Systemtavlans element (sim.systems) ur stationens egna instrument."""
        return []

    def heard_as(self, vessel_id: str) -> str | None:
        """Beteckningen stationen gett ljudkällan, eller None (sonar). Bara för facit (`sim/facit.py`, `Game._note_beliefs`)."""
        return None

    def overview_items(self) -> list:
        """Översiktens element (sim.overview) ur stationens kunskap och egna instrument."""
        return []

    def room_items(self, at: str) -> list:
        """Det som märks av stationen i rummet `at` där kaptenen är, och skenen på båtremsan (sim.rooms), ur egna
        instrument och kunskap. Aldrig ur sanningen om andra fartyg."""
        return []

    def propose(self, p: Proposal) -> bool:
        return self.suggest(p.key, p.type, p.data, order=p.order, cooldown=p.cooldown,
                            quality=p.quality, level=p.level, needed=p.needed)

    # --- vägen till sanningen ---------------------------------------------------
    @property
    def own(self) -> OwnShip:
        """Egen ubåt: egna instrument och reglage."""
        return self.game.boat

    @property
    def masts_free(self) -> bool:
        """Kan masterna komma upp (ingen is ovanför)? Hydrauliken känner det själv."""
        from ..ice import masts_clear
        return masts_clear(self.game.world, self.own)

    @property
    def area_nm(self) -> float:
        """Operationsområdets storlek (står i ordern)."""
        return self.game.world.size_nm

    @property
    def patrol_end(self) -> int | None:
        """Tidsgränsen i simtid (står i ordern): båtens, räknat från dess inträde i ett område (`World.boat_patrol_end`).
        Kriget flyttar havets slut: den gränsen gäller ombord först när båten hört att det är krig (UT7)."""
        world = self.game.world
        unheard = world.epoch is not None and world.epoch.at_war and not self.game.knowledge.at_war()[0]
        return world.boat_patrol_end(self.own.id, world.epoch.end_before_war() if unheard else None)

    @property
    def in_world(self) -> bool:
        """Är vi i ett av världens hav på servern (`World.epoch`), inte i ett scenario? Det säger ordern."""
        return self.game.world.epoch is not None

    @property
    def on_world_patrol(self) -> bool:
        """Ordern är världspatrullens (staben väntar lägesrapporter vid sambandstiderna), inte ett scenarios."""
        return bool(getattr(self.game.scenario, "report_windows", ()))

    @property
    def world(self) -> World:
        """Världen, för stationens sensorer och vapen. Bara med REACHES_WORLD."""
        if not self.REACHES_WORLD:
            raise RuntimeError(f"{type(self).__name__} är ingen sensor och når inte världen")
        return self.game.world

    # --- hjälp --------------------------------------------------------------
    @property
    def member(self) -> CrewMember:
        return self.game.crew[self.role]

    @property
    def now(self) -> int:
        return self.game.now

    def suggest(self, key: str, type: str, data: dict[str, Any] | None = None, *,
                order: str | None = None, cooldown: int = 600,
                quality: Quality | None = None, alarm: bool = False,
                alarm_backoff: bool = False, level: Level = Level.LESSON, follows: str | tuple[str, ...] = "",
                deadline: int | None = None, needed: bool = False, about: str = "") -> bool:
        """Föreslå en åtgärd. order är texten som utförs om kaptenen svarar ja.

        Samma förslag (key) upprepas inte inom cooldown sekunder. Ett förslag
        om något kaptenen redan har beordrat ges inte alls (se
        Game.suggestion_redundant) och förbrukar då ingen cooldown.

        Har kaptenen inte sagt något sedan förslaget senast gavs glesas det ut:
        väntetiden fördubblas för varje obesvarad upprepning (larm undantagna). Med alarm_backoff
        glesas också ett larm ut, från dess egen cooldown och högst till ALARM_BACKOFF_MAX_S
        (vakthavandes "djup 60" för radarn kom en gång i minuten medan kaptenen teg).

        level är rådets nivå (`sim/advice.py`): ett lägre väntar medan en fara pågår, och ett råd
        kaptenen följt vänds inte inom tio minuter utan skäl. Falskt också då, och ingen cooldown
        förbrukas: `self.waits` säger varför. follows: typen (och kontakten) rådet är nästa steg
        efter, en eller flera, `ANY` när det alltid ska fram. deadline: när fristen stänger (sambandstiden).
        needed: uppdraget eller båten kräver det (rapporten i ordern, fixen före farligt vatten): väntar inte på att
        området tystnat, men säger risken. about: fartyget staben vill ha rapporten om; då väntar vägen upp bara
        en kort stund (`advice.masts_hold`).
        Har kaptenen sagt nej till samma råd med samma order väntar det en halvtimme (nivå 3–5, inte en frist eller en plan).
        """
        self.waits = None
        if order and self.game.suggestion_redundant(order, self.now):
            return False
        if order and any(st.vetoes(order) for st in self.game.stations):
            return False
        if order and deadline is None and follows not in (ANY, ASKED) and \
                self.game.declined_wait(mark(type, data or {}), order, level):
            return False
        last = self._suggested.get(key)
        if last is not None and level == Level.MISSION and last < self.game.resumed_t:
            last = None             # faran är över, och starpom tar upp uppdraget igen: genast, inte när spärren gått ut
        n = 0
        if last is not None and (not alarm or alarm_backoff) and self.game.last_command_t <= last:
            n = self._unanswered.get(key, 0) + 1
        if n == 0:
            wait = cooldown
        elif alarm:
            wait = min(cooldown * 2 ** n, max(cooldown, ALARM_BACKOFF_MAX_S))
        else:
            wait = min(max(cooldown, BACKOFF_BASE_S) * 2 ** n, BACKOFF_MAX_S)
        if last is not None and self.now - last < wait or \
                any(k == key and self.now < t for k, t in self._put_back):
            return False
        if order and (w := self.game.advice_wait(order, level, follows, deadline, needed, about, mark(type, data or {}))) is not None:
            self.waits = w
            return False
        before = [last, self._unanswered.get(key)]
        self._suggested[key] = self.now
        self._unanswered[key] = n
        d = dict(data or {})
        if order:
            d["order"] = order
            d["made_t"] = self.now
            d["advice"] = {"by": self.__class__.__name__, "key": key, "level": int(level), "follows": follows,
                           "deadline": deadline, "needed": needed, "about": about, "before": before}
        self.say(type, d, kind="suggest", quality=quality, alarm=alarm)
        return True

    def put_back(self, advice: dict[str, Any]) -> None:
        """Förslaget nådde aldrig kaptenen (ett annat gick före): dess cooldown räknas inte."""
        key, (t, n) = advice["key"], advice["before"]
        for book, old in ((self._suggested, t), (self._unanswered, n)):
            if old is None:
                book.pop(key, None)
            else:
                book[key] = old
        self._put_back = (*((k, x) for k, x in self._put_back if k != key and x > self.now),
                          (key, self.now + DROPPED_RETRY_S))

    def later(self, method: str, for_s: int = HOLD_S) -> None:
        """Rådet fick inte ges nu och kommer inte av sig självt igen: pröva `method` (namnet, så att det kan
        sparas) var LATER_EVERY_S, tills den ger sant (givet, eller inte längre aktuellt) eller tiden gått."""
        self._later = (*(x for x in self._later if x[0] != method), (method, self.now + for_s))

    def try_later(self) -> None:
        """Råden som väntar (`later`); `Game` anropar efter `update`."""
        if self._later and self.now % LATER_EVERY_S == 0:
            waiting = self._later
            self._later = ()
            left = tuple(x for x in waiting if self.now <= x[1] and not getattr(self, x[0])())
            self._later = (*left, *(x for x in self._later if x[0] not in [y[0] for y in left]))

    def say(self, type: str, data: dict[str, Any] | None = None, *, kind: str = "info",
            quality: Quality | None = None, alarm: bool = False, extra_delay: int = 0) -> None:
        self.game.say(self.role, type, data or {}, kind=kind, quality=quality,
                      alarm=alarm, extra_delay=extra_delay)
