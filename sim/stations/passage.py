"""Överfarten (7.7): båten går från världens ena område till nästa (`sim/overfart.py`).

När staben skickat båten vidare (`Knowledge.transfer`, telegrammet från `campaign.WorldTheatre`, eller från
bevakningsfartyget när provturen är anmäld) föreslår navigatören kursen mot kanten mot målet, och vid kanten `överfart`. Går
vägen genom ett bevakat pass frågar starpom en gång: djupt och långsamt (ja), eller fort (nej). Har kaptenen själv begärt
resan för kaptenen i stället båten genom passet (V4, `overfart.PASS_LEGS`): överfarten går till passet, och därifrån vidare. Sedan lämnar båten havet
(utfallet `transferred`, bara för den båten) med starpom i befälet, och servern för den till nästa område.

Framme (`Boarded` med `Scenario.arrival`, packningen) håller starpom lägesrapporten: hur det gick i passet och var vi är.
Har havet byggts om på världens dag medan kaptenen var borta (V2, `inpassering.rebuilt`) säger han bara det. Var båten redan
hemkallad eller på väg till ett annat område ger radion den ordern genast efter det (`WorldTheatre.standing_orders`), och
annars den första uppgiften (9.2), som väntar medan starpom visar en ny kapten båten. Genomgången inför patrullen (`brief.patrol`, `harbor_officer.py`) kommer efter den, som annars.

Utanför världens områden (`World.separate`) gör stationen ingenting, utom att `överfart` svarar att vi inte har order om det.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from ..advice import HOLD_S, Level
from .. import phrases
from .. import russian as R
from ..broadcasts import day_now, day_words, first_day
from ..crew import Role
from ..epok import AGREEMENT, WAR
from ..events import Boarded, DeadlineMoved, PositionReported, ReportDelivered, TasksOrdered, TransferOrdered
from ..fmt import fmt_course, nm
from ..geo import angle_diff, distance
from ..goals import TrialGoal
from ..isuppdrag import ICE
from ..orders import CommandSpec, DeclineSuggestion, Order
from ..overfart import AREA_NAMES, AREA_RU, DEEP, FAST, LINE_MARK, PASS_AREAS, TASK, Leg, at_edge, into, leg, pass_between, resolve, \
    through
from ..overview import Line
from ..ownship import PERISCOPE_DEPTH
from ..radiogram import RadioMessage
from ..reports import Quality
from .base import Station
from .navigation import NavigationStation
from .radio import RadioStation
from .starpom import FirstOfficer

TURNED = {AGREEMENT: "crisis.relief", WAR: "crisis.war"}      # vändpunkten (E3): starpoms ord efter telegrammet
ASK_ORDER = "överfart djupt"    # ja på starpoms fråga; nej är `överfart fort`
STEP_S = 10                     # så ofta ses vägen över
MOVED_S = 30                    # omplacerad (A4): så länge har kaptenen på sig att läsa ordern innan båten lämnar havet
LEAVE_S = 12                    # efter ordern: starpoms rad hinner fram innan båten lämnar havet
ARRIVED_S = 2                   # lägesrapporten så snart efter inträdet (genomgången kommer efter 5 s)
AGAIN_S = 45                    # … och den nya ordern efter en vila, när starpom har lämnat över (L8)
ORDERS_S = 90                   # första uppgiften, hemkallelsen eller ordern vidare: när kaptenen hunnit läsa den hemliga ordern
SHOWN_S = 25 * 60               # så länge kan den första uppgiften vänta på rundturen, manöverprovet och frågan om det första uppdraget
FIRST_ORDERS_S = 8              # … vill kaptenen ha det första uppdraget kommer ordern så snart efter hans ja
FIRST_STARTS_S = 60             # det första uppdraget (FU1): genomgången börjar så snart efter ordern
COURSE_OFF = 15                 # kursen mot kanten föreslås när den beordrade är längre ifrån
COURSE_EVERY_S = 900
READY_EVERY_S = 600
DIVE_M = 50                     # vid kanten i ytläge: djupet som föreslås först
START_KN = 8                    # stilla: farten i kursförslaget
TRIAL_NEXT = "norska"           # stabens order när provturen är anmäld
# i ett spelat pass (V4)
QUIET_M, QUIET_KN = 200, 5      # starpoms förslag: så djupt och långsamt går vi genom passet
PASS_RUN_KN = 10                # … och aldrig fortare än så på besättningens råd, inte heller jagade: då hörs vi långt
LOUD_KN = 12                    # så fort har vi själva gått när starpom säger att det var farten de hörde …
LOUD_S = 15 * 60                # … om det var så nyss
QUIET_S = 40                    # … så här långt efter inträdet (efter hans rapport)
GAP_CHECK_S = 60                # luckan: så ofta ser navigatören efter ett handelsfartyg som går över linjen
GAP_NEAR_NM = 2.0              # fartyget är så nära när vi går över: dess buller dränker hydrofonerna (`passteatern.PassLine.noise_nm`)
GAP_AHEAD_S = 5 * 60           # tidigast så långt innan vi är vid linjen
GAP_KN = (3, 7)                # farten dit: tyst
GAP_GAIN_NM = 0.5              # en ny fart ska ta oss så mycket närmare fartyget för att vara värd en order
PAST_LINE_NM = 2.0             # så långt förbi linjen föreslår han vanlig fart igen, om luckan bad oss sakta ned
GAP_TURN = 60                  # kursen skiljer högst så mycket från vägen genom passet
LEG_S = 10 * 60                # ett ben åt plottet (eller sonar) får gå så länge, sedan kursen tillbaka mot kanten: en plan
LEG_CLEAR_NM = 3.0             # ett ben åt plottet föreslås bara där det är djupt nog så långt åt alla håll
LINE_NEAR_NM = 3.0             # så nära hydrofonlinjen (vars läge är osäkert) gås inga ben: rakt över, kortast tid nära den
LEG_EVERY_S = 35 * 60          # … och nästa ben tidigast så långt efter det förra: vi ska igenom
RIDGE_NM = 6.0                 # ryggen: djupet över den tas ur kortet så här långt fram, i ett steg
RIDGE_NEAR_NM = 0.8            # … och föreslås så här långt innan navigatören annars hade börjat varna (`chart_ahead`)
RIDGE_SIDE_NM = 1.0            # minst så brett åt sidorna läses kortet
RIDGE_SPARE_M = 10             # marginal över ryggen: besticket hinner bli osäkrare på vägen
DEEP_NEAR_M = 20               # ned igen först när det nästan går att gå så djupt som förut
DEEP_GAIN_M = 40               # så mycket djupare ska det gå att gå för att vara värt en order
PLAN = "passage."               # `follows`: djupet, luckan och ryggen genom passet är en plan, och benet och kursen tillbaka
FIXES = ("periskopdjup", "fix", "bottenfix")      # föreslås inte i ett pass: vi ska igenom oupptäckta, och besticket räcker


@dataclass(frozen=True)
class Transit(Order):
    """Lämna området för överfarten dit staben sagt; är vägen bevakad frågar starpom hur."""


@dataclass(frozen=True)
class PassChoice(Order):
    """Överfarten med valet i passet gjort: djupt (och långsamt) eller fort. En egen order: svaret på starpoms fråga."""
    mode: str = DEEP


class PassageStation(Station):
    REACHES_WORLD = True        # lämnar havet (utfallet), och sanningen om någon följer efter oss ut
    role = Role.NAVIGATOR
    HELP_GROUP = "radion"
    COMMANDS = [
        CommandSpec(r"överfart|overfart", lambda m: Transit(),
                    "överfart (vid kanten, när staben skickar oss till nästa område)"),
        CommandSpec(r"(?:(?:överfart|overfart) )?(djupt|fort)(?: och långsamt)?", lambda m: PassChoice(m[1])),
    ]

    moved: float | None = None  # staben omplacerar båten (A4): när kaptenen får gå in i området igen (unix-tid)
    trial_told = False          # stabens order efter provturen är lämnad (en gång; på klassen: hav sparade före fältet)
    quiet_t: int | None = None      # när starpom föreslår djupet och farten genom passet (V4)
    gap_told: str | None = None     # handelsfartyget som navigatören sagt att vi går över linjen med
    chased = False                  # besättningen har märkt att fienden haft oss i passet (kunskap: `Knowledge.hunted`)
    loud: tuple[int, int] | None = None     # (när, farten) vi senast gick minst `LOUD_KN` i passet, ur egen fart
    loud_told = False               # starpom har sagt att det troligen var farten de hörde
    shoal_seen: tuple = (-1, 0, False)      # (minuten, djupet, svaret) senast `_shoal_near` läste kortet
    deep_m = 0                      # så djupt har kaptenen gått i passet (högst `QUIET_M`): dit föreslås djupet igen efter ryggen
    orders_t: int | None = None     # när ordern som redan gällde vid inträdet ges (`WorldTheatre.standing_orders`)

    turned: tuple | None = None     # (läget, telegrammets nummer): vändpunkten som starpom säger något om när den är läst (E3)

    def __init__(self, game):
        super().__init__(game)
        self.leaving: tuple[int, str | None] | None = None      # (när vi lämnar havet, valet i passet)
        self.arrived_t: int | None = None

    def attach(self, bus) -> None:
        super().attach(bus)
        bus.subscribe(Boarded, self._on_boarded)
        bus.subscribe(ReportDelivered, self._on_delivered)

    def _on_boarded(self, e: Boarded) -> None:
        bag = self.game.scenario.arrival
        self.orders_t = e.t + ORDERS_S
        if bag is not None:
            self.arrived_t = e.t
            self.game.logbook.sea = (bag["sea_h"], e.t)
        if self._here() in PASS_AREAS and bag is not None:      # ordern vi har med oss gäller från första sekunden (V4)
            self.game.bus.publish(TransferOrdered(e.t, bag.get("final") or bag["transfer"]))
            self.quiet_t = e.t + QUIET_S

    def back(self, word: dict) -> None:
        """Kaptenen är tillbaka och båten har vilat (`Sea.wake`): det staben säger om uppdraget (`vilan.RestTaskMixin.woken`). Gäller det
        inte längre är ordern att patrullera tills den nya kommer; annars gäller den nya fristen också ombord. Starpom säger det när
        han lämnar över."""
        k, now = self.game.knowledge, self.now
        if word.get("new"):
            self.orders_t = now + AGAIN_S
        if k.order_tasks <= {"patrull"}:        # besättningen räknar redan uppdraget som gjort
            return
        if word.get("gone"):
            self.game.bus.publish(TasksOrdered(now, ("patrull",), "starpom"))
        elif word["kind"] == ICE and (wp := k.waypoints.get(k.task_place)) is not None and word["due"] != wp.t:
            self.game.bus.publish(PositionReported(now, wp.name, wp.x, wp.y, wp.sigma0, word["due"], task=True))
        elif word["kind"] == "bevakning":
            self.game.bus.publish(DeadlineMoved(now, word["due"]))
        self.game.station(FirstOfficer).task_word = \
            {**word, "due": self.game.clock_str(word["due"])[:5]} if "due" in word else word

    def reading(self) -> int | None:
        """Läser kaptenen som just gått in den hemliga ordern än? Då när stabens första radiogram får komma, annars None."""
        return self.orders_t if self.orders_t is not None and self.now < self.orders_t else None

    def orders_waiting(self) -> bool:
        """Väntar en hemkallelse eller en order om ett annat område på att han läst klart? Telegrammet säger vilken: vi vet bara att
        staben söker oss."""
        may_wait = getattr(self.game.scenario.theatre, "order_may_wait", None)
        return self.reading() is not None and may_wait is not None and self.game.scenario.theatre.assignment(self.own).stands

    # --- läget ------------------------------------------------------------------
    def _here(self) -> str | None:
        """Områdets nyckel, som ordern säger den (None: inget av världens områden)."""
        sc = self.game.scenario
        if sc is None or not self.world.separate:
            return None
        if sc.trial:
            return "kola"
        return sc.theatre.adef.key if sc.theatre is not None and sc.theatre.adef is not None else None

    def _leg(self) -> Leg | None:
        """Vägen staben skickat oss (None: ingen order)."""
        to = self.game.knowledge.transfer
        return leg(self._here(), to) if to is not None else None

    def _nav(self) -> NavigationStation:
        return self.game.station(NavigationStation)

    def _at_edge(self, leg: Leg) -> bool:
        return at_edge(leg, *self._nav().position_estimate(), self.area_nm)

    # --- order ------------------------------------------------------------------
    def intercept(self, order: Order) -> bool:
        if isinstance(order, DeclineSuggestion) and self.leaving is None:
            sug = self.game.active_suggestion()
            if sug is not None and sug[0] == ASK_ORDER and self._refusal() is None:
                self._leave(FAST)           # nej på starpoms fråga: fort
        return False

    def on_order(self, order: Order) -> None:
        if not isinstance(order, (Transit, PassChoice)) or self.leaving is not None:
            return
        why = self._refusal()
        if why is not None:
            self.say("passage.refused", why)
            return
        if isinstance(order, PassChoice):
            self._leave(order.mode)
        elif self._leg().gate is not None and self._plays() is None:
            self._ask_gate()
        else:
            self._leave(None)

    def _refusal(self) -> dict | None:
        """Varför vi inte kan gå nu (ur ordern, besticket och plottet), None: vi kan."""
        leg, k = self._leg(), self.game.knowledge
        if leg is None:
            return {"why": "order"}
        if not self._at_edge(leg):
            course, dist = self._nav().route_to_edge(leg)
            return {"why": "far", "course": round(course) % 360, "dist": dist, "edge": leg.edge}
        if self.own.depth <= PERISCOPE_DEPTH:
            return {"why": "shallow"}
        if k.torpedo_alarm(self.now):
            return {"why": "torpedo"}
        if k.hunted(self.now):
            return {"why": "hunted"}
        return None

    def _ask_gate(self) -> None:
        self.game.say(Role.XO, "passage.ask", {"to": self.game.knowledge.transfer, "order": ASK_ORDER, "made_t": self.now},
                      kind="suggest")

    def _leave(self, mode: str | None) -> None:
        leg, to = self._leg(), self.game.knowledge.transfer
        gate = self._plays()
        mode = mode if leg.gate is not None and gate is None else None
        self.leaving = (self.now + LEAVE_S, mode)
        self.game.say(Role.XO, "passage.leaving", {"to": to, "mode": mode, "gate": gate}, kind="ack")

    def _plays(self) -> str | None:
        """Passet på vägen som kaptenen själv för båten igenom (V4): bara när kaptenen begärt resan. När staben skickar båten
        vidare, eller omplacerar den, tar starpom den genom passet (`overfart.resolve`)."""
        gate = pass_between(self._here(), self.game.knowledge.transfer)
        if gate is None or self.moved is not None:
            return None
        return gate if self.game.scenario.theatre.assignment(self.own).requested else None

    # --- varje sekund -------------------------------------------------------------
    def update(self) -> None:
        if self.arrived_t is not None and self.now >= self.arrived_t + ARRIVED_S:
            self.arrived_t = None
            self._report_arrival()
        if self.orders_t is not None and self._first_wanted() and not self.first_ice():
            self.orders_t = min(self.orders_t, self.now + FIRST_ORDERS_S)       # han har läst klart
        if self.orders_t is not None and self.now >= self.orders_t and not self._shown_around():
            self.orders_t = None
            if self._first_mission():
                return
            staff = getattr(self.game.scenario.theatre, "standing_orders", None)
            for msg in staff(self.world, self.own) if staff is not None else ():
                self.game.station(RadioStation).relayed(msg)
        elif self.orders_t is None:
            self._first_mission()
        if self.leaving is not None:
            if self.now >= self.leaving[0]:
                self._depart(self.leaving[1])
            return
        if self.now % STEP_S or self._here() is None:
            return
        self._trial_done()
        self._urgent()
        if self._here() in PASS_AREAS:
            self._in_pass()
        leg = self._leg()
        if leg is not None:
            self._steer(leg)

    # --- i ett spelat pass (V4) -----------------------------------------------------
    def _urgent(self) -> None:
        """Det viktiga från staben genast, på långvåg: i ett pass, och i haven vändpunkten (E3): överenskommelsen når
        alla båtar i samma stund, kriget den som har antennen eller flytkabeln uppe; den som ligger djupt får det nästa sambandstid (UT7). Starpom säger vad den betyder ombord. Den som just gått in läser först sin order."""
        if self.reading() is not None:
            return
        staff = getattr(self.game.scenario.theatre, "urgent", None)
        radio = self.game.station(RadioStation)
        for msg in staff(self.world, self.own, radio.hears_staff()) if staff is not None else ():
            radio.relayed(msg, via="vlf")
            phase = msg.world.phase if msg.world is not None else None
            if phase in TURNED:
                self.turned = (phase, radio.received)

    def _on_delivered(self, e: ReportDelivered) -> None:
        """Telegrammet om vändpunkten är läst: först nu säger starpom vad det betyder. Ingen sjunger medan de har oss."""
        if self.turned is None or e.report.data.get("telegram") != self.turned[1]:
            return
        phase, self.turned = self.turned[0], None
        k = self.game.knowledge
        tense = phase == AGREEMENT and (k.hunted(self.now) or k.torpedo_alarm(self.now))
        self.game.say(Role.XO, "crisis.relief_quiet" if tense else TURNED[phase], {}, kind="info")

    def _in_pass(self) -> None:
        """Starpoms förslag om djupet och farten, och navigatörens lucka."""
        k = self.game.knowledge
        hunted = k.hunted(self.now)
        self.chased = self.chased or hunted
        self._speed_heard(hunted)
        if hunted or k.torpedo_alarm(self.now):
            return
        if self.quiet_t is not None and self.now >= self.quiet_t:
            self.quiet_t = None
            depth = self.dive_depth(QUIET_M)
            if depth is not None:
                self.game.station(FirstOfficer).suggest(
                    "pass_quiet", "passage.suggest.quiet", {"depth": depth, "speed": QUIET_KN},
                    order=f"smygmotor, djup {depth}, fart {QUIET_KN}", cooldown=1800,
                    level=Level.MISSION, follows=PLAN)
        elif self.now % GAP_CHECK_S == 0 and not self._ridge():
            self._gap()

    def _speed_heard(self, hunted: bool) -> None:
        """Jakten märks och vi har nyss gått fort: starpom säger en gång vad som troligen hördes (ur egen fart och jakttecknen)."""
        kn = round(self.own.state.speed)
        if kn >= LOUD_KN:
            self.loud = (self.now, max(kn, self.loud[1] if self.was_loud() else 0))
        if hunted and not self.loud_told and self.was_loud():
            self.loud_told = True
            slowed = self.own.state.ordered_speed <= PASS_RUN_KN
            self.game.say(Role.XO, "passage.speed_heard", {"speed": self.loud[1], **({"slowed": True} if slowed else {})})

    def was_loud(self) -> bool:
        """Har vi själva gått minst `LOUD_KN` i passet den senaste kvarten?"""
        return self._here() in PASS_AREAS and self.loud is not None and self.now - self.loud[0] <= LOUD_S

    def run_kn(self) -> int | None:
        """Högsta farten besättningen föreslår i ett bevakat pass, None utanför dem."""
        return PASS_RUN_KN if self._here() in PASS_AREAS else None

    def vetoes(self, order: str) -> bool:
        """I ett pass föreslår ingen en fix: masterna och ekolodet syns och hörs, och ordern är att gå oupptäckt."""
        return super().vetoes(order) or order in FIXES and self._here() in PASS_AREAS and not self.own.sys.smoke

    def _shoal_near(self) -> bool:
        """Visar kortet inom `LEG_CLEAR_NM` åt något håll för grunt för djupet vi går på?"""
        chart, nav, key = self.game.knowledge.bathymetry, self._nav(), (self.now // 60, self.own.state.ordered_depth)
        if chart is None or self._here() not in PASS_AREAS:
            return False
        if self.shoal_seen[:2] == key:              # plottet frågar varje sekund: kortet läses en gång i minuten
            return self.shoal_seen[2]
        x, y = nav.position_estimate()
        points = ((x + r * math.sin(math.radians(b)), y + r * math.cos(math.radians(b)))
                  for r in (LEG_CLEAR_NM / 2, LEG_CLEAR_NM) for b in range(0, 360, 30))
        depths = [chart.depth_at(px, py) for px, py in points if 0 <= px <= self.area_nm and 0 <= py <= self.area_nm]
        self.shoal_seen = (*key, bool(depths) and nav._over(min(depths)) < key[1])
        return self.shoal_seen[2]

    def _to_line(self) -> float | None:
        """Sjömil kvar till hydrofonlinjen på väg ut ur passet (minus: förbi den), None utan linje."""
        leg, line = self._leg(), self.game.knowledge.waypoints.get(LINE_MARK)
        if leg is None or line is None or self._here() not in PASS_AREAS:
            return None
        out = math.radians({"N": 0.0, "E": 90.0, "S": 180.0, "W": 270.0}[leg.sides[0]])
        x, y = self._nav().position_estimate()
        return (line.x - x) * math.sin(out) + (line.y - y) * math.cos(out)

    def at_line(self) -> bool:
        """Är vi så nära linjen att ingen ska föreslå en gir (`LINE_NEAR_NM`, tills vi är `PAST_LINE_NM` förbi)?"""
        left = self._to_line()
        return left is not None and -PAST_LINE_NM < left < LINE_NEAR_NM

    def leg_gap(self) -> float:
        """Så lång tid ska det gå mellan plottets ben i ett pass (annars 0): benet och kursen tillbaka är en plan. Inga vid linjen,
        eller där benet skulle ta oss in över en rygg vi måste upp för."""
        if self.at_line() or self._shoal_near():
            return math.inf
        return LEG_EVERY_S if self._here() in PASS_AREAS else 0

    def _off_way(self) -> bool:
        """Går vi vid sidan av vägen mot kanten i ett pass (`COURSE_OFF`)?"""
        if self._here() not in PASS_AREAS or (leg := self._leg()) is None:
            return False
        nav, st = self._nav(), self.own.state
        return st.ordered_speed >= 1 and nav.course_set_t > 0 and \
            abs(angle_diff(nav.route_to_edge(leg)[0], st.ordered_course)) > COURSE_OFF

    def on_leg(self) -> bool:
        """Går vi ett ben vid sidan av vägen genom passet? Det får gå `LEG_S`, och sedan föreslås kursen tillbaka."""
        return self._off_way() and self.now - self._nav().course_set_t < LEG_S

    def hold_course(self) -> bool:
        """I ett pass: ska ingen annan än plottet och navigatören föreslå en gir nu? Sonar följer samma plan som plottets ben: inte
        förrän vi är tillbaka på vägen och hållit den lika länge, och inte vid linjen eller en rygg."""
        return self._here() in PASS_AREAS and (self._off_way() or self.leg_gap() == math.inf
                                               or self.now - self._nav().course_set_t < LEG_EVERY_S)

    def _ridge(self) -> bool:
        """Djupet över en rygg i ett steg, ur kortet `RIDGE_NM` framåt, och ned igen när den är passerad. Navigatörens vanliga
        varning ser bara någon sjömil och hade tagit oss upp fem gånger. Sant om något föreslogs."""
        nav, st = self._nav(), self.own.state
        chart = self.game.knowledge.bathymetry
        self.deep_m = min(QUIET_M, max(self.deep_m, st.ordered_depth))
        if chart is None or st.ordered_depth <= PERISCOPE_DEPTH or st.ordered_astern:
            return False
        sigma = nav.uncertainty()
        near = max(0.6, st.speed / 10) + sigma + RIDGE_NEAR_NM
        x, y = nav.position_estimate()
        side, b = max(RIDGE_SIDE_NM, sigma), math.radians(st.ordered_course)
        ahead = []                                  # (djupet, avståndet) längs kursen, det grundaste på bredden
        for i in range(int(RIDGE_NM / 0.2) + 1):
            d = i * 0.2
            px, py = x + d * math.sin(b), y + d * math.cos(b)
            if not (0 <= px <= self.area_nm and 0 <= py <= self.area_nm):
                break
            ahead.append((min(chart.depth_at(px + s * math.cos(b), py - s * math.sin(b)) for s in (-side, 0.0, side)), d))
        if not ahead:
            return False
        shoal, dist = min(ahead)
        clear = int(min(nav._over(shoal), self.hull_depth()))
        up = max(clear - RIDGE_SPARE_M, PERISCOPE_DEPTH)
        if nav._over(min(ahead[:int(near / 0.2) + 1])[0]) < st.ordered_depth:
            return up > PERISCOPE_DEPTH and self.suggest(
                "pass_ridge", "passage.suggest.ridge", {"shoal": round(shoal, -1), "dist": dist, "depth": up},
                order=f"djup {up}", cooldown=1200, level=Level.MISSION, follows=PLAN)
        deep = min(self.deep_m, clear)
        lifted = self.now - self._suggested.get("pass_ridge", -10**9) < HOLD_S      # upp för ryggen nyss: inte ned igen en minut senare
        if not lifted and not self._off_way() and deep >= max(st.ordered_depth + DEEP_GAIN_M, self.deep_m - DEEP_NEAR_M):       # i ett steg, inte vartefter
            return self.suggest("pass_deep", "passage.suggest.deep", {"depth": deep}, order=f"djup {deep}", cooldown=1200,
                                level=Level.MISSION, follows=(PLAN, "nav.suggest.shoal"))
        return False

    def _gap(self) -> None:
        """Luckan: ett handelsfartyg nära oss när vi går över hydrofonlinjen dränker den i sitt buller, åt vilket håll det än
        går. Navigatören räknar ur plottets lösning var det är då, och föreslår farten som tar oss över närmast det. På djupet
        hörs fartygen sent, så lösningen är ofta osäker: då säger han det."""
        k, leg, st = self.game.knowledge, self._leg(), self.own.state
        line = k.waypoints.get(LINE_MARK)
        if leg is None or line is None:
            return
        out = {"N": 0.0, "E": 90.0, "S": 180.0, "W": 270.0}[leg.sides[0]]
        x, y = self._nav().position_estimate()
        left = self._to_line()
        top = int(self.own.max_speed())                             # smygmotorn går bara 5 knop
        if left <= -PAST_LINE_NM:                                   # förbi linjen: luckan är inget skäl att gå långsamt längre
            if 1 <= st.ordered_speed < QUIET_KN <= top and not st.ordered_astern:
                self.suggest("pass_on", "passage.suggest.on", {"speed": QUIET_KN}, order=f"fart {QUIET_KN}", cooldown=1800,
                             level=Level.MISSION, follows=PLAN)
            return
        turn = angle_diff(st.ordered_course, out)
        if abs(turn) > GAP_TURN:
            return
        run = left / math.cos(math.radians(turn))                   # så långt har vi kvar till linjen på kursen vi håller
        px, py = x + run * math.sin(math.radians(st.ordered_course)), y + run * math.cos(math.radians(st.ordered_course))
        best = None
        for tr in k.tracks.values():
            sol = tr.solution
            if sol is None or not tr.held or "handelsfartyg" not in (tr.classification or "") or \
                    sol.quality < Quality.OSAKER or self.now - sol.t > 300:
                continue
            sx, sy, vx, vy = sol.state
            age = (self.now - sol.t_ref) / 3600
            sx, sy = sx + vx * age, sy + vy * age

            def near(kn: float) -> float:
                """Avståndet till fartyget när vi är vid linjen i farten `kn`."""
                return distance(px, py, sx + vx * run / kn, sy + vy * run / kn)
            now_nm = near(st.ordered_speed) if st.ordered_speed >= 1 else math.inf
            for kn in range(GAP_KN[0], min(GAP_KN[1], top) + 1):
                if run / kn * 3600 >= GAP_AHEAD_S and (d := near(kn)) <= GAP_NEAR_NM and (best is None or d < best[0]):
                    best = (d, tr.designation, kn, sol.quality, now_nm)
        if best is None:
            return
        d, name, kn, quality, now_nm = best
        if d > now_nm - GAP_GAIN_NM:            # som vi går nu är vi redan nära nog: han säger det en gång
            if name != self.gap_told and now_nm <= GAP_NEAR_NM:
                self.gap_told = name
                self.say("passage.gap", {"contact": name, "mins": max(1, round(run / st.ordered_speed * 60)),
                                         "quality": quality.label})
            return
        self.suggest("pass_gap", "passage.suggest.gap",
                     {"contact": name, "mins": max(1, round(run / kn * 60)), "speed": kn, "dist": round(d, 1),
                      "quality": quality.label}, order=f"fart {kn}", cooldown=900, level=Level.MISSION, follows=PLAN)

    def first_refusal(self) -> str | None:
        """Varför staben inte kan ge det första uppdraget (FU1) här och nu, None: den kan."""
        ask = getattr(getattr(self.game.scenario, "theatre", None), "no_first", None)
        if ask is None or self._here() is None or self._here() in PASS_AREAS:
            return "mission"
        return ask(self.world, self.own)

    def first_ready(self) -> bool:
        """Har staben ett lugnt första uppdrag åt oss just nu? Starpom hör efter innan han frågar kaptenen."""
        return self.first_refusal() is None and self.game.scenario.theatre.first_ready(self.world, self.own, *self._nav().position_estimate())

    def first_ice(self) -> bool:
        """Är det första uppdraget här en råk i isen (`sim/isuppdrag.py`)?"""
        return bool(getattr(getattr(self.game.scenario, "theatre", None), "under_ice", False))

    def _first_wanted(self) -> bool:
        from .first_mission import FirstMissionOfficer
        return self.game.station(FirstMissionOfficer).wanted

    def _first_mission(self) -> bool:
        """Vill kaptenen ha det första uppdraget ger staben det i stället för en vanlig uppgift. Sant om ordern är given."""
        from .first_mission import FirstMissionOfficer
        xo = self.game.station(FirstMissionOfficer)
        if not xo.wanted:
            return False
        if self.game.knowledge.order_tasks_t >= self.now - FIRST_STARTS_S and xo._ours() is not None:
            return True                         # ordern är given: starpom börjar strax
        why, msgs = (self.first_refusal(), [])
        if why is None:
            nav = self._nav()
            why, msgs = self.game.scenario.theatre.first_orders(self.world, self.own, (*nav.position_estimate(), nav.uncertainty()))
        if why is not None:
            xo.refused(why)
        for msg in msgs:
            self.game.station(RadioStation).relayed(msg)
        return why is None or why == "none"

    def _shown_around(self) -> bool:
        """Den nya kaptenen får båten visad (rundturen, manöverprovet): stabens första uppgift (9.2) väntar tills det är klart,
        högst `SHOWN_S`. Har han sagt ja till det första uppdraget väntar det inte på resten."""
        from .harbor_officer import HarborOfficer
        may_wait = getattr(self.game.scenario.theatre, "order_may_wait", None)
        return not self._first_wanted() and may_wait is not None and self.now < self.orders_t - ORDERS_S + SHOWN_S and may_wait(self.own) \
            and self.game.station(HarborOfficer).showing()

    def move_out(self, to: str, until: float) -> None:
        """Staben omplacerar båten (A4, `sim.net.Room.move_out`): ordern på radion genast, och starpom för den ut därifrån
        den är, med överfarten till grannområdet `to`. Kaptenen får varken veta vem som begärt det eller att andra frågats."""
        here, sc = self._here(), self.game.scenario
        if here is None or here in PASS_AREAS or sc.theatre is None or leg(here, to) is None:
            return
        self.moved = until
        if self.leaving is not None:            # redan på väg ut, dit kaptenen själv skulle
            return
        sc.theatre.moved_out(self.own, to)
        self.game.station(RadioStation).relayed(RadioMessage(
            f"FRÅN HUVUDSTABEN. {sc.boat_name} OMPLACERAS TILL {AREA_NAMES[to].upper()} OMEDELBART. STARPOM FÖR BÅTEN DIT. "
            "PATRULLEN FORTSÄTTER DÄR.", {"tasks": (TASK,), "transfer": to}))
        mode = DEEP if self._leg().gate is not None else None
        self.leaving = (self.now + MOVED_S, mode)
        self.game.say(Role.XO, "passage.leaving", {"to": to, "mode": mode, "moved": True}, kind="ack")

    def _depart(self, mode: str | None) -> None:
        """Ut ur havet: utfallet är båtens eget, och resan räknas ur valet och fröet (`overfart.resolve`)."""
        w = self.world
        if self._here() in PASS_AREAS:              # genom ett spelat pass (V4)
            trip = through(self._here(), self.game.knowledge.transfer, self.game.scenario.arrival or {},
                           self.game.scenario.theatre.detected(w, self.own), self.chased, self.game.rng_for("överfart"), loud=self.loud_told)
            w.end("transferred", boat=self.own.id, trip=trip)
            return
        hunted = any(w._hunting_us(ai, boat=self.own) for ai in w.ais)
        to, rng = self.game.knowledge.transfer, self.game.rng_for("överfart")
        trip = resolve(self._here(), to, mode, hunted, rng) if self._plays() is None else into(self._here(), to, hunted, rng)
        if self.moved is not None:
            trip["moved"] = self.moved          # lobbyn och klienten: omplacerad, och till när (A4)
        w.end("transferred", boat=self.own.id, trip=trip)

    def _trial_done(self) -> None:
        """Provturen är anmäld: bevakningsfartyget lämnar stabens nästa order, en gång (hamnen har ingen skådeplats)."""
        if self.trial_told or self._here() != "kola" or self.game.knowledge.transfer is not None:
            return
        goal = self.world.goal(TrialGoal)
        t = goal.done.get(self.own.id) if goal is not None else None
        if t is None or self.now < t:
            return
        self.trial_told = True
        name = self.game.scenario.boat_name
        self.game.station(RadioStation).relayed(RadioMessage(
            f"FRÅN STABEN, NORRA FLOTTAN, GENOM SKR-112. PROVTUREN GODKÄND. {name} GÅR TILL "
            f"{AREA_NAMES[TRIAL_NEXT].upper()} OCH VIDARE MOT KARIBIEN. LÄMNA BARENTS HAV VID "
            f"{leg('kola', TRIAL_NEXT).edge.upper()} I UNDERVATTENSLÄGE. STRIDSTORPEDER TAS OMBORD FRÅN "
            "BASFARTYGET PÅ VÄGEN.", {"tasks": (TASK,), "transfer": TRIAL_NEXT}))

    def _steer(self, leg: Leg) -> None:
        """Kursen mot kanten, och vid den `överfart`. Inte medan de har oss eller en torped går."""
        k, nav, st = self.game.knowledge, self._nav(), self.own.state
        if k.hunted(self.now) or k.torpedo_alarm(self.now):
            return
        to = k.transfer
        if self._at_edge(leg):
            if self.own.depth <= PERISCOPE_DEPTH:
                depth = self.dive_depth(DIVE_M)
                if depth is not None:
                    self.suggest("passage_dive", "passage.suggest.dive", {"to": to, "depth": depth},
                                 order=f"djup {depth}", cooldown=READY_EVERY_S, level=Level.MISSION, follows="passage.")
                return
            self.suggest("passage_go", "passage.suggest.go", {"to": to, "edge": leg.edge}, order="överfart",
                         cooldown=READY_EVERY_S, level=Level.MISSION, follows="passage.")
            return
        if nav.vak is not None or self.now % 60:        # på väg till en öppning; och vägen räknas en gång i minuten
            return
        course, dist = nav.route_to_edge(leg)
        in_pass = self._here() in PASS_AREAS
        if self.on_leg() and not self.at_line():    # ett ben på gång: kursen tillbaka när det är klart, vid linjen genast
            return
        order, speed = nav.exit_order(course, dist)
        kn = min(START_KN, int(self.own.max_speed()))   # på smygmotorn 5: "fart 8" nekas där, och båten låg kvar utan fart
        if speed is None and st.ordered_speed < 1 and kn >= 1:
            order, speed = f"{order}, fart {kn}", kn
        if speed is None and abs(angle_diff(course, st.ordered_course)) <= COURSE_OFF:
            return
        self.suggest("passage_course", "passage.suggest.course",
                     {"to": to, "course": round(course) % 360, "dist": dist, "edge": leg.edge, "speed": speed,
                      **({"back": True} if in_pass and nav.course_set_t > 0 else {})},
                     order=order, cooldown=LEG_S if in_pass else COURSE_EVERY_S,
                     level=Level.MISSION, follows=(PLAN, "plot.suggest") if in_pass else "")

    def _report_arrival(self) -> None:
        bag = self.game.scenario.arrival
        if bag.get("rebuilt"):                  # havet byggdes om på världens dag (V2): ingen överfart
            day = day_now(first_day(self.game.scenario), self.game.start_clock, self.now)
            self.game.say(Role.XO, "passage.rebuilt", {"day": day, "boat": self.game.scenario.boat_name,
                                                       "renamed": bag.get("renamed")})
            return
        if self._here() in PASS_AREAS:
            leg_out = self._leg()
            self.game.say(Role.XO, "passage.pass_in", {
                "area": self._here(), "to": self.game.knowledge.transfer, "edge": leg_out.edge,
                "dist": self._nav().route_to_edge(leg_out)[1], "waited": bool(bag.get("waited"))})
            return
        if bag["from"] in PASS_AREAS:           # vi spelade oss igenom: bara det vi själva märkte (`through`)
            self.game.say(Role.XO, "passage.passed", {
                "gate": bag["from"], "from": bag["origin"], "to": bag["to"], "heard": bag["noticed"],
                "loud": bool(bag.get("loud")),
                "boat": self.game.scenario.boat_name, "renamed": bag.get("renamed"), "bound": bag.get("bound"),
                "waited": bool(bag.get("waited"))})
            return
        gate = leg(bag["from"], bag["to"]).gate
        self.game.say(Role.XO, "passage.arrived", {
            "from": bag["from"], "to": bag["to"], "mode": bag["mode"] if gate else None,
            "heard": bag["detected"], "boat": self.game.scenario.boat_name, "renamed": bag.get("renamed"),
            "armed": bag["from"] == "kola", "bound": bag.get("bound"), "waited": bool(bag.get("waited"))})

    def overview_items(self) -> list:
        leg = self._leg()
        if leg is None:
            return []
        to = AREA_NAMES[self.game.knowledge.transfer]
        if self._at_edge(leg):
            return [Line("UPPDRAG", "Överfart", f"{to}, vi är vid {leg.edge}", "info")]
        dist = self._nav().route_to_edge(leg)[1]
        return [Line("UPPDRAG", "Överfart", f"{to}, {nm(dist)} nm till {leg.edge}", "info")]


# --------------------------------------------------------------------------- fraser
def _gate(d: dict):
    return leg(d["from"], d["to"]).gate


def _refused(d: dict) -> str:
    match d["why"]:
        case "order":
            return "Kapten, vi har ingen order till ett annat område. Staben ger den, eller begär den: `begär norska havet`."
        case "far":
            return (f"Kapten, vi är inte framme vid {d['edge']} än. Det är {nm(d['dist'])} sjömil dit, kurs "
                    f"{fmt_course(d['course'])}.")
        case "shallow":
            return "Kapten, vi lämnar området i undervattensläge. Dyk först."
        case "torpedo":
            return "Kapten, inte med en torped i vattnet."
    return "Kapten, de har oss. Vi måste skaka av dem innan vi går, annars följer de med."


def _ask(d: dict) -> str:
    return (f"Kapten, starpom. Passet är bevakat. Djupt och långsamt, eller fort? Djupt hörs vi mindre. Jag föreslår "
            "djupt och långsamt; nej betyder fort.")


def _leaving(d: dict) -> str:
    how = {DEEP: " Vi går djupt och långsamt genom passet.", FAST: " Vi går fort genom passet."}.get(d["mode"], "")
    if d.get("gate"):
        how = f" Jag ringer er vid {AREA_NAMES[d['gate']]}."
    start = "Kapten, starpom. Staben omplacerar oss." if d.get("moved") else "Uppfattat, kapten."
    return (f"{start} Vi lämnar området och går mot {AREA_NAMES[d['to']]}.{how} Jag tar "
            "befälet, gå ni och vila.")


def _arrived(d: dict) -> str:
    parts = [f"Kapten, starpom. Lägesrapport. Överfarten från {AREA_NAMES[d['from']]} är klar."]
    if d["mode"] is not None:
        how = "djupt och långsamt" if d["mode"] == DEEP else "fort"
        parts.append(f"Vi gick {how} genom {_gate(d).name}.")
    if d["heard"]:
        parts.append("Sonar hörde pingar och en ubåts propeller efter oss på vägen: räkna med att de vet att vi kommer, "
                     "och att någon ligger akterut.")
    else:
        parts.append("Vi har inte märkt att någon hört oss.")
    if d["armed"]:
        parts.append("Stridstorpederna är ombord från basfartyget, och alla tuber är laddade.")
    if d["renamed"]:
        parts.append(f"Staben har gett oss nytt nummer: vi är {d['boat']}, för det finns redan en {d['renamed']} här.")
    if d["waited"]:
        parts.append("Vi fick vänta vid kanten tills staben släppte in oss.")
    parts.append(f"Vi är i {AREA_NAMES[d['to']]}, vid kanten, på 80 meter."
                 + (f" Därifrån ska vi vidare mot {AREA_NAMES[d['bound']]}." if d["bound"] else ""))
    return " ".join(parts)


def _pass_in(d: dict) -> str:
    return (f"Kapten, starpom. Lägesrapport. Vi är framme vid {AREA_NAMES[d['area']]}, på 80 meter. "
            + ("Vi fick vänta vid kanten tills staben släppte in oss. " if d["waited"] else "")
            + f"Vi ska igenom till {AREA_NAMES[d['to']]}, ut vid {d['edge']}, {nm(d['dist'])} sjömil härifrån. Fienden kan ha "
            "hydrofoner tvärs passet ungefär halvvägs, men staben är inte säker. Går vi fort hörs vi på flera sjömil, och då hinner "
            "de lägga sig framför oss. Hör de oss: sakta, gå djupt och byt kurs.")


def _passed(d: dict) -> str:
    parts = [f"Kapten, starpom. Lägesrapport. Vi är genom {AREA_NAMES[d['gate']]}, och överfarten"
             + (f" från {AREA_NAMES[d['from']]}" if d["from"] else "") + " är klar."]
    parts.append(("De jagade oss i passet, troligen för att de hörde farten: räkna med att de vet att vi kommer." if d.get("loud") else
                  "De jagade oss i passet: räkna med att de vet att vi kommer.") if d["heard"] else
                 "Vi har inte märkt att någon hört oss.")
    if d["renamed"]:
        parts.append(f"Staben har gett oss nytt nummer: vi är {d['boat']}, för det finns redan en {d['renamed']} här.")
    if d["waited"]:
        parts.append("Vi fick vänta vid kanten tills staben släppte in oss.")
    parts.append(f"Vi är i {AREA_NAMES[d['to']]}, vid kanten, på 80 meter."
                 + (f" Därifrån ska vi vidare mot {AREA_NAMES[d['bound']]}." if d["bound"] else ""))
    return " ".join(parts)


def _rebuilt(d: dict) -> str:
    return (f"Kapten, starpom. Staben har flyttat oss medan ni var borta. Det är den {day_words(d['day'])}."
            + (f" Vi har fått nytt nummer: vi är {d['boat']}, för det finns redan en {d['renamed']}." if d["renamed"] else ""))


PHRASES = {
    "crisis.relief": lambda d: "Kapten, starpom. Då blir det inget krig. Karlarna sjunger i förliga avdelningen, och jag låter "
    "dem hållas. Vi går hem.",
    "crisis.relief_quiet": lambda d: "Kapten, starpom. Då blir det inget krig. Men de söker efter oss än. Jag säger det tyst till "
    "avdelningarna.",
    "crisis.war": lambda d: "Kapten, starpom. Det är krig. Jag har sagt det till besättningen, och ingen sade ett ord. Från och "
    "med nu skjuter de för att sänka oss.",
    "passage.refused": _refused,
    "passage.ask": _ask,
    "passage.leaving": _leaving,
    "passage.arrived": _arrived,
    "passage.rebuilt": _rebuilt,
    "passage.pass_in": _pass_in,
    "passage.passed": _passed,
    "passage.speed_heard": lambda d: f"Kapten, starpom. Det var troligen farten de hörde: vi har gått {d['speed']} knop. "
    + ("Håll farten nere, gå djupt och byt kurs, så tappar de oss." if d.get("slowed") else
       "Sakta, gå djupt och byt kurs, så tappar de oss."),
    "passage.suggest.quiet": lambda d: "Kapten, starpom. Djupt och långsamt genom passet hörs vi minst. Föreslår smygmotor, "
    f"djup {d['depth']} meter, fart {d['speed']} knop.",
    "passage.gap": lambda d: f"Kapten, navigatören. Som vi går nu är handelsfartyget {d['contact']} nära oss när vi går över "
    f"platsen för hydrofonlinjen, om {d['mins']} minuter. Bedömningen är {d['quality']}. Håller vi farten drunknar vi i dess buller.",
    "passage.suggest.gap": lambda d: f"Kapten, navigatören. Går vi {d['speed']} knop är handelsfartyget {d['contact']} nära oss "
    f"när vi går över platsen för hydrofonlinjen, om {d['mins']} minuter: då drunknar vi i dess buller. Bedömningen är "
    f"{d['quality']}. Föreslår fart {d['speed']} knop.",
    "passage.suggest.on": lambda d: "Kapten, navigatören. Vi är förbi platsen för hydrofonlinjen. "
    f"Föreslår fart {d['speed']} knop, så kommer vi fortare ur passet.",
    "passage.suggest.ridge": lambda d: f"Kapten, navigatören. En rygg ligger tvärs vår väg: kortet visar {d['shoal']:.0f} meter som "
    f"grundast, {nm(d['dist'])} sjömil framåt. Föreslår djup {d['depth']} meter över hela ryggen.",
    "passage.suggest.deep": lambda d: "Kapten, navigatören. Kortet visar djupt vatten igen. "
    f"Föreslår djup {d['depth']} meter, där hörs vi minst.",
    "passage.suggest.course": lambda d: f"Kapten, navigatören. {'Tillbaka på vår väg. ' if d.get('back') else ''}Vägen till {AREA_NAMES[d['to']]} går ut vid {d['edge']}, "
    f"{nm(d['dist'])} sjömil bort. Föreslår kurs {fmt_course(d['course'])}"
    + (f", fart {d['speed']} knop." if d["speed"] else "."),
    "passage.suggest.dive": lambda d: f"Kapten, navigatören. Vi är vid kanten mot {AREA_NAMES[d['to']]} men måste gå ut i "
    f"undervattensläge. Föreslår djup {d['depth']} meter.",
    "passage.suggest.go": lambda d: f"Kapten, navigatören. Vi är framme vid {d['edge']}. Föreslår att vi börjar överfarten "
    f"till {AREA_NAMES[d['to']]}.",
}
phrases.register(PHRASES)


def _refused_ru(d: dict) -> str:
    return {"order": f"{R.CAPTAIN}, приказа о переходе в другой район нет.",
            "far": f"{R.CAPTAIN}, штурман. До границы района ещё идти.",
            "shallow": f"{R.CAPTAIN}, выходим только в подводном положении.",
            "torpedo": f"{R.CAPTAIN}, торпеда в воде, выходить нельзя."}.get(
                d["why"], f"{R.CAPTAIN}, противник держит контакт. Сначала надо оторваться.")


def _arrived_ru(d: dict) -> str:
    return (f"{R.CAPTAIN}, старпом. Докладываю обстановку. Переход окончен. "
            + ("В пути нас, вероятно, обнаружили." if d["heard"] else "Признаков обнаружения нет.")
            + f" Район: {AREA_RU[d['to']]}.")


RU_PHRASES = {
    "crisis.relief": lambda d: f"{R.CAPTAIN}, старпом. Войны не будет. Идём домой.",
    "crisis.relief_quiet": lambda d: f"{R.CAPTAIN}, старпом. Войны не будет. Но нас ещё ищут.",
    "crisis.war": lambda d: f"{R.CAPTAIN}, старпом. Война. Экипаж оповещён.",
    "passage.refused": _refused_ru,
    "passage.ask": lambda d: f"{R.CAPTAIN}, старпом. Рубеж охраняется. Глубоко и медленно, или полным ходом? Предлагаю "
    "глубоко и медленно.",
    "passage.leaving": lambda d: f"Есть. Начинаем переход. Командование принял, отдыхайте, "
    "товарищ командир.",
    "passage.arrived": _arrived_ru,
    "passage.rebuilt": lambda d: f"{R.CAPTAIN}, старпом. Пока вас не было, штаб перевёл нас в другую точку района.",
    "passage.pass_in": lambda d: f"{R.CAPTAIN}, старпом. Докладываю обстановку. Подошли к рубежу. Противник, возможно, "
    "поставил гидрофоны поперёк прохода. На большой скорости нас услышат издалека и перехватят.",
    "passage.passed": lambda d: f"{R.CAPTAIN}, старпом. Докладываю обстановку. Рубеж пройден. "
    + ("Нас преследовали: противник, вероятно, знает о нас." if d["heard"] else "Признаков обнаружения нет.")
    + f" Район: {AREA_RU[d['to']]}.",
    "passage.speed_heard": lambda d: f"{R.CAPTAIN}, старпом. Нас, вероятно, услышали из-за скорости: шли "
    f"{R.count(d['speed'], R.KNOT)}. {'Не прибавлять ход' if d.get('slowed') else 'Сбавить ход'}, уйти на глубину и сменить курс.",
    "passage.suggest.quiet": lambda d: f"{R.CAPTAIN}, старпом. Предлагаю пройти рубеж глубоко и медленно, на электромоторе, "
    f"глубина {R.count(d['depth'], R.METER)}.",
    "passage.gap": lambda d: f"{R.CAPTAIN}, штурман. Торговое судно, {R.contact(d['contact'])}, пройдёт рядом с нами над "
    f"линией гидрофонов. Предлагаю держать скорость.",
    "passage.suggest.gap": lambda d: f"{R.CAPTAIN}, штурман. Торговое судно, {R.contact(d['contact'])}, пройдёт рядом с нами над "
    f"линией гидрофонов. Предлагаю скорость {R.count(d['speed'], R.KNOT)}, пройти под его шумом.",
    "passage.suggest.on": lambda d: f"{R.CAPTAIN}, штурман. Прошли линию гидрофонов. "
    f"Предлагаю скорость {R.count(d['speed'], R.KNOT)}.",
    "passage.suggest.ridge": lambda d: f"{R.CAPTAIN}, штурман. Впереди подводный хребет. Предлагаю глубину "
    f"{R.count(d['depth'], R.METER)}.",
    "passage.suggest.deep": lambda d: f"{R.CAPTAIN}, штурман. Впереди снова глубоко. Предлагаю глубину "
    f"{R.count(d['depth'], R.METER)}.",
    "passage.suggest.course": lambda d: f"{R.CAPTAIN}, штурман. Предлагаю курс {R.course(d['course'])} к границе района.",
    "passage.suggest.dive": lambda d: f"{R.CAPTAIN}, штурман. Граница района. Предлагаю погружение на глубину "
    f"{R.count(d['depth'], R.METER, 'acc')}.",
    "passage.suggest.go": lambda d: f"{R.CAPTAIN}, штурман. Вышли на границу района. Предлагаю начать переход.",
}
phrases.register_ru(RU_PHRASES)
