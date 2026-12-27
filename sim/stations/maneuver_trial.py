"""Manöverprovet (H2): starpom provar båten med kaptenen där den är, i det hav han valt.

När rundturen är slut, eller avböjd, frågar starpom en gång om vi ska göra ett manöverprov (`harbor_officer.py` håller
ordning på vad som erbjudits); ordet `manöverprov` startar det när som helst. Ett moment i taget: farten, en gir, stopp och
back, ett nytt djup, tyst gång, periskopdjup och en fix, och tillbaka till djupet och kursen vi hade. Under isen är det
isekolodet i stället för periskopet. Varje moment är ett förslag med ordern som behövs, och bockas av ur egna instrument;
`nej` hoppar över det och `manöverprov slut` avslutar.

Provet är inget uppdrag: patrullen, stabens order och klockan går som vanligt, inget räknas i utfallet, och inget moment
gäller vapen eller radio. Det slutar med en rad ("Vi tar provet en annan gång") när något händer (`trouble`: ett larm,
jakten, en torped, ett hot inom `NEAR_NM`), när starpom tar befälet, eller när en egen order visar att kaptenen gör annat.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..advice import Level
from .. import phrases
from .. import russian as R
from ..crew import Role
from ..events import OrderIssued, ReportDelivered
from ..geo import angle_diff, norm360
from ..orders import CommandSpec, DeclineSuggestion, Order
from ..overview import Line
from ..ownship import PERISCOPE_DEPTH
from ..reports import Quality
from .base import Station
from .engineering import EmergencyBlow, ReactorOrder, SetPropulsion
from .navigation import AttackApproach, GoToOpening, GoToStation, GoToWait, NavigationStation, SetCourse, SetDepth, \
    SetSpeed, SettleOnBottom, SteerTo, TakeFix
from .navigation.common import FollowContact, FollowFairway, IceReport
from .passage import PassChoice, Transit
from .radio.common import SendReport
from .sonar_room import ActivePing
from .starpom import FirstOfficer
from .torpedo_room import LaunchDecoy
from .trim import Hover

ORDER = "manöverprov"
NEAR_NM = 4.0               # ett hot så nära (plottets lösning, minst osäker): inget prov
TURNED = ("crisis.war", "crisis.relief", "crisis.relief_quiet")     # starpom säger att kriget eller avtalet kommit
CALM_S = 300                # så länge efter ett larm erbjuds eller börjar inget prov
PAUSE_S = 6                 # mellan två moment: stationen hinner säga sitt
ANSWER_S = 8                # isekolodets svar
REMIND_S = 120              # momentet föreslås en gång till
ORDER_WAIT_S = 300          # kaptenen har inte gett ordern: han gör annat
STEP_MAX_S = 240            # ordern är given men momentet blir inte klart: nästa
VETO_WAIT_S = 150           # någon i besättningen säger nej till ordern (nyss beordrade ned …): så länge väntar vi
TRIAL_KN = 7
TURNS = (45, -45, 90, -90, 135, -135, 180)
DEPTH_STEP_M = 20
SHALLOWEST_M = 40           # ett nytt djup grundare än så är nästan periskopdjup

# en order av de här slagen visar att kaptenen gör annat än momentet (`Step.accepts` undantaget); frågor gör det inte
MANEUVERS: tuple[type[Order], ...] = (
    SetCourse, SetSpeed, SetDepth, SetPropulsion, ReactorOrder, SteerTo, AttackApproach, FollowContact, FollowFairway,
    GoToOpening, GoToStation, GoToWait, SettleOnBottom, Hover, EmergencyBlow, ActivePing, LaunchDecoy, SendReport, Transit,
    PassChoice)


@dataclass(frozen=True)
class ManeuverTrial(Order):
    """Börja manöverprovet (eller säg momentet igen)."""


@dataclass(frozen=True)
class ManeuverTrialEnd(Order):
    """Avsluta manöverprovet."""


# momenten i tur och ordning, och orderna som hör till dem
STEPS: tuple[str, ...] = ("fart", "gir", "stopp", "back", "djup", "tyst", "periskop", "fix", "åter")
ICE_STEPS: tuple[str, ...] = ("fart", "gir", "stopp", "back", "djup", "tyst", "is", "åter")
ACCEPTS: dict[str, tuple[type[Order], ...]] = {
    "fart": (SetSpeed,), "gir": (SetCourse, SetSpeed), "stopp": (SetSpeed,), "back": (SetSpeed,),
    "djup": (SetDepth, SetSpeed), "tyst": (SetPropulsion, SetSpeed), "periskop": (SetDepth, SetSpeed),
    "fix": (TakeFix, SetSpeed), "is": (IceReport, SetSpeed), "åter": (SetPropulsion, SetSpeed, SetCourse, SetDepth),
}
# ordern som bockar av momentet (de andra i `ACCEPTS` stör det inte)
NEEDS: dict[str, type[Order]] = {
    "fart": SetSpeed, "gir": SetCourse, "stopp": SetSpeed, "back": SetSpeed, "djup": SetDepth, "tyst": SetPropulsion,
    "periskop": SetDepth, "fix": TakeFix, "is": IceReport, "åter": SetDepth,
}


class ManeuverTrialOfficer(Station):
    role = Role.XO
    COMMANDS = [
        CommandSpec(r"(?:manöverprov|manoverprov|manöverprovet|manoverprovet)", lambda m: ManeuverTrial(),
                    "manöverprov (prova båten, ett moment i taget)"),
        CommandSpec(r"(?:manöverprov|manoverprov|manöverprovet|manoverprovet) slut|"
                    r"(?:avsluta|avbryt) (?:manöverprov|manoverprov|manöverprovet|manoverprovet)",
                    lambda m: ManeuverTrialEnd()),
    ]

    def __init__(self, game):
        super().__init__(game)
        self.step: int | None = None            # momentet, None: inget prov
        self.step_t = 0
        self.order: str | None = None           # ordern momentet föreslår (None: inte föreslagen än)
        self.given_t: int | None = None         # kaptenen gav momentets order
        self.started_t = 0
        self.before: dict | None = None         # farten, kursen, djupet och maskinen när provet började
        self.alarm_t = -10**9                   # besättningens senaste larm, eller när kriget eller avtalet kom

    def attach(self, bus) -> None:
        super().attach(bus)
        bus.subscribe(ReportDelivered, self._on_report)

    def _on_report(self, e: ReportDelivered) -> None:
        # ett telegram är ingen fara (9.2: ordern vid inträdet), men vändpunkten avbryter (`passage._on_delivered`)
        if e.report.alarm and e.report.type != "radio.message" or e.report.type in TURNED:
            self.alarm_t = e.t

    # --- läget ------------------------------------------------------------------
    @property
    def steps(self) -> tuple[str, ...]:
        return ICE_STEPS if self.ice_above() else STEPS

    @property
    def active(self) -> bool:
        return self.step is not None

    def _adef(self):
        """Havsområdet ordern gäller (None: inget av världens hav; krigspatrullens `Theatre` har inget område)."""
        sc = self.game.scenario
        return getattr(sc.theatre, "adef", None) if sc is not None else None

    def ice_above(self) -> bool:
        """Ligger isen över oss i hela området (ordern säger det), eller nu (isekolodet)?"""
        a = self._adef()
        return a is not None and a.ice is not None or self._nav().under_ice()

    def _nav(self) -> NavigationStation:
        return self.game.station(NavigationStation)

    def trouble(self, since: int, but: str | None = None, alarm_t: int | None = None, sure: bool = False) -> bool:
        """Har något hänt sedan `since` som är viktigare än att visa eller prova båten: ett larm (också nära pingar), kriget
        eller avtalet, tecken på att de har oss, en torped, eller ett hot nära (inte kontakten `but`: den vi
        själva går mot; `sure`: bara klassade örlogsfartyg)? Bara det besättningen vet. `alarm_t`: senaste larmet som den som
        frågar räknar det."""
        k, now = self.game.knowledge, self.now
        if (self.alarm_t if alarm_t is None else alarm_t) >= since or k.hunted(now) or k.torpedo_alarm(now):
            return True
        return any(t.threat and (not sure or t.warship) and t.designation != but and t.solution is not None and t.solution.quality > Quality.DALIG
                   and t.solution.range_nm <= NEAR_NM for t in k.tracks.values())

    def warship_heard(self) -> bool:
        """Hör sonar ett klassat örlogsfartyg just nu?"""
        return any(t.held and t.warship and not t.sunk and not t.friendly for t in self.game.knowledge.tracks.values())

    def overview_items(self) -> list:
        if self.step is None:
            return []
        name = self.steps[self.step]
        return [Line("UPPDRAG", "Manöverprov", f"{NAMES[name]}, {self.step + 1} av {len(self.steps)}", "info")]

    # --- order ------------------------------------------------------------------
    def intercept(self, order: Order) -> bool:
        if isinstance(order, DeclineSuggestion) and self.step is not None:
            sug = self.game.active_suggestion()
            if sug is not None and sug[0] == self.order:
                self._next()                    # nej: nästa moment
        return False

    def _on_order_issued(self, e: OrderIssued) -> None:
        if self.step is not None and e.by == "captain":
            name = self.steps[self.step]
            if isinstance(e.order, SetSpeed if self._speed_only(name) else NEEDS[name]):
                self.given_t = e.t
            down = name == "periskop" and isinstance(e.order, SetDepth) and e.order.depth > PERISCOPE_DEPTH
            if e.order.WEAPON or down or isinstance(e.order, MANEUVERS) and not isinstance(e.order, ACCEPTS[name]):
                self._stop("trial.another_time")
        super()._on_order_issued(e)

    def on_order(self, order: Order) -> None:
        if isinstance(order, ManeuverTrialEnd):
            if self.step is None:
                self.say("trial.none")
            else:
                self._stop("trial.ended")
        elif isinstance(order, ManeuverTrial):
            if self.step is not None:
                self._propose(again=True)
            elif why := self._refusal():
                self.say("trial.refused", {"why": why})
            else:
                self._start()

    def _refusal(self) -> str | None:
        """Varför provet inte går att göra nu (nyckel i `WHY`)."""
        if self.own.sys.moored:
            return "quay"
        if self._adef() is None:
            return "mission"
        if self.game.station(FirstOfficer).in_command:
            return "command"
        if self.trouble(self.now - CALM_S):
            return "trouble"
        if self.own.surfaced or self.own.state.depth <= PERISCOPE_DEPTH:
            return "surface"
        return None

    def ready(self) -> bool:
        """Kan provet erbjudas nu (`HarborOfficer`)?"""
        return self.step is None and self._refusal() is None

    def _start(self) -> None:
        s = self.own.state
        self.before = {"speed": round(s.ordered_speed) if not s.ordered_astern and s.ordered_speed >= 1 else 5,
                       "course": round(s.ordered_course) % 360, "depth": round(s.ordered_depth),
                       "turbine": self.own.sys.propulsion == "turbine"}
        self.started_t = self.now
        self.say("trial.start", {"n": len(self.steps), "ice": self.ice_above()}, kind="ack")
        self.step = -1
        self._next()

    def _next(self) -> None:
        self.step += 1
        self.step_t, self.order, self.given_t = self.now, None, None
        if self.step >= len(self.steps):
            self.step = None
            self.say("trial.done", {"minutes": max(1, round((self.now - self.started_t) / 60))})

    def _stop(self, type: str) -> None:
        """Slut före slutet: en rad, och förslaget som stod gäller inte längre."""
        sug = self.game.active_suggestion()
        if sug is not None and self.order is not None and sug[0] == self.order:
            self.game.suggestion = None
        self.step, self.order, self.given_t = None, None, None
        self.say(type)

    # --- momenten -----------------------------------------------------------------
    def update(self) -> None:
        if self.step is None:
            return
        if self.trouble(self.started_t) or self.game.station(FirstOfficer).in_command:
            self._stop("trial.another_time")
            return
        t = self.now - self.step_t
        if t < PAUSE_S:
            return
        if self.order is None:
            order = self._order_for(self.steps[self.step])
            if order is None or self.game.suggestion_redundant(order, self.now):
                self._next()                    # går inte här (kortet), eller redan beordrat
            elif any(st.vetoes(order) for st in self.game.stations):
                if t >= VETO_WAIT_S:
                    self._next()
            else:
                self.order = order
                self._propose()
            return
        if self.given_t is None:
            if t >= ORDER_WAIT_S:
                self._stop("trial.another_time")
            elif t >= REMIND_S:
                self._propose(again=True)
            return
        if self._done(self.steps[self.step]) or self.now - self.given_t >= STEP_MAX_S:
            self._next()

    def _propose(self, again: bool = False) -> None:
        if self.order is None:
            return
        name = self.steps[self.step]
        self.suggest(f"trial{self.started_t}:{self.step}{':igen' if again else ''}", "trial.step",
                     {"step": name, "n": self.step + 1, "of": len(self.steps), "try": self.order}, order=self.order,
                     cooldown=3600, level=Level.LESSON)

    def _order_for(self, name: str) -> str | None:
        """Ordern till momentet, ur läget nu (None: det går inte här)."""
        s, b, nav = self.own.state, self.before, self._nav()
        match name:
            case "fart":
                return f"fart {TRIAL_KN if abs(s.ordered_speed - TRIAL_KN) >= 1 else TRIAL_KN - 3}"
            case "gir":
                for a in TURNS:
                    c = round(norm360(s.ordered_course + a)) % 360
                    if nav.course_safe(c) and nav.keeps_depth(c):
                        return f"kurs {c:03d}"
                return None
            case "stopp":
                return "stopp"
            case "back":
                return "back 2"
            case "djup":
                d = s.ordered_depth
                if not self.ice_above() and d - DEPTH_STEP_M >= SHALLOWEST_M:
                    new = d - DEPTH_STEP_M      # uppåt, på väg mot periskopdjup
                else:
                    new = self.dive_depth(round(d + DEPTH_STEP_M)) or 0
                    if new < d + DEPTH_STEP_M / 2:
                        return "fart 5"         # för grunt: bara framåt igen efter backen
                return f"fart 5, djup {new:.0f}"
            case "tyst":
                return "smygmotor, fart 4"
            case "periskop":
                return None if self.warship_heard() else "periskopdjup"      # däruppe syns masterna: bara när sonar är lugn
            case "fix":
                return "fix" if s.depth <= PERISCOPE_DEPTH else None
            case "is":
                return "isekolod"
            case "åter":
                depth = self.dive_depth(b["depth"]) or b["depth"]
                course = b["course"] if nav.course_safe(b["course"]) else round(s.ordered_course) % 360
                return f"{'turbin' if b['turbine'] else 'smygmotor'}, fart {b['speed']}, kurs {course:03d}, djup {depth}"
        return None

    def _speed_only(self, name: str) -> bool:
        """Det nya djupet när det är för grunt för ett: ordern är bara farten framåt (`_order_for`)."""
        return name == "djup" and self.order is not None and "djup" not in self.order

    def _done(self, name: str) -> bool:
        """Är momentet klart, ur egna instrument?"""
        s, given = self.own.state, self.now - self.given_t
        if self._speed_only(name):
            name = "fart"
        match name:
            case "fart":
                return not s.astern and abs(s.speed - s.ordered_speed) < 0.3
            case "gir":
                return abs(angle_diff(s.course, s.ordered_course)) < 2
            case "stopp":
                return s.ordered_speed == 0 and s.speed < 1.9        # nästa stilla: backen tar resten, tyst
            case "back":
                return s.astern and s.speed >= 1.5
            case "tyst":
                return self.own.sys.propulsion == "electric" and given >= ANSWER_S
            case "periskop":
                return s.depth <= PERISCOPE_DEPTH
            case "fix":
                return self._nav().last_fix_t > self.step_t
            case "is":
                return given >= ANSWER_S
        return abs(s.depth - s.ordered_depth) < 3           # djup, åter


# --------------------------------------------------------------------------- fraser
NAMES = {"fart": "farten", "gir": "gir", "stopp": "stopp", "back": "back i maskin", "djup": "nytt djup", "tyst": "tyst gång",
         "periskop": "periskopdjup", "fix": "fix", "is": "isekolodet", "åter": "tillbaka"}
STEP_TEXT = {
    "fart": "Farten. `fart` och knopen: maskin säger när vi är där.",
    "gir": "En gir. `kurs` och tre siffror; navigatören lägger rodret och säger när vi ligger på kursen.",
    "stopp": "Stopp i maskin. Båten glider en stund innan den ligger still, och trimmaren håller djupet.",
    "back": "Back. `back` och knopen: båten svarar trögt akterut.",
    "djup": "Framåt igen, och ett nytt djup. Två order på samma rad går bra, med komma emellan.",
    "tyst": "Tyst gång. Smygmotorn hörs minst men orkar bara några knop: så lyssnar vi bäst.",
    "periskop": "Upp till periskopdjup. Bara när sonar är lugn: däruppe syns masterna.",
    "fix": "En fix i periskopet. Navigatören rättar vår plats på sjökortet, och ringen runt den krymper.",
    "is": "Isekolodet. Under packisen går vi inte till periskopdjup: navigatören mäter isen ovanför och säger till om en öppning. "
          "Då heter ordern `vak`.",
    "åter": "Sista momentet: tillbaka till farten, kursen och djupet vi hade.",
}
TOO_SHALLOW = "Framåt igen. Här är det för grunt för ett nytt djup, så vi håller det vi har."


def _shallow(d: dict) -> bool:
    return d["step"] == "djup" and "djup" not in d.get("try", "djup")


WHY = {
    "quay": "vi ligger vid kajen. Manöverprovet tar vi till sjöss",
    "mission": "manöverprovet tar vi på patrull i världens hav, inte under det här uppdraget",
    "command": "jag har befälet. Ta tillbaka det först, med `jag har befälet`",
    "trouble": "inte nu, vi har annat att göra. Vi tar manöverprovet när det är lugnt",
    "surface": "manöverprovet börjar vi i undervattensläge. Dyk först",
}
PHRASES = {
    "trial.offer": lambda d: "Kapten, starpom. Ska vi göra ett manöverprov där vi är? Ett moment i taget, i ungefär tio "
    "minuter, medan patrullen går som vanligt. Svara ja eller nej; `manöverprov` startar det senare också.",
    "trial.start": lambda d: f"Manöverprov, {d['n']} moment. Jag säger ordern till varje: svara ja, eller skriv den själv. `nej` "
    "hoppar över ett moment, `manöverprov slut` avslutar.",
    "trial.step": lambda d: f"{TOO_SHALLOW if _shallow(d) else STEP_TEXT[d['step']]} (Manöverprov, {d['n']} av {d['of']}.)",
    "trial.done": lambda d: "Manöverprovet är klart, kapten. Båten svarar som den ska, och hon är er.",
    "trial.ended": lambda d: "Uppfattat, manöverprovet är slut. Skriv `manöverprov` när ni vill göra det igen.",
    "trial.another_time": lambda d: "Vi tar provet en annan gång, kapten.",
    "trial.none": lambda d: "Kapten, inget manöverprov pågår. Skriv `manöverprov` så börjar vi.",
    "trial.refused": lambda d: f"Kapten, {WHY[d['why']]}.",
}
phrases.register(PHRASES)

STEP_RU = {
    "fart": "Проверим ход.", "gir": "Проверим поворот.", "stopp": "Проверим стоп.", "back": "Проверим задний ход.",
    "djup": "Проверим изменение глубины.", "tyst": "Проверим малошумный ход.", "periskop": "Проверим всплытие под перископ.",
    "fix": "Определим место.", "is": "Проверим эхоледомер.", "åter": "Возвращаемся на прежний курс и глубину.",
}
RU_PHRASES = {
    "trial.offer": lambda d: f"{R.CAPTAIN}, старпом. Разрешите провести проверку манёвров корабля?",
    "trial.start": lambda d: "Есть. Начинаем проверку манёвров.",
    "trial.step": lambda d: "Проверим передний ход." if _shallow(d) else STEP_RU[d["step"]],
    "trial.done": lambda d: f"{R.CAPTAIN}, проверка манёвров закончена. Корабль управляется нормально.",
    "trial.ended": lambda d: "Есть закончить проверку манёвров.",
    "trial.another_time": lambda d: "Проверку закончим в другой раз, товарищ командир.",
    "trial.none": lambda d: f"{R.CAPTAIN}, проверка манёвров не проводится.",
    "trial.refused": lambda d: f"{R.CAPTAIN}, сейчас проверку манёвров провести не можем.",
}
phrases.register_ru(RU_PHRASES)
