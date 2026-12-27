"""Paret: två kaptener som valt att segla ihop (BK2, `docs/historik/uppdrag/utl14.md`), och stabens uppdrag åt dem. Sanning, bara i haven med en epok.

`uppdrag.TaskingMixin` ärver delen här. Uppdragen är de gemensamma (`samarbete.py`, `Pair`); skillnaden är att staben inte valt paret och inte
frågar före det första: koden är jaet. Utan ett par räknar bara det staben vet om huvudrollen (`_coop_done` med flera), som gäller alla
gemensamma uppdrag. Konvojen ges aldrig om någon av de två är spärrad från anfall (`samarbete._convoy_barred`).

**Gränssnittet** (servern genom `net.Room.pair`, BK1). Mellan två steg i havet, aldrig mitt i ett:
- `sail_together(theatre, world, host, guest, new=())` (funktionen, för serverns skull; metoden utan `theatre`): para ihop två båtar i samma hav (id:n, båda inne: för den som just kommit efter `Sea.wake`).
  `new`: de av dem vars kapten är ny. Svaret är None, eller varför det inte går (en av `REFUSALS`), och då är inget ändrat.
- `part_ways(world, boat_id)`: bryt paret båten är med i. Falskt: den är inte med i något. Ett uppdrag som pågår får de slutföra.
- `together(world, boat_id)`: läget (`dict`, bara namn och ord, aldrig ett läge eller ett id), None: har aldrig varit i ett par.

**Skedena** (`Company.state`):
- `WAITING`: uppdraget läggs ut så snart båda är klara (`_company_ready`): inne, båda har hört om kriget (är det krig), den nyas rundtur och manöverprov över (senast efter 25 min,
  `passage.SHOWN_S`), och ingen uppgift som måste göras klart först (`KEPT`, eller en bild som väntar på sin rapport). Ett lugnt uppdrag byts mot
  det gemensamma. Går inget att lägga ut får båda vanliga, lugna uppdrag, och staben försöker igen vid nästa sambandstillfälle.
- `TASKED`: det gemensamma uppdraget (det sista i `Company.missions`), med `samarbete`s regler. Den vars del är klar får veta att den andra har sin kvar,
  och väntar högst `WAIT_S` på honom (`_company_waited`): vakten avslutas då för båda; är det huvudrollen som dröjer får han ett eget uppdrag genast.
- `ASKED`: staben frågar båda om de fortsätter (`staben ja|nej`), och var och en har `ANSWER_S` från att frågan nått honom. Ett nej bryter paret. Tystnad är
  inget nej, utom av den som lät tiden för sin del gå ut, eller andra gången i rad varken blev klar med den eller svarade (`Company.idle`, `strikes`):
  en passiv kamrat håller aldrig den andra, men den som bara hade längre väg får inte paret brutet för det.
- `OVER`: någon sade nej, svarade inte (ovan), bröt det, var borta i `AWAY_S`, förlorades, kallades hem eller skickades till ett annat hav (`Company.why`).
  Båda får veta att de inte längre är ett par, aldrig varför.

**Det staben inte vet** får kamraten aldrig höra: en skada eller en förlust märks först när båten själv hört sin hemkallelse, eller varit borta i `AWAY_S`,
och hur anfallet på konvojen gick först när anfallaren rapporterat efter det (`_coop_known`); efter `REPORT_WAIT_S` utan rapport sägs inget om utfallet.

**Valet** (`_company_kinds`): vakten är alltid det första; sedan det som var längst sedan av vakten, avledningen och konvojen (bara i krig, och bara för två
vana: botarna löser den nästan aldrig, `kalibrering/README.md`). Konvojen och avledningen läggs bara ut när huvudrollen hinner fram i `MAIN_KN`.
All slump kommer ur `samarbete`s egna strömmar."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from .duellen import DUEL, EXERCISE, TAIL
from .fmt import hours
from .forsta import FIRST
from .epok import AGREEMENT, WAR
from .geo import bearing_to, distance
from .kamrater import SOLVED
from .medbatar import give_way, is_staff
from .overfart import AREA_NAMES
from .ownship import boat_name
from .radiogram import RadioMessage
from .samarbete import ANSWER_S, AWAY_S, CONVOY, DIVERT, GOON, GUARD, GUARD_REACH_NM, PART_OVER, REPORT_WAIT_S, UNHEARD_S, Pair
from .theatre import STEP_S, Task, _compass

if TYPE_CHECKING:
    from .campaign import Assignment
    from .ownship import OwnShip
    from .world import World

WAITING, TASKED, ASKED, OVER = "väntar", "uppdrag", "frågar", "slut"
# varför två båtar inte går att para ihop
SAME, NOT_IN, STAFFED, TAKEN, LEAVING, NOT_HERE = "samma båt", "inte inne", "medbåt", "redan i ett par", "på väg bort", "inte i det här havet"
REFUSALS = (SAME, NOT_IN, STAFFED, TAKEN, LEAVING, NOT_HERE)
# stabens ord till en inbjuden kamrat om den som bjöd in (BK1, `server/inbjudan.py`), genast på långvåg: han är inte inne än, det blir inget, och
# (kamraten är i ett annat hav) den andra väntar där; ordern dit kommer strax efter. Aldrig varför
LATE, ENDED, WAITS = "dröjer", "nej", "väntar"
COMRADE_WORDS = {LATE: "{bat} ÄR INTE KLAR ÄN. BÖRJA SJÄLV. NI FÅR ORDER TILLSAMMANS NÄR {bat} ÄR KLAR.",
                 ENDED: "{bat} KOMMER INTE ATT OPERERA MED ER. ER ORDER GÄLLER.",
                 WAITS: "{bat} VÄNTAR PÅ ER I {hav}."}
# kan staben ge en inbjuden kamrat order till havet där den andra är (`campaign.WorldTheatre.may_go`)
MAY, ALREADY, MAY_NOT = "ja", "redan", "nej"
# varför ett par tog slut
NO, SILENT, BROKEN_UP, AWAY, LOST, SENT_OFF = "nej", "inget svar", "brutet", "borta", "förlorad", "annan order"
# det som görs klart före det gemensamma: anfallet, jakten, ubåtsduellerna och det första uppdraget
KEPT = ("anfall", "jagad", TAIL, DUEL, EXERCISE, FIRST)
RECORD_SOON_S = 30 * 60         # … och inspelningen, när Polarisbåten går förbi så snart (annars väntade kamraten i upp till tre timmar)
REPORT_KEPT_S = 60 * 60         # … och målet ur en rapport så länge: staben vill höra om det igen efter en halvtimme, men uppgiften löper i tre
READY_S = 27 * 60               # så länge väntar den andra utan uppdrag på en ny kamrat: `passage.SHOWN_S`, `ORDERS_S` och lite till
# posten så långt från båten som ska dit, i den ordningen: längre bort än de 3,5 sjömil där radion räknar båten som framme (annars räcker det ofta att
# rapportera det som redan hörs), sedan som i de gemensamma uppdragen, och för två som är långt isär längre bort
GUARD_REACHES = ((4.5, 10.0), GUARD_REACH_NM, (2.0, 18.0))
# … och nästa post, räknad från den båten just höll: helst så långt att den som ligger vid den förra inte är framme (3,5 sjömil) genast
NEXT_REACHES = ((6.0, 11.0), *GUARD_REACHES)
WAIT_S = 40 * 60                # den vars del är klar väntar högst så länge på den andra (med frågan efteråt ungefär 45 min), också i stabens egna par (GU3)
WAIT_AGAIN_S = 15 * 60          # … och så länge på den som förra gången varken blev klar eller svarade
POST_KNOWN_NM = 2.0             # stabens osäkerhet om båten som just hållit sin post …
POST_NEWS_S = 10 * 60           # … när den inte sänt sitt läge så nyss
MAIN_KN = 6.0                   # i så många knop ska huvudrollen i konvojen och avledningen hinna …
MAIN_S = 75 * 60                # … på så lång tid …
MAIN_NEAR_NM = {"anfall": 2.0}  # … så nära målet (annars 4 sjömil: spaningen och fotot)
STORY_S = 30 * 60               # ett par som bröts innan dess, utan ett uppdrag, står inte i slutrapporten


@dataclass
class Company:
    """Två båtar som seglar ihop. `boats`: den som bjöd in först."""
    n: int
    boats: list[str]
    since: int
    new: list[str] = field(default_factory=list)            # de vars kapten är ny, tills de haft ett uppdrag tillsammans
    state: str = WAITING
    missions: list[int] = field(default_factory=list)       # deras gemensamma uppdrag i ordning (`Pair.n`); är de `TASKED` pågår det sista
    try_t: int = 0                                          # nästa försök att lägga ut ett, tidigast
    asked_at: int = 0
    said: dict[str, bool] = field(default_factory=dict)     # båten → svaret på frågan om att fortsätta
    away: dict[str, int] = field(default_factory=dict)      # båten → så länge har den varit borta
    owed: list[str] = field(default_factory=list)           # de som ska ha ett vanligt uppdrag genast om det inte blir ett gemensamt
    part_t: dict[str, int] = field(default_factory=dict)    # båten → när dess del av uppdraget var klar
    heard: dict[str, int] = field(default_factory=dict)     # båten → när frågan om att fortsätta nådde den
    idle: list[str] = field(default_factory=list)           # de vars tystnad om frågan betyder att paret är slut
    strikes: list[str] = field(default_factory=list)        # de som förra gången varken blev klara med sin del eller svarade
    cut: list[str] = field(default_factory=list)            # de vars del avslutades för att den andra väntat länge nog
    untold: dict[str, int] = field(default_factory=dict)    # … och deras uppgifts nummer, tills de hört att den inte gäller
    posts: dict[str, tuple[float, float]] = field(default_factory=dict)      # båten → posten den senast hade (också den som avbröts)
    met: list[str] = field(default_factory=list)            # de som läst att de seglar ihop
    novice: bool = False                                    # någon av dem var ny när de möttes
    led: str = ""                                           # den som hade huvudrollen senast
    over_t: int | None = None
    why: str = ""

    def mate(self, boat_id: str) -> str:
        return self.boats[1 - self.boats.index(boat_id)]


@dataclass(frozen=True)
class CompanyWord:
    """Stabens ord till en båt i paret, genast på långvåg. Texten skrivs när radion tar emot den."""
    n: int
    what: str                   # "nu", "inget", "byte", "del", "fråga", "slut"
    task: int = 0               # "byte": uppgiften som ställs in för det gemensamma
    urgent: bool = True


def sail_together(theatre: Any, world: World, host: str, guest: str, new: tuple[str, ...] = ()) -> str | None:
    """Som metoden, också där det inte finns någon stab (hamnen och provturen har ingen krigsskådeplats): serverns väg in."""
    return NOT_HERE if theatre is None else theatre.sail_together(world, host, guest, new)


def comrade_word(theatre: Any, boat: OwnShip, what: str, mate: str, area: str) -> None:
    """Stabens ord till `boat` om `mate` (`COMRADE_WORDS`). Ett som ännu inte sänts och inte gäller längre tas bort. Väntar `mate` i ett annat hav
    skyndas en order dit som redan är given på (`WorldTheatre.hurry_on`): här, så att uppspelningen gör detsamma."""
    from .uppdrag import TaskReply
    if theatre is None or not theatre.COMPANY:
        return
    a = theatre.assignment(boat)
    _forget_words(a, mate)
    a.queue.append(TaskReply(_comrade_text(what, mate, area), urgent=True))
    if what == WAITS:
        theatre.hurry_on(boat)


def _comrade_text(what: str, mate: str, area: str = "") -> str:
    return "FRÅN HUVUDSTABEN. " + COMRADE_WORDS[what].format(bat=mate.upper(), hav=AREA_NAMES.get(area, area).upper())


def _forget_words(a: Assignment, mate: str) -> None:
    late = _comrade_text(LATE, mate)
    a.queue = [i for i in a.queue if getattr(i, "text", None) != late]


class CompanyMixin:
    """Paren, som `uppdrag.TaskingMixin` ärver. Klassvärdet: äldre sparfiler."""
    _company_read: int = 0
    COMPANY = True                                          # falskt i passen (`passteatern.PassTheatre`)

    # ------------------------------------------------------------------ gränssnittet
    def sail_together(self, world: World, host: str, guest: str, new: tuple[str, ...] = ()) -> str | None:
        from .campaign import FriendlyBoat
        two = (host, guest)
        if host == guest:
            return SAME
        if not self.COMPANY:
            return NOT_HERE
        here = {b.id: b for b in world.boats}
        if world.epoch is None or any(b not in here or not self._at_sea(world, b) for b in two):
            return NOT_IN
        if any(is_staff(world, b) for b in two):
            return STAFFED
        if any(self._company(b) is not None for b in two):
            return TAKEN
        if self.world_ending or any(self._leaves(self.assignment(here[b])) for b in two):
            return LEAVING
        c = Company(len(self.companies) + 1, [host, guest], world.time, [b for b in two if b in new], try_t=world.time, owed=list(two), novice=bool(new))
        self.companies.append(c)
        for b in two:
            p = self._pair_of(b)
            if p is not None and p.state == "frågar":
                p.said[b] = False                   # stabens fråga med en annan faller, som vid ett nej
            elif p is not None and guest in p.boats and host in p.boats and not p.let_go:
                c.state, c.missions, c.owed = TASKED, [p.n], []     # de har redan ett ihop …
                c.part_t = dict(p.part_t)           # … och den som väntar har redan hört det: hans 40 minuter börjar inte om
            a, mate = self.assignment(here[b]), c.mate(b)
            a.queue = [i for i in a.queue if not (isinstance(i, FriendlyBoat) and i.boat_id == mate)]
            _forget_words(a, boat_name(mate))       # "inte klar än" gäller inte längre
            if mate not in a.boats_told:
                a.boats_told.append(mate)           # telegrammet säger var kamraten är
            a.queue.append(CompanyWord(c.n, "nu"))
        return None

    def part_ways(self, world: World, boat_id: str) -> bool:
        c = self._company(boat_id)
        if c is not None:
            self._company_end(world, c, BROKEN_UP)
        return c is not None

    def together(self, world: World, boat_id: str) -> dict[str, Any] | None:
        """`med`: kamratens namn. `skede`: som ovan. `vantar_pa`: namnen på dem som inte är klara. `uppdrag`: slaget som pågår (eller None).
        `uppdrag` först när båten själv hört sin order: konvojen finns bara i krig, som den kanske inte hört om. `uppdragen`: så många de haft, och `losta`. `sedan` och `slut`: havets tid. `skal`: varför det tog slut (aldrig till en spelare)."""
        c = next((c for c in reversed(self.companies) if boat_id in c.boats), None)
        if c is None:
            return None
        late = [boat_name(b) for b in c.boats if not self._company_ready(world, b)] if c.state == WAITING else []
        p = self._mission(c)
        told = p is not None and (self.assignments[boat_id].told_t is not None if self._coop_task(p, boat_id) is not None
                                  else self._coop_result(p, boat_id) is not None)
        return {"med": boat_name(c.mate(boat_id)), "skede": c.state, "vantar_pa": late,
                "uppdrag": p.kind if c.state == TASKED and told else None, "uppdragen": len(c.missions),
                "losta": self._company_solved(world, c, known=True), "sedan": c.since, "slut": c.over_t, "skal": c.why}

    # ------------------------------------------------------------------ vem och när
    def _company(self, boat_id: str) -> Company | None:
        """Paret båten är med i nu."""
        return next((c for c in reversed(self.companies) if c.state != OVER and boat_id in c.boats), None)

    @staticmethod
    def _leaves(a: Assignment) -> bool:
        return a.recalled or a.recall_queued or a.transfer is not None or a.bound is not None

    @staticmethod
    def _sent_off(a: Assignment) -> bool:
        """Har båten själv hört att den ska hem eller till ett annat hav? Förr får kamraten inget veta: hemkallelsen läggs i kön i samma sekund som
        skrovet skadas illa eller torpederna är slut, och det vet staben inte förrän båten sagt det."""
        from .campaign import Transfer
        return a.recalled or a.transfer is not None and not any(isinstance(i, Transfer) for i in a.queue)

    @staticmethod
    def _company_silent(world: World, boat_id: str) -> bool:
        """Är båten borta utan att staben vet varför (förlorad)?"""
        return world.boat_outcomes.get(boat_id, {}).get("outcome") in (None, "lost")

    @staticmethod
    def _war_unheard(a: Assignment) -> bool:
        """Ligger telegrammet om kriget ännu i båtens kö? Då kommer inget annat fram, och inget får läggas ut före det."""
        from .campaign import CrisisNews
        return any(isinstance(i, CrisisNews) and i.kind == WAR for i in a.queue)

    def _company_ready(self, world: World, boat_id: str) -> bool:
        """Kan båten få det gemensamma uppdraget nu?"""
        return not self._war_unheard(self.assignments[boat_id]) and self._company_free(world, boat_id)

    def _company_free(self, world: World, boat_id: str) -> bool:
        """Är den inne, och har den inget som ska göras klart först?"""
        a = self.assignments[boat_id]
        if not any(b.id == boat_id for b in world.boats) or not self._at_sea(world, boat_id) or a.entry or a.asked is not None or self._leaves(a) or self._pair_of(boat_id) is not None:
            return False
        t = a.task
        if t is None or a.told_t is None:
            return True
        if t.kind in KEPT or t.origin is not None and world.time - a.told_t < REPORT_KEPT_S:
            return False
        if t.kind == "inspelning":
            from .uppdrag import RECORD_AFTER_S
            return (t.t_done or 0) - RECORD_AFTER_S - world.time > RECORD_SOON_S
        shot = t.kind == "frakt" and bool(self._freight_shot(world, a)) or t.kind == "foto" and any(
            p[0] >= a.told_t and (len(p) < 3 or p[2] == boat_id) for p in world.mission.get("photos", []))
        return not shot                                 # bilden är tagen: rapporten först

    def _due_in(self, world: World, boat_id: str) -> int | None:
        """När en ny kamrat senast är klar med rundturen och manöverprovet (simtid), None: är det redan, eller tiden har gått."""
        at = world.boarded_t(boat_id) + READY_S
        return at if self.assignments[boat_id].entry and world.time < at else None

    def _company_holds(self, world: World, c: Company, boat_id: str) -> bool:
        """Väntar båten på det gemensamma, så att staben inte ger den något annat?"""
        if c.state == ASKED:
            return world.time - c.asked_at < 2 * ANSWER_S   # den andra kanske inte hört frågan än: så länge väntar ingen
        if c.state == TASKED:
            return world.time - c.part_t.get(boat_id, world.time) < self._company_wait_s(c, boat_id)
        return self._due_in(world, c.mate(boat_id)) is not None and any(b.id == c.mate(boat_id) for b in world.boats)

    @staticmethod
    def _company_wait_s(c: Company, boat_id: str) -> int:
        """Så länge väntar båten på den andra när dess egen del är klar."""
        return WAIT_AGAIN_S if c.mate(boat_id) in c.strikes else WAIT_S

    def _company_pick(self, world: World, boat: OwnShip, a: Assignment, c: Company) -> Task | None:
        """Ett vanligt uppdrag medan paret väntar: ett lugnt, som går att byta mot det gemensamma."""
        return None if self._company_holds(world, c, boat.id) else self._pick(world, boat, a, attack=False, skip="inspelning")

    # ------------------------------------------------------------------ steget
    def _company_step(self, world: World) -> None:
        """Var 10:e s, efter `_coop_step`."""
        if not self.companies:
            return
        answers = world.mission.get("coop_answers", [])
        for r in answers[self._company_read:]:
            c = self._company(r["boat"])
            if c is not None and r["n"] == -c.n and c.state == ASKED and r["t"] >= c.asked_at:
                c.said[r["boat"]] = r["yes"]
        self._company_read = len(answers)
        for c in self.companies:
            if c.state != OVER:
                self._company_one(world, c)

    def _company_one(self, world: World, c: Company) -> None:
        here = {b.id for b in world.boats}
        for b in c.boats:
            c.away[b] = 0 if b in here and self._at_sea(world, b) else c.away.get(b, 0) + STEP_S
        if c.state == TASKED:
            self._company_parts(world, c)
            self._company_waited(world, c)
        if (why := self._company_gone(world, c)) is not None:
            self._company_end(world, c, why)
            return
        if c.state == TASKED and self._mission(c).state == "slut":
            p = self._mission(c)
            c.state, c.asked_at, c.said, c.new, c.part_t, c.heard = ASKED, world.time, {}, [], {}, {}
            late = [b for b in c.boats if b in c.cut or self._coop_result(p, b) == "missad"]
            # ett anfall som missade är ingen passiv båt: bara en post som ingen gick till på fyra timmar
            c.idle = [b for b in late if b in c.strikes or b not in c.cut and self._company_post(p, b)]
            c.strikes, c.cut = late, []
            for b in c.boats:
                self.assignments[b].free = False
                self.assignments[b].queue.append(CompanyWord(c.n, "fråga"))
        elif c.state == ASKED:
            if False in c.said.values():
                self._company_end(world, c, NO)
            elif all(b in c.said or self._company_late(world, c, b) for b in c.boats):
                if any(b in c.heard and b not in c.said for b in c.idle):
                    self._company_end(world, c, SILENT)
                    return
                c.strikes = [b for b in c.strikes if b in c.heard and b not in c.said]
                c.state, c.try_t, c.owed = WAITING, world.time, list(c.boats)
                for b in c.boats:                           # den som aldrig hörde frågan får den inte i efterhand
                    a = self.assignments[b]
                    a.queue = [i for i in a.queue if i != CompanyWord(c.n, "fråga")]
        if c.state == WAITING:
            self._company_try(world, c)
            for b in [b for b in c.owed if b in here]:
                self._company_fill(world, c, b)

    @staticmethod
    def _company_late(world: World, c: Company, boat_id: str) -> bool:
        """Är tiden för båtens svar ute? Den räknas från att frågan nådde den, eller så har frågan inte kommit fram."""
        return world.time - c.heard[boat_id] > ANSWER_S if boat_id in c.heard else world.time - c.asked_at > UNHEARD_S

    def _company_heard(self, world: World, boat: OwnShip, item: CompanyWord) -> None:
        """Radion har tagit emot stabens ord."""
        c = next(c for c in self.companies if c.n == item.n)
        if item.what == "fråga":
            c.heard[boat.id] = world.time
        elif item.what == "nu":
            c.met.append(boat.id)
        if item.what in ("fråga", "slut", "slut ensam", "inget"):
            c.untold.pop(boat.id, None)

    def company_calls(self, boat_id: str) -> bool:
        """Hör staben av sig på långvåg om nästa order (ett gemensamt uppdrag pågår)? För radion ombord, som annars säger sambandstiden."""
        c = self._company(boat_id)
        return c is not None and c.state == TASKED and boat_id in c.met

    def _company_held(self, one: str, other: str) -> dict[str, tuple[float, float]]:
        """Posterna de två senast hade, om de seglar ihop."""
        c = self._company(one)
        return c.posts if c is not None and other in c.boats else {}

    def _company_reaches(self, world: World, t: Task, boat: OwnShip, a: Assignment) -> bool:
        """Hinner huvudrollen fram till målet i måttlig fart? Bara för två som seglar ihop: stabens egna par är som förut."""
        if self._company(boat.id) is None:
            return True
        from .campaign import REACH_NM
        return self._reach(world, t, self._staff_picture(world, boat, a)[:2], world.time, MAIN_S, MAIN_KN, MAIN_NEAR_NM.get(t.kind, REACH_NM)) is not None

    def _mission(self, c: Company) -> Pair | None:
        """Parets senaste gemensamma uppdrag."""
        return self.pairs[c.missions[-1] - 1] if c.missions else None

    @staticmethod
    def _solved_ones(world: World) -> set[int]:
        return {r["n"] for r in world.mission.get("coop", []) if r["result"] == "löst"}

    def _company_solved(self, world: World, c: Company, known: bool = False) -> int:
        """`known`: bara dem staben vet är lösta (det en spelare får se medan han är ute)."""
        return sum(not known or self._coop_known(world, self.pairs[n - 1]) for n in self._solved_ones(world) & set(c.missions))

    # ------------------------------------------------------------------ det staben vet om huvudrollen
    def _coop_done(self, world: World, p: Pair) -> None:
        """Antecknar när huvudrollen löste sin del (sanning): en rapport efter det säger staben hur det gick, som i `kamrater._solved`."""
        if p.done_t is None and p.kind != GUARD and (how := self._coop_result(p, p.boats[0])) not in (None, "inställd"):
            now = world.time - STEP_S
            p.done_t = min(now, world.mission.get("last_sink_t", now)) if how == "sänkt" else now

    def _coop_known(self, world: World, p: Pair) -> bool:
        """Vet staben hur det gick för huvudrollen? Först när han rapporterat efter det."""
        lead = p.boats[0]
        return p.done_t is None or self._coop_result(p, lead) == "rapporterad" or \
            any(r.get("boat") == lead and r["t"] >= p.done_t for r in world.mission.get("report_truth", []))

    def _coop_quiet(self, world: World, p: Pair) -> bool:
        """Är anfallet på konvojen avgjort utan att staben vet det, så att spanaren inget får höra än?"""
        return p.kind == CONVOY and p.done_t is not None and world.time - p.done_t < REPORT_WAIT_S and not self._coop_known(world, p)

    def _company_waits_for_report(self, world: World, p: Pair) -> bool:
        """Väntar paret med frågan om att fortsätta, för att den säger att uppdraget är slut? Inte när spanarens tid också är ute: det vet staben."""
        return self._coop_quiet(world, p) and self._coop_result(p, p.boats[1]) != "missad" and any(c.state == TASKED and c.missions[-1] == p.n for c in self.companies)

    def _coop_waited(self, world: World, p: Pair) -> None:
        """Stabens egna par (GU3): den vars del är klar får veta att den andra har sin kvar, och efter `WAIT_S` ett eget, lugnt uppdrag genast (eller
        målet han själv bekräftat, `_confirmed_task`). Den andra behåller sin del, i vakten också (här kommer ingen fråga efteråt), och får inget veta.
        Går inget att ge honom väljer staben åt honom vid sambandstillfällena som annars. Tiden gäller också när uppdraget tagit slut under väntan
        (den andra blev klar eller försvann), om han inte fått något annat dessförinnan. Seglar han nu ihop med en tredje blir han fri för deras
        gemensamma. Två som seglar ihop, i deras eget uppdrag: `_company_parts` och `_company_waited`."""
        from .uppdrag import TaskReply
        over = p.state == "slut"
        for b in [b for b in (list(p.part_t) if over else p.boats) if b not in p.let_go and self._coop_task(p, b) is None]:
            first, a, c = b not in p.part_t, self.assignments[b], self._company(b)
            since = p.part_t.setdefault(b, world.time)
            if over and (a.task is not None or a.entry or c is not None or self._pair_of(b) is not None or not self._at_sea(world, b)):
                p.let_go.append(b)                          # han har fått en ny order eller en ny fråga: väntan är över
                continue
            if c is not None and p.n in c.missions or self._leaves(a):
                continue
            if first and a.task is None and self._coop_result(p, b) not in (None, "inställd"):
                a.free = False                              # telegrammet säger redan att han ska patrullera
                a.queue.append(TaskReply(PART_OVER.format(bat=self._coop_name(world, p.mate(b))), ("patrull",), urgent=True))
            boat = next((x for x in world.boats if x.id == b), None)
            if boat is None or world.time - since < WAIT_S or self._war_unheard(a):
                continue                                    # vilar han får han ordern när han är tillbaka
            p.let_go.append(b)
            if c is None and a.task is None and (t := self._pick(world, boat, a, attack=False)) is not None:
                self._order_now(world, a, t)

    def _part_word_back(self, world: World, p: Pair) -> None:
        """Uppdraget är slut: den som inte hört att den andra har sin del kvar får inte höra det nu, bara att han ska patrullera (`Assignment.free`)."""
        for b in p.boats:
            a, word = self.assignments[b], PART_OVER.format(bat=self._coop_name(world, p.mate(b)))
            left = [i for i in a.queue if getattr(i, "text", None) != word]
            if len(left) < len(a.queue):
                a.queue, a.free = left, a.task is None

    def _company_gone(self, world: World, c: Company) -> str | None:
        """Är någon av dem borta för gott? En hemkallelse eller en order till ett annat hav räknas när båten hört den (`_sent_off`).
        Är en förlorad ser det ut som när en kapten loggat ut: staben säger inget förrän efter `AWAY_S`, om inte uppdragets telegram redan sagt det."""
        for b in c.boats:
            if not self._at_sea(world, b):
                if not self._company_silent(world, b):
                    return SENT_OFF
                known = c.missions and c.state != WAITING and c.mate(b) in self._mission(c).told_alone
                if known or c.away[b] >= AWAY_S:
                    return LOST
                continue
            if c.away[b] >= AWAY_S:
                return AWAY
            if self._sent_off(self.assignments[b]) or self.world_ending and self._leaves(self.assignments[b]):      # världen tar slut för alla
                return SENT_OFF
        return None

    def _company_parts(self, world: World, c: Company) -> None:
        """Den vars del är klar medan den andra har sin kvar får veta det. Den som hållit sin post är vid den: det blir stabens bild av läget."""
        from .uppdrag import POST
        p = self._mission(c)
        for b in c.boats:
            t = next((t for t in self.tasks if t.n == p.tasks.get(b)), None)
            if t is not None and t.kind == POST and c.posts.get(b) != t.at and (how := self._coop_result(p, b)) is not None:
                c.posts[b] = t.at
                a, boat = self.assignments[b], next((x for x in world.all_boats if x.id == b), None)
                if boat is None or how not in SOLVED:       # platsen har en ny båt, eller så vet staben inte om han kom fram
                    continue
                self._staff_picture(world, boat, a)         # läser den senaste rapporten
                if a.known is None or world.time - a.known[3] > POST_NEWS_S:
                    a.known = (*t.at, POST_KNOWN_NM, world.time)
        for b in c.boats:
            if b not in c.part_t and p.state == "pågår" and self._coop_task(p, b) is None and self._coop_task(p, c.mate(b)) is not None:
                c.part_t[b] = world.time
                if self._coop_result(p, b) not in (None, "inställd"):
                    self.assignments[b].free = False
                    self.assignments[b].queue.append(CompanyWord(c.n, "del"))

    def _company_post(self, p: Pair, boat_id: str) -> bool:
        """Var båtens del av uppdraget en post att hålla?"""
        from .uppdrag import POST
        return any(t.n == p.tasks.get(boat_id) and t.kind == POST for t in self.tasks)

    def _company_waited(self, world: World, c: Company) -> None:
        """Den som väntat i `WAIT_S`: vakten är slut för båda, för den som är kvar på sin post håller ingen spärr ensam. Dröjer huvudrollen i konvojen
        eller avledningen får den göra klart, och den som väntar får ett eget, lugnt uppdrag genast."""
        p = self._mission(c)
        for b in [b for b in c.boats if b in c.part_t and world.time - c.part_t[b] >= self._company_wait_s(c, b) and p.state == "pågår"]:
            other, a = c.mate(b), self.assignments[b]
            if p.kind == GUARD:
                c.cut.append(other)
                o, t = self.assignments[other], self._coop_task(p, other)
                if o.told_t is not None:
                    c.untold[other], c.posts[other] = o.n, t.at     # nästa post läggs inte där han redan är eller är på väg
                self._resolve_for(world, o, "inställd")
                self._coop_watch(world, p)
            elif a.task is None and b not in c.owed and not self._leaves(a):
                c.owed.append(b)                            # en gång: sedan får han sina vid sambandstillfällena
                self._company_own(world, c, b)

    def _company_own(self, world: World, c: Company, boat_id: str) -> None:
        """Ett eget, lugnt uppdrag genast på långvåg, om båten inget har."""
        a, boat = self.assignments[boat_id], next((b for b in world.boats if b.id == boat_id), None)
        if boat is not None and a.task is None and not self._leaves(a) and (t := self._company_pick(world, boat, a, c)) is not None:
            self._order_now(world, a, t)

    def _order_now(self, world: World, a: Assignment, t: Task) -> None:
        """Ordern genast på långvåg."""
        self._give(a, t)
        give_way(self, world, a)
        self._order_first(a)

    def _company_try(self, world: World, c: Company) -> bool:
        """Lägg ut ett gemensamt uppdrag nu, om båda är klara och det är dags."""
        if world.time < c.try_t or not all(self._company_ready(world, b) for b in c.boats):
            return False
        boats = {b.id: b for b in world.boats}
        if (p := self._company_begin(world, c, boats)) is not None:
            c.state, c.led, c.owed, c.part_t = TASKED, p.boats[0], [], {}
            c.missions.append(p.n)
            for b in c.boats:
                give_way(self, world, self.assignments[b])
                self._order_first(self.assignments[b])
            return True
        c.try_t = self._next_slot(world.time) or 10**9
        for b in c.boats:
            if self.assignments[b].task is None and b in c.owed:
                self.assignments[b].queue.append(CompanyWord(c.n, "inget"))
        return False

    def _company_kinds(self, c: Company) -> list[str]:
        """Slagen att pröva, i ordning."""
        if c.new or not c.missions or c.strikes:        # inte en huvudroll åt den som tigit och inte gjort sin del
            return [GUARD]
        had = [self.pairs[n - 1].kind for n in c.missions]
        kinds = [CONVOY, DIVERT, GUARD] if self.at_war and not c.novice else [DIVERT, GUARD]
        return sorted(kinds, key=lambda k: max((i for i, x in enumerate(had) if x == k), default=-1))

    def _company_begin(self, world: World, c: Company, boats: dict[str, OwnShip]) -> Pair | None:
        """Ett uppdrag av slagen som går, med deras lugna uppdrag lagda åt sidan så länge. Går inget är allt som förut."""
        two = [boats[b] for b in c.boats]
        if c.led == two[0].id:
            two.reverse()                               # huvudrollen går till den andra
        a, o = (self.assignment(b) for b in two)
        held, laid, n = {b.id: self.assignment(b).task for b in two}, {b.id: self.setup_t.get(b.id) for b in two}, len(self.tasks)
        a.task = o.task = None
        for kind in self._company_kinds(c):
            for (x, xa), (y, ya) in (((two[0], a), (two[1], o)), ((two[1], o), (two[0], a))):
                reach = next((r for r in (NEXT_REACHES if c.posts else GUARD_REACHES) if self._guard_places(world, x, xa, y, ya, r) is not None), None)
                if reach is None if kind == GUARD else not self._coop_possible(world, kind, x, xa, y, ya):
                    continue
                p = Pair(len(self.pairs) + 1, kind, [x.id, y.id], world.time, said={x.id: True, y.id: True}, reach=reach or GUARD_REACH_NM)
                if self._coop_begin(world, p, x, y, held):
                    p.instead_of = None                 # de har inte svarat ja till något visst
                    self.pairs.append(p)
                    return p
                for t in self.tasks[n:]:                # det som lades ut åt dem och inte dög
                    self._unlay(world, t, None)
                for b, t in laid.items():
                    self.setup_t.pop(b, None)
                    if t is not None:
                        self.setup_t[b] = t
        for b, t in held.items():
            self.assignments[b].task = t
        return None

    def _company_drop(self, world: World, a: Assignment) -> None:
        """Det lugna uppdraget byts mot det gemensamma, som kommer i nästa telegram (`samarbete._coop_begin`)."""
        told, n = a.told_t is not None, a.n
        self._resolve_for(world, a, "utbytt")           # inte mottagen: den dras tillbaka utan ett ord
        if told:
            a.queue.append(CompanyWord(self._company(a.boat_id).n, "byte", n))

    def _company_fill(self, world: World, c: Company, boat_id: str) -> None:
        """Det blev inget gemensamt genast: ett vanligt uppdrag nu, om båten inte har ett och inte väntar på en ny kamrat."""
        a = self.assignments[boat_id]
        if a.entry or self._war_unheard(a) or self._company_holds(world, c, boat_id) or self._pair_of(boat_id) is not None:
            return                                      # den som just gått in får sin order när den visats runt (`_company_entry`)
        c.owed.remove(boat_id)
        self._company_own(world, c, boat_id)

    @staticmethod
    def _order_first(a: Assignment) -> None:
        """Ordern genast på långvåg, före det andra som väntat i kön på sambandstillfället. Kriget läses alltid först, och parets egna ord och stabens
        svar till båten själv (på det förra uppdraget: "fortsätt patrullera", eller ett avslag: "tidigare order gäller") före den nya: besättningen
        följer den order den läste sist."""
        from .campaign import PATROL, AreaReply, CrisisNews
        from .svaret import FollowWord
        from .uppdrag import TaskReply
        a.hurry = True
        a.queue.sort(key=lambda i: -1 if isinstance(i, CrisisNews) and i.kind in (WAR, AGREEMENT) else 1 if i is a.task
                     else 0 if isinstance(i, (CompanyWord, TaskReply, AreaReply, FollowWord)) or i == PATROL else 2)

    def _company_entry(self, world: World, boat: OwnShip, a: Assignment) -> bool:
        """Båten har gått in och är klar att få sin första order (`standing_orders`). Sant: den har fått den gemensamma, eller väntar på den."""
        c = self._company(boat.id)
        if c is None or c.state != WAITING:
            return c is not None
        self._company_try(world, c)
        if c.state == WAITING and not self._company_holds(world, c, boat.id):
            if boat.id in c.owed:
                c.owed.remove(boat.id)
            return False                                # den vanliga, aldrig ett anfall (`_entry_task`)
        return True

    def _company_end(self, world: World, c: Company, why: str) -> None:
        """Paret är slut. Den som är kvar får veta det, och ett vanligt uppdrag om han inget har. Ett gemensamt uppdrag som pågår löper vidare."""
        c.state, c.why, c.over_t = OVER, why, world.time
        p = self._mission(c)
        if p is not None and p.state == "pågår" and all(self._coop_task(p, b) is None for b in p.boats):
            self._coop_close(world, p)                  # det väntade bara på anfallarens rapport: ingen fråga kommer nu
        for boat in [b for b in world.all_boats if b.id in c.boats]:
            a = self.assignment(boat)
            unheard = CompanyWord(c.n, "nu") in a.queue
            a.queue = [i for i in a.queue if not (isinstance(i, CompanyWord) and i.n == c.n)]
            if not self._at_sea(world, boat.id) or self._leaves(a):
                continue
            if unheard:                                 # han fick aldrig veta det: staben säger var kamraten är som till andra
                a.boats_told = [b for b in a.boats_told if b != c.mate(boat.id)]
            elif p is None or boat.id not in p.told_alone or p.state == "slut":
                alone = why in (AWAY, LOST, SENT_OFF) and p is not None and p.state == "pågår" and self._coop_task(p, boat.id) is not None \
                    and a.told_t is not None
                if alone:                               # samma telegram säger att uppdraget är hans: inget till om samma sak (`_coop_watch`)
                    p.told_alone.append(boat.id)
                a.queue.append(CompanyWord(c.n, "slut ensam" if alone else "slut"))
            if a.task is None and not a.entry and boat in world.boats and self._pair_of(boat.id) is None \
                    and (t := self._pick(world, boat, a, attack=self.at_war)) is not None:
                self._order_now(world, a, t)

    # ------------------------------------------------------------------ telegrammen
    def _company_message(self, world: World, boat: OwnShip, a: Assignment, item: CompanyWord) -> RadioMessage | None:
        c = next(c for c in self.companies if c.n == item.n)
        mate_id = c.mate(boat.id)
        mate, head = boat_name(mate_id), "FRÅN HUVUDSTABEN. "
        if item.what in ("slut", "slut ensam"):
            if off := self._company_off(c, a, boat.id):
                return RadioMessage(head + f"NI OCH {mate} OPERERAR INTE LÄNGRE TILLSAMMANS." + off, {"tasks": ("patrull",)}, ask_over=True)
            rest = "" if a.told_t is None else f" UPPGIFT {a.n} GÄLLER, NI HAR DEN ENSAM." if item.what == "slut ensam" else f" UPPGIFT {a.n} GÄLLER."
            return RadioMessage(head + f"NI OCH {mate} OPERERAR INTE LÄNGRE TILLSAMMANS." + rest,
                                ask_over=True)
        if item.what == "fråga":
            until = world.time + ANSWER_S               # från att han hör frågan
            if c.state != ASKED or boat.id in c.said or boat.id in c.heard:
                return None
            how = "LÖST" if c.missions[-1] in self._solved_ones(world) and self._coop_known(world, self._mission(c)) else "AVSLUTAT"
            mine = self._company_off(c, a, boat.id)
            silent = "UTAN SVAR OPERERAR NI INTE LÄNGRE TILLSAMMANS." if boat.id in c.idle else "UTAN SVAR FORTSÄTTER NI TILLSAMMANS."
            return RadioMessage(head + f"DET GEMENSAMMA UPPDRAGET ÄR {how}.{mine} VILL NI FORTSÄTTA TILLSAMMANS MED {mate}? SVARA STABEN JA ELLER STABEN NEJ "
                                f"SENAST KL {self._clock(until)}. {silent}", {"tasks": ("patrull",)} if mine else {}, ask=(-c.n, mate, GOON, until, boat.id in c.idle))
        if item.what == "byte":
            return RadioMessage(head + f"UPPGIFT {item.task} INSTÄLLD. NI OCH {mate} FÅR ETT GEMENSAMT UPPDRAG.")
        if item.what == "del":
            return RadioMessage(PART_OVER.format(bat=mate), {"tasks": ("patrull",)}) if c.state == TASKED and self._mission(c).state != "slut" else None
        if item.what == "inget":
            off = self._company_off(c, a, boat.id)
            return RadioMessage(head + f"DET FINNS INGET GEMENSAMT UPPDRAG FÖR ER OCH {mate} NU." + off + " STABEN FÖRSÖKER IGEN VID NÄSTA SAMBANDSTILLFÄLLE.",
                                {"tasks": ("patrull",)} if off else {}) if c.state == WAITING else None
        other = next((b for b in world.all_boats if b.id == mate_id), None)
        if other is None:                               # kamraten är borta och platsen har en ny båt: slutordet kommer när staben märker det
            return None
        x, y, sig = self._staff_picture(world, other, self.assignment(other))
        ox, oy, words = self._origin(world, boat, a)
        text = head + f"NI OCH {mate} OPERERAR TILLSAMMANS TILLS VIDARE. {mate} PATRULLERAR CIRKA {round(distance(ox, oy, x, y))} SJÖMIL " \
            f"{_compass(bearing_to(ox, oy, x, y))} {words}. SKJUT EJ PÅ OIDENTIFIERADE UBÅTAR."
        if c.state == WAITING:
            text += self._company_wait(world, a, boat.id, mate_id, mate)
        return RadioMessage(text, {}, (mate, x, y, max(sig, 1.0), world.time), friend=(mate, True), ask_over=True)

    @staticmethod
    def _company_off(c: Company, a: Assignment, boat_id: str) -> str:
        """Orden om att båtens del ställdes in, om den inte hört det. En ny uppgift som den hört har redan ersatt den."""
        n = c.untold.get(boat_id)
        return f" UPPGIFT {n} GÄLLER INTE LÄNGRE." if n is not None and a.told_t is None and a.n - (a.task is not None) == n else ""

    def _company_wait(self, world: World, a: Assignment, me: str, mate_id: str, mate: str) -> str:
        """Varför uppdraget inte kommer genast."""
        out = ""
        if a.task is not None and a.told_t is not None and not self._company_free(world, me):
            out += f" UPPGIFT {a.n} GÄLLER FÖRST."
        if (at := self._due_in(world, mate_id)) is not None:
            out += f" {mate} GÖR SIG KLAR, SENAST KL {self._clock(at)}."
        elif not self._company_free(world, mate_id) and self._at_sea(world, mate_id) and any(b.id == mate_id for b in world.boats):
            out += f" {mate} HAR EN EGEN UPPGIFT FÖRST."
        return out + " ORDERN KOMMER NÄR NI BÅDA ÄR KLARA."

    # ------------------------------------------------------------------ slutrapporten
    def company_lines(self, world: World, boat_id: str) -> list[str]:
        """Vem båten seglade ihop med, hur länge och vad de löste: en mening per par."""
        out = []
        for c in (c for c in self.companies if boat_id in c.boats):
            solved, p, for_s = self._company_solved(world, c), self._mission(c), (c.over_t or world.time) - c.since
            if boat_id not in c.met or for_s < STORY_S and p is None:
                continue                                # han fick aldrig veta det, eller så bröts det genast
            if p is not None and p.state == "pågår" and self._coop_result(p, p.boats[0]) in SOLVED:
                solved += 1                             # det sista, vars huvuddel är gjord
            what = "" if not solved else " och löste ett gemensamt uppdrag" if solved == 1 else f" och löste {solved} gemensamma uppdrag"
            out.append(f"Vi seglade tillsammans med {boat_name(c.mate(boat_id))} i {hours(for_s)}{what}.")
        return out
