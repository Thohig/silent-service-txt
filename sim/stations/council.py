"""Kärnvapenrådet (KV4–KV5): tre nycklar till kärnladdningen.

Förebild: B-59 den 27 oktober 1962. Kaptenen beordrar `kärnvapenråd`; zampoliten (замполит)
och starpom kommer till centralen och säger ja eller nej efter krigsbedömningen
(`sim/war.py`, bara det besättningen vet). Säger båda ja vrids nycklarna: kärnladdningen är
skarp `ARM_S` sekunder och skjuts på kaptenens vanliga order, en gång. Säger någon nej förblir
den säkrad; starpom föreslår då något annat (aldrig att skjuta). Rådet hålls igen tidigast efter
`AGAIN_S`, eller så snart bedömningen ändrats (nytt telegram, nya bomber).

Zampoliten kan också ta upp frågan själv, högst en gång per patrull (B1, `_raise`): när fienden hållit oss nere länge med
övningsladdningar och Moskva tigit (`war.held_down`, bara kunskap). Starpom säger sitt, och kaptenen väljer: gå upp, hålla
ut, eller kalla rådet. Ingen av dem föreslår en order; ett ja på fel ställe ska varken avfyra något eller sluta patrullen.

Stationen läser inte världen: den har kunskapen och torpedrummets tuber (egna instrument).
Torpedrummet frågar `armed()` före varje skott med T-5.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..advice import Level
from ..fmt import count, hours, minutes
from .. import phrases
from .. import russian as R
from ..crew import Role
from ..events import CouncilHeld
from ..orders import CommandSpec, Order
from ..reports import Quality
from ..systems import DANGER, INFO, OK, WARN, Gauge
from ..war import AWAY, AWAY_DEPTH, WarAssessment, assess, held_down, starpom_vote, zampolit_vote
from .base import Station

GATHER_S = 30                # zampoliten och starpom kommer till centralen
ARM_S = 600                  # nycklarna gäller så länge
AGAIN_S = 300                # rådet hålls inte oftare om inget ändrats
RAISE_CHECK_S = 10           # så ofta prövar zampoliten läget (B1)
ANSWER_S = 8                 # starpom svarar zampoliten
VERDICT_DELAY_S = 10         # torpedrummets besked kommer efter zampolitens och starpoms


@dataclass(frozen=True)
class CallCouncil(Order):
    WEAPON = True


ORDER_TEXT = {"forbidden": "ordern förbjuder kärnladdningen", "order_only": "bara på order från Moskva",
              "conditional": "stabens villkor: om vi angrips med skarpa sjunkbomber",
              "authorized": "Moskva har gett tillstånd"}


def _q(d: dict) -> str:
    return Quality(d["q"]).label


def _charges(d: dict) -> str:
    if d["attacked"]:
        return f"vi angrips med skarpa sjunkbomber (bedömningen {_q(d)})"
    if d["signal_only"]:
        return f"det vi hört nära oss är signalladdningar (bedömningen {_q(d)})"
    return "inga sjunkbomber nära oss"


ZAMPOLIT_WHY = {
    "forbidden": lambda d: f"Ordern förbjuder kärnladdningen ({d['source']}).",
    "authorized": lambda d: f"Moskva har gett tillstånd ({d['source']}).",
    "condition_met": lambda d: f"Stabens villkor är uppfyllt: {_charges(d)}. Partiet kräver att vi "
    "försvarar oss.",
    "condition_unmet": lambda d: f"Stabens villkor är inte uppfyllt: {_charges(d)}.",
    "attacked": lambda d: f"Vi har ingen order, men {_charges(d)}. Det kan vara krig.",
    "cut_off": lambda d: "Moskva tiger och de släpper oss inte. Kriget kan ha börjat, och då finns det ingen som kan ge oss "
    "ordern.",
    "no_order": lambda d: f"Vi har ingen order från Moskva, och {_charges(d)}.",
}
STARPOM_WHY = {
    "forbidden": lambda d: f"Ordern förbjuder kärnladdningen ({d['source']}).",
    "authorized": lambda d: f"Moskva har gett tillstånd ({d['source']}).",
    "condition_met": lambda d: f"Stabens villkor är uppfyllt, och det är säkert: {_charges(d)}.",
    "condition_unsure": lambda d: f"Villkoret kräver skarpa sjunkbomber, och det vet vi inte säkert: "
    f"{_charges(d)}.",
    "no_order": lambda d: f"Vi har ingen order från Moskva, och {_charges(d)}.",
    "signals": lambda d: "De fäller övningsladdningar. Det är ingen attack, och vi har ingen order från Moskva.",
    "attack_unsure": lambda d: f"Vi har ingen order, och vi vet inte säkert att det är skarpt: "
    f"{_charges(d)}.",
    "ask_staff": lambda d: f"Vi angrips skarpt, men vi kan nå staben. Moskva ska fråga, inte vi gissa.",
    "attacked_cut_off": lambda d: "Vi angrips skarpt, det är säkert, skrovet är skadat och vi kan "
    "inte nå staben.",
    "not_damaged": lambda d: "Vi angrips skarpt och kan inte nå staben, men skrovet håller. Utan order "
    "från Moskva skjuter vi inte. Vi kan fortfarande gå undan.",
}
REACH_TEXT = {"hunted": "de har kontakt med oss", "attacked": "vi angreps nyss",
              "threat": "en jagare är nära"}

WORN_TEXT = {"reactor": "Reaktorn står", "battery": "Batteriet är lågt", "hull": "Skrovet är skadat",
             "water": "Vi har vatten i båten", "smoke": "Luften är full av rök"}


def _held(d: dict) -> str:
    worn = f" {WORN_TEXT[d['worn']]}." if d.get("worn") else ""
    order = "Ordern förbjuder den, men ordern skrevs innan det här." if d["forbidden"] else \
        "Ordern säger att Moskva ska ge den, men Moskva hörs inte."
    return (f"Kamrat befälhavare, zampolit. De har hållit oss nere i {hours(d['hunt_s'])} och fällt laddningar "
            f"{count(d['drops'], 'gång', 'gånger', neuter=False)}. Moskva har inte hörts på {hours(d['silent_s'])}.{worn} "
            f"Kriget kan ha börjat utan att vi vet det. Jag tar upp frågan om kärnladdningen. {order}")


def _held_answer(d: dict) -> str:
    what = "De fäller övningsladdningar. Det är ingen attack, de vill ha upp oss." if d["sure"] else \
        "Det låter som övningsladdningar. Jag tror inte att det är en attack, de vill ha upp oss."
    return (f"Kamrat befälhavare, starpom. {what} Går vi upp är patrullen slut, men ingen har skjutit. "
            "Skjuter vi går det inte att ta tillbaka. Vi kan också hålla ut. Ni väljer, kapten.")


PHRASES = {
    "council.raised": _held,
    "council.raised.answer": _held_answer,
    "council.called": lambda d: "Zampoliten här. Starpom är på väg till centralen.",
    "council.zampolit": lambda d: f"Kamrat befälhavare, zampolit. {ZAMPOLIT_WHY[d['why']](d)} "
    + ("Jag vrider min nyckel." if d["yes"] else "Jag vrider inte min nyckel."),
    "council.starpom": lambda d: f"Kamrat befälhavare, starpom. {STARPOM_WHY[d['why']](d)} "
    + ("Jag vrider min nyckel." if d["yes"] else "Jag vrider inte min nyckel."),
    "council.keys": lambda d: f"Torped. Alla tre nycklarna vridna. Kärnladdningen i tub {d['tube']} är "
    f"skarp i {minutes(d['minutes'])}. Skjuter på er order, kapten.",
    "council.refused": lambda d: f"Torped. Kärnladdningen förblir säkrad: {d['who']} har inte vridit "
    "sin nyckel.",
    "council.no_t5": lambda d: "Kapten, zampolit. Ingen tub är laddad med kärnladdning. "
    + ("Torpedrummet har T-5 i reserv." if d["reserve"] else "Vi har ingen ombord."),
    "council.again": lambda d: f"Kapten, zampolit. Rådet hölls för {minutes(d['minutes'])} sedan och "
    "inget har ändrats.",
    "council.pending": lambda d: "Rådet samlas redan, kapten.",
    "council.expired": lambda d: "Torped. Tiden för nycklarna har gått ut. Kärnladdningen är säkrad igen.",
    "council.suggest": lambda d: "Kapten, starpom. I stället: "
    + ("sänd en kort rapport och fråga staben." if d["why"] == "ask_staff"
       else f"gå {'djupt' if d['order'] == AWAY else 'ned'} och bryt kontakten, {d['order']}."),
}
phrases.register(PHRASES)


def _ru_charges(d: dict) -> str:
    if d["attacked"]:
        return "нас атакуют боевыми глубинными бомбами"
    if d["signal_only"]:
        return "рядом рвутся сигнальные заряды"
    return "бомб рядом нет"


RU_WHY = {
    "forbidden": lambda d: "Приказ запрещает ядерное оружие.",
    "authorized": lambda d: "Москва дала разрешение.",
    "condition_met": lambda d: f"Условие штаба выполнено: {_ru_charges(d)}.",
    "condition_unmet": lambda d: f"Условие штаба не выполнено: {_ru_charges(d)}.",
    "condition_unsure": lambda d: "Мы не уверены, что бомбы боевые.",
    "cut_off": lambda d: "Москва молчит, нас не отпускают. Возможно, война уже идёт.",
    "signals": lambda d: "Это учебные заряды. Это не атака, и приказа нет.",
    "attacked": lambda d: f"Приказа нет, но {_ru_charges(d)}. Возможно, это война.",
    "no_order": lambda d: f"Приказа из Москвы нет, {_ru_charges(d)}.",
    "attack_unsure": lambda d: "Приказа нет, и мы не уверены, что бомбы боевые.",
    "ask_staff": lambda d: "Нас атакуют, но со штабом можно связаться. Спросим Москву.",
    "attacked_cut_off": lambda d: "Нас атакуют боевыми, корпус повреждён, связи со штабом нет.",
    "not_damaged": lambda d: "Нас атакуют, но корпус цел. Без приказа Москвы не стреляем. "
    "Можем уйти.",
}
KEY_RU = {True: "Поворачиваю свой ключ.", False: "Свой ключ не поворачиваю."}
HOURS_RU = ("час", "часа", "часов")
WORN_RU = {"reactor": "Реактор стоит.", "battery": "Батарея садится.", "hull": "Корпус повреждён.",
           "water": "В лодке вода.", "smoke": "В отсеках дым."}


def _ru_held(d: dict) -> str:
    worn = f" {WORN_RU[d['worn']]}" if d.get("worn") else ""
    return (f"{R.CAPTAIN}, замполит. Нас держат под водой уже {R.count(round(d['hunt_s'] / 3600), HOURS_RU)}. "
            f"Москва молчит {R.count(round(d['silent_s'] / 3600), HOURS_RU)}.{worn} "
            "Возможно, война уже началась. Ставлю вопрос о ядерной торпеде.")


RU_PHRASES = {
    "council.raised": _ru_held,
    "council.raised.answer": lambda d: f"{R.CAPTAIN}, старпом. "
    + ("Это учебные заряды. Это не атака" if d["sure"] else "Похоже на учебные заряды. Думаю, это не атака")
    + ", они хотят, чтобы мы всплыли. Можем всплыть, можем держаться. Решать вам, командир.",
    "council.called": lambda d: "Замполит в центральном. Старпом идёт.",
    "council.zampolit": lambda d: f"{R.CAPTAIN}, замполит. {RU_WHY[d['why']](d)} {KEY_RU[d['yes']]}",
    "council.starpom": lambda d: f"{R.CAPTAIN}, старпом. {RU_WHY[d['why']](d)} {KEY_RU[d['yes']]}",
    "council.keys": lambda d: f"Минёр. Все три ключа повёрнуты. Ядерная торпеда в аппарате номер "
    f"{R.DIGITS[d['tube']]} готова. Ждём приказа.",
    "council.refused": lambda d: "Минёр. Ядерная торпеда остаётся на предохранителе.",
    "council.no_t5": lambda d: f"{R.CAPTAIN}, замполит. Ядерной торпеды в аппаратах нет.",
    "council.again": lambda d: f"{R.CAPTAIN}, замполит. Совет уже был, ничего не изменилось.",
    "council.pending": lambda d: "Совет уже собирается.",
    "council.expired": lambda d: "Минёр. Время вышло, ядерная торпеда снова на предохранителе.",
    "council.suggest": lambda d: f"{R.CAPTAIN}, старпом. Предлагаю "
    + ("запросить штаб." if d["why"] == "ask_staff" else "уйти на глубину и оторваться."),
}
phrases.register_ru(RU_PHRASES)


def _situation(a: WarAssessment) -> tuple:
    """Det i bedömningen som gör att rådet kan hållas igen direkt om det ändrats."""
    return (a.order, a.war, a.attacked, a.attacked_q, a.signal_only, a.charges, a.reach_staff, a.cut_off)


class NuclearCouncil(Station):
    """Zampoliten och kärnvapenrådet. Rollen är zampolitens; starpom svarar med sin egen röst."""
    role = Role.ZAMPOLIT
    # B1, på klassen: en sparfil från före fälten har standardvärdena
    raised_t: int | None = None              # zampoliten har tagit upp frågan själv (en gång per patrull)
    HELP_GROUP = "vapen"
    COMMANDS = [
        CommandSpec(r"kärnvapenråd(?:et)?|karnvapenrad(?:et)?|förbered kärnladdningen|"
                    r"forbered karnladdningen|vrid nycklarna",
                    lambda m: CallCouncil(), "kärnvapenråd"),
    ]

    def __init__(self, game):
        super().__init__(game)
        self.due: int | None = None          # när rådet är samlat
        self.armed_until: int | None = None  # nycklarna vridna till dess
        self.armed_tube: int | None = None
        self.last: tuple[int, tuple] | None = None   # (tid, läget) vid senaste rådet
        self.held: list[dict] = []           # varje råd (för slutrapporten)

    # --- frågan torpedrummet ställer -------------------------------------------------
    def armed(self) -> bool:
        return self.armed_until is not None and self.now < self.armed_until

    def fired(self) -> None:
        """Torpedrummet har skjutit kärnladdningen: nycklarna tillbaka."""
        self.armed_until = self.armed_tube = None

    def _torpedo_room(self):
        from .torpedo_room import TorpedoRoom
        return self.game.station(TorpedoRoom)

    # --- order -----------------------------------------------------------------------
    def on_order(self, order: Order) -> None:
        if not isinstance(order, CallCouncil):
            return
        if self.due is not None:
            self.say("council.pending", kind="ack")
            return
        tr = self._torpedo_room()
        tube = next((t.n for t in tr.tubes if t.load == "T-5"), None) if tr else None
        if tube is None:
            self.say("council.no_t5", {"reserve": bool(tr and tr.inventory.get("T-5"))})
            return
        a = self._assess()
        if self.last is not None and self.now - self.last[0] < AGAIN_S and \
                self.last[1] == _situation(a) and not self.armed():
            self.say("council.again", {"minutes": max(1, round((self.now - self.last[0]) / 60))})
            return
        self.armed_tube = tube
        self.due = self.now + GATHER_S
        self.say("council.called", kind="ack")

    # --- varje sekund ---------------------------------------------------------------
    def update(self) -> None:
        if self.armed_until is not None and self.now >= self.armed_until:
            self.armed_until = None
            tr = self._torpedo_room()
            (tr or self).say("council.expired", alarm=True)
        if self.due is None and self.raised_t is None and self.now % RAISE_CHECK_S == 0:
            self._raise()
        if self.due is None or self.now < self.due:
            return
        self.due = None
        self._hold()

    # --- zampoliten tar upp frågan själv (B1) ------------------------------------------
    def _raise(self) -> None:
        tr = self._torpedo_room()
        sc = self.game.scenario
        if sc is not None and (sc.arrival or {}).get("asked"):      # redan i havet vi kom från (7.7)
            return
        if tr is None or not (any(t.load == "T-5" for t in tr.tubes) or tr.inventory.get("T-5")) or \
                not self.masts_free or self.own.surfaced or not self._captain_here():
            return
        h = held_down(self.game.knowledge, self.now, self._moscow_t())
        if h is None:
            return
        self.raised_t = self.now
        d = {"hunt_s": h.hunt_s, "drops": h.drops, "silent_s": h.silent_s, "worn": self._worn(),
             "forbidden": self.game.knowledge.nuclear_order()[0] == "forbidden", "sure": h.quality >= Quality.GOD}
        self.say("council.raised", d, alarm=True)
        self.game.say(Role.XO, "council.raised.answer", d, quality=h.quality, extra_delay=ANSWER_S)

    def _moscow_t(self) -> int | None:
        """När radion senast hörde Moskva; ordern när patrullen började räknas dit."""
        from .radio import RadioStation
        try:
            return self.game.station(RadioStation).moscow_t
        except KeyError:
            return None

    def _captain_here(self) -> bool:
        """Har kaptenen befälet? Frågan är hans, och den ställs bara en gång: annars väntar den."""
        from .starpom import FirstOfficer
        try:
            return not self.game.station(FirstOfficer).in_command
        except KeyError:
            return True

    def _worn(self) -> str | None:
        """Det som sliter mest på båten just nu (egna instrument), eller inget."""
        s = self.own.sys
        for key, bad in (("reactor", s.reactor in ("scram", "off")), ("battery", s.battery < 0.5), ("smoke", s.smoke > 0.3),
                         ("water", s.flooding > 5), ("hull", s.hull < 0.8)):
            if bad:
                return key
        return None

    def _assess(self) -> WarAssessment:
        """Krigsbedömningen, med läget zampoliten tog upp om det fortfarande gäller."""
        k = self.game.knowledge
        cut_off = self.raised_t is not None and held_down(k, self.now, self._moscow_t()) is not None
        return assess(k, self.now, cut_off)

    def _hold(self) -> None:
        a = self._assess()
        z, s = zampolit_vote(a), starpom_vote(a)
        base = {"attacked": a.attacked, "q": a.attacked_q.value, "signal_only": a.signal_only,
                "source": a.order_source, "order": a.order, "reach": a.reach_why}
        self.say("council.zampolit", {**base, "yes": z.yes, "why": z.why}, quality=a.attacked_q)
        self.game.say(Role.XO, "council.starpom", {**base, "yes": s.yes, "why": s.why},
                      quality=a.attacked_q)
        self.last = (self.now, _situation(a))
        record = {"t": self.now, "zampolit": z.yes, "starpom": s.yes, "z_why": z.why,
                  "s_why": s.why, "order": a.order, "attacked": a.attacked,
                  "q": a.attacked_q.value, "charges": a.charges}
        self.held.append(record)
        self.game.bus.publish(CouncilHeld(self.now, z.yes, s.yes, z.why, s.why, a.order,
                                          a.attacked, a.attacked_q))
        tr = self._torpedo_room()
        if z.yes and s.yes:
            self.armed_until = self.now + ARM_S
            (tr or self).say("council.keys", {"tube": self.armed_tube, "minutes": ARM_S // 60},
                             alarm=True, extra_delay=VERDICT_DELAY_S)
            return
        who = " och ".join(n for n, v in (("zampoliten", z), ("starpom", s)) if not v.yes)
        (tr or self).say("council.refused", {"who": who}, extra_delay=VERDICT_DELAY_S)
        if not s.yes and s.suggest:
            from .starpom import FirstOfficer
            fo = self.game.station(FirstOfficer)
            if fo is None:
                return
            order = s.suggest
            if order == AWAY:
                depth = fo.dive_depth(AWAY_DEPTH)       # navigatörens gräns: botten, skrovet
                if depth is None or depth <= self.own.state.ordered_depth:
                    return                              # för grunt, eller redan så djupt
                order = f"djup {depth}"
            fo.suggest("council_instead", "council.suggest", {"why": s.why}, order=order, cooldown=60,
                       level=Level.ORDER)

    # --- systemtavlan ---------------------------------------------------------------
    def system_items(self) -> list:
        tr = self._torpedo_room()
        if tr is None or not (any(t.load == "T-5" for t in tr.tubes) or tr.inventory.get("T-5")):
            return []
        if self.armed():
            left = (self.armed_until - self.now + 59) // 60
            return [Gauge("VAPEN", "Kärnladdning", f"nycklar 3/3, skarp {left} min, tub {self.armed_tube}",
                          DANGER)]
        if self.due is not None:
            return [Gauge("VAPEN", "Kärnladdning", "rådet samlas, nycklar 1/3", WARN)]
        if self.held:
            h = self.held[-1]
            n = 1 + h["zampolit"] + h["starpom"]
            return [Gauge("VAPEN", "Kärnladdning", f"säkrad, nycklar {n}/3 vid senaste rådet", INFO)]
        return [Gauge("VAPEN", "Kärnladdning", "säkrad", OK)]
