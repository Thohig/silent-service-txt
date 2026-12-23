"""Överfarten (7.7): båten går från världens ena område till nästa (`sim/overfart.py`).

När staben skickat båten vidare (`Knowledge.transfer`, telegrammet från `campaign.WorldTheatre`, eller från
bevakningsfartyget när provturen är anmäld) föreslår navigatören kursen mot kanten mot målet, och vid kanten `överfart`. Går
vägen genom ett bevakat pass frågar starpom en gång: djupt och långsamt (ja), eller fort (nej). Sedan lämnar båten havet
(utfallet `transferred`, bara för den båten) med starpom i befälet, och servern för den till nästa område.

Framme (`Boarded` med `Scenario.arrival`, packningen) håller starpom lägesrapporten: hur det gick i passet och var vi är.
Har havet byggts om på världens dag medan kaptenen var borta (V2, `inpassering.rebuilt`) säger han bara det. Var båten redan
hemkallad eller på väg till ett annat område ger radion den ordern genast efter det (`WorldTheatre.standing_orders`), och
annars den första uppgiften (9.2), som väntar medan starpom visar en ny kapten båten. Genomgången inför patrullen (`brief.patrol`, `harbor_officer.py`) kommer efter den, som annars.

Utanför världens områden (`World.separate`) gör stationen ingenting, utom att `överfart` svarar att vi inte har order om det.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..advice import Level
from .. import phrases
from .. import russian as R
from ..broadcasts import day_now, day_words, first_day
from ..crew import Role
from ..events import Boarded
from ..fmt import fmt_course, nm
from ..geo import angle_diff
from ..goals import TrialGoal
from ..orders import CommandSpec, DeclineSuggestion, Order
from ..overfart import AREA_NAMES, AREA_RU, DEEP, FAST, TASK, Leg, at_edge, leg, resolve
from ..overview import Line
from ..ownship import PERISCOPE_DEPTH
from ..radiogram import RadioMessage
from .base import Station
from .navigation import NavigationStation
from .radio import RadioStation

ASK_ORDER = "överfart djupt"    # ja på starpoms fråga; nej är `överfart fort`
STEP_S = 10                     # så ofta ses vägen över
MOVED_S = 30                    # omplacerad (A4): så länge har kaptenen på sig att läsa ordern innan båten lämnar havet
LEAVE_S = 12                    # efter ordern: starpoms rad hinner fram innan båten lämnar havet
ARRIVED_S = 2                   # lägesrapporten så snart efter inträdet (genomgången kommer efter 5 s)
ORDERS_S = 3                    # hemkallelsen eller ordern vidare, om den gällde redan: efter lägesrapporten
SHOWN_S = 20 * 60               # så länge kan den första uppgiften vänta på rundturen och manöverprovet
COURSE_OFF = 15                 # kursen mot kanten föreslås när den beordrade är längre ifrån
COURSE_EVERY_S = 900
READY_EVERY_S = 600
DIVE_M = 50                     # vid kanten i ytläge: djupet som föreslås först
START_KN = 8                    # stilla: farten i kursförslaget
TRIAL_NEXT = "norska"           # stabens order när provturen är anmäld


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
    COMMANDS = [
        CommandSpec(r"överfart|overfart", lambda m: Transit(),
                    "överfart (vid kanten, när staben skickar oss till nästa område)"),
        CommandSpec(r"(?:(?:överfart|overfart) )?(djupt|fort)(?: och långsamt)?", lambda m: PassChoice(m[1])),
    ]

    moved: float | None = None  # staben omplacerar båten (A4): när kaptenen får gå in i området igen (unix-tid)
    trial_told = False          # stabens order efter provturen är lämnad (en gång; på klassen: hav sparade före fältet)
    orders_t: int | None = None     # när ordern som redan gällde vid inträdet ges (`WorldTheatre.standing_orders`)

    def __init__(self, game):
        super().__init__(game)
        self.leaving: tuple[int, str | None] | None = None      # (när vi lämnar havet, valet i passet)
        self.arrived_t: int | None = None

    def attach(self, bus) -> None:
        super().attach(bus)
        bus.subscribe(Boarded, self._on_boarded)

    def _on_boarded(self, e: Boarded) -> None:
        bag = self.game.scenario.arrival
        self.orders_t = e.t + ORDERS_S
        if bag is not None:
            self.arrived_t = e.t
            self.game.logbook.sea = (bag["sea_h"], e.t)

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
        elif self._leg().gate is not None:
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
        mode = mode if leg.gate is not None else None
        self.leaving = (self.now + LEAVE_S, mode)
        self.game.say(Role.XO, "passage.leaving", {"to": to, "mode": mode}, kind="ack")

    # --- varje sekund -------------------------------------------------------------
    def update(self) -> None:
        if self.arrived_t is not None and self.now >= self.arrived_t + ARRIVED_S:
            self.arrived_t = None
            self._report_arrival()
        if self.orders_t is not None and self.now >= self.orders_t and not self._shown_around():
            self.orders_t = None
            staff = getattr(self.game.scenario.theatre, "standing_orders", None)
            for msg in staff(self.world, self.own) if staff is not None else ():
                self.game.station(RadioStation).relayed(msg)
        if self.leaving is not None:
            if self.now >= self.leaving[0]:
                self._depart(self.leaving[1])
            return
        if self.now % STEP_S or self._here() is None:
            return
        self._trial_done()
        leg = self._leg()
        if leg is not None:
            self._steer(leg)

    def _shown_around(self) -> bool:
        """Den nya kaptenen får båten visad (rundturen, manöverprovet): stabens första uppgift (9.2) väntar tills det är klart,
        högst `SHOWN_S`."""
        from .harbor_officer import HarborOfficer
        may_wait = getattr(self.game.scenario.theatre, "order_may_wait", None)
        return may_wait is not None and self.now < self.orders_t + SHOWN_S and may_wait(self.own) \
            and self.game.station(HarborOfficer).showing()

    def move_out(self, to: str, until: float) -> None:
        """Staben omplacerar båten (A4, `sim.net.Room.move_out`): ordern på radion genast, och starpom för den ut därifrån
        den är, med överfarten till grannområdet `to`. Kaptenen får varken veta vem som begärt det eller att andra frågats."""
        here, sc = self._here(), self.game.scenario
        if here is None or sc.theatre is None or leg(here, to) is None:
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
        hunted = any(w._hunting_us(ai, boat=self.own) for ai in w.ais)
        trip = resolve(self._here(), self.game.knowledge.transfer, mode, hunted, self.game.rng_for("överfart"))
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
        order, speed = nav.exit_order(course, dist)
        if speed is None and st.ordered_speed < 1:
            order, speed = f"{order}, fart {START_KN}", START_KN
        if speed is None and abs(angle_diff(course, st.ordered_course)) <= COURSE_OFF:
            return
        self.suggest("passage_course", "passage.suggest.course",
                     {"to": to, "course": round(course) % 360, "dist": dist, "edge": leg.edge, "speed": speed},
                     order=order, cooldown=COURSE_EVERY_S, level=Level.MISSION)

    def _report_arrival(self) -> None:
        bag = self.game.scenario.arrival
        if bag.get("rebuilt"):                  # havet byggdes om på världens dag (V2): ingen överfart
            day = day_now(first_day(self.game.scenario), self.game.start_clock, self.now)
            self.game.say(Role.XO, "passage.rebuilt", {"day": day, "boat": self.game.scenario.boat_name,
                                                       "renamed": bag.get("renamed")})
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


def _rebuilt(d: dict) -> str:
    return (f"Kapten, starpom. Staben har flyttat oss medan ni var borta. Det är den {day_words(d['day'])}."
            + (f" Vi har fått nytt nummer: vi är {d['boat']}, för det finns redan en {d['renamed']}." if d["renamed"] else ""))


PHRASES = {
    "passage.refused": _refused,
    "passage.ask": _ask,
    "passage.leaving": _leaving,
    "passage.arrived": _arrived,
    "passage.rebuilt": _rebuilt,
    "passage.suggest.course": lambda d: f"Kapten, navigatören. Vägen till {AREA_NAMES[d['to']]} går ut vid {d['edge']}, "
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
    "passage.refused": _refused_ru,
    "passage.ask": lambda d: f"{R.CAPTAIN}, старпом. Рубеж охраняется. Глубоко и медленно, или полным ходом? Предлагаю "
    "глубоко и медленно.",
    "passage.leaving": lambda d: f"Есть. Начинаем переход. Командование принял, отдыхайте, "
    "товарищ командир.",
    "passage.arrived": _arrived_ru,
    "passage.rebuilt": lambda d: f"{R.CAPTAIN}, старпом. Пока вас не было, штаб перевёл нас в другую точку района.",
    "passage.suggest.course": lambda d: f"{R.CAPTAIN}, штурман. Предлагаю курс {R.course(d['course'])} к границе района.",
    "passage.suggest.dive": lambda d: f"{R.CAPTAIN}, штурман. Граница района. Предлагаю погружение на глубину "
    f"{R.count(d['depth'], R.METER, 'acc')}.",
    "passage.suggest.go": lambda d: f"{R.CAPTAIN}, штурман. Вышли на границу района. Предлагаю начать переход.",
}
phrases.register_ru(RU_PHRASES)
