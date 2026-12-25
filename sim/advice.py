"""Rådens prioritetsordning: vilket förslag som går först, och hur länge ett råd står fast.

Kaptenens beslut 2026-12-23: "besättningen ger många olika förslag … bevara båten prio 1 och därefter uppdraget".
Varje förslag har en nivå där det ges (`Station.suggest(..., level=Level.X)`, `Proposal.level`), den högsta går först:

    SAVE     1  rädda båten: grund, is, torped i vattnet, läcka, haveri
    ESCAPE   2  undkomma: jakt, sonar, radar, flyg
    MISSION  3  uppdraget: rapporten, sambandet, skjutläget, fotot, titten mot konvojen, stabens uppgifter
    LEARN    4  veta mer: fix, plottets ben, lyssna akterut, skiktet i lugn
    ROUTINE  5  rutin: trim, omladdning, mindre reparationer

och utanför ordningen `ORDER` (följdrådet på en order kaptenen själv gett: han har redan valt) och `LESSON`
(övningen, rundturen och manöverprovet: kaptenen har bett om stegen).

Reglerna (`Game.advice_wait` prövar dem när förslaget görs, när det levereras och medan det står):
(a) lägre får vänta på högre: medan en fara på nivå 1–2 pågår (`Concern`, ur stationernas `concerns`) väntar råden på
    nivå 3–5 om det faran rör (`blocks`);
(b) jaktens råd är ett: vakthavande väger ihop sonars och maskins (`stations/evasion.py`);
(c) stå fast: ett råd kaptenen följt (`Followed`) vänds inte inom `HOLD_S` av ett råd på samma eller en lägre nivå, om
    inget viktigt hänt sedan dess (`_news`), och inte om en frist stänger under tiden (`deadline`);
(d) bryts ett följt råd ändå säger rapporten vad som avbryts och varför (`data["change"]`, texten i `sim/phrases.py`);
(e) besättningen minns (`masts`): har radarn, flyget eller jakten nyss drivit ned oss, eller pingar någon nära, föreslås
    vägen upp till masterna först när det varit tyst (`Station.mast_risk`), eller när båten flyttat sig. Det nödvändiga
    (`needed`, eller en frist) får gå, och säger då risken i samma råd (`data["mast_risk"]`). Rapporten om ett fartyg
    (`about`) väntar inte på pingar, och kortast efter jakt, radar och flyg;
(f) uppdragets pågående steg (`Step`, `stations/steps.py`) skyddar djupet, kursen och farten det behöver mot råden på nivå
    4–5, så länge det pågår och inte bara i tio minuter. Nivå 1–2 går före. Försiktighet utan fara är ingen fara då
    (`Station.precaution`);
(g) i världen: två råd åt var sitt håll kommer inte tätt inpå varandra. Det senare väntar `APART_S`, vad kaptenen än svarar
    på det första och också när båda är steg i samma plan, om inget viktigt hänt (`Game.lately`, `apart`). Det som bara gäller
    medan öppningen är ovanför oss (`FLEETING`) väntar inte, och inte vägen bort från havets kant (`EDGE`) på ett råd på nivå 3–5 när en
    fara är nära: grundet och undanmanövern går före kanten.

Ett nej minns besättningen också (`Game.declined`, `DECLINED_S`): samma råd med samma order på nivå 3–5 väntar.

Bara råden väntar, aldrig varningar och rapporter. Ett råd som väntar förbrukar ingen cooldown. Kunskap: inget här ser
världen; läget kommer ur det stationerna vet.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
from typing import Any, Iterable

DECLINED_S = 1800           # ett nej: samma råd med samma order på nivå 3–5 kommer inte igen inom så här lång tid
HOLD_S = 600                # så länge står ett följt råd fast
APART_S = 120               # … och så länge väntar ett råd åt ett annat håll än det besättningen nyss gett (g)
DRIVEN_S = 3600             # nedjagade från masterna, eller jagade: så länge ska området ha varit tyst innan vi föreslår vägen upp
DRIVEN_MAX_S = 10800        # … dubbelt så länge för varje gång till, högst så här länge
DRIVEN_NEEDED_S = 1800      # det nödvändiga (rapporten ordern kräver), och båten som flyttat sig
SIGN_S = 1800               # en nära ping, eller ett örlogsfartyg i plottet: fixen och det andra som kan vänta …
SIGN_NEEDED_S = 600         # … och det nödvändiga: aldrig upp minuten efter en nära ping
SIGN_REPORT_S = 180         # … och rapporten om ett fartyg (`about`): lösningen åldras, och risken sägs i rådet
SIGN_MISSION_S = 900        # … och titten mot konvojen
MOVED_NM = 5.0              # så långt från platsen där de drev ned oss: det är inte samma område
DROVE = ("hunted", "radar", "air")
EVASIONS = ("off.suggest.shake", "sonar.suggest.evade", "sonar.suggest.spoil", "eng.suggest.lift")     # svaren på en jakt
DEADLINE_LEFT_S = 300       # en frist: skulle vänta till senare än så här lång tid före den, vänta inte
STEPS = {"depth": 30.0, "speed": 3.0, "course": 45.0}   # en mindre ändring än så vänder inget
WAY_OFF_DEG = 60.0          # på väg till uppgiften: en kurs mer än så från vägen dit lämnar den
ANY = "*"                   # `follows`: nästa steg i en plan kaptenen redan valt; väntar aldrig
EDGE = "nav.suggest.area"   # bort från havets kant: med en fara nära väntar det inte på ett råd på nivå 3–5 åt ett annat håll (g)
FLEETING = ("nav.suggest.stop_here", "nav.suggest.station_stop")    # gäller bara medan öppningen är ovanför oss: en väntan är ett nej (g)
GROUND = ("nav.suggest.shoal", "nav.suggest.land")     # `follows`: kursen är prövad mot kortet, grundet är rundat
DRIVES = ("off.suggest.down", "off.suggest.shake", "bridge.suggest.dive")     # råden som driver ned oss från masterna
TELLS_RISK = ("radio.suggest.air_clear",)       # säger redan själva när flyget hördes
ASKED = "?"                 # `follows`: kaptenen bad om förslag; får vända på ett tidigare råd

EVERYTHING = ("depth", "speed", "course", "motor", "up", "shallow", "mast")
MASTS_M = 30.0              # så grunt går vi för masterna och antennen (`ownship.ANTENNA_DEPTH`, sanningen: testet jämför)
SHALLOW = ("shallow",)       # radarn och flyget: bara vägen upp till masterna, inte den till långvågsdjupet
# vad ordern rör utöver det den ställer in (klassnamn: modulen känner inga stationer)
# styrorderna: målet är deras plats på kursaxeln (`settings`), så att två olika mål, eller ett mål och en siffra, är ett byte
_STEERS = frozenset({"SteerTo", "GoToWait", "FollowFairway", "FollowContact", "AttackApproach", "GoToStation", "GoToOpening",
                     "SearchLead", "TurnBy"})
_MASTS = frozenset({"PeriscopeLook", "PeriscopeHold", "RadarSweep", "Photograph", "SendReport", "Intercept"})
_FIXES = frozenset({"TakeFix", "StarFix"})


class Level(IntEnum):
    ORDER = 0
    SAVE = 1
    ESCAPE = 2
    MISSION = 3
    LEARN = 4
    ROUTINE = 5
    LESSON = 6


def hearing(designation: str) -> tuple[str, ...]:
    """`follows` för plottets ben och sonars gir om samma kontakt: benet lägger den akterut, giren hämtar den igen och är
    själv nästa ben. Utan det kom den ena tio minuter efter den andra, och övningens skott fick ingen lösning."""
    return f"plot.suggest:{designation}", f"sonar.suggest.astern_lost:{designation}"


def matches(mark: str, marks: str | tuple[str, ...]) -> bool:
    """Är rådet (`mark`: typen och kontakten) ett av `marks`? En typ utan kontakt är en början, en beteckning gäller hel: S-2 är inte S-21."""
    return any(mark == m if ":" in m else mark.startswith(m) for m in ((marks,) if isinstance(marks, str) else marks) if m)


@dataclass(frozen=True)
class Step:
    """Det uppdragets pågående steg behöver nu (`stations/steps.py`). Råd på en lägre nivå tar det inte ifrån oss (`breaks`)."""
    name: str                   # det starpom kallar det: "fraktfartyget", "rapporten", "posten" …
    up: bool = False            # masterna: inte längre ned än vi är beordrade
    way: float | None = None    # kursen dit, vart vi än är på väg just nu: ingen ny kurs mer än `WAY_OFF_DEG` från den
    speed: float = 0.0          # inte långsammare än så
    stay: bool = False          # navigatören håller läget: ingen annan kurs, fart eller plats
    afloat: bool = False        # på posten: inte till botten
    serves: tuple[str, ...] = ()        # råden som hjälper steget: "plot.suggest:S-2"
    goals: tuple[str, ...] = ()         # platsen i ordern, som styrordern kallar den (`_goal`): dit får vi styra

    def breaks(self, orders: Iterable[Any], ordered_depth: float) -> bool:
        """Tar orderna ifrån steget det som det behöver?"""
        orders = list(orders)
        new, names = settings(orders), {type(o).__name__ for o in orders}
        depth, course, speed = new.get("depth"), new.get("course"), new.get("speed")
        if "SettleOnBottom" in names:
            return True
        if self.up and depth is not None and depth > MASTS_M and depth >= ordered_depth:
            return True
        if self.stay and (course is not None or speed is not None):
            return True
        if self.way is not None and course is not None and "GoToOpening" not in names and (
                course not in self.goals if isinstance(course, str) else abs((course - self.way + 180) % 360 - 180) > WAY_OFF_DEG):
            return True             # en annan plats (vraket) är också en annan väg
        return "Hover" in names and self.way is not None or speed is not None and 0 <= speed < self.speed - 0.5


@dataclass(frozen=True)
class Concern:
    """Något som gäller nu, så som en station vet det. since: när det började (nyare än ett följt råd: något viktigt har
    hänt). blocks: det råden på nivå 3–5 (och under farans egen) inte får röra medan det gäller (tomt: bara en nyhet). last: när det senast
    märktes. answers: råden som redan är svaret på det; för ett följt råd om något annat ("djup 60" för radarn) är varje
    nytt tecken en nyhet, för svaret bara en ny omgång. eases: så länge efter `last` räcker det att vänta för ett råd vars
    frist annars går ut."""
    level: Level
    why: str
    since: int
    blocks: tuple[str, ...] = ()
    last: int | None = None
    answers: tuple[str, ...] = ()
    eases: int = 0
    step: Step | None = None        # uppdragets pågående steg (nivå 3): det det behöver, inte en nyhet
    waits: bool = False             # vi väntar bara på något (radion i råken): spärrar, men är ingen nyhet och häver inget nej

    @property
    def new(self) -> bool:
        """Kan det vara ett skäl att ändra ett råd?"""
        return self.step is None and not self.waits

    def news_t(self, f: Followed) -> int:
        """När det blev något nytt för det följda rådet `f`."""
        if self.last is None or not self.answers or f.mark.startswith(self.answers):
            return self.since
        return self.last + 1        # tecknet som kom samma sekund som rådet följdes räknas


@dataclass(frozen=True)
class MastRisk:
    """Det senaste tecknet på att fienden kan se masterna här: "hunted", "radar", "air", "ping" eller "ship"."""
    why: str
    t: int


@dataclass(frozen=True)
class Followed:
    """Ett råd kaptenen (eller starpom med befälet) följt, på en axel."""
    axis: str
    new: float | str
    t: int
    level: Level
    mark: str               # rapporttypen och kontakten den gällde: "plot.suggest:S-4"


@dataclass(frozen=True)
class Wait:
    """Varför ett råd väntar: `rule` "danger" (a), "steady" eller "driven" (c), "step" (f), "apart" (g), `why` faran, det följda rådets typ eller steget,
    `until` när det senast släpper (None: när faran är över)."""
    rule: str
    why: str
    until: int | None = None


def mark(type: str, data: dict[str, Any]) -> str:
    d = data.get("designation")
    return f"{type}:{d}" if d else type


def _goal(o: Any) -> str:
    """Målet en styrorder går mot: platsen, kontakten eller orderns namn (väntläget, farleden, råken)."""
    return str(getattr(o, "name", None) or getattr(o, "designation", None) or type(o).__name__).strip().lower()


def settings(orders: Iterable[Any]) -> dict[str, float | str]:
    """Det orderna ställer in: axel -> värde (kursen: grader, eller målet för en styrorder)."""
    out: dict[str, float | str] = {}
    for o in orders:
        match type(o).__name__:
            case "SetDepth":
                out["depth"] = float(o.depth)
            case "SetSpeed" if o.level is None:
                out["speed"] = float(-o.speed if o.astern else o.speed)
            case "SetCourse":
                out["course"] = float(o.course)
            case "SetPropulsion":
                out["motor"] = o.mode
            case "SettleOnBottom":
                out["speed"] = 0.0          # stilla på botten: tvärt emot "turbin, fart 11" ur jaktens råd
            case name if name in _STEERS:
                out["course"] = _goal(o)
    return out


def touches(orders: Iterable[Any], ordered_depth: float) -> set[str]:
    """Allt orderna rör: axlarna, vägen upp (`up`, till masterna `shallow`) eller ned (`down`), masterna."""
    orders = list(orders)
    out = set(settings(orders))
    if "depth" in out:
        d = settings(orders)["depth"]
        out |= {"down"} if d >= ordered_depth else {"up", "shallow"} if d <= MASTS_M else {"up"}
    for o in orders:
        name = type(o).__name__
        if name == "GoToOpening":
            out |= {"up", "shallow"}
        elif name in _FIXES:
            out |= {"up", "shallow", "mast"}
        elif name in _MASTS:
            out.add("mast")
        elif name == "SettleOnBottom":
            out |= {"depth", "down"}
    return out


def differs(axis: str, a: float | str, b: float | str) -> bool:
    """Är det en ändring värd att kalla ett byte?"""
    if axis == "motor" or isinstance(a, str) or isinstance(b, str):
        return a != b
    if axis == "course":
        return abs((a - b + 180) % 360 - 180) > STEPS[axis]
    return abs(a - b) >= STEPS[axis]


def _news(c: Concern, level: Level) -> bool:
    """Är det som hänt ett skäl för ett råd på den här nivån? En fara för råden som räddar eller undkommer, stabens nya
    order för uppdraget (inte att ett steg i det börjat)."""
    return c.new and (c.level <= level <= Level.ESCAPE or c.level == level == Level.MISSION)


def danger(level: Level, orders: Iterable[Any], ordered_depth: float, concerns: Iterable[Concern],
           follows: str | tuple[str, ...] = "", now: int = 0, deadline: int | None = None, mark: str = "") -> Wait | None:
    """Regel (a), och (f): uppdragets pågående steg. mark: rådets typ och kontakt, för steget det hjälper (`Step.serves`)."""
    if not Level.MISSION <= level <= Level.ROUTINE:
        return None
    orders, concerns = list(orders), list(concerns)
    # steget gäller också nästa steg i en plan (`ANY`): sonar ville tillbaka till en kurs bort från stabens nya plats
    if level > Level.MISSION and (c := next((c for c in concerns if c.step is not None), None)) is not None and \
            not matches(mark, c.step.serves) and c.step.breaks(orders, ordered_depth):
        return Wait("step", c.step.name)
    if follows == ANY:
        return None
    what = touches(orders, ordered_depth)
    for c in sorted(concerns, key=lambda c: c.level):
        if c.eases and c.last is not None and deadline is not None and now - c.last >= c.eases and deadline - now <= HOLD_S:
            continue            # flyget hördes inte de senaste minuterna, och sambandstiden stänger
        if (c.level <= Level.ESCAPE or c.level < level) and what & set(c.blocks):
            return Wait("danger", c.why)
    return None


def changed(orders: Iterable[Any], followed: Iterable[Followed], now: int, follows: str | tuple[str, ...] = "") -> list[Followed]:
    """De följda råden (inom `HOLD_S`) som ordern skulle ändra; inte steget före i samma plan (`follows`)."""
    new = settings(orders)
    if follows == ANY:
        return []
    before = () if follows in ("", ASKED) else follows
    return [f for f in followed if now - f.t < HOLD_S and f.axis in new and differs(f.axis, f.new, new[f.axis])
            and not matches(f.mark, before)]


def reason(f: Followed, level: Level, concerns: Iterable[Concern]) -> str | None:
    """Det viktiga som hänt sedan rådet `f` följdes, om något."""
    new = [c for c in concerns if c.news_t(f) > f.t and _news(c, level)]
    return min(new, key=lambda c: (c.level, -c.since)).why if new else None


def steady(level: Level, orders: Iterable[Any], followed: Iterable[Followed], concerns: Iterable[Concern], now: int,
           follows: str | tuple[str, ...] = "", deadline: int | None = None) -> Wait | None:
    """Regel (c)."""
    if level in (Level.ORDER, Level.SAVE, Level.LESSON) or follows in (ANY, ASKED):
        return None
    concerns = list(concerns)
    for f in changed(orders, followed, now, follows):
        if level < f.level or reason(f, level, concerns) is not None:
            continue
        if level == Level.ESCAPE and f.level == Level.SAVE and any(c.why in ("hunted", "air", "radar", "close") for c in concerns):
            continue            # grundet är passerat eller torpeden borta (navigatörens gräns räknas in i djupet)
        if deadline is not None and f.t + HOLD_S > deadline - DEADLINE_LEFT_S:
            continue
        return Wait("steady", f.mark.split(":")[0], f.t + HOLD_S)
    return None


def apart(level: Level, orders: Iterable[Any], lately: Iterable[Followed], concerns: Iterable[Concern], now: int,
          follows: str | tuple[str, ...] = "", deadline: int | None = None, mark: str = "", danger: bool = False) -> Wait | None:
    """Regel (g). lately: råden som nyss gavs, besvarade eller inte; `mark`: rådets eget, som inte väntar på sig självt. danger: en verklig
    fara pågår (`Game.danger_now`), och då väntar inte vägen bort från kanten (`EDGE`) på råden på nivå 3–5, men på det som räddar oss."""
    if not Level.MISSION <= level <= Level.ROUTINE or follows in (ANY, ASKED) or deadline is not None:
        return None
    concerns, kind = list(concerns), mark.split(":")[0]
    if kind in FLEETING:
        return None
    recent = [f for f in lately if now - f.t < APART_S and f.mark.split(":")[0] != kind
              and not (danger and kind == EDGE and f.level >= Level.MISSION)]
    for f in recent:
        if (new := settings(orders).get(f.axis)) is not None and differs(f.axis, f.new, new) and reason(f, level, concerns) is None:
            return Wait("apart", f.mark.split(":")[0], f.t + APART_S)
    return None


def goes_up(orders: Iterable[Any], ordered_depth: float) -> bool:
    """Tar ordern oss från djupet upp till masterna?"""
    return ordered_depth > MASTS_M and "shallow" in touches(orders, ordered_depth)


def masts_hold(level: Level, why: str, drives: int, needed: bool = False, report: bool = False) -> int:
    """Så länge väntar vägen upp till masterna efter det senaste tecknet på att fienden kan se dem (`MastRisk`). Det
    nödvändiga väntar tio minuter, en halvtimme när vi drivits ned, och aldrig längre för varje gång; det andra dubbelt så länge för
    varje gång till. report: rapporten om ett fartyg, vars lösning blir för gammal medan vi väntar: tre minuter efter jakten,
    radarn eller flyget. Pingen håller den inte: fartyget är ofta själv ett örlogsfartyg som pingar, med
    fler i sällskap, och väntan började om för varje ping. Radion prövar att inget hot är inom fem sjömil, och risken sägs."""
    if report:
        return SIGN_REPORT_S if why in DROVE else 0
    if needed:
        return DRIVEN_NEEDED_S if why in DROVE and drives else 0 if why == "ship" else SIGN_NEEDED_S
    if why in DROVE:
        return min(DRIVEN_S * 2 ** max(0, drives - 1), DRIVEN_MAX_S)
    return SIGN_S if level >= Level.LEARN else 0 if why == "ship" else SIGN_MISSION_S


def masts(level: Level, orders: Iterable[Any], ordered_depth: float, risks: Iterable[MastRisk], drives: int, now: int,
          follows: str | tuple[str, ...] = "", deadline: int | None = None, needed: bool = False,
          moved: bool = False, about: str = "") -> Wait | None:
    """Regel (e), minnet: området är inte tyst. moved: båten har flyttat sig därifrån, och då räcker den kortaste
    väntan. En sambandstid stänger och väntar inte. about: fartyget rapporten gäller (`masts_hold`)."""
    if not Level.MISSION <= level <= Level.ROUTINE or deadline is not None or follows in (ANY, ASKED) \
            or not goes_up(orders, ordered_depth):
        return None
    until = {r.t + min(masts_hold(level, r.why, drives, needed, bool(about)), DRIVEN_NEEDED_S if moved else DRIVEN_MAX_S): r.why for r in risks}
    last = max(until, default=now)
    return Wait("driven", until[last], last) if last > now else None
