"""Navigation: kurs, fart, djup, bestick (dödräkning med drift), fix och ekolod.

Under is lodar det uppåtriktade isekolodet isen var femte sekund
(IceSounded, med beräknad position). Navigatören läser iskartan i
kunskapen, varnar för kölar och tjock is, och kan på order ("vak") styra
ubåten tillbaka till en loggad öppning och stoppa under den."""
from __future__ import annotations

import math
import re

from ...advice import DRIVEN_S, HOLD_S, MASTS_M, WAY_OFF_DEG, Level, settings
from ... import acoustics
from ...chart import LAYER_CONTOUR, LAYER_ICE, LAYER_OWN, LAYER_TRACK, Mark, Note, Ray, Ring, Track
from ...crew import Role
from ...events import Boarded, OrderIssued, OwnSoundMade, PositionReported, Relocated
from ...fmt import clock, fmt_course, kn, nm
from ...geo import angle_diff, bearing_to, distance, norm360, velocity
from ...ice import SAIL_TOP_M
from ...icemap import Opening
from ...moteskurs import AREA, AWAY
from ...lagesomrade import chart_items as situation_items
from ...orders import NUM, CommandSpec, Order, Unknown, num
from ...overfart import TASK
from ...ownship import ANTENNA_DEPTH, CRUSH_DEPTH, PERISCOPE_DEPTH
from ...reports import Quality
from ...profile import BottomSounding, ChartBottom, DepthTrace, IceSounding
from ...profile import Level as DepthLine
from ...sonar_view import KEEP_S as SONAR_KEEP_S
from ...sonar_view import OwnHeading, own_turns
from ...systems import DANGER, INFO, OK, WARN, Gauge
from ..base import Proposal, Station
from ..engineering import EmergencyBlow, EngineeringStation, SetPropulsion
from .bottom import BottomMixin, light_items, wreck_items
from .current import CurrentMixin, CurrentReport
from .common import (
    AWAY_ROOM_H,
    SAFE_ICE_DEPTH,
    DOWN_ORDER_HOLD_S,
    ASTERN_LOUD_KN,
    ASTERN_SLOW_KN,
    ATTACK_STEP_S,
    BRIDGE_FIX_EVERY_S,
    DEPTH_LOG_INTERVAL_S,
    DIVE_ORDER,
    DR_GROWTH_NM_PER_H,
    RELOCATE_KN,
    DR_LABEL_S,
    DR_TICK_S,
    DR_TRACK_INTERVAL_S,
    FIX_VAK_MAX_M,
    ICE_FIX_SIGMA_NM,
    CROSSING_FIX_SIGMA_NM,
    IDLE_FIX_SIGMA_NM,
    OWN_VECTOR_S,
    PERISCOPE_FIX_SIGMA,
    PROFILE_KEEP_S,
    SEARCH_LEG_S,
    SHOAL_CHECK_S,
    SHOAL_MARGIN_M,
    TIDE_TABLE_ERR,
    AttackApproach,
    BottomFix,
    EchoSounder,
    FollowContact,
    FollowFairway,
    GoToOpening,
    GoToStation,
    GoToWait,
    IceReport,
    ReportPosition,
    SearchLead,
    SetCourse,
    TurnBy,
    SetDepth,
    SetSpeed,
    SettleOnBottom,
    StarFix,
    SteerTo,
    TakeFix,
    WAIT_ARRIVED_NM,
    WAIT_NAME,
)
from .exit_route import ExitMixin
from .fixes import FixMixin
from .ice import STILL_KN, IceMixin
from .ice_task import LEAD_DEEP_M, LEAD_SLOW_KN, LeadMixin
from .steering import SteeringMixin
from .staff_tasks import StaffTaskMixin
from .tasks import Attack, Fairway, Follow, Lead, NavTask, Steering, Wait
from .tasks import Station as StationSteer


def _course(m: re.Match) -> Order:
    c = num(m[1])
    if not 0 <= c < 360:
        return Unknown("", "kursen måste vara 000–359")
    return SetCourse(int(round(c)) % 360)


def _turn(m: re.Match) -> Order:
    d = num(m[2])
    if not 0 < d <= 180:
        return Unknown("", "giren kan vara 1–180 grader")
    return TurnBy(int(round(d)) * (-1 if m[1] in ("babord", "bb") else 1))


def _negative(m: re.Match) -> Order:
    """Ett minustecken framför talet: säg vad som gäller i stället för bara "Kapten?"."""
    what = m[1]
    if what in ("kurs", "k", "styr"):
        return Unknown("", "kursen måste vara 000–359")
    if what in ("djup", "d"):
        return Unknown("", "djupet räknas nedåt från ytan, 0 är ytläge")
    return Unknown("", "farten kan inte vara negativ, för fart akterut: back 3")



STEERS = (SetCourse, SteerTo, GoToWait, FollowFairway, FollowContact, AttackApproach, GoToStation, GoToOpening, SearchLead)
TASK_PLACE_TASKS = frozenset({"anfall", "rapport", "foto"})   # uppgifter med en plats att gå till
TASK_NEAR_NM = 3.0          # så nära uppgiftens plats slutar navigatören föreslå kursen dit
TASK_NEAR = {"fyrar": 1.5, "foto": 2.0, "bevakning": 2.5}      # … utom dem: där ska vi hålla oss kvar
TASK_MOVES_S = 1800         # ett mål som går: starpom tas tillbaka mot det så här ofta, när vi går ifrån det
TASK_OFF_DEG = 30.0         # och föreslår den igen när vi gått så här långt ifrån den
TASK_SUGGEST_S = 900
TASK_AGAIN_S = 1800         # kursen mot en ny uppgift som fick vänta prövas så länge
GUESS_ASKED_S = 300         # frågan om en order ingen förstod kan stå så länge (ett förslags liv, `game.SUGGESTION_TTL`)
TASK_TRANSIT_NM = 6.0       # så långt bort föreslår navigatören marschfart dit
TASK_TRANSIT_KN = 8
SURFACE_THREAT_NM = 6.0     # ytläge med en fiende så nära i plottet: navigatören frågar en gång
PENDING_ORDER = ("course", "speed", "depth")   # ordningen för "klar" när flera order blir klara i samma sekund


