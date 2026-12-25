"""Starpom (старпом), förste officer: håller befälet när kaptenen är i sin hytt.

Kaptenen lämnar över (`starpom har befälet`) och går till sin hytt. Starpom håller då
de stående orderna (kurs, fart, djup och pågående uppdrag som farleden, följ eller anfall
fortsätter som förut) och beslutar om besättningens förslag inom ett fast mandat
(MANDATE): djup, kurs, fart, smygmotor, periskop, fix, ventilera, skenmål … Ordern
kan lägga till (ORDER_MANDATE): i ett anfallsuppdrag går han mot skjutläget,
och kräver ordern en bild tar han den. Aldrig
avfyring, salva, radiosändning, ytläge eller att avbryta uppdraget; då ringer han
kaptenen. Han väger förslagen mot ordern (`_objection`) och säger nej till det som
skulle bryta anfallet, följandet eller rapporten. Inga slumpade beslut, och han läser bara kunskapen och egna
instrument.

Han hör av sig på tre nivåer:
- information: lampan på snabbtelefonen i hytten lyser (civil kontakt …).
- fråga: telefonen ringer (ny hotkontakt, konvoj, telegram, förslag utanför mandatet,
  tidsgränsen nära). Tiden går till 1×. Svarar kaptenen inte inom
  ORDERLY_S kommer en ordonnans och knackar.
- fara: larm eller jakttecken. Högtalaren ropar kaptenen till centralen, tiden går
  till 1× och kaptenen tar befälet direkt och får lägesrapport.

Kaptenen kan också ringa (`lägesrapport`), ge order per telefon (starpom behåller
befälet), ge direktiv (`directives.py`), låta tiden gå till något (`cabin.py`) och gå till centralen
(`jag har befälet`), där han har befälet direkt.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any

from .. import phrases
from .. import russian as R
from ..advice import HOLD_S, MASTS_M, Level, Step, matches
from ..broadcasts import day_now, day_words, first_day
from ..crew import Role
from ..epok import AGREEMENT, WAR
from ..events import BY_ROOM, Boarded, OrderIssued, Relocated, ReportDelivered
from ..fmt import clock, count, fmt_course, kn, minutes, nm
from ..geo import bearing_to
from ..ownship import ANTENNA_DEPTH
from ..orders import (REST_SCALE, AcceptSuggestion, CommandSpec, DeclineSuggestion, Order,
                      SetTimeScale, split_orders)
from ..reports import Quality, without_phone_order
from ..russian import ru
from .base import Station
from . import cabin, directives
from . import rooms as walk
from .cabin import CabinMixin
from .directives import STEP_S as DIRECT_S
from .directives import DirectiveMixin
from .keep_off import KeepOffMixin
from .report_ascent import ReportAscentMixin
from .rooms import RoomsMixin
from .engineering import EngineReport, SetPropulsion, Ventilate
from .navigation import (AttackApproach, BottomFix, EchoSounder, FollowFairway, GoToOpening, GoToStation, SearchLead,
                         GoToWait, IceReport, NavigationStation, ReportPosition, SetCourse,
                         SetDepth, SetSpeed, SettleOnBottom, SteerTo, TakeFix)
from .officer import OfficerStation, Photograph, is_big_ship, situation
from .periscope import PeriscopeDown, PeriscopeHold, PeriscopeLook, PeriscopeTrain
from .plot import QuerySolution, ShowPlot
from .trim import Hover, TrimHold, TrimNow, TrimReport
from .navigation.current import CurrentReport
from .radio import RadioStation, RadioStatus
from .torpedo_room import FiringSolution, LaunchDecoy, LoadTube, TorpedoStatus, TubeStatus

ORDERLY_S = 20          # obesvarat samtal: ordonnansen knackar
STEPS_S = 4             # så länge före knackningen hörs (syns) han utanför dörren
AJAR_S = 12             # så länge står dörren på glänt medan han talar
WATCH_S = 5             # så ofta starpom ser över läget
SUMMON_S = 120          # så långt före skjutläget ropas kaptenen till centralen
SUMMON_RANGE_NM = 3.5   # anfallsorder: ett stort fartyg så nära enligt plottet ⇒ kaptenen hit
TIME_WARN_S = 900       # tidsgränsen så här nära: ring kaptenen
REPEAT_S = 600          # samma fråga ringer inte igen förrän efter så här länge
LOGGED_OUT_KEEP = 4     # så många skäl i lägesrapporten till en kapten som varit utloggad
PHONE_ORDER_S = 600     # en telefonorder så här färsk ändrar starpom inte på förslag: han ringer

# Det starpom får besluta om utan kaptenen. Vid allt annat ringer han.
MANDATE: tuple[type[Order], ...] = (
    SetCourse, SetSpeed, SetDepth, SetPropulsion, Ventilate,
    PeriscopeLook, PeriscopeHold, PeriscopeDown, PeriscopeTrain,
    TakeFix, ReportPosition, EchoSounder, IceReport, BottomFix, SettleOnBottom,
    FollowFairway, SteerTo, GoToWait, GoToStation, GoToOpening, SearchLead,
    QuerySolution, ShowPlot, EngineReport, TubeStatus, TorpedoStatus, FiringSolution,
    RadioStatus, LaunchDecoy, LoadTube, TrimNow, TrimHold, TrimReport, Hover, CurrentReport,
)

# Det ordern lägger till: i ett anfallsuppdrag får starpom gå mot skjutläget (`anfall S-x`).
# Avfyringen är alltid kaptenens; i skjutläget ropas han till centralen. Kräver ordern en bild tar starpom den (kaptenens
# beslut 2026-12-24); att sända den är kaptenens, för det röjer båten. Under en fara väntar rådet om bilden (`advice.danger`).
ORDER_MANDATE: dict[str, tuple[type[Order], ...]] = {"anfall": (AttackApproach,), "foto": (Photograph,), "frakt": (Photograph,),
                                                 "första": (Photograph,)}


RESUME_CALM_S = 60          # så länge ska faran vara borta innan han tar upp uppdraget igen


def mandate_for(tasks) -> tuple[type[Order], ...]:
    """Starpoms mandat med det ordern (Knowledge.order_tasks) lägger till."""
    return MANDATE + tuple(c for t in sorted(tasks) for c in ORDER_MANDATE.get(t, ()))


@dataclass(frozen=True)
class HandOver(Order):
    """Kaptenen lämnar befälet till starpom och går till hytten."""


@dataclass(frozen=True)
class TakeBack(Order):
    """Kaptenen tar tillbaka befälet (går till centralen om han är i hytten)."""


@dataclass(frozen=True)
class CallCentral(Order):
    """Kaptenen ringer centralen: lägesrapport."""


@dataclass(frozen=True)
class AnswerPhone(Order):
    pass


# Larmrapporter som inte är fara. None: starpoms egen bevakning tar det (kontakter,
# konvoj, telegram). Allt annat larm (torped, sjunkbomb, snabb pingtakt, skada,
# läcka, brand, stridslarm …) är fara: kaptenen till centralen.
ALARM_LEVELS = {
    "sonar.new_contact": "info", "sonar.regained": "info", "sonar.regained.many": "info", "plot.maneuver": "info",
    "radio.message": None, "plot.convoy.found": None,
    "sonar.ping.first": "question", "nav.wait.arrived": "question",
    "nav.attack.arrived": "danger", "nav.attack.passed": "question",
    "nav.follow.lost": "question", "nav.settle.not_reached": "question",
    "off.esm": "question", "off.esm.air": "question", "off.ready": "question",
}
# order som tar över styrningen (avbryter navigatörens anfall eller följande)
STEERING: tuple[type[Order], ...] = (SetCourse, SteerTo, GoToWait, GoToStation, GoToOpening,
                                     SearchLead, FollowFairway)

TURNED = (WAR, AGREEMENT)       # vändpunkten: telegrammet ringer alltid (som hemkallelsen)
DANGER_PREFIXES = ("bridge.column", "bridge.hit")

# vad en order bestämmer över: ett förslag om samma sak går emot en färsk telefonorder
SLOTS: tuple[tuple[str, tuple[type[Order], ...]], ...] = (
    ("depth", (SetDepth, SettleOnBottom, Hover)),
    ("course", STEERING),
    ("speed", (SetSpeed,)),
    ("propulsion", (SetPropulsion,)),
)


def order_slots(order: Order) -> set[str]:
    return {name for name, kinds in SLOTS if isinstance(order, kinds)}


def alarm_level(type_: str) -> str | None:
    if type_ in ALARM_LEVELS:
        return ALARM_LEVELS[type_]
    if type_.startswith(DANGER_PREFIXES):
        return "danger"
    if type_.startswith(("off.periscope", "bridge.", "nav.")):
        return "question"               # något i sikte, navigatörens varningar
    return "danger"


def in_mandate(game, order_text: str) -> bool:
    """Får starpom själv verkställa ordern (alla delar på raden)?"""
    parts = split_orders(order_text)
    if not parts:
        return False
    allowed = mandate_for(game.knowledge.order_tasks)
    for part in parts:
        o = game.registry.parse(part)
        if not isinstance(o, allowed):
            return False
        if isinstance(o, SetDepth) and o.depth < 1:     # ytläge är kaptenens beslut
            return False
    return True


# --------------------------------------------------------------------------- fraser
# vägen upp för en rapport: frågan i telefonen, och lappen till en kapten som loggat ut
REPORT_UP_WORDS = {"ask": "Jag stannar på djupet tills ni svarat ja: sändningen är ert beslut.",
                   "away": "Jag gick inte upp för den medan ni var borta: sändningen är ert beslut."}


def reason_text(d: dict) -> str:
    """Varför starpom ringer kaptenen, i en mening."""
    k = d["kind"]
    if k == "contact":
        s = f"Ny kontakt {d['designation']}, {d['label']}, bäring {fmt_course(d['bearing'])}"
        if d.get("range") is not None:
            s += f", cirka {nm(d['range'])} sjömil ({Quality(d['quality']).label})"
        return s + "."
    if k == "civil":
        return f"{d['designation']}, {d['label']}, i plottet."
    if k == "hunted":
        return "Sonar hör att fienden troligen har kontakt med oss."
    if k == "alarm":
        return f"Larm: {d['text']}"
    if k == "convoy":
        return "Plottet har en konvoj."
    if k == "big":
        return f"Sonar hör ett stort fartyg, {d['designation']}."
    if k == "telegram":
        return f"Telegram från staben, mottagning nummer {d['number']}."
    if k == "time":
        return f"Det är {minutes(d['minutes'])} kvar enligt ordern."
    if k == "attack":
        return (f"Vi är i skjutläge mot {d['designation']} om cirka {minutes(d['minutes'])}. "
                f"Avfyringen är ert beslut.")
    if k == "target":
        return (f"{d['designation']}, {d['label']}, cirka {nm(d['range'])} sjömil. "
                f"Inom skjutavstånd snart; avfyringen är ert beslut.")
    if k == "window":
        return f"Sambandstillfälle klockan {d['clock']}. Ordern kräver rapporten."
    if k == "suggestion":
        step = f" Då lämnar vi {d['step']}." if d.get("step") else ""
        if (r := d.get("report")) is not None:      # vägen upp bara för en rapport (`report_ascent.py`)
            return f"{d['who']} föreslår {d['proposed']}.{_quoted(d)} " + REPORT_UP_WORDS[r]
        return f"{d['who']} föreslår {d['proposed']}.{_quoted(d)}{step} Det beslutet är ert."
    if k == "unanswered":
        return f"Frågan om rapporten stod obesvarad i {minutes(d['minutes'])}, och jag gick ned till {d['depth']} meter. Rapporten är inte sänd."
    if k == "kept_off":
        return f"Från klockan {d['clock']} har jag försökt hålla cirka {d['nm']:.0f} sjömil till eskorten: anfallet är ert. Uppdraget har jag inte lämnat."
    if k == "phone_order":
        return (f"{d['who']} föreslår {d['proposed']}.{_quoted(d)} Ni beordrade {d['ordered']} "
                f"klockan {d['clock']}. Det beslutet är ert.")
    return ""


_ADDRESS = re.compile(r"^(?:Kapten|Tovarisjtj komandir)[,!]\s*[^.!]*[.!]\s*")


def suggestion_why(why: dict | None) -> str:
    """Stationens förslag som det lät (`why`: förslagets typ och data), utan tilltalet
    ("Kapten, radio.") och ja-ordern: det starpom läser upp i telefonen och hytten visar."""
    if not why:
        return ""
    phrase = phrases.PHRASES.get(why["type"])
    try:
        return _ADDRESS.sub("", phrase(why["data"])).strip() if phrase else ""
    except KeyError:                    # en fras som behöver ordern (`_why_of` tar bort den): hellre inget citat än ett stoppat hav
        return ""


def _quoted(d: dict) -> str:
    q = suggestion_why(d.get("why"))
    return f" Han säger: »{q}«" if q else ""


def _why_not(d: dict) -> str:
    """Varför starpom säger nej till ett förslag: det går emot ordern."""
    w = d["why"]
    if w == "attack":
        return f"Vi håller kursen mot skjutläget för {d['designation']}, enligt ordern."
    if w == "follow":
        return f"Vi följer {d['designation']}; navigatören styr."
    if w == "goal":
        return f"Vi går till målet ni valt, {d['name']}."
    if w == "directive":
        return {"post": "Vi går till posten, enligt ert direktiv.", "evade": "Vi håller undan, enligt ert direktiv.",
                "follow": f"Vi följer {d['designation']}, enligt ert direktiv."}[d["task"]]
    if w == "step":
        return f"Uppdraget går före: {d['name']}."
    if w == "escort" and d.get("course"):
        return f"Den kursen för oss närmare eskorten än {d['nm']:.0f} sjömil."
    if w == "escort":
        return f"Vi håller cirka {d['nm']:.0f} sjömil till eskorten medan kaptenen är borta."
    if w == "report":
        return "Radion behöver masten vid sambandstillfället; ordern kräver rapporten."
    return ""


# faran som tar oss från uppdraget (`Game.danger_now`), på svenska
LEAVES = {"torpedo": "torped i vattnet", "doors": "någon öppnar torpedluckor", "charges": "laddningarna faller", "echo": "de har fått eko på oss",
          "hunted": "de jagar oss", "damage": "vi har skador", "radar": "stark radar nära", "air": "flyg nära",
          "ship": "ett örlogsfartyg är för nära", "close": "ett örlogsfartyg är för nära"}


def _leaves(d: dict) -> str:
    """Rådet tar oss från uppdragets pågående steg: varför."""
    x = d.get("leaves")
    return f" {STEP_LEAVES.get(x['name'], 'Vi lämnar uppdraget så länge')}, {LEAVES.get(x['why'], 'det är för farligt')}." if x else ""


# uppdragets steg (`steps.py`, `Step.name`): så lämnar vi det för en fara, och så tar vi upp det igen
STEP_LEAVES = {"fraktfartyget": "Vi lämnar fraktfartyget så länge", "fotograferingen": "Vi väntar med bilderna", "rapporten": "Vi väntar med rapporten",
               "fyrarna": "Vi lämnar fyrarna så länge", "posten": "Vi lämnar posten så länge", "väntläget": "Vi lämnar väntläget så länge",
               "råken": "Vi lämnar råken så länge", "vägen till uppgiften": "Vi avbryter vägen till platsen i ordern"}
STEP_RESUMES = {"fraktfartyget": "Vi söker upp fraktfartyget igen.", "fotograferingen": "Vi fortsätter med bilderna.", "rapporten": "Vi tar upp rapporten igen.",
                "fyrarna": "Vi går tillbaka till fyrarna.", "posten": "Vi går tillbaka till posten.", "väntläget": "Vi går tillbaka till väntläget.",
                "råken": "Vi söker oss till råken igen.", "vägen till uppgiften": "Vi går mot platsen i ordern igen."}


def _resumes(d: dict) -> str:
    if d.get("gone"):
        return "Faran är över, men fraktfartyget har gått ifrån oss. Vi hinner inte ikapp det."
    up = f" Upp till masterna går vi tidigast om {minutes(d['minutes'])}." if d.get("minutes") else ""
    return f"Faran är över. {STEP_RESUMES.get(d['name'], 'Vi tar upp uppdraget igen.')}{up}"


def _stays(reason: dict) -> bool:
    """Lappen som alltid står i lägesrapporten till en kapten som varit utloggad: det starpom lät bli för att han inte var här."""
    return reason.get("report") is not None or reason["kind"] in ("unanswered", "kept_off")


def _why_of(report) -> dict:
    """Förslagets typ och data (inte färdig text): frasen återges när starpom säger det."""
    return {"type": report.type, "data": {k: v for k, v in report.data.items() if k != "order"}}


def _canon(order: str) -> str:
    """Kaptenens order som besättningen säger den: kurser med tre siffror (\"kurs 0\" ⇒ kurs 000)."""
    return re.sub(r"\b(kurs|k|styr)\s+(\d{1,3})\b", lambda m: f"kurs {int(m[2]) % 360:03d}",
                  " ".join(order.strip().lower().split()))


def _reasons(d: dict) -> str:
    return " ".join(reason_text(r) for r in d.get("reasons", ()))


def _standing(d: dict) -> str:
    return (f"djup {d['depth']:.0f} meter, kurs {fmt_course(d['course'])}, "
            f"fart {kn(d['speed'])} knop")


def _decisions(d: dict) -> str:
    ds = d.get("decisions") or []
    if not ds:
        return "Inga beslut sedan förra samtalet."
    return "Sedan förra samtalet: " + "; ".join(f"{c} {o}" for c, o in ds) + "."


def _friends(d: dict) -> list[str]:
    """De andra av våra båtar som staben meddelat i området (7.0, kunskapen): en mening, ingenting utan dem."""
    n = d.get("friendly_boats", 0)
    return [f"Staben har {count(n, 'annan av våra båtar', 'andra av våra båtar', neuter=False)} i området."] \
        if n else []


def _task(d: dict) -> list[str]:
    """Uppdraget när båten har vilat (L8): fristen som gäller nu, eller att målet är borta."""
    w = d.get("task")
    if w is None:
        return []
    if "gone" in w:
        why = {"target": "målet är borta", "time": "tiden har gått ut", "ice": "isen har slutit sig vid platsen"}[w["gone"]]
        return [f"Uppgift {w['n']} gäller inte längre, {why}." + (" En ny order från staben är på väg." if w["new"] else "")]
    if w["kind"] == "inspelning":
        return [f"Uppgift {w['n']} gäller fortfarande. Polarisbåten väntas som staben sade."]
    return [f"Uppgift {w['n']} gäller fortfarande" + (", och tiden har stått still. Den nya fristen är" if w["place"] else ", till")
            + f" klockan {w['due']}."]


BOATS_RU = ("лодка", "лодки", "лодок")


def _friends_ru(d: dict) -> str:
    n = d.get("friendly_boats", 0)
    return f" По данным штаба, в районе ещё {R.count(n, BOATS_RU)} из наших." if n else ""


def _report(d: dict) -> str:
    out = [f"Kapten, starpom. Vi går {_standing(d)}."] + situation(d) + _friends(d)
    out.append(_decisions(d))
    if d.get("reasons"):
        out.append(_reasons(d))
    out.append("Jag fortsätter enligt order.")
    return " ".join(out)


def _handback(d: dict) -> str:
    out = [f"Kapten, starpom. {ru('Komandovanie sdal')}, ni har befälet. Vi går {_standing(d)}."]
    if d.get("moved_nm"):
        out.append(f"Jag har {'lättat från botten och ' if d.get('moved_lifted') else ''}flyttat båten {nm(d['moved_nm'])} sjömil "
                   f"i kurs {fmt_course(d['moved_course'])}, "
                   f"{'till djupare vatten' if d.get('moved_why') == 'shoal' else 'undan från andra fartyg'}; besticket är fört dit.")
    out += _task(d)
    if d.get("reasons"):
        out.append(_reasons(d))
    out += situation(d) + _friends(d)
    out.append(_decisions(d))
    return " ".join(out)


PHRASES = {
    "xo.took": lambda d: f"{ru('Komandovanie prinjal')}. Jag har befälet, kapten. Vi håller "
    f"{_standing(d)}. Jag ringer om något händer.",
    "xo.already": lambda d: "Kapten, jag har redan befälet.",
    "xo.captain_has": lambda d: "Kapten, ni har befälet.",
    "xo.not_in_command": lambda d: "Kapten, ni har befälet själv. Lämna över till mig först.",
    "xo.time_refused": lambda d: "Kapten, så fort går vakten bara när jag har befälet.",
    "xo.accept": lambda d: f"{d['who']} föreslår {d['proposed']}. Verkställ.{_leaves(d)}",
    "xo.unanswered": lambda d: f"Kapten, starpom. Ingen har svarat om rapporten på {minutes(d['minutes'])}. Vi går ned till {d['depth']} meter. "
    "Upp igen för den går vi när ni säger till.",
    "xo.resume": _resumes,
    "xo.decline": lambda d: f"{d['who']} föreslår {d['proposed']}. Nej. {_why_not(d)}",
    "xo.report": _report,
    "xo.handback": _handback,
    "xo.ring": lambda d: "Snabbtelefonen ringer från centralen (svara).",
    "xo.call": lambda d: "Kapten, starpom. " + _reasons(d),
    "xo.orderly": lambda d: "Det knackar. Ordonnansen: Kamrat kapten, starpom ber er "
    "ringa centralen. " + _reasons(d),
    "xo.danger": lambda d: f"I högtalaren: {ru('Komandir, v tsentralnyj')}! Kaptenen till "
    f"centralen! " + _reasons(d),
    "xo.phone.silent": lambda d: "Kapten, starpom. Ingen har ringt, läget är oförändrat.",
}
phrases.register(PHRASES)

XO = f"{R.CAPTAIN}, старпом."
RU_PHRASES = {
    "xo.took": lambda d: "Командование принял. Если что, разбужу.",
    "xo.already": lambda d: f"{XO} Командование уже у меня.",
    "xo.captain_has": lambda d: f"{XO} Командование у вас.",
    "xo.not_in_command": lambda d: f"{XO} Командование у вас.",
    "xo.time_refused": lambda d: f"{XO} Так быстро только когда вахту несу я.",
    "xo.accept": lambda d: "Добро. Исполнять.",
    "xo.decline": lambda d: "Нет. Отставить.",
    "xo.unanswered": lambda d: f"{XO} Ответа по донесению нет. Уходим на глубину.",
    "xo.resume": lambda d: "Опасность миновала, но транспорт ушёл. Не догнать." if d.get("gone") else "Опасность миновала. Продолжаем выполнять задачу.",
    "xo.report": lambda d: f"{XO} Докладываю обстановку." + _friends_ru(d),
    "xo.handback": lambda d: f"{XO} Командование сдал." + _friends_ru(d),
    "xo.ring": lambda d: "",
    "xo.call": lambda d: f"{XO} Прошу вашего решения.",
    "xo.orderly": lambda d: "Товарищ командир, старпом просит позвонить в центральный.",
    "xo.danger": lambda d: "Командир, в центральный! Командир, в центральный!",
    "xo.phone.silent": lambda d: f"{XO} Всё спокойно.",
}
phrases.register_ru(RU_PHRASES)


class FirstOfficer(CabinMixin, DirectiveMixin, RoomsMixin, ReportAscentMixin, KeepOffMixin, Station):
    role = Role.XO
    # båten kom tillbaka ur vilan på en annan plats (sjömil, kurs dit), till lägesrapporten; klassens värde:
    # en sparfil från före flytten
    moved: tuple[float, float] | None = None
    moved_why: tuple[str, bool] = ("ships", False)      # … varför, och om vi lättade från botten (`Relocated`)
    task_word: dict | None = None       # uppdraget efter vilan (L8, `PassageStation.back`), till överlämnandet
    _recall_seen: bool | None = None    # hemkallelsen är sagd (klassens värde: en äldre sparfil, som inte vet det)
    # vem som gav den senaste ordern (OrderIssued.by): rummet lämnar över tyst när kaptenen loggat ut
    _issued_by: str = "captain"
    # kaptenen har loggat ut (rummet lämnade över): ingen att ringa, och starpom behåller befälet också i fara, tills han är tillbaka
    logged_out: bool = False
    # steget i uppdraget som starpom lämnade för en fara, och när (klassens värde: äldre sparfiler)
    left: tuple[str, int] | None = None
    _calm_t: int | None = None          # sedan när faran är borta
    HELP_GROUP = "hytten"
    COMMANDS = [
        CommandSpec(r"(?:starpom (?:har|tar|övertar|overtar) befälet|starpom (?:har|tar) befalet|"
                    r"(?:överlämna|overlamna|lämna över|lamna over|ge) befälet(?: till starpom)?|"
                    r"(?:överlämna|overlamna|lämna över|lamna over|ge) befalet(?: till starpom)?)",
                    lambda m: HandOver(), "starpom har befälet"),
        CommandSpec(r"(?:jag (?:har|tar) (?:befälet|befalet)|(?:kaptenen )?till centralen|"
                    r"(?:gå|ga) (?:till )?(?:centralen|(?:avdelning )?3))",
                    lambda m: TakeBack(), "jag har befälet"),
        CommandSpec(r"(?:ring (?:centralen|starpom)|lägesrapport|lagesrapport)",
                    lambda m: CallCentral(), "lägesrapport"),
        CommandSpec(r"(?:svara|svara telefonen|lyft luren)", lambda m: AnswerPhone(), "svara"),
        *cabin.COMMANDS,
        *directives.COMMANDS,
        *walk.COMMANDS,
    ]

    # larmförslaget starpom just verkställt själv (typ, order, sekund): Game frågar keeps_time_scale samma
    # sekund, efter on_suggestion. Sparas inte; gäller bara den sekunden.
    _decided: tuple[str, str, int] | None = None
    SAVE_SKIP = {"_decided": None}

    def __init__(self, game):
        super().__init__(game)
        self.in_command = False
        self.captain_at = "central"         # central, cabin (hytten) eller ett av rummen (`sim/rooms.py`, `WALKS`)
        self.ring_t: int | None = None      # telefonen ringer sedan
        self.orderly_t: int | None = None   # ordonnansen knackade
        self.pending: list[dict] = []       # det kaptenen ska få veta (orsaker)
        self.asking: dict | None = None     # förslaget starpom senast bad kaptenen besluta om
        self.lamp = False
        self.decisions: list[tuple[str, str]] = []   # (klocka, order) sedan förra samtalet
        self._seen: set[str] = set()
        self._convoy_seen = False
        self._telegrams_seen = 0
        self._hunt_seen = False
        self._time_warned = False
        self._asked: dict[str, int] = {}    # fråga -> senast ringd
        # kaptenens order per telefon medan starpom har befälet: sak -> (tid, ordertext)
        self.phone_orders: dict[str, tuple[int, str]] = {}
        sc = getattr(game, "scenario", None)
        self.order_day = first_day(sc) if sc and sc.secret_order else None

    def _after_load(self) -> None:
        """En sparfil från före rättelsen minns kaptenens egna ord i `kurs mot` per telefon (SP1). Spelet är redan inläst."""
        self.phone_orders = {slot: (t, _canon(self.game.own_words(text))) for slot, (t, text) in self.phone_orders.items()}
        for p in self.pending:
            if "ordered" in p:
                p["ordered"] = _canon(self.game.own_words(p["ordered"]))
        if self.notes:
            self.notes = tuple((t, without_phone_order(text, self.game.own_words)) for t, text in self.notes)
            self.note_data = tuple((without_phone_order(text, self.game.own_words),
                                    {**d, "ordered": _canon(self.game.own_words(d["ordered"]))} if "ordered" in d else d)
                                   for text, d in self.note_data)

    def attach(self, bus) -> None:
        super().attach(bus)
        bus.subscribe(ReportDelivered, self._on_report)
        bus.subscribe(OrderIssued, self._on_issued)
        bus.subscribe(Relocated, self._on_relocated)
        bus.subscribe(Boarded, self._on_boarded)

    def _on_order_issued(self, e: OrderIssued) -> None:
        self._issued_by = e.by              # on_order ser vem som gav ordern
        if e.by == BY_ROOM:
            self.logged_out, self.ring_t = isinstance(e.order, HandOver), None
        elif e.by == "captain":
            self.logged_out = False
        super()._on_order_issued(e)

    def _on_relocated(self, e: Relocated) -> None:
        """Båten kom tillbaka ur vilan på en annan plats (`Sea.wake`): starpom säger det i lägesrapporten."""
        self.moved = (math.hypot(e.dx, e.dy), bearing_to(0.0, 0.0, e.dx, e.dy))
        self.moved_why = (e.why, e.lifted)

    def _on_boarded(self, e: Boarded) -> None:
        """En ny båt går in i området (M5.4): den flyttades till sin plats av staben, inte av starpom."""
        self.moved = None

    def _on_issued(self, e: OrderIssued) -> None:
        """Kaptenens order per telefon: starpom ändrar dem inte själv på ett förslag."""
        self._note_stop(e.order, e.by == "captain" and not self.game.accepting)
        self._note_answer(e.order, e.by)
        if self.in_command and e.by == "captain":
            for slot in order_slots(e.order):
                self.phone_orders[slot] = (e.t, _canon(self.game.own_words(e.text)))

    # --- läget ------------------------------------------------------------------
    def status_fields(self) -> dict:
        return {"command": "starpom" if self.in_command else "captain",
                "captain_at": self.captain_at,
                "phone": "ring" if self.ring_t is not None else "lamp" if self.lamp else None,
                "order_day": self.order_day, "date": self._date(), "door": self._door(),
                "decision": self._decision(),
                "decision_why": suggestion_why(self.asking.get("why")) if self._decision() else None,
                **self._cabin_fields()}

    def _date(self) -> str | None:
        """Dagens datum i almanackan."""
        day = day_now(self.order_day, self.game.start_clock, self.now)
        return day_words(day) if day else None

    def room_items(self, at: str) -> list:
        return self._room_items()

    def _decision(self) -> str | None:
        """Förslaget som väntar på kaptenens ja eller nej sedan han svarat i telefonen."""
        if not self.in_command or self.asking is None or self.ring_t is not None:
            return None
        sug = self.game.active_suggestion()
        if (sug[0] if sug is not None else self._open_ask()) != self.asking["proposed"]:
            return None
        return f"{self.asking['who']} föreslår {self.asking['proposed']}"

    def _door(self) -> str | None:
        """Hyttdörren: ordonnansen står utanför och knackar."""
        if self.captain_at != "cabin":
            return None
        if self.ring_t is not None and self.now - self.ring_t >= ORDERLY_S - STEPS_S:
            return "steps"
        if self.orderly_t is not None and self.now - self.orderly_t < AJAR_S:
            return "ajar"
        return None

    def _situation(self) -> dict:
        from .officer import OfficerStation
        try:
            d = self.game.station(OfficerStation).briefing_data(0)
        except KeyError:
            st = self.own.state
            d = {"depth": st.depth, "course": st.course, "speed": round(st.speed),
                 "contacts": [], "civil": 0, "convoy": None}
        st = self.own.state
        d.update(depth=st.ordered_depth, course=st.ordered_course,
                 speed=round(st.ordered_speed, 1))
        if n := len(self.game.knowledge.friendly_boats):     # bara det staben sagt (7.0)
            d["friendly_boats"] = n
        return d

    def _mark_seen(self) -> None:
        """Det kaptenen redan vet när han lämnar över."""
        k = self.game.knowledge
        self._seen = {t.designation for t in k.tracks.values()}
        self._convoy_seen = k.convoy is not None
        self._telegrams_seen = len(k.telegrams)
        self._recall_seen = self.game.recalled()
        self._hunt_seen = k.hunted(self.now)
        self._time_warned = False

    # --- order -------------------------------------------------------------------
    def intercept(self, order: Order) -> bool:
        if isinstance(order, SetTimeScale):
            if order.scale > REST_SCALE and not self.in_command:
                self.say("xo.time_refused")
                return True
            self.scale_before = self.entered = None     # kaptenen väljer själv: centralen ändrar den inte tillbaka
            self.spool = None
        if isinstance(order, (AcceptSuggestion, DeclineSuggestion)) and self.in_command and \
                self.ring_t is not None:
            self._answer()                  # ja eller nej: kaptenen lyfter luren först
        if isinstance(order, (AcceptSuggestion, DeclineSuggestion)) and self.in_command:
            self._late_answer()
        if isinstance(order, DeclineSuggestion):
            self._note_no()
        return False

    def on_order(self, order: Order) -> None:
        if self._issued_by != "starpom" and not isinstance(order, (walk.GoTo, TakeBack)):
            self.entered = None             # en order i hytten: han är där, och går inte bara igenom
        if self._cabin_order(order) or self._directive_order(order) or self._room_order(order):
            return
        match order:
            case HandOver():
                if self.in_command:
                    if self._issued_by != BY_ROOM:
                        self.say("xo.already")
                    return
                self._take_command()
                if self._issued_by != BY_ROOM:      # kaptenen har loggat ut: ingen hör kvittensen
                    self.say("xo.took", self._situation(), kind="ack", extra_delay=-1)
            case TakeBack():
                if not self.in_command and self.captain_at != "central":
                    self._walk("central")       # kaptenen har befälet och kommer tillbaka ur en avdelning
                elif not self.in_command:
                    self.say("xo.captain_has")
                elif self._passing():
                    self._pass_on("central")
                else:
                    self._arrive()
            case CallCentral():
                if not self.in_command:         # kaptenen är i centralen: vakthavande svarar
                    from .officer import OfficerStation
                    try:
                        self.game.station(OfficerStation).situation_report()
                    except KeyError:
                        self.say("xo.not_in_command")
                    return
                d = self._situation()
                d["decisions"] = list(self.decisions)
                d["reasons"] = list(self.pending)
                if self.ring_t is None and self._decision() and \
                        not any(r["kind"] in ("suggestion", "phone_order") for r in self.pending):
                    # förslaget ordonnansen bad om väntar fortfarande på kaptenens ja eller nej
                    d["reasons"].append({"kind": "suggestion", **self.asking})
                self._note_asking()
                self._clear_calls()
                self.say("xo.report", d)
            case AnswerPhone():
                if not self.in_command:
                    self.say("xo.not_in_command")
                elif self.pending:
                    self._answer()
                else:
                    self.say("xo.phone.silent")

    def _take_command(self) -> None:
        """Starpom tar befälet och kaptenen går till hytten."""
        self.in_command = True
        self.captain_at = "cabin"
        self.scale_before = self.called_t = self.call_data = self.call_order = None
        self.entered = None
        self.phone_orders = {}
        self._new_watch()
        self._kept_off = None
        self.decisions = []
        self.pending = []
        self.asking = None
        self.lamp = False
        self.spool = None
        self.notes = self.note_data = ()
        self._mark_seen()

    def keeps_time_scale(self, report) -> bool:
        """Med befälet: larm som bara tänder lampan (eller som han själv bevakar) väcker inte
        kaptenen och sänker inte tiden. Frågor och fara sänker han själv (_wake). Ett larmförslag
        han själv verkställt inom sitt mandat sänker inte heller tiden: det tände lampan (on_suggestion)."""
        if not (self.in_command and self.captain_at == "cabin"):
            return False
        if report.kind == "suggest" and \
                self._decided == (report.type, report.data.get("order"), self.now):
            return True
        return alarm_level(report.type) in ("info", None)

    def _answer(self) -> None:
        """Kaptenen svarar: starpom säger varför han ringde."""
        d = {"reasons": list(self.pending)}
        self._note_asking()
        self._clear_calls()
        self.say("xo.call", d, extra_delay=-1)

    def _note_asking(self) -> None:
        """Det senaste förslaget i samtalet är det kaptenens ja eller nej gäller."""
        for r in reversed(self.pending):
            if r["kind"] in ("suggestion", "phone_order"):
                self.asking = {"who": r["who"], "proposed": r["proposed"], "why": r.get("why")}
                return

    def _clear_calls(self) -> None:
        self.pending = []
        self.ring_t = None
        self.lamp = False

    # --- förslagen ---------------------------------------------------------------
    def _step_broken(self, order: str) -> Step | None:
        """Uppdragets steg, om ordern tar ifrån det något det behöver, också när de jagar oss."""
        step = self.game.mission_step()
        return step if step is not None and step.breaks(self.game._parts(order), self.own.state.ordered_depth) else None

    def _resume_watch(self) -> None:
        """Lämnade han uppdraget för en fara: när den varit borta en stund, och rådet vi följde inte längre står fast, tar han upp det
        igen. Stationernas råd för uppdraget kommer då genast (`Station.suggest`), och han säger ja till dem."""
        if self.left is None:
            return
        name, t = self.left
        k = self.game.knowledge
        if k.order_tasks_t > t or self.game.recalled() or not self._officer().task_left():
            self.left = self._calm_t = None         # ett nytt uppdrag, eller det är gjort: inget att ta upp
            return
        if self.game.danger_now() is not None or any(f.level <= Level.ESCAPE and self.now - f.t < HOLD_S for f in self.game.followed):
            self._calm_t = None
            return
        if self._calm_t is None:
            self._calm_t = self.now
        if self.now - self._calm_t >= RESUME_CALM_S:
            self.left = self._calm_t = None
            self.game.resumed_t = self.now
            step, off = self.game.mission_step(), self._officer()
            if "frakt" in k.order_tasks and not off.freight_open():
                off.freight_gone()          # ingen väg till det: säg inte att vi tar upp det
                self.say("xo.resume", {"name": name, "gone": True})
                self.game.log("STARPOM: fraktfartyget är utom räckhåll")
                return
            if step is not None:
                name = step.name            # det som väntar nu: titten kan ha blivit vägen dit igen
            wait = self._masts_wait()
            self.say("xo.resume", {"name": name, **({"minutes": wait} if wait else {})})
            self.game.log(f"STARPOM tar upp uppdraget igen: {name}")

    def _masts_wait(self) -> int:
        """Minuterna tills besättningen föreslår vägen upp till masterna, om steget behöver dem och området inte är tyst (rådens ordning e)."""
        step = self.game.mission_step()
        if step is None or not step.up or self.own.state.ordered_depth <= MASTS_M:
            return 0
        w = self.game.advice_wait("periskopdjup", Level.MISSION, needed=True)
        return math.ceil((w.until - self.now) / 60) if w is not None and w.until is not None else 0

    def _officer(self) -> OfficerStation:
        return self.game.station(OfficerStation)

    def _objection(self, report, order: str) -> dict | None:
        """Går förslaget emot det som för ordern framåt? Fasta regler, ingen slump.
        Larm och jakttecken går alltid före: då verkställs förslaget."""
        if report.alarm or self.game.knowledge.hunted(self.now):
            return None
        parts = [self.game.registry.parse(p) for p in split_orders(order)]
        nav = self._nav()
        # navigatören styr mot skjutläget eller efter en kontakt: kursförslag från andra
        # stationer (t.ex. plottets TMA-gir) skulle avbryta det
        if nav is not None and nav.goal in ("attack", "follow") and \
                report.role != Role.NAVIGATOR.value and any(isinstance(o, STEERING) for o in parts):
            return {"why": nav.goal, "designation": nav.steer.designation}
        if self._to_goal() and any(isinstance(o, SettleOnBottom) for o in parts):       # som när vi är hemkallade (`_settle_proposal`)
            return {"why": "goal", "name": self.spool.name}
        if self.directives.task == "evade" and any(isinstance(o, GoToWait) for o in parts):
            return {"why": "directive", "task": "evade", "designation": ""}     # stilla vid fartygens väg: inte att hålla undan
        if (against := self._steers_against(report, any(isinstance(o, STEERING) for o in parts))) is not None:
            return against
        if (escort := self._against_escort(report, parts)) is not None:
            return escort
        # uppdragets pågående steg: rådet väntar oftast redan hos stationen (regel f), men steget kan ha börjat sedan det gavs
        a = self.game.suggestion_advice
        if a is not None and a["level"] > Level.MISSION and not (step := self.game.step()) is None and \
                not matches(a["mark"], step.serves) and self._step_broken(order) is not None:
            return {"why": "step", "name": step.name}
        # ordern kräver en rapport och radion behöver masten: inte djupare än antenndjup
        radio = self._radio()
        if "rapport" in self.game.knowledge.order_tasks and radio is not None and \
                radio.needs_mast() and report.role != Role.NAVIGATOR.value and any(
                    isinstance(o, SettleOnBottom) or
                    isinstance(o, SetDepth) and o.depth > (radio.up_depth() or ANTENNA_DEPTH)
                    for o in parts):
            return {"why": "report"}
        return None

    def _against_phone_order(self, report, order: str) -> dict | None:
        """Går förslaget emot en order kaptenen gett per telefon de senaste tio minuterna?
        Larm och jakttecken går före, som i _objection."""
        if report.alarm or self.game.knowledge.hunted(self.now):
            return None
        for part in split_orders(order):
            wanted = self.game.registry.parse(part)
            for slot in order_slots(wanted):
                if slot in self.phone_orders:
                    t, text = self.phone_orders[slot]
                    if self.now - t <= PHONE_ORDER_S and self.game.registry.parse(text) != wanted:
                        return {"ordered": text, "clock": self.game.clock_str(t)[:5]}
        return None

    def _nav(self) -> NavigationStation | None:
        try:
            return self.game.station(NavigationStation)
        except KeyError:
            return None

    def _radio(self) -> RadioStation | None:
        try:
            return self.game.station(RadioStation)
        except KeyError:
            return None

    def on_suggestion(self, report) -> bool:
        if report.type == "order.did_you_mean":
            return False                # "Menade ni …?" gäller kaptenens egen order: bara hans ja verkställer den, och ingen ringer om det
        order = report.data["order"]
        if not self.in_command:
            self._note_send_question(report)
            return False
        if in_mandate(self.game, order) and (why := self._objection(report, order)) is not None:
            self.decisions.append((self.game.clock_str()[:5], f"nej till {order}"))
            self.say("xo.decline", {"who": report.speaker.split(" (")[0], "proposed": order, **why},
                     kind="ack", extra_delay=-1)
            self.game.log(f"STARPOM avslår: {order!r} ({why})")
            return True
        if in_mandate(self.game, order) and (ph := self._against_phone_order(report, order)):
            self._wake("question", {"kind": "phone_order", "who": report.speaker.split(" (")[0],
                                    "proposed": order, "why": _why_of(report), **ph})
            return False
        if in_mandate(self.game, order) and self._only_for_report(report, order):
            # sändningen är kaptenens beslut: fråga före uppgången, inte uppe vid ytan
            self._ask_open(report)
            self._wake("question", {"kind": "suggestion", "who": report.speaker.split(" (")[0], "proposed": order,
                                    "why": _why_of(report), "report": "away" if self.logged_out else "ask"})
            return False
        if in_mandate(self.game, order):
            step, a, why = self._step_broken(order), self.game.suggestion_advice, self.game.danger_now()
            escapes = a is not None and Level.SAVE <= a["level"] <= Level.ESCAPE
            if step is not None and escapes and why is None and not report.alarm and a["level"] == Level.ESCAPE and \
                    any(isinstance(o, SettleOnBottom) for o in self.game._parts(order)):
                # till botten utan en fara är att ge upp uppdraget: kaptenens beslut
                self._wake("question", {"kind": "suggestion", "who": report.speaker.split(" (")[0],
                                        "proposed": order, "why": _why_of(report), "step": step.name})
                return False
            leaves = {}
            if step is not None and (escapes or report.alarm) and why is not None:
                if self.left is None:               # han säger det en gång, inte för varje råd i jakten
                    leaves = {"leaves": {"name": step.name, "why": why}}
                    self.left = step.name, self.now
                self._calm_t = None
            self.decisions.append((self.game.clock_str()[:5], order))
            self.say("xo.accept", {"who": report.speaker.split(" (")[0], "proposed": order, **leaves},
                     kind="ack", extra_delay=-1)
            self.game.log(f"STARPOM beslutar: {order!r}")
            self.game.follow(order, self.game.suggestion_advice)    # rådet står fast som när kaptenen svarat ja
            self.game.command(order, by="starpom")
            if report.alarm:
                # larmet är hanterat: tiden står kvar (keeps_time_scale) och lampan säger att något hänt
                self._decided = (report.type, order, self.now)
                if not any(p.get("type") == report.type for p in self.pending):
                    self._wake("info", {"kind": "alarm", "type": report.type, "text": report.text})
            if report.type.startswith("radio.prewarn") and \
                    "rapport" in self.game.knowledge.order_tasks:
                self._wake("question", {"kind": "window", "clock": report.data.get("clock", "")})
            return True
        fresh = self._note_send_question(report)
        if self._sends(order):
            self._ask_open(report)
        self._wake("danger" if report.alarm else "question",
                   {"kind": "suggestion", "who": report.speaker.split(" (")[0],
                    "proposed": order, "why": _why_of(report)}, fresh=fresh)
        return False

    # --- väckning ------------------------------------------------------------------
    def _on_report(self, e: ReportDelivered) -> None:
        r = e.report
        self._call_to_central(r)
        if not self.in_command or not (r.alarm or r.type == "off.ready") or r.role == self.role.value or r.kind == "suggest":
            return
        level = alarm_level(r.type)
        if level is None:
            return
        if level != "danger" and any(p.get("type") == r.type for p in self.pending):
            return                          # samma slags larm väntar redan på kaptenen
        self._wake(level, {"kind": "alarm", "type": r.type, "text": r.text})

    def _wake(self, level: str, reason: dict[str, Any], fresh: bool = False) -> None:
        """level: info (lampan), question (telefonen ringer) eller danger (högtalaren). fresh: en ny fråga, fast ordertexten nyss ringt."""
        if not self.in_command:
            return
        if self.logged_out:
            return self._leave_note(reason)
        level = self._ring_level(level, "turned" if reason.get("turned") else reason["kind"])
        if level == "question":
            key = f"{reason['kind']}:{reason.get('type') or reason.get('proposed') or ''}"
            if reason["kind"] in ("suggestion", "alarm", "phone_order"):
                if not fresh and self.now - self._asked.get(key, -10**9) < REPEAT_S:
                    return
                self._asked[key] = self.now
        if reason.get("report") is not None:        # frågan om uppgången en gång i samtalet, inte en gång per påminnelse
            self.pending = [r for r in self.pending if r.get("report") is None or r["proposed"] != reason["proposed"]]
        self.pending.append(reason)
        self.game.log(f"STARPOM väcker ({level}): {reason}")
        self._note(reason_text(reason), reason)
        if level == "info":
            self.lamp = True
            if self.captain_at != "cabin":  # i de andra rummen
                self.game.set_time_scale(1, "avdelningarna")
            return
        self._pause_spool()
        self.game.set_time_scale(1, "starpom")
        if level == "danger":
            d = {"reasons": [reason]}
            self.pending.remove(reason)     # sagt i högtalaren; upprepas inte
            self.say("xo.danger", d, alarm=True, extra_delay=-1)
            self._arrive(first=reason)
            return
        if self.ring_t is None:
            self.ring_t = self.now
            self.say("xo.ring", kind="system", extra_delay=-1)

    def _leave_note(self, reason: dict[str, Any]) -> None:
        """Ingen kapten ombord: starpom behåller befälet, beslutar inom mandatet och lägger en lapp på skrivbordet. Det senaste av varje
        slag står i lägesrapporten när kaptenen kommer tillbaka."""
        key = lambda r: (r["kind"], r.get("type") or r.get("proposed"))       # noqa: E731
        notes = [*(r for r in self.pending if key(r) != key(reason)), reason]
        rest = [r for r in notes if not _stays(r)][-LOGGED_OUT_KEEP:]
        self.pending = [r for r in notes if _stays(r) or any(r is x for x in rest)]
        self.lamp = True
        self.game.log(f"STARPOM utan kapten ombord: {reason}")
        self._note(reason_text(reason))

    def _watch(self) -> None:
        k, now = self.game.knowledge, self.now
        hunted = k.hunted(now)
        if hunted and not self._hunt_seen:
            self._wake("danger", {"kind": "hunted"})
        self._hunt_seen = hunted
        for tr in sorted(k.tracks.values(), key=lambda t: t.first_t):
            if tr.designation in self._seen or not tr.held:
                continue
            if tr.benign or tr.friendly:
                self._seen.add(tr.designation)
                self._wake("info", {"kind": "civil", "designation": tr.designation,
                                    "label": tr.classification})
                continue
            if is_big_ship(tr):
                self._seen.add(tr.designation)
                self._wake("question", {"kind": "big", "designation": tr.designation})
                continue
            sol = tr.solution
            if sol is None or sol.quality < Quality.OSAKER or tr.last_bearing is None:
                continue                    # vänta tills plottet vet något
            self._seen.add(tr.designation)
            self._wake("question", {"kind": "contact", "designation": tr.designation,
                                    "label": tr.classification, "bearing": tr.last_bearing,
                                    "range": sol.range_nm, "quality": int(sol.quality)})
        if k.convoy is not None and not self._convoy_seen:
            self._convoy_seen = True
            self._wake("question", {"kind": "convoy"})
        self._telegram_watch()
        nav = self._nav()
        if nav is not None and nav.goal == "attack" and nav.attack_eta_t is not None and \
                nav.attack_eta_t - now <= SUMMON_S and \
                self._asked.get(f"attack:{nav.steer.designation}", -10**9) < now - REPEAT_S:
            self._asked[f"attack:{nav.steer.designation}"] = now
            self._wake("danger", {"kind": "attack", "designation": nav.steer.designation,
                                  "minutes": max(1, round((nav.attack_eta_t - now) / 60))})
        if "anfall" in k.order_tasks and not hunted:
            self._target_watch()
        end = self.patrol_end       # tidsgränsen står i ordern
        if end is not None and not self._time_warned and end - now <= TIME_WARN_S:
            self._time_warned = True
            self._wake("question", {"kind": "time", "minutes": max(1, (end - now) // 60)})

    def _telegram_watch(self, recalled: bool = False) -> None:
        """Telegrammen sedan sist. Kriget, överenskommelsen och hemkallelsen ringer också med `direktiv ring fara`."""
        k = self.game.knowledge
        new = [t for t in k.telegrams[self._telegrams_seen:] if t.kind == "telegram"]
        self._telegrams_seen = len(k.telegrams)
        for t in new:
            turned = recalled or t.world is not None and t.world.about_phase and t.world.phase in TURNED
            self._wake("question", {"kind": "telegram", "number": t.number, **({"turned": True} if turned else {})})

    def _recall_watch(self) -> None:
        """Staben kallar hem oss, varje sekund: `tid till målet` är slut innan navigatören hinner föreslå kursen hem, annars
        avslog starpom den gång på gång."""
        if self._recall_seen is None:       # äldre sparfil: är vi redan hemkallade vet kaptenen det, och hans direktiv gäller
            self._recall_seen = self.game.recalled()
        if self._recall_seen or not self.game.recalled():
            return
        self._recall_seen = True
        if self.spool is not None and self.spool.what == "goal":
            self._reached({"what": "goal_recalled", "name": self.spool.name})
        if self.directives.task in ("post", "area"):        # … och direktivet förde oss tillbaka till posten
            self._end_task("Staben har kallat hem oss. Direktivet är avslutat, vi håller kursen.")
        self._telegram_watch(recalled=True)

    def _target_watch(self) -> None:
        """Anfallsorder: ett klassat stort fartyg med färsk lösning närmare än SUMMON_RANGE_NM
        ⇒ kaptenen till centralen (avfyringen är hans)."""
        now = self.now
        for tr in self.game.knowledge.tracks.values():
            sol = tr.solution
            if not tr.held or not is_big_ship(tr) or tr.class_quality < Quality.GOD or \
                    sol is None or sol.quality < Quality.OSAKER or now - sol.t > 180 or \
                    sol.range_nm > SUMMON_RANGE_NM:
                continue
            key = f"target:{tr.designation}"
            if now - self._asked.get(key, -10**9) < REPEAT_S:
                continue
            self._asked[key] = now
            self._wake("danger", {"kind": "target", "designation": tr.designation,
                                  "label": tr.classification, "range": sol.range_nm})
            return

    def update(self) -> None:
        if not self.in_command:
            return
        if self.ring_t is not None and self.captain_at == "cabin" and \
                self.now - self.ring_t >= ORDERLY_S:
            d = {"reasons": list(self.pending)}
            self._note_asking()         # förslaget väntar på kaptenens ja eller nej (hyttens kort)
            self._clear_calls()
            self.orderly_t = self.now
            self.say("xo.orderly", d, kind="system", extra_delay=-1)
        self._recall_watch()
        self._drop_sent_notes()
        if self.now % WATCH_S == 0:
            self._watch()
            self._resume_watch()
            self._unanswered_watch()
        if self.now % DIRECT_S == 0 and not self._passing():     # ett direktiv från förra gången väntar tills han stannat
            self._direct()
        self._cabin_update()

    def _arrive(self, first: dict | None = None) -> None:
        """Kaptenen är i centralen: befälet tillbaka och lägesrapport. first: larmet som kallade
        kaptenen i högtalaren, först bland skälen."""
        d = self._situation()
        d["decisions"] = list(self.decisions)
        d["reasons"] = ([first] if first else []) + list(self.pending)
        if self.moved is not None:
            d["moved_nm"], d["moved_course"] = self.moved
            d["moved_why"], d["moved_lifted"] = self.moved_why
            self.moved = None
        if self.task_word is not None:
            d["task"], self.task_word = self.task_word, None
        self.in_command = False
        self.left = self._calm_t = None         # kaptenen har befälet: vad som tas upp igen är hans sak
        self.entered = None
        self.captain_at = "central"
        self.spool = self._report_ask = None
        self._end_task()
        self._clear_calls()
        self.decisions = []
        self.game.set_time_scale(1, "kaptenen")
        self.say("xo.handback", d, extra_delay=-1)