class NavigationStation(CurrentMixin, BottomMixin, FixMixin, IceMixin, SteeringMixin, ExitMixin, StaffTaskMixin, LeadMixin,
                        Station):
    REACHES_WORLD = True        # ekolodet, isekolodet och dagsljuset för landmärken
    role = Role.NAVIGATOR
    _attack_own: bool = False       # anfallet är kaptenens egen order (`_attack_level`); klassvärden för äldre sparfiler
    _must_t: tuple[int, bool] | None = None     # farligt vatten inom räckhåll? (`fix_must`)
    _must_up_t: int = -10**9                    # … och när vi kom upp på periskopdjup för den
    _must_fix_t: int | None = None              # när fixen som inte får vänta föreslogs (`fix_first`)
    captains_course: tuple[int, float, float] | None = None     # kaptenen gav kursen själv: när och var enligt besticket (None: besättningen)
    _meet: tuple[str, float, str] | None = None     # möteskursen vi håller: målet, farten den räknades i och `Meet.kind`
    _meet_due: bool = False                         # … och kaptenen har just ändrat farten (`_meet_again`)
    _task_name: str = ""            # uppgiftens plats, medan rådet om kursen dit får vänta (`_task_course_again`)
    _task_order: tuple[str, int] | None = None      # platsen staben senast gav med en uppgift, och ordern den kom med (`_task_over`)
    _unknown_t: int = -10**9        # kaptenen gav senast en order ingen förstod: frågan "Menade ni …?" är hans egen (`_task_course_vetoed`)
    SAVE_SKIP = {"_contour_items": None}    # sjökortets djupkurvor: ritas igen ur kortet (Clyde-in ~5 MB)
    HELP_GROUP = "styrning"
    COMMANDS = [
        CommandSpec(rf"(?:kurs|k|styr)\s+{NUM}", _course, "kurs 090"),
        CommandSpec(rf"(?:gira\s+)?(babord|bb|styrbord|sb)\s+{NUM}(?:\s*(?:grader|°))?", _turn,
                    "babord 30 / styrbord 30 (gir från beordrad kurs)"),
        CommandSpec(rf"(?:fart|f)\s+{NUM}(?:\s*(?:knop|kn))?", lambda m: SetSpeed(num(m[1])), "fart 5"),
        CommandSpec(r"stopp|stoppa|stopp i maskin", lambda m: SetSpeed(0.0), "stopp"),
        CommandSpec(rf"back(?: i maskin)?\s+{NUM}(?:\s*(?:knop|kn))?",
                    lambda m: SetSpeed(num(m[1]), astern=True), "back 3"),
        CommandSpec(r"(?:back|back i maskin|sakta back)",
                    lambda m: SetSpeed(0.0, astern=True, level="sakta")),
        CommandSpec(r"halv back", lambda m: SetSpeed(0.0, astern=True, level="halv")),
        CommandSpec(r"full back", lambda m: SetSpeed(0.0, astern=True, level="full")),
        CommandSpec(r"(kurs|k|styr|fart|f|back|djup|d)\s*-\s*\d[\d,.]*.*", _negative),
        CommandSpec(rf"(?:djup|d)\s+{NUM}(?:\s*(?:m|meter))?",
                    lambda m: SetDepth(int(round(num(m[1])))), "djup 100"),
        CommandSpec(r"periskopdjup|pd", lambda m: SetDepth(int(PERISCOPE_DEPTH - 1)), "periskopdjup"),
        CommandSpec(r"antenndjup", lambda m: SetDepth(int(ANTENNA_DEPTH - 2)), "antenndjup"),
        CommandSpec(r"ytläge|ytlage|upp till ytan|till ytan", lambda m: SetDepth(0), "ytläge"),
        CommandSpec(r"fix|ta fix", lambda m: TakeFix(),
                    "fix (navigatören väljer: periskop, landmärken eller botten)"),
        CommandSpec(r"stjärnfix|stjarnfix|ta stjärnfix|astrofix|sextant", lambda m: StarFix()),
        CommandSpec(r"position|var är vi\??|pos", lambda m: ReportPosition(), "position"),
        CommandSpec(r"ström|strom|strömmen|strommen", lambda m: CurrentReport(), "ström"),
        CommandSpec(r"ekolod|loda", lambda m: EchoSounder(), "ekolod"),
        CommandSpec(r"isekolod|isläge|islage", lambda m: IceReport(), "isekolod"),
        CommandSpec(r"vak|gå till vaken|ga till vaken|öppning|oppning|till öppningen",
                    lambda m: GoToOpening(), "vak"),
        CommandSpec(r"(?:gå till |ga till |till )?(?:(?:vak(?:en)?|öppning|oppning) |ö ?)(\d+)",      # Ö2 på kortet; "opening 2", "O2": sim/en/order.py
                    lambda m: GoToOpening(int(m[1]))),
        CommandSpec(r"(?:gå till |ga till |kurs mot |mot )?(?:drivstationen|stationen|nord-?7)",
                    lambda m: GoToStation(), "drivstationen"),
        CommandSpec(r"(?:sök|sok|leta|leta efter) (?:en )?(?:råk|rak)(?:en)?", lambda m: SearchLead()),    # inte i handboken: den står i klientens ord.json, och navigatören föreslår ordern
        CommandSpec(r"anfall (?:mot )?(s-?\d+)|anfallsläge (s-?\d+)|anfallslage (s-?\d+)",
                    lambda m: AttackApproach(m.group(1) or m.group(2) or m.group(3)),
                    "anfall S-1"),
        CommandSpec(r"(?:gå till |ga till |till )?(?:väntläget|vantlaget|väntläge|vantlage)",
                    lambda m: GoToWait(), "väntläget"),
        CommandSpec(r"(?:följ |folj |gå |ga |styr |ut )?(?:i |genom )?(?:farleden|fjorden)|lotsa",
                    lambda m: FollowFairway(), "farleden"),
        CommandSpec(r"följ (s-?\d+)|folj (s-?\d+)",
                    lambda m: FollowContact(m.group(1) or m.group(2)), "följ S-1"),
        CommandSpec(r"(?:kurs|styr|gå|ga) mot (.+)", lambda m: SteerTo(m.group(1)), "kurs mot <plats>"),
        CommandSpec(r"bottenfix|fix mot botten|djupfix|lodfix", lambda m: BottomFix()),
        CommandSpec(r"(?:lägg oss på |lagg oss pa |lägg på |lagg pa |sätt oss på |satt oss pa |"
                    r"gå ned på |ga ned pa )?botten", lambda m: SettleOnBottom(), "botten"),
    ]

    def attach(self, bus) -> None:
        super().attach(bus)
        bus.subscribe(PositionReported, self._on_task_position)
        bus.subscribe(Relocated, self._on_relocated)
        bus.subscribe(Boarded, self._on_boarded)

    def _on_order_issued(self, e: OrderIssued) -> None:
        if isinstance(e.order, Unknown) and not e.order.reason:
            self._unknown_t = e.t       # bara tiden: orden är kaptenens och sparas inte här, och gissningen görs en gång, av `Game`
        super()._on_order_issued(e)

    def _on_boarded(self, e: Boarded) -> None:
        """Båten går in i området nu (M5.4): staben gav oss läget vid inträdet, besticket räknas därifrån."""
        sc = getattr(self.game, "scenario", None)
        self.fix_sigma = sc.start_fix_sigma if sc is not None and sc.start_fix_sigma is not None \
            else PERISCOPE_FIX_SIGMA
        self.last_fix_t = e.t
        self._tide_fix_t, self._tide_sigma = e.t, 0.0
        self.dr_track = [[(self.est_x, self.est_y)]]    # platsen kan ha valts om vid inträdet (7.9): inget spår dit

    def _on_relocated(self, e: Relocated) -> None:
        """Starpom förde båten undan medan kaptenen var borta (`Sea.wake`): besticket följer med som om vi gått dit
        i `RELOCATE_KN`, och osäkerheten växer som för den gången (nytt spår på kortet från den nya platsen)."""
        moved = math.hypot(e.dx, e.dy)
        self.dr_track[-1].append((self.est_x, self.est_y))
        self.est_x += e.dx
        self.est_y += e.dy
        self.dr_track.append([(self.est_x, self.est_y)])
        self.fix_sigma += DR_GROWTH_NM_PER_H * moved / RELOCATE_KN
        if e.lifted:                                    # vi låg på botten, och nu utan fart: navigatören ber om den
            self._lifted_t = e.t

    def _on_task_position(self, e: PositionReported) -> None:
        """Staben ger en ny uppgift med en position (krigspatrullen): föreslå kurs dit."""
        # inte mot jagarna vi ska undan, och mot fraktfartyget räknar vakthavande förhållet (9.3, `freighter.py`)
        if e.task:
            self._task_order = (e.name, self.game.knowledge.order_tasks_t)
        if e.task and "inspelning" in self.game.knowledge.order_tasks:
            self._record_watch(new=True)            # väntläget vid dess väg, inte platsen den passerar (9.4)
        elif e.task and "råken" in self.game.knowledge.order_tasks:
            self._lead_advice(new=True)             # dit under isen, och leta en råk (9.5)
        elif e.task and not self.game.knowledge.order_tasks & {"jagad", "frakt", "första"}:
            self._suggest_task_course(e.name, cooldown=0)
            if self.waits is not None or self.game.knowledge.hunted(self.now):
                self._task_name = e.name
                self.later("_task_course_again", TASK_AGAIN_S)

    def _task_course_again(self) -> bool:
        """Kursen mot stabens nya uppgift fick vänta (jakten, fixen, eller ett råd vi nyss följt)."""
        if self.game.knowledge.hunted(self.now) or self.fix_first() or self.ice_fix_first() or self._radio_stays():
            return False
        if self._task_name not in self.game.knowledge.waypoints or self.steer is not None or self._task_over(self._task_name):
            return True
        self._suggest_task_course(self._task_name, cooldown=0)
        return self.waits is None

    def _task_over(self, name: str) -> bool:
        """Har ordern bytts sedan staben gav platsen med en uppgift? Då är den uppgiften löst, bruten eller ersatt av en utan plats (platsen
        står kvar på kortet), och ingen föreslår vägen dit. En ny uppgift med plats kommer med sin egen order (`_on_task_position`)."""
        return self._task_order is not None and self._task_order[0] == name and \
            self.game.knowledge.order_tasks_t != self._task_order[1]

    def _task_course_vetoed(self, order: str) -> bool:
        """Kursrådet mot uppgiftens plats som gjordes medan uppgiften stod och väntade bakom ett annat råd när den blev löst.
        Inte frågan "Menade ni kurs mot …?" om det kaptenen själv skrev: han får styra dit, och frågan är hans egen order. Den är bara kursen
        (rådet har ofta fart med), och kommer efter en order ingen förstod."""
        if self._task_order is None or order.strip() == f"kurs mot {self._task_order[0]}" and self.now - self._unknown_t <= GUESS_ASKED_S:
            return False
        return order.split(",")[0].strip() == f"kurs mot {self._task_order[0]}" and \
            self._task_over(self._task_order[0])

    def _task_watch(self) -> None:
        """På väg mot uppgiftens fasta plats (ankarplatsen): föreslå kursen igen om vi gått ifrån
        den (sökben, undanmanöver), tills vi är nära eller plottet har ett hot."""
        k = self.game.knowledge
        if k.task_place is None or not (k.order_tasks & TASK_PLACE_TASKS) or \
                self.steer is not None or self.vak is not None or self.game.danger_now(deep=self.ship.ordered_depth > MASTS_M) is not None or \
                k.order_tasks & {"råken", "första"}:
            return                  # (ett fartyg långt borta i plottet är ingen fara: förut gick vi då vidare bort från fyrarna; på djupet hindrar en radar inte vägen
            # tillbaka lika länge som den hindrar masterna: annars gick vi från ankarplatsen i en timme)
        if any(f.axis == "course" and f.level == Level.LEARN and self.now - f.t < HOLD_S for f in self.game.followed):
            return                  # plottets ben, lyssnandet eller fixen i råken: först det, sedan vägen igen
        wp = k.waypoints.get(k.task_place)
        moves = wp is not None and wp.motion is not None
        if wp is None or moves and not self._starpom_leaves_it():
            return                  # ett mål som rör sig (konvojen) kommer själv: inget tjat
        wx, wy = wp.at(self.now)
        near = next((nm for kind, nm in TASK_NEAR.items() if kind in k.order_tasks), TASK_NEAR_NM)
        if distance(self.est_x, self.est_y, wx, wy) < near:
            return
        c = self.course_to(k.task_place)        # samma kurs som ordern ger: mötet med ett mål som går
        if abs(angle_diff(c, self.ship.ordered_course)) > (WAY_OFF_DEG if moves else TASK_OFF_DEG):
            self._suggest_task_course(k.task_place, cooldown=TASK_MOVES_S if moves else TASK_SUGGEST_S)

    def _starpom_leaves_it(self) -> bool:
        """Har starpom befälet, och är uppgiften om målet som går ogjord? Undanmanövern tog oss bort från det, och han säger ja till vägen
        tillbaka. Kaptenen får ingen påminnelse: han vet vart han går."""
        from ..starpom import FirstOfficer
        return self.game.station(FirstOfficer).in_command and "frakt" not in self.game.knowledge.order_tasks and self._task_waits()

    def _task_waits(self) -> bool:
        from ..officer import OfficerStation
        return self.game.station(OfficerStation).task_waits() is not None

    def _suggest_task_course(self, name: str, cooldown: int) -> None:
        if self.game.knowledge.hunted(self.now) or self._task_over(name):
            return
        wp = self.game.knowledge.waypoints.get(name)
        if wp is None:
            return
        if self.fix_first() or self.ice_fix_first() or self.in_world and "fix" in self.tasks or self._radio_stays():
            # kursrådet trängde undan fixen, och båten låg kvar uppe utan den; eller radion väntar på sambandstiden i råken
            self._task_name = name
            self.later("_task_course_again", TASK_AGAIN_S)
            return
        wx, wy = wp.at(self.now)
        r = distance(self.est_x, self.est_y, wx, wy)
        if self.ice_first():
            # i isen: först ned under kölarna, sedan kursen och farten (ur råken i 8 knop tog vi i isen varje gång)
            if self.ship.ordered_depth >= SAFE_ICE_DEPTH:
                self._task_dive, self.waits = name, None        # redan på väg ned: "djup 60" hade stannat oss på väg till radions 100
            elif self.suggest(f"task_dive_{name}", "nav.suggest.task_dive",
                            {"name": name, "range": r, "course": bearing_to(self.est_x, self.est_y, wx, wy), "depth": SAFE_ICE_DEPTH},
                            order=f"djup {SAFE_ICE_DEPTH}", cooldown=cooldown, level=Level.MISSION, follows=("nav.", "radio.")):
                self._task_dive = name
            return
        order = f"kurs mot {name}"
        # en fast plats långt bort och inget hot i plottet: marschfart på turbinen (under
        # kavitationen på 60 m). Mot ett mål som rör sig (en konvoj) väntar vi hellre in det.
        # mot linjens jagare (9.3) går vi tyst: vi ska höra dem först
        transit = wp.motion is None and r > TASK_TRANSIT_NM and "linjen" not in self.game.knowledge.order_tasks and \
            self.ship.ordered_speed < TASK_TRANSIT_KN - 1 and not self.game.knowledge.threat_held()
        if transit:
            order += f", turbin, fart {TASK_TRANSIT_KN}"
        # stilla: en kurs utan fart lämnade båten liggande, ofta en halvtimme (9.5 under isen, Clyde i krig frö 91)
        still = not transit and self.ship.ordered_speed == 0 and not self.own.sys.moored
        if still:
            order += f", fart {STILL_KN}"
        b, moves = bearing_to(self.est_x, self.est_y, wx, wy), {}
        if self._moves(wp):
            kn = self._meet_speed()[0]
            way = self._way(wp, kn)
            if self.in_world and way.kind == AWAY and self._room_h(way.course, kn) < (AWAY_ROOM_H, AREA):
                self.waits = None       # det går ifrån oss, och kursen för oss ut ur havet: han hade bett oss vända strax efter
                return
            b, moves = way.course, {"bearing": b, "kn": kn, **self._way_data(way)}
        self.suggest(f"task_{name}", "nav.suggest.task",
                     {"name": name, "course": b, "range": r, "sigma": wp.sigma(self.now) + self.uncertainty(), **moves,
                      "speed": TASK_TRANSIT_KN if transit else None, **({"slow": STILL_KN} if still else {})},
                     order=order, cooldown=cooldown, level=Level.MISSION, follows="nav.suggest.task")

    def _freight_course_due(self) -> bool:
        from ..officer import OfficerStation
        return self.game.station(OfficerStation).freight_course_due(on_way=True)

    def _task_dive_watch(self) -> None:
        """Under kölarna på väg till uppgiften: nu kursen och farten."""
        k, name = self.game.knowledge, self._task_dive
        if name is None:
            return
        if k.task_place != name or k.hunted(self.now):
            self._task_dive = None
        elif self.ship.depth >= SAFE_ICE_DEPTH - 1:
            self._task_dive = None
            self._suggest_task_course(name, cooldown=0)

    def __init__(self, game):
        super().__init__(game)
        self._pending: set[str] = set()
        s = self.ship
        self.est_x, self.est_y = s.x, s.y
        # besticket på kortet: ett spår per fix, och fixarna (x, y, tid)
        self.dr_track: list[list[tuple[float, float]]] = [[(s.x, s.y)]]
        self.dr_ticks: list[tuple[int, float, float]] = []   # besticket var 10:e min på klockan
        self.fixes: list[tuple[float, float, int]] = []
        self.rng = rng = game.rng_for("navigation")
        skill = self.member.effective_skill()
        self.gyro_err = rng.gauss(0, 0.3)
        self.log_bias = rng.gauss(0, 0.01 + 0.02 * (1 - skill))
        self.last_fix_t = 0
        self.fix_sigma = PERISCOPE_FIX_SIGMA
        sc = getattr(game, "scenario", None)
        if sc is not None and sc.start_fix_sigma is not None:
            # besticket vid start: så osäkert, och felet verkligt (egen ström, rör inte de andra)
            r0 = game.rng_for("navigation:start")
            self.fix_sigma = sc.start_fix_sigma
            self.est_x += r0.gauss(0, sc.start_fix_sigma / 1.4)
            self.est_y += r0.gauss(0, sc.start_fix_sigma / 1.4)
            self.dr_track = [[(self.est_x, self.est_y)]]
        self._tide_fix_t, self._tide_sigma = 0, 0.0
        self._current_init()
        self.course_set_t = 0
        self.down_ordered_t = -10**9
        self.heading_for: tuple[str, float] | None = None   # "kurs mot X": platsen och kursen dit    # när kaptenen senast beordrade oss djupare än antenndjup
        self.tasks: dict[str, NavTask] = {}   # pågående fixar (tasks.py), per namn
        self._next_sound = 0
        self.vak: Opening | None = None
        self._vak_t = 0
        self._vak_stopping = False
        self._vak_here = False
        self._vak_phase = ""                # "measure": över råken sakta tills slutet syns; "back": till mitten
        self._hull_ice: tuple[int, float, float] | None = None   # isekolodet för och akter (t, m, m)
        self._vak_tries = 0                 # gånger vi lagt om mot mitten för att skrovet inte rymdes
        self._surfacing_through: int | None = None  # öppningen vi föreslog ytläge genom (nyis)
        self._narrow_at_station: set[int] = set()   # öppningar vid stationen för smala för ytläge
        self._narrow_station_t = -10**9           # senast vi sa att en öppning vid stationen var för smal
        self._prev_usable = False
        self._told_out = False                # har sagt att vi lämnat området
        self.exit_via: str | None = None      # vägen ut går först runt land
        self.steer: Steering | None = None    # styruppdraget (tasks.py): följ, anfall, väntläget …
        self._attack_arrived_t = -10**9       # senaste skjutläge (inget nytt anfallsförslag strax)
        self._attack_pass_t = -10**9          # ... och när målet då skulle vara tvärs
        self._attack_what: dict = {}
        self._fw_done = False                 # farleden är gången
        self._water = None                    # sjökortets vattenrutnät för vägsökning
        self._exit_cache: tuple[int, tuple | None, str | None] | None = None
        self._touching = False
        self._was_reversing = False           # maskinen slog mot farten förra sekunden
        self._settle_aim = 0.0
        self._bombed_on_bottom_t = -10**9   # skarpa laddningar nära medan vi låg på botten
        # djupprofilen: djupmätaren (t, djup) och ekolodets bottenlodningar
        self.depth_log: list[tuple[int, float]] = [(0, s.depth)]
        self.course_log: list[tuple[int, float]] = [(0, round(s.course, 1))]   # sonarvyn: gyrot
        self.bottom_soundings: list[BottomSounding] = []
        cd = self.chart_depth_at(s.x, s.y)
        self.chart_depth_log: list[tuple[int, float]] = [] if cd is None else [(0, round(cd))]
        self._contour_items: tuple | None = None


    @property
    def ship(self):
        return self.own.state

    # --- bestick ---------------------------------------------------------------
    def position_estimate(self) -> tuple[float, float]:
        return self.est_x, self.est_y

    def uncertainty(self) -> float:
        return self.fix_sigma + DR_GROWTH_NM_PER_H * self.dr_growth_factor() * \
            (self.now - self.last_fix_t) / 3600.0 \
            + (self._tide_sigma if self._tide_fix_t == self.last_fix_t else 0.0)

    # --- systemtavlan ------------------------------------------------------------
    def system_items(self) -> list:
        s, sys = self.ship, self.own.sys
        items: list = []
        g = lambda label, text, state=OK, level=None: \
            items.append(Gauge("NAVIGATION", label, text, state, level))
        txt = f"{s.depth:.0f} m"
        if abs(s.ordered_depth - s.depth) >= 1:
            txt += f" ▸ {s.ordered_depth:.0f} m"
        test = self.own.test_depth()
        g("Djup", txt, DANGER if s.depth > test else
          WARN if s.depth > test - 30 else OK, min(1.0, s.depth / CRUSH_DEPTH))
        txt = fmt_course(s.course)
        if abs(angle_diff(s.ordered_course, s.course)) >= 1:
            txt += f" ▸ {fmt_course(s.ordered_course)}"
        g("Kurs", txt, INFO)
        back = lambda astern, v: f"back {kn(v)} kn" if astern and v > 0 else f"{kn(v)} kn"
        txt = back(s.astern, s.speed)
        if abs(s.ordered_speed - s.speed) >= 0.1 or s.reversing:
            txt += f" ▸ {back(s.ordered_astern, s.ordered_speed)}"
        cav = not self.own.surfaced and s.speed > acoustics.cavitation_speed(s.depth, s.prop_astern) + 0.2
        g("Fart", txt + (", kaviterar" if cav else ""), WARN if cav else INFO)
        sigma = self.uncertainty()
        g("Bestick", f"± {nm(sigma)} nm, fix {clock(self.game.start_clock + self.last_fix_t)[:5]}",
          WARN if sigma >= 1.0 else OK)
        if (cur := self.current_gauge_text()) is not None:
            g("Ström", cur, INFO)
        bh = self.bottom_here()
        if sys.on_bottom:
            g("Botten", f"vi ligger på botten, {s.depth:.0f} m", INFO)
        elif bh is not None:
            depth, kind, sounded = bh
            under = depth - s.depth
            txt = f"{depth:.0f} m " + ("lodat" if sounded else "enligt kortet")
            if kind:
                txt += f", {kind}"
            g("Botten", txt, WARN if under < 60 else OK)
        else:
            g("Botten", "okänd", INFO)
        if self.under_ice():
            g("Is", "is ovanför" + (", på väg mot öppning" if self.vak is not None else ""), INFO)
        if self.own.masts_up(self.now):
            now = self.now
            up = [name for name, t in (("periskop", sys.periscope_until), ("radar", sys.radar_until),
                                       ("antenn", sys.transmit_until)) if t > now]
            g("Master", ", ".join(up) + " uppe", WARN)
        elif s.depth <= PERISCOPE_DEPTH:
            g("Master", "periskopdjup, nere", INFO)
        return items

    # --- sjökortet -------------------------------------------------------------
    def chart_items(self) -> list:
        s, now = self.ship, self.now
        sigma = self.uncertainty()
        items: list = [Note(f"besticket osäkert {nm(sigma)} nm, "
                            f"senaste fix {clock(self.game.start_clock + self.last_fix_t)[:5]}")]
        for seg in self.dr_track:
            pts = list(seg)
            if seg is self.dr_track[-1]:
                pts.append((self.est_x, self.est_y))
            items.append(Track(tuple(pts), "track"))
        items.extend(self._contours())
        fw = self.game.knowledge.fairway
        if len(fw) >= 2:
            items.append(Track(tuple(fw), "fairway", LAYER_CONTOUR + 0.05, "╌"))
        for b in reversed(self.bottom_soundings):      # nyaste först: dess etikett vinner
            if b.x is not None:
                items.append(Mark(b.x, b.y, "∙", "sounding", f"{b.depth:.0f}".replace(",", " "),
                                  layer=LAYER_ICE))
        for x, y, _ in self.fixes:
            items.append(Mark(x, y, "+", "fix"))
        for t, x, y in self.dr_ticks:            # tidsstreck: klockslaget varje halvtimme
            c = self.game.start_clock + t
            label = clock(c)[:5] if c % DR_LABEL_S == 0 else ""
            items.append(Mark(x, y, "◦", "track", label, layer=LAYER_TRACK + 0.2))
        # isen: lodningarna där vi beräknade att vi var
        for o in self.icemap.soundings:
            # i samma ruta vinner tunnast: öppet vatten är det vi letar efter
            sym, style, up = (("≈", "ice_open", 0.2) if o.open else
                              ("=", "ice_thin", 0.1) if o.usable else ("#", "ice_thick", 0.0))
            items.append(Mark(o.x, o.y, sym, style, layer=LAYER_ICE + up))
        for o in self.icemap.candidates(now):
            q = o.quality(now)
            cx, cy = o.center
            items.append(Mark(cx, cy, "Ö", "opening", f"Ö{o.no} {q.label}", quality=q))
        chart = self.game.knowledge.bathymetry
        if chart is not None:
            items.extend(wreck_items(chart))
        items.extend(light_items(self.game.knowledge.lights))
        for wp in self.game.knowledge.waypoints.values():
            ws = wp.sigma(now)
            wx, wy = wp.at(now)                 # ett rörligt mål: framräknat med meddelad kurs
            items.append(Ring(wx, wy, ws, "waypoint"))
            items.append(Mark(wx, wy, "⊕", "waypoint", f"{wp.name} ±{nm(ws)} nm"))
        items.extend(situation_items(self.game.knowledge.situations.values(), now, self.game.start_clock))
        items.append(Ring(self.est_x, self.est_y, sigma, "own"))
        if s.speed > 0.2:
            items.append(Ray(self.est_x, self.est_y, s.track, s.speed * OWN_VECTOR_S / 3600,
                             "own_vector"))
        items.append(Mark(self.est_x, self.est_y, "@", "own", layer=LAYER_OWN))
        return items

    # --- djupprofilen ------------------------------------------------------------
    def profile_items(self) -> list:
        items: list = [
            DepthLine(0.0, "yta", "surface", "≈"),
            DepthLine(PERISCOPE_DEPTH, "periskopdjup", "periscope", "┄"),
            DepthLine(self.own.test_depth(), "provdjup", "test", "╌"),
            DepthLine(self.own.crush_depth(), "krossdjup", "crush", "━"),
            DepthTrace(tuple(self.depth_log) + ((self.now, self.ship.depth),)),
        ]
        if self.chart_depth_log:
            items.append(ChartBottom(tuple(self.chart_depth_log)))
        items.extend(self.bottom_soundings)
        items.extend(IceSounding(o.t, o.thickness, o.draft, o.open, o.usable)
                     for o in self.icemap.soundings)
        return items

    # --- sonarvyn ----------------------------------------------------------------
    def sonar_items(self) -> list:
        """Vår kurs över tid (för relativ bäring) och våra girar, ur gyrot."""
        pts = tuple(self.course_log)
        if not pts or pts[-1][0] < self.now:          # kursen nu, om den inte just loggats
            pts += ((self.now, round(self.ship.course, 1)),)
        return [OwnHeading(pts), *own_turns(pts)]

    def _log_depth(self) -> None:
        if self.now % DEPTH_LOG_INTERVAL_S:
            return
        self.depth_log.append((self.now, round(self.ship.depth, 1)))
        self.course_log.append((self.now, round(self.ship.course, 1)))
        if self.course_log[0][0] < self.now - SONAR_KEEP_S:
            self.course_log = [p for p in self.course_log if p[0] >= self.now - SONAR_KEEP_S]
        cd = self.chart_depth_at(self.est_x, self.est_y)
        if cd is not None:
            self.chart_depth_log.append((self.now, round(cd)))
        cutoff = self.now - PROFILE_KEEP_S
        if self.depth_log[0][0] < cutoff:
            self.depth_log = [p for p in self.depth_log if p[0] >= cutoff]
            self.chart_depth_log = [p for p in self.chart_depth_log if p[0] >= cutoff]
            self.bottom_soundings = [b for b in self.bottom_soundings if b.t >= cutoff]

    def _dead_reckon(self) -> None:
        s = self.ship
        vx, vy = velocity(s.track + self.gyro_err, s.speed * (1 + self.log_bias))
        if self._tide_fix_t != self.last_fix_t:
            self._tide_fix_t, self._tide_sigma = self.last_fix_t, 0.0
        tide = self.game.knowledge.tide_table
        if tide is not None and not self.own.sys.on_bottom:
            depth = self.chart_depth_at(self.est_x, self.est_y)
            if depth is not None:
                sp = tide.speed(self.now, depth)
                tx, ty = velocity(tide.flood_set, sp)
                vx, vy = vx + tx, vy + ty
                self._tide_sigma += TIDE_TABLE_ERR * abs(sp) / 3600.0
        if not self.own.sys.on_bottom:
            cx, cy = self.current_velocity()            # strömmen navigatören räknat ut
            vx, vy = vx + cx, vy + cy
        self.est_x += vx
        self.est_y += vy

    # --- order -------------------------------------------------------------------
    def intercept(self, order: Order) -> bool:
        """Dykning i fjorden och ytläge med en fiende nära: fråga en gång (`confirm_once`)."""
        self._ice_declined(order)
        if not isinstance(order, SetDepth) or order.depth > self.ship.max_depth:
            return False
        if order.depth > 0 and self._dive_forbidden_here():
            return self.confirm_once("fjord", "nav.fjord_dive")
        if order.depth == 0 and self.ship.depth > 1 and (near := self._threat_near()) is not None:
            return self.confirm_once("surface", "nav.surface_confirm", near)
        return False

    def _threat_near(self) -> dict | None:
        """En fientlig kontakt i plottet som ser oss i ytläge: lösning inom SURFACE_THREAT_NM, eller
        ett örlogsfartyg utan avstånd som vi hört nyss."""
        best = None
        for tr in self.game.knowledge.tracks.values():
            if not tr.threat:
                continue
            sol = tr.solution
            if sol is not None and sol.quality >= Quality.OSAKER:
                r = sol.range_nm
                # ett uppmätt avstånd går före ett örlogsfartyg utan avstånd (krig-kort frö 71, kaos:
                # jagaren utan lösning först, sedan en med lösning, och ytläge kraschade)
                if r <= SURFACE_THREAT_NM and (best is None or best["range"] is None or r < best["range"]):
                    best = {"designation": tr.designation, "range": r,
                            "classification": tr.classification}
            elif tr.warship and best is None:
                best = {"designation": tr.designation, "range": None,
                        "classification": tr.classification}
        return best

    def order_in_force(self, order: Order) -> bool | None:
        """Kurs, fart och djup gäller så länge rodren och maskinen står på dem och inget av våra
        uppdrag (vaken, styrningen) styr; annars kan samma order behöva ges igen."""
        s = self.ship
        match order:
            case SetCourse(course=c):
                return self.steer is None and self.vak is None and s.ordered_course is not None \
                    and abs(angle_diff(s.ordered_course, c)) < 1.0
            case SetSpeed(speed=v, astern=a, level=None):
                return self.vak is None and abs(s.ordered_speed - min(v, self.own.max_speed())) < 0.5 \
                    and bool(s.ordered_astern) == a
            case SetDepth(depth=d):
                return abs(s.ordered_depth - d) < 1.0
        return None

    def resolve(self, order: Order) -> Order:
        if isinstance(order, TurnBy):
            s = self.ship
            base = s.ordered_course if s.ordered_course is not None else s.course
            return SetCourse(int(round(base + order.delta)) % 360)
        return order

    def on_order(self, order: Order) -> None:
        s = self.ship
        if isinstance(order, STEERS):
            self.captains_course = (self.now, self.est_x, self.est_y) if self.game.captains_own() else None
        if "course" in settings([order]):
            self._meet = None                   # en annan kurs eller ett annat mål: mötet gäller inte längre
        elif isinstance(order, SetSpeed | SetPropulsion):
            self._meet_due = self._meet is not None     # räknas om när hela raden är verkställd
        match order:
            case SetCourse(course=c):
                self.vak = None
                self.steer = None
                self.course_set_t = self.now
                s.order_course(c)
                self._ack("course", {"course": c, **self._lying()}, s.course == s.ordered_course)
            case SetSpeed(speed=v, astern=astern, level=level):
                # back medan vi mäter upp råken: kaptenen bromsar själv, navigatören stoppar oss i mitten
                vak = self.vak if astern and self._vak_phase in ("measure", "back") else None
                self.vak = None
                self._ice_stop = False          # kaptenen tar farten själv
                self._own_stop = v == 0 and not self._crews_stop()
                if isinstance(self.steer, Wait):
                    self.steer = None           # kaptenen tar över farten: vi håller inte läget
                if isinstance(self.steer, Lead) and v == 0:
                    self.steer = None           # kaptenen stoppar: vi letar inte vidare av oss själva
                if isinstance(self.steer, Follow):
                    self.steer.hold_speed = False   # kaptenen sätter farten själv
                if astern:
                    self.steer = None           # inget styruppdrag går akterut
                    self._order_astern(v, level)
                    if vak is not None and s.ordered_astern:
                        self._vak_back_ordered(vak)
                    return
                limit = self.own.max_speed()
                if v > limit:
                    self.say("nav.limit", {"what": "speed", "limit": limit})
                    if not self.in_world or self.game.captains_own() or limit < 1:
                        return
                    v = float(int(limit))       # besättningens eget råd med en skadad maskin: så fort vi kan, inte samma råd och nej igen
                if v > 0:
                    self._lift()                # först när farten går: en nekad order lättar inte
                s.max_speed = limit             # turbinen kan just ha kopplats in på samma rad
                was_astern = s.astern and s.speed > 0
                s.order_speed(v)
                data = {"speed": v}
                if was_astern and v > 0:
                    data["from_astern"] = True
                if self._reversal_heard():
                    data["loud"] = True
                self._ack("speed", data, s.speed == s.ordered_speed and not s.reversing)
            case SetDepth(depth=d):
                if d > s.max_depth:
                    self.say("nav.limit", {"what": "depth", "limit": s.max_depth})
                    return
                if self.own.sys.blowing and d > 0:
                    # nödblåsningen håller det beordrade djupet på ytan tills vi är uppe: ett "Jest"
                    # här vore fel (ordern skrevs över och båten låg kvar i ytläge)
                    self.say("nav.depth.blowing")
                    return
                self._lift(new_depth=True)
                if d > s.ordered_depth and d > ANTENNA_DEPTH:
                    self.down_ordered_t = self.now
                s.order_depth(d)
                if self._ice_stop and d < LEAD_DEEP_M:
                    self._ice_drop()
                self._ice_to = min(d, SAFE_ICE_DEPTH)
                if isinstance(self.steer, Lead) and self.vak is None and d >= LEAD_DEEP_M and s.ordered_speed == 0:
                    self.steer.dive = "order"       # han tar oss ned ur råken: sökandet går vidare under kölarna, inte först om tio minuter
                data = {"depth": d, "below_test": d > self.own.test_depth()}
                if self._lead_shallow(d):
                    data["lead_slow"] = LEAD_SLOW_KN
                if self._steep() and d - s.depth > 10:
                    data["steep"] = True                # brant vinkel ned: det brådskar
                latest = self.icemap.latest(self.now)
                if latest is not None and not latest.usable and d < latest.draft + SAIL_TOP_M:
                    data["ice_ceiling"] = latest.draft + SAIL_TOP_M
                elif latest is not None and not latest.open and d <= ANTENNA_DEPTH:
                    data["ice_masts"] = True
                shoal = self.known_bottom()
                if shoal is not None and d > shoal[0] - SHOAL_MARGIN_M:
                    data["shoal"] = round(shoal[0], -1)
                    data["shoal_nm"] = round(shoal[1], 1)    # 0: här, annars framåt
                self._ack("depth", data, s.depth == s.ordered_depth)
            case TakeFix():
                self._start_any_fix()
            case StarFix():
                self._start_star_fix()
            case CurrentReport():
                self._current_report()
            case ReportPosition():
                self.say("nav.position", {"x": self.est_x, "y": self.est_y,
                                          "sigma": self.uncertainty(),
                                          "last_fix": self.game.clock_str(self.last_fix_t)})
            case EchoSounder():
                self.say("nav.echo", {"under_keel": self._echo() - s.depth})
            case BottomFix():
                self._start_bottom_fix()
            case IceReport():
                self._ice_report()
            case GoToOpening(no=no):
                self._go_to_opening(no)
            case GoToStation():
                self._go_to_station()
            case SearchLead():
                self._search_lead()
            case SteerTo(name=name):
                self._steer_to(name)
            case GoToWait():
                self._start_wait()
            case FollowFairway():
                self._start_fairway()
            case FollowContact(designation=d):
                self._start_follow(d)
            case AttackApproach(designation=d):
                self._start_attack(d)
            case SettleOnBottom():
                self._settle()

    def _lying(self) -> dict:
        """Till kvittensen på en kurs: vi ligger på botten, och inget på samma rad lättar oss. Kursen gäller när vi har fart."""
        sys = self.own.sys
        return {"bottom": True} if sys.on_bottom and not sys.blowing and not self._line_lifts() else {}

    def _line_lifts(self) -> bool:
        """Lättar något som står efter på samma rad oss från botten? Inte det som nekas (`nav.limit`), och farten prövas mot maskineriet som
        det är när raden kommit dit: "smygmotor, fart 12" nekas fast vi går på turbinen nu."""
        own = self.own
        drive, power = own.sys.propulsion, own.power
        for o in self.game.rest_of_line():
            drive, power = self._engine_after(o, drive, power)
            match o:
                case EmergencyBlow() if self.game.station(EngineeringStation).will_blow():
                    return True
                case SetDepth(depth=d) if d <= self.ship.max_depth:
                    return True
                case SetSpeed(speed=v, astern=astern) if (astern or v > 0) and self._speed_taken(o, drive, power):
                    return True
        return False

    def _crews_stop(self) -> bool:
        """Är stoppet besättningens eget råd (rodren, land akterut)? Då ber navigatören om fart när skälet är borta. Stegen i en övning
        eller ett prov har kaptenen bett om."""
        a = self.game.suggestion_advice
        return not self.game.captains_own() and a is not None and a["level"] != Level.LESSON

    def _order_astern(self, v: float, level: str | None) -> None:
        """Back i maskin: farten ur ordern, eller ur maskinens backfart (sakta, halv, full)."""
        s = self.ship
        limit = self.own.max_astern_speed()
        if limit <= 0:
            self.say("nav.limit", {"what": "astern", "limit": 0.0})
            return
        if level is not None:
            v = {"sakta": min(ASTERN_SLOW_KN, limit), "halv": round(limit / 2),
                 "full": limit}[level]
            v = round(v, 1)
        elif v <= 0:
            self.say("nav.limit", {"what": "astern_zero", "limit": limit})
            return
        elif v > limit:
            self.say("nav.limit", {"what": "astern", "limit": limit})
            return
        self._lift()
        was_ahead = not s.astern and s.speed > 0
        s.order_speed(v, astern=True)
        loud = self._reversal_heard()
        self._ack("speed", {"speed": v, "astern": True, "level": level, "loud": loud,
                            "from_ahead": round(s.speed, 1) if was_ahead else 0.0},
                  s.astern and s.speed == s.ordered_speed)

    def _reversal_heard(self) -> bool:
        """Maskinen slår om mot farten: omkastningen hörs. Besättningen vet det (plottet sätter
        ett blyertsmärke, sonarn ett märke i vyn). Sant om det är i hög fart."""
        s = self.ship
        if not s.reversing or s.speed < acoustics.ASTERN_TRANSIENT_MIN_KN:
            return False
        self.game.bus.publish(OwnSoundMade(self.now, "astern"))
        return s.speed >= ASTERN_LOUD_KN

    def _ack(self, what: str, data: dict, already: bool) -> None:
        self.say(f"nav.{what}.ack", {**data, "already": already}, kind="ack")
        if already:
            self._pending.discard(what)
        else:
            self._pending.add(what)

    def _periscope_vetoed(self) -> bool:
        """Säger någon nej till periskopdjup just nu (vakthavande: mycket stark radar)?"""
        return any(st.vetoes("periskopdjup") for st in self.game.stations if st is not self)

    def vetoes(self, order: str) -> bool:
        """Ingen i besättningen föreslår dykning där ordern förbjuder det, och ingen föreslår en fix
        i periskopet när kaptenen just beordrat oss ned. Vid kajen förbereds ett djup bara (7.6). Botten
        väntar medan fienden har oss, också ett förslag som redan står (`_bottom_vetoed`). Vägen till en uppgifts plats föreslås inte när
        uppgiften inte står kvar i ordern (`_task_over`)."""
        if self._bottom_vetoed(order) or self._lead_vetoes(order) or self._task_course_vetoed(order):
            return True
        if bool(DIVE_ORDER.search(order.lower())) and self._dive_forbidden_here() and not self.own.sys.moored:
            return True
        if self.vak is not None and order.strip() == f"fart 5, djup {SAFE_ICE_DEPTH}":
            # "sök vidare" när kaptenen just sagt vak (arktis frö 3: svaret avbröt vaken, röken vann)
            return True
        if self.ship.ordered_depth > PERISCOPE_DEPTH and self.ship.depth <= PERISCOPE_DEPTH + 2 \
                and isinstance(self.game.registry.parse(order), TakeFix):
            return True
        # kaptenen beordrade oss just ned (krig-kort: djup 120, och 9 s senare föreslog vakthavande
        # periskopdjup): ingen föreslår masterna förrän det beslutet fått stå en stund
        return self.now - self.down_ordered_t < DOWN_ORDER_HOLD_S and self._goes_to_masts(order)

    def _goes_to_masts(self, order: str) -> bool:
        """Tar ordern oss upp till antenndjup eller grundare (eller är det en fix i periskopet)?"""
        from ...orders import split_orders
        for part in split_orders(order):
            o = self.game.registry.parse(part)
            if isinstance(o, TakeFix):
                return True
            if isinstance(o, SetDepth) and 1 <= o.depth <= ANTENNA_DEPTH and o.depth < self.ship.ordered_depth:
                return True
        return False

    def _dive_forbidden_here(self) -> bool:
        """Ordern förbjuder dykning i fjorden, och kortet säger att vi är där."""
        sc = self.game.scenario
        chart = self.game.knowledge.bathymetry
        if sc is None or not getattr(sc, "no_dive_in_fjord", False) or chart is None:
            return False
        return any(hasattr(f, "in_fjord") and bool(f.in_fjord(self.est_x, self.est_y, 0.0))
                   for f in chart.features)

    # --- initiativ vid tystnad -----------------------------------------------------
    def _quiet_contact_picture(self) -> bool:
        """Ingen kontakt hålls och ingen har hörts på SEARCH_LEG_S sekunder."""
        tracks = self.game.knowledge.tracks.values()
        if any(t.threat for t in tracks):
            return False
        last = max((t.observations[-1].t for t in tracks if t.observations), default=-10**9)
        return self.now - last >= SEARCH_LEG_S

    def crossing(self) -> bool:
        """Staben har skickat oss till nästa område (7.7), eller vi är i ett pass på vägen dit (V4): inga sökben, inte tillbaka
        in från kanten vi ska ut vid, inte ligga stilla på botten, och upp för en fix bara när den behövs."""
        return TASK in self.game.knowledge.order_tasks

    def _idle_fix_sigma(self) -> float:
        """Söker någon i närheten, också långt bort, är en fix för säkerhets skull inte värd att visa masterna för."""
        from ..sonar_room import SonarRoom
        t = self.game.station(SonarRoom).heard_ping_t
        return IDLE_FIX_SIGMA_NM if t < 0 or self.now - t > DRIVEN_S else 1.0

    def idle_proposals(self) -> list[Proposal]:
        s = self.ship
        out = []
        if s.depth > self.own.test_depth() + 5:
            up = self.hull_depth()
            out.append(Proposal(1, "idle_test_depth", "nav.suggest.test_depth", f"djup {up}",
                                {"depth": s.depth, "to": up}, cooldown=300, level=Level.SAVE))
        size = self.area_nm
        if self.game.escape_nm is not None:
            if self.game.escape_ready() and not self._listening_astern() and (route := self.exit_route()) is not None:
                c, dist, clear = route
                order, speed = self.exit_order(c, dist)
                deep = self.exit_depth()
                out.append(Proposal(3, "idle_exit", "nav.suggest.exit", order,
                                    {"course": c, "dist": dist, "clear": clear,
                                     "area": self.game.area_name, "via": self.exit_via,
                                     **({"speed": speed} if speed else {}),
                                     **({"depth": deep} if deep else {})},
                                    cooldown=900,
                                    level=Level.ESCAPE if self.game.knowledge.hunted(self.now) else Level.MISSION))
        elif self._out_of_area():
            c = bearing_to(self.est_x, self.est_y, size / 2, size / 2)
            out.append(Proposal(3, "idle_area", "nav.suggest.area", f"kurs {fmt_course(c)}",
                                {"course": c, "area": self.game.area_name}, cooldown=900, level=Level.MISSION))
        if (p := self._settle_proposal()) is not None:
            out.append(p)
        held = self.game.knowledge.threat_held()
        sigma = self.uncertainty()
        if self.icemap.soundings:
            o = self.best_opening() if self.under_ice() else None
            if not held and sigma > ICE_FIX_SIGMA_NM and "fix" not in self.tasks and \
                    o is not None and self.vak is None and \
                    self.opening_data(o)["range"] <= FIX_VAK_MAX_M:
                out.append(Proposal(4, "idle_fix_vak", "nav.suggest.fix_vak", "vak",
                                    {"sigma": sigma, **self.opening_data(o)},
                                    quality=o.quality(self.now), level=Level.LEARN))
        elif not held and sigma > (CROSSING_FIX_SIGMA_NM if self.crossing() else self._idle_fix_sigma()) and not self._record_near() \
                and "fix" not in self.tasks and self.lights_expected() is not False:
            if s.depth <= PERISCOPE_DEPTH and s.speed <= 7:
                out.append(Proposal(4, "idle_fix_now", "nav.suggest.fix_now", "fix",
                                    {"sigma": sigma}, cooldown=900, level=Level.LEARN))
            elif s.depth > PERISCOPE_DEPTH:
                # samma nyckel som det vanliga fixförslaget: en spärr för båda
                out.append(Proposal(4, "fix", "nav.suggest.fix", "periskopdjup",
                                    {"sigma": sigma}, cooldown=1800, level=Level.LEARN))
        if self.game.escape_nm is None and not self.crossing() and self._quiet_contact_picture() \
                and self.now - self.course_set_t >= SEARCH_LEG_S \
                and self.vak is None and self.goal is None and s.ordered_speed > 0 and not self._freight_course_due() \
                and not self._task_waits() \
                and not self._to_meeting():       # inget sökben från mötet han själv räknat
            # gir 90° åt den sida som pekar mest mot kvadratens mitt
            size = self.area_nm
            to_mid = bearing_to(self.est_x, self.est_y, size / 2, size / 2)
            c = min((norm360(s.ordered_course + 90), norm360(s.ordered_course - 90)),
                    key=lambda k: abs(angle_diff(k, to_mid)))
            out.append(Proposal(6, "idle_search", "nav.suggest.search",
                                f"kurs {fmt_course(c)}", {"course": c}, level=Level.LEARN))
        return out

    # --- löpande -----------------------------------------------------------------
    # --- pågående uppdrag (tasks.py) --------------------------------------------------
    @property
    def goal(self) -> str | None:
        """Styruppdragets namn: follow, attack, wait, fairway, station, circle eller lead."""
        return self.steer.goal if self.steer is not None else None

    def goal_left(self) -> tuple[str, float, float | None] | None:
        """Målet navigatören går mot: namnet, sjömilen dit enligt besticket och sekunderna i den fart vi gör (None: vi
        ligger stilla). None utan mål, och när vi är framme och håller läget. Tiden i hytten går dit (`cabin.py`)."""
        s, speed = self.steer, abs(self.ship.speed)
        k = self.game.knowledge
        name, d = None, 0.0
        if isinstance(s, Attack):
            if s.eta_t is None:
                return None
            left = max(0, s.eta_t - self.now)
            return f"skjutläget mot {s.designation}", speed * left / 3600, left
        if isinstance(s, Fairway):
            pts = self._fairway_points()
            name, d = "farledens slut", self._fairway_dist(pts, s.index)
        elif isinstance(s, Wait) and not s.arrived:
            name = WAIT_NAME
        elif isinstance(s, Lead) and s.circle is None:
            name = k.task_place
        elif s is None and self.heading_for is not None and \
                abs(angle_diff(self.ship.ordered_course, self.heading_for[1])) < 5:
            name = self.heading_for[0]
        if name is None:
            return None
        if not isinstance(s, Fairway):
            wp = k.waypoints.get(name)
            if wp is None:
                return None
            wx, wy = wp.at(self.now)
            d = distance(self.est_x, self.est_y, wx, wy)
            if s is None and self._moves(wp) and speed >= 0.5:      # målet går: vägen till mötet, eller dit vi kommer närmast
                left = self._passage(wp, self.ship.ordered_course, speed)[1]
                if left > 0:
                    return name, speed * left, left * 3600
            if isinstance(s, Wait):
                d = max(0.0, d - WAIT_ARRIVED_NM)       # där är vi framme (`_wait_step`)
        return name, d, d / speed * 3600 if speed >= 0.5 else None

    @property
    def attack_arrived_t(self) -> int:
        """När vi senast kom fram till skjutläget."""
        return self._attack_arrived_t

    @property
    def attack_target(self) -> str | None:
        """Målet för skjutläget vi senast kom fram till."""
        return self._attack_what.get("designation")

    @property
    def attack_eta_t(self) -> int | None:
        """Beräknad ankomst till skjutläget, medan vi anfaller."""
        return self.steer.eta_t if isinstance(self.steer, Attack) else None

    def _steer_step(self, kind: type[Steering]) -> bool:
        """Ett steg i styruppdraget om det är av slaget `kind` och det är dags.
        Sant om det var dags (då görs inte det som annars görs på samma takt)."""
        task = self.steer
        if not isinstance(task, kind) or self.now % task.STEP_S:
            return False
        task.step(self)
        return True

    def _run_task(self, name: str) -> None:
        """Ett steg i uppdraget, eller avbrott. Uppdraget tas bort innan det talar."""
        task = self.tasks.pop(name, None)
        if task is None:
            return
        if (why := task.abort(self)) is not None:
            if why[0]:
                self.say(why[0], why[1] or None)
            return
        if not task.step(self):
            self.tasks.setdefault(name, task)

    def _apply_fix(self, x: float, y: float, sigma: float) -> None:
        """Besticket flyttas till fixen: nytt spår på kortet, fixen noteras, ny σ. Restfelet
        är en mätning av strömmen (current.py)."""
        self._current_measure(x, y, sigma)
        self.dr_track[-1].append((self.est_x, self.est_y))
        self.dr_track.append([(x, y)])
        self.fixes.append((x, y, self.now))
        self.est_x, self.est_y = x, y
        self.last_fix_t = self.now
        self.fix_sigma = sigma

    def _steep(self) -> bool:
        """Brant dykvinkel när det brådskar: fienden har oss eller en torped är i vattnet. Bara ned
        (undan); uppåt och annars normal vinkel (lösa föremål far inte, det hörs mindre)."""
        k = self.game.knowledge
        return k.hunted(self.now) or k.torpedo_alarm(self.now)

    def update(self) -> None:
        self.own.sys.steep = self._steep()
        self._current_age()
        self._dead_reckon()
        self._meet_again()
        if self.now % 60 == 0:
            self._task_watch()
            self._task_dive_watch()
            self._record_watch()
            self._lights_watch()
            self._lead_advice()
        if (self.game.start_clock + self.now) % DR_TICK_S == 0:
            self.dr_ticks.append((self.now, self.est_x, self.est_y))
        self._steer_step(Follow)
        if not self._steer_step(Attack) and self.now % ATTACK_STEP_S == 0:
            self._fire_depth_watch()
            self._convoy_watch()
            self._harbor_watch()
        self._steer_step(Wait)
        if not self._steer_step(Fairway) and self.now % SHOAL_CHECK_S == 0:
            self._fairway_watch()
        self._log_depth()
        if self.now % DR_TRACK_INTERVAL_S == 0:
            self.dr_track[-1].append((self.est_x, self.est_y))
        self._sound_ice()
        self._run_task("bfix")
        self._settle_watch()
        self._lifted_watch()
        self._unstick_watch()
        self._shoal_watch()
        self._keel_watch()
        self._still_watch()
        self._steer_to_opening()
        self._steer_step(StationSteer)
        self._steer_step(Lead)
        self._lead_watch()
        self._ice_advice()
        s = self.ship
        reversing = s.reversing
        if self._was_reversing and not reversing and s.ordered_speed > 0:
            self.say("nav.speed.stopped", {"astern": s.astern})
        self._was_reversing = reversing
        changing = s.changing()
        # i fast ordning: `_pending` är en mängd, och dess ordning följer PYTHONHASHSEED (kurs och djup klara i
        # samma sekund rapporterades i olika ordning i olika processer)
        for what in [w for w in PENDING_ORDER if w in self._pending]:
            if what not in changing:
                self._pending.discard(what)
                value = {"course": s.course, "speed": s.speed, "depth": s.depth}[what]
                data = {what: value}
                if what == "speed" and s.astern:
                    data["astern"] = True
                self.say(f"nav.{what}.done", data, kind="done")

        fixing = "fix" in self.tasks
        self._run_task("fix")
        if self._must_fix_t is not None and self._must_up_t < self._must_fix_t and s.depth <= PERISCOPE_DEPTH + 0.5:
            self._must_up_t = self.now
        if not fixing and self.now - self.last_fix_t >= BRIDGE_FIX_EVERY_S and self.now % 10 == 0 \
                and self._bridge_bearings():
            self._start_fix(quiet=True)       # navigatören pejlar landmärken från bryggan

        self._run_task("starfix")
        self._star_watch()
        sigma = self.uncertainty()
        no_lights = self.lights_expected() is False
        if no_lights and sigma > 1.0 and s.depth > PERISCOPE_DEPTH and self._bfix_worthwhile():
            # natt och ingen fyr att vänta sig enligt kortet: lodningarna i stället för en titt
            self.suggest("bfix", "nav.suggest.bfix", {"sigma": sigma}, order="bottenfix",
                         cooldown=1800, level=Level.LEARN)
        elif no_lights:
            pass
        elif s.depth <= PERISCOPE_DEPTH and s.ordered_depth <= PERISCOPE_DEPTH and sigma > 0.8 \
                and "fix" not in self.tasks and s.speed <= 7 and "depth" not in changing and self.masts_free:
            self.suggest("fix_now", "nav.suggest.fix_now", {"sigma": sigma}, order="fix",
                         cooldown=900, level=Level.MISSION if self.fix_first() or self.fix_must() else Level.LEARN)
        elif sigma > 1.0 and s.depth > PERISCOPE_DEPTH and self.icemap.soundings:
            o = self.best_opening() if self.under_ice() else None
            if o is not None and self.vak is None and \
                    self.opening_data(o)["range"] <= FIX_VAK_MAX_M:
                self.suggest("fix_vak", "nav.suggest.fix_vak", {"sigma": sigma, **self.opening_data(o)},
                             order="vak", cooldown=1800, quality=o.quality(self.now), level=Level.LEARN)
            elif self.under_ice() and self._bfix_worthwhile():
                self.suggest("bfix", "nav.suggest.bfix", {"sigma": sigma}, order="bottenfix",
                             cooldown=1800, level=Level.LEARN)
        elif sigma > 1.0 and s.depth > PERISCOPE_DEPTH and \
                (self.under_ice() or self.game.knowledge.threat_held() or self._periscope_vetoed() or
                 self.game.driven_down()) and self._bfix_worthwhile():
            self.suggest("bfix", "nav.suggest.bfix", {"sigma": sigma}, order="bottenfix",
                         cooldown=1800, level=Level.LEARN)
        elif sigma > (CROSSING_FIX_SIGMA_NM if self.crossing() else 1.0) and s.depth > PERISCOPE_DEPTH:
            must = self.fix_must()
            if (must or not self._record_near()) and self.suggest("fix", "nav.suggest.fix", {"sigma": sigma, **({"must": must} if must else {})}, order="periskopdjup",
                            cooldown=1800, level=Level.LEARN, needed=must is not None):
                self._must_fix_t = self.now if must else None
        size = self.area_nm
        if self.game.escape_nm is not None:
            self._escape_watch()
        elif self._out_of_area():
            c = bearing_to(self.est_x, self.est_y, size / 2, size / 2)
            self.suggest("area", "nav.suggest.area", {"course": c, "area": self.game.area_name},
                         order=f"kurs {fmt_course(c)}", cooldown=900, level=Level.MISSION)
        if s.depth > self.own.test_depth() + 5:
            up = self.hull_depth()
            self.suggest("test_depth", "nav.suggest.test_depth", {"depth": s.depth, "to": up},
                         order=f"djup {up}", cooldown=300, level=Level.SAVE)
