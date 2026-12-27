"""De gemensamma uppdragen för två båtar (KM2, `docs/historik/uppdrag/samarbetet.md`): stabens fråga, rollerna och vad som händer när den
ena inte är med. Sanning: `uppdrag.TaskingMixin` ärver delen här. Bara i haven med en epok.

- **Frågan** (`CoopAsk`). Vid ett sambandstillfälle när två båtar är utan uppdrag frågar staben båda spelarna. De svarar `staben ja`
  eller `staben nej` inom `ANSWER_S` från att telegrammet kommit fram; ett nej, och tystnad, ger var och en ett vanligt uppdrag. När
  spelare saknas tar en medbåt den andra rollen: staben för henne, så hon frågas inte, och telegrammen säger att hon är en medbåt.
  Aldrig som första order, högst en fråga per båt och `EVERY_S`.
- **Konvojen** (krig). Spanaren (`SPOT`) hittar konvojen och rapporterar den; staben sänder rapporten vidare till anfallaren genast på
  långvåg. Anfallaren har konvojen som ett vanligt anfall och ligger i dess väg. Mot en medbåt är det alltid spelaren som anfaller.
- **Avledningen**. Den ena spanar på en styrka eller fotograferar en ankarplats (de vanliga uppdragen), den andra (`DECOY`) sänder en
  full rapport från en plats en bit därifrån: jakten går dit pejlingen visar.
- **Vakten**. Två vanliga poster (`uppdrag.POST`) som två delar av en spärr.
- **Går en bort** (`_coop_step`): är den andra hemkallad, på väg till ett annat hav eller har fått en annan uppgift säger staben det genast, och
  uppgiften gäller. Har han varit borta i `AWAY_S` också: en förlorad båt har för staben bara tystnat, som när en kapten loggat ut (GU2).
  Bara avledaren har inget att göra utan den andra: den ställs in.
- **Anfallet är avgjort**: då behövs inte spanarens rapport, och hans del ställs in. Staben vet det när anfallaren rapporterat efter det
  (`paret._coop_known`); efter `REPORT_WAIT_S` utan rapport sägs inget om hur det gick. Anfallaren väntar inte på det: hans del är klar, och
  han får en ny order vid nästa sambandstillfälle (`Pair.let_go`).
- **Den andra dröjer** (GU3, `paret._coop_waited`): den som är klar med sin del får veta att den andra har sin kvar, och efter `paret.WAIT_S` ett
  eget, lugnt uppdrag, också när uppdraget tagit slut under väntan. Den andra behåller sin del, får inget veta om det, och får den räknad när han
  löser den.

Undantaget från "aldrig samma mål åt två" gäller bara här: spanarens uppgift är dess egen (`Task`) med konvojens fartyg som mål. Var och
en avgörs för sig, så att den som är ensam kvar kan lösa sin del. `mission["coop"]` har utfallet till slutrapporten och mätningen."""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from .geo import bearing_to, distance
from .medbatar import is_staff
from .ownship import boat_name
from .radiogram import RadioMessage
from .theatre import STEP_S, Task, _compass

if TYPE_CHECKING:
    from .campaign import Assignment
    from .ownship import OwnShip
    from .world import World

CONVOY, DIVERT, GUARD = "konvojen", "avledningen", "vakten"     # de gemensamma uppdragen
SPOT, DECOY = "spanaren", "avledning"       # rollerna som inte är ett vanligt uppdrag (`Task.kind`)
COOP_KINDS = (SPOT, DECOY)
EVERY_S = 3 * 3600              # högst en fråga per båt och så lång tid
ANSWER_S = 10 * 60              # så länge väntar staben på svaret
UNHEARD_S = 40 * 60             # telegrammet nådde aldrig fram: frågan dras tillbaka
AWAY_S = 15 * 60                # borta så länge: den andra får veta det (som övningen, `norska.RIVAL_AWAY_S`)
APART_NM = 28.0                 # längre isär än så (stabens bild) blir det inget gemensamt
SPOT_MAX_S = 4 * 3600
SPOT_HEAR_NM = 9.0              # så långt hör sonar konvojen: dit ska spanaren hinna …
SPOT_REACH_S = 5400             # … inom så här lång tid
SPOT_SIGMA_NM = 2.0             # stabens fel i konvojens läge, som i anfallsordern
DECOY_MAX_S = 3 * 3600
LAY_OUT_NM = 18.0               # … och en konvoj eller styrka läggs bara ut för två som är så nära varandra
DECOY_FROM_NM = (8.0, 16.0)     # avledarens plats så långt från målet …
DECOY_MATE_NM = 6.0             # … och minst så långt från den andra båten
DECOY_REACH_NM = (10.0, 15.0)   # … och högst så långt dit, helst det första: styrkan ligger ofta 13–15 nm bortom den andra båten
DECOY_SIGMA_NM = 0.5
GUARD_REACH_NM = (2.0, 10.0)    # posten så långt från båten som ska dit
POST_AGAIN_NM = 4.5             # … och minst så långt från den post samma båt nyss höll, för två som seglar ihop
GUARD_NM = (0.4, 0.65)          # avståndet mellan posterna, i delar av områdets `apart_nm`
TRIES = 80
REPORT_WAIT_S = 20 * 60         # så länge väntar staben på anfallarens rapport innan spanaren får veta att hans inte behövs
PART_OVER = "FRÅN HUVUDSTABEN. ER DEL AV DET GEMENSAMMA UPPDRAGET ÄR AVSLUTAD. {bat} HAR SIN DEL KVAR. FORTSÄTT PATRULLERA."
GOON = "fortsättningen"         # slaget i stabens fråga till ett par om de fortsätter tillsammans (`paret.py`)
WAR_ASK = {
    CONVOY: "KONVOJEN: EN BÅT SPANAR OCH RAPPORTERAR DEN, DEN ANDRA LIGGER I DESS VÄG OCH ANFALLER",
    DIVERT: "AVLEDNINGEN: EN BÅT SÄNDER OCH DRAR FIENDEN TILL SIG, DEN ANDRA NÄRMAR SIG MÅLET",
    GUARD: "VAKTEN: TVÅ POSTER, TVÅ DELAR AV SAMMA SPÄRR",
}


@dataclass
class Pair:
    """Två båtar och deras gemensamma uppdrag. `boats`: huvudrollen först (anfallaren, den som närmar sig målet)."""
    n: int
    kind: str
    boats: list[str]
    asked_at: int                                   # när staben skrev frågan
    state: str = "frågar"                           # frågar, pågår, slut
    heard: dict[str, int] = field(default_factory=dict)     # båten → när frågan nådde den
    said: dict[str, bool] = field(default_factory=dict)     # båten → svaret
    tasks: dict[str, int] = field(default_factory=dict)     # båten → uppgiftens nummer (`Task.n`)
    away: dict[str, int] = field(default_factory=dict)      # båten → så länge har den varit borta
    told_alone: list[str] = field(default_factory=list)     # de som fått veta att de är ensamma
    instead_of: str | None = None                   # det de sade ja till, när det inte gick och vakten kom i stället
    reach: tuple[float, float] = GUARD_REACH_NM     # posten så långt från båten (`paret.GUARD_REACHES`)
    done_t: int | None = None                       # när huvudrollens del avgjordes (staben vet det först när han rapporterat)
    let_go: list[str] = field(default_factory=list)         # klara med sin del och fria för nya order, fast uppdraget pågår för den andra
    part_t: dict[str, int] = field(default_factory=dict)    # båten → när dess del var klar medan den andra hade sin kvar

    def mate(self, boat_id: str) -> str:
        return self.boats[1 - self.boats.index(boat_id)]


@dataclass(frozen=True)
class CoopAsk:
    """Stabens fråga i båtens kö."""
    n: int


class CoopMixin:
    """De gemensamma uppdragen, som `uppdrag.TaskingMixin` ärver."""

    # ------------------------------------------------------------------ vem som är med vem
    def _pair_of(self, boat_id: str) -> Pair | None:
        """Båtens gemensamma uppdrag, frågat eller pågående (inte ett som den är fri från, `Pair.let_go`)."""
        return next((p for p in reversed(self.pairs) if p.state != "slut" and boat_id in p.boats and boat_id not in p.let_go), None)

    def mates(self, one: str, other: str) -> bool:
        """Har de två ett pågående gemensamt uppdrag? Då får de ha samma mål."""
        p = self._pair_of(one)
        return p is not None and p.state == "pågår" and other in p.boats

    def mates_task(self, boat_id: str) -> bool:
        """Är båtens uppgift en del av ett pågående gemensamt uppdrag? Den byts inte ut för den ena."""
        p = self._pair_of(boat_id)
        return p is not None and p.state == "pågår"

    def _pair_ids(self, boat_id: str) -> tuple[str, ...]:
        """Båten, och den den har ett pågående gemensamt uppdrag med: deras torpeder räknas som ens."""
        p = self._pair_of(boat_id)
        return (boat_id,) if p is None or p.state != "pågår" else (boat_id, p.mate(boat_id))

    def _coop_name(self, world: World, boat_id: str) -> str:
        return boat_name(boat_id) + (" UNDER STABENS BEFÄL" if is_staff(world, boat_id) else "")

    def _may_coop(self, world: World, boat: OwnShip, a: Assignment, staff: bool) -> bool:
        """Kan staben räkna med båten nu? En medbåt får lämna sitt lugna uppdrag."""
        return self._at_sea(world, boat.id) and (a.task is None or staff and a.task.kind != "anfall") and not a.entry and not a.recalled \
            and not a.recall_queued and a.transfer is None and a.bound is None and a.asked is None and self._pair_of(boat.id) is None \
            and self._company(boat.id) is None                      # två som seglar ihop får sina av `paret.py`

    def _coop_offer(self, world: World, boat: OwnShip, a: Assignment) -> bool:
        """Frågan läggs i kön åt båda, om det finns någon att göra det med och något att göra. Sant: båten väntar på svaret."""
        if is_staff(world, boat.id) or a.n == 0 or not self._may_coop(world, boat, a, False) or self._coop_lately(world, boat.id):
            return False
        x, y, _ = self._staff_picture(world, boat, a)
        near = []
        for o in world.boats:
            staff = is_staff(world, o.id)
            if o is boat or (oa := self.assignments.get(o.id)) is None or not self._may_coop(world, o, oa, staff) \
                    or not staff and (oa.n == 0 or self._coop_lately(world, o.id)):
                continue
            ox, oy, _ = self._staff_picture(world, o, oa)
            if (d := distance(x, y, ox, oy)) <= APART_NM:
                near.append((staff, d, o.id, o, oa))
        for *_, other, oa in sorted(near, key=lambda e: e[:3]):     # en spelare före en medbåt, sedan den närmaste
            kinds = [k for k in (CONVOY, DIVERT, GUARD) if self._coop_possible(world, k, boat, a, other, oa)]
            if not kinds:
                continue
            last = [p.kind for p in self.pairs if boat.id in p.boats]
            kind = min(kinds, key=lambda k: max((i for i, x in enumerate(last) if x == k), default=-1))   # det längst sedan
            p = Pair(len(self.pairs) + 1, kind, [boat.id, other.id], world.time)
            self.pairs.append(p)
            for b, ba in ((boat, a), (other, oa)):
                if is_staff(world, b.id):
                    p.said[b.id] = True
                else:
                    ba.free = False
                    ba.queue.append(CoopAsk(p.n))
            return True
        return False

    def _coop_lately(self, world: World, boat_id: str) -> bool:
        return any(boat_id in p.boats and world.time - p.asked_at < EVERY_S for p in self.pairs) \
            or any(boat_id in c.boats and world.time - (c.over_t or world.time) < EVERY_S for c in self.companies)      # nyss i ett par (BK2)

    def _coop_possible(self, world: World, kind: str, boat: OwnShip, a: Assignment, other: OwnShip, o: Assignment) -> bool:
        """Finns det något sådant nu? Inget läggs ut: det gör staben när båda sagt ja."""
        from .scenario.varldsupplagg import SETUPS, possible
        if kind == GUARD:
            return self._guard_places(world, boat, a, other, o) is not None
        kinds = ("anfall",) if kind == CONVOY else ("spaning", "foto")
        if self.under_ice or kind == CONVOY and (not self.at_war or self._convoy_barred(world, boat, a, other, o)):
            return False
        return self._coop_target(world, kinds, boat, a, other, o) is not None \
            or distance(*self._staff_picture(world, boat, a)[:2], *self._staff_picture(world, other, o)[:2]) <= LAY_OUT_NM \
            and any(SETUPS[k].kind in kinds for k in possible(self, world, boat))

    def _convoy_barred(self, world: World, boat: OwnShip, a: Assignment, other: OwnShip, o: Assignment) -> bool:
        """Spärrarna för anfall (UT6) gäller båda: ingen konvoj om den ena missat sin förra order eller snart ska hem."""
        return any(not is_staff(world, b.id) and self._attack_barred(world, b, x) for b, x in ((boat, a), (other, o)))

    def _coop_target(self, world: World, kinds: tuple[str, ...], boat: OwnShip, a: Assignment, other: OwnShip, o: Assignment) -> Task | None:
        """Kalenderns rörelse som huvudrollen når, och spanaren också."""
        t = self._choose(world, boat, a, kinds)
        if t is None or kinds == ("anfall",) and (
                self._reserved(world, t, other) or self._taken(world, t, other)
                or not self._spot_reach(t, world, other, o)):
            return None
        return t

    # ------------------------------------------------------------------ svaren och ordern
    def _read_coop_answers(self, world: World) -> None:
        said = world.mission.get("coop_answers", [])
        for r in said[self._coop_read:]:
            p = next((p for p in self.pairs if p.n == r["n"]), None)
            if p is not None and p.state == "frågar" and r["boat"] in p.boats:
                p.said[r["boat"]] = r["yes"]
        self._coop_read = len(said)

    def _coop_step(self, world: World) -> None:
        """Var 10:e s, före stabens val: svaren, och de pågående där någon gått bort."""
        self._read_coop_answers(world)
        for p in self.pairs:
            if p.state == "frågar":
                self._coop_answered(world, p)
            elif p.state == "pågår":
                self._coop_watch(world, p)
            elif any(b not in p.let_go for b in p.part_t):         # slut medan den ena väntade: hans 40 minuter gäller ändå (GU3)
                self._coop_waited(world, p)

    def _coop_answered(self, world: World, p: Pair) -> None:
        now = world.time
        boats = {b.id: b for b in world.all_boats}
        secret = [b for b in p.boats if self._coop_secret(world, b)]
        lost = any(b not in secret and (not self._at_sea(world, b) or (a := self.assignments[b]).recalled or a.recall_queued
                                        or a.transfer is not None or a.entry) for b in p.boats)
        said = {b: yes for b, yes in p.said.items() if b not in secret or not yes}      # ett ja från en av dem räknas inte: som en som inte svarar
        if all(said.get(b) for b in p.boats) and not lost and self._coop_begin(world, p, *(boats[b] for b in p.boats)):
            return
        silent = [b for b in p.boats if b not in said]
        if all(b in p.heard for b in silent):           # var och en har sin tid, den som telegrammet säger
            late = any(now - p.heard[b] > ANSWER_S for b in silent)
        else:                                           # den ena har inte hört frågan: den andra väntar inte längre än så
            late = p.heard and now - min(p.heard.values()) > ANSWER_S or now - p.asked_at > UNHEARD_S
        if not (lost or late or False in said.values() or all(said.get(b) for b in p.boats)):
            return
        p.state = "slut"
        for b in p.boats:
            a = self.assignments.get(b)
            if a is None or b not in boats or is_staff(world, b):
                continue
            a.queue = [i for i in a.queue if not (isinstance(i, CoopAsk) and i.n == p.n)]
            if a.task is not None or not self._at_sea(world, b) or a.recalled or a.recall_queued or a.transfer is not None:
                continue
            heard = p.heard.get(b)
            # den som svarat ja, eller ännu har tid på sig att svara, får veta att det inte blir något
            told = heard is not None and (p.said.get(b) is True or b not in p.said and now - heard <= ANSWER_S)
            self._coop_ordinary(world, boats[b], a, heard is not None, told)
        self._coop_note(world, p, "nej" if False in said.values() else "inget svar" if not all(said.get(b) for b in p.boats) else "inget mål")

    def _coop_secret(self, world: World, boat_id: str) -> bool:
        """Är båten borta på ett sätt som staben inte vet än (GU2)? Förlorad, eller hemkallad efter en skada eller sista torpeden utan att ha hört det:
        hemkallelsen läggs i kön ur sanningen i samma sekund (`campaign._spent`, som `paret._sent_off`)."""
        if not self._at_sea(world, boat_id):
            return self._company_silent(world, boat_id)
        a = self.assignments[boat_id]
        return a.recall_queued and not a.recalled and a.transfer is None and not self.world_ending

    def _coop_ordinary(self, world: World, boat: OwnShip, a: Assignment, heard: bool, told: bool) -> None:
        """Ett vanligt uppdrag i stället, genast om båten hört frågan."""
        from .medbatar import give_way
        from .uppdrag import TaskReply
        if self._company(boat.id) is not None:
            return                                      # seglar ihop med en annan kapten nu (`paret.py`), som staben har ett uppdrag åt
        if (t := self._pick(world, boat, a)) is not None:
            self._give(a, t)
            give_way(self, world, a)
        if heard and (told or t is None):
            a.queue.insert(0, TaskReply("FRÅN HUVUDSTABEN. DET BLIR INGET GEMENSAMT UPPDRAG." + (" FORTSÄTT PATRULLERA." if t is None else ""),
                                        ask_over=True))
        a.hurry = heard

    def _coop_begin(self, world: World, p: Pair, boat: OwnShip, other: OwnShip, held: dict[str, Task | None] | None = None) -> bool:
        """Båda har sagt ja: uppgifterna läggs ut och sänds genast. Falskt: läget har ändrats och det går inte längre. `held`: de lugna
        uppdrag som två i ett par har och som byts mot det här (`paret._company_begin`)."""
        a, o = self.assignment(boat), self.assignment(other)
        old = o.task if is_staff(world, other.id) else None
        if (a.task is not None) or (o.task is not None and old is None):
            return False
        n, laid = len(self.tasks), self.setup_t.get(boat.id)
        made = {CONVOY: self._convoy_pair, DIVERT: self._divert_pair, GUARD: self._guard_pair}[p.kind](world, p, boat, a, other, o)
        if made is None and held is None and p.kind != GUARD and self._guard_places(world, boat, a, other, o) is not None:
            for t in self.tasks[n:]:                    # styrkan som just lades ut åt dem: ingen har den, och ingen har sett den
                self._unlay(world, t, laid)
            made = self._guard_pair(world, p, boat, a, other, o)
            p.instead_of, p.kind = p.kind, GUARD        # det de sade ja till går inte: vakten i stället för ett avslag
        if made is None:
            return False
        boat, other = made[0][0], made[1][0]
        p.boats, p.state = [boat.id, other.id], "pågår"
        for b, t in made:
            x = self.assignment(b)
            if held is not None:
                x.task = held[b.id]
                if x.task is not None:
                    self._company_drop(world, x)
            if x.task is not None:                      # medbåtens lugna uppdrag
                self.take_back(world, x)
            self._give(x, t)
            x.last, x.hurry, p.tasks[b.id] = t.kind, True, t.n
        return True

    def _unlay(self, world: World, t: Task, laid: int | None) -> None:
        """Ta tillbaka ett upplägg samma sekund som det lades ut (`lay_out`). `laid`: när båten fick det förra."""
        self._remove(world, t.vessels, t.ais, t.spawners)
        self.tasks.remove(t)
        world.mission["setups"] = [s for s in world.mission.get("setups", []) if s["n"] != t.n]
        self.setup_t.pop(t.boat, None)
        if laid is not None:
            self.setup_t[t.boat] = laid

    def _convoy_pair(self, world: World, p: Pair, boat: OwnShip, a: Assignment, other: OwnShip, o: Assignment) -> Any:
        if self._convoy_barred(world, boat, a, other, o):
            return None
        t = self._coop_target(world, ("anfall",), boat, a, other, o) or self._setup_task(world, boat, ("anfall",), asked=True)
        if t is None:
            return None
        # aldrig den som staben inte vet var den är: den blir spanare (UT6)
        if not is_staff(world, other.id) and not self._astray(world, other, o) and self._ahead_nm(t, world, other, o) > self._ahead_nm(t, world, boat, a) \
                and self._reach(world, t, self._staff_picture(world, other, o)[:2], world.time) is not None:
            boat, other, a, o = other, boat, o, a       # den som ligger längst fram i konvojens väg, och når den, anfaller
            t.boat = boat.id if t.boat is not None else None
        if not self._spot_reach(t, world, other, o) or not self._company_reaches(world, t, boat, a):
            return None                                 # den andra kommer inte ens inom hörhåll: konvojen blir ett vanligt uppdrag
        spot = self._own(world, other, SPOT, list(t.targets), world.time + SPOT_MAX_S + 3600)
        return (boat, t), (other, spot)

    def _spot_reach(self, t: Task, world: World, boat: OwnShip, a: Assignment) -> bool:
        """Kommer spanaren inom sonarens hörhåll av konvojen medan den är i området? Han behöver inte ligga i dess väg."""
        from .campaign import REACH_KN
        if (plan := self._plan(t)) is None:
            return False
        mx, my, course, speed = plan
        x, y, _ = self._staff_picture(world, boat, a)
        for m in range(0, SPOT_REACH_S // 60 + 1, 5):
            run = speed * m / 60.0
            tx, ty = mx + run * math.sin(math.radians(course)), my + run * math.cos(math.radians(course))
            if self._inside(tx, ty, 0.0) and distance(x, y, tx, ty) <= REACH_KN * m / 60.0 + SPOT_HEAR_NM:
                return True
        return False

    def _ahead_nm(self, t: Task, world: World, boat: OwnShip, a: Assignment) -> float:
        mx, my, course, _ = self._plan(t) or (0.0, 0.0, 0.0, 0.0)
        x, y, _ = self._staff_picture(world, boat, a)
        return (x - mx) * math.sin(math.radians(course)) + (y - my) * math.cos(math.radians(course))

    def _divert_pair(self, world: World, p: Pair, boat: OwnShip, a: Assignment, other: OwnShip, o: Assignment) -> Any:
        kinds = ("spaning", "foto")
        t = self._coop_target(world, kinds, boat, a, other, o) or self._setup_task(world, boat, kinds, asked=True)
        at = self._decoy_place(world, t, boat, a, other, o) if t is not None and self._company_reaches(world, t, boat, a) else None
        if at is None:
            return None
        return (boat, t), (other, self._own(world, other, DECOY, [], world.time + DECOY_MAX_S + 3600, at))

    def _decoy_place(self, world: World, t: Task, boat: OwnShip, a: Assignment, other: OwnShip, o: Assignment) -> tuple[float, float] | None:
        """Platsen avledaren sänder ifrån: en bit från målet och från den andra båten, och nära avledaren."""
        if (plan := self._plan(t)) is None:
            return None
        rng = random.Random(f"avledning:{t.n}:{other.id}:{world.time}")
        ox, oy, _ = self._staff_picture(world, other, o)
        bx, by, _ = self._staff_picture(world, boat, a)
        for i in range(2 * TRIES):
            r, b = rng.uniform(1.0, DECOY_REACH_NM[i // TRIES]), math.radians(rng.uniform(0.0, 360.0))
            x, y = ox + r * math.sin(b), oy + r * math.cos(b)
            if DECOY_FROM_NM[0] <= distance(x, y, plan[0], plan[1]) <= DECOY_FROM_NM[1] and distance(x, y, bx, by) >= DECOY_MATE_NM \
                    and self._inside(x, y, -1.0) and self._deep(world, x, y, 60.0):
                return x, y
        return None

    def _guard_pair(self, world: World, p: Pair, boat: OwnShip, a: Assignment, other: OwnShip, o: Assignment) -> Any:
        from .uppdrag import PACE_REACH_S, POST, POST_MAX_S
        at = self._guard_places(world, boat, a, other, o, p.reach)
        if at is None:
            return None
        until = world.time + POST_MAX_S + PACE_REACH_S
        return tuple((b, self._own(world, b, POST, [], until, q)) for b, q in zip((boat, other), at))

    def _guard_places(self, world: World, boat: OwnShip, a: Assignment, other: OwnShip, o: Assignment,
                      reach: tuple[float, float] = GUARD_REACH_NM) -> Any:
        """Två platser `GUARD_NM` isär som var sin båt når, långt från de andras uppdrag."""
        apart = self.adef.apart_nm
        lo, hi = max(1.5, GUARD_NM[0] * apart), max(2.5, GUARD_NM[1] * apart)
        rng = random.Random(f"vakten:{boat.id}:{other.id}:{world.time // 600}")
        busy = [b.state for b in self.busy_places(world, boat) if a.task is None] + \
            [b.state for b in world.boats if b is not boat and b is not other]
        held = self._company_held(boat.id, other.id)    # två som seglar ihop: inte samma post en gång till
        far = max(POST_AGAIN_NM, reach[0])
        spots = []
        for b, ba in ((boat, a), (other, o)):
            x, y, _ = self._staff_picture(world, b, ba)
            ring = []
            for _ in range(TRIES):
                r, c = rng.uniform(*reach), math.radians(rng.uniform(0.0, 360.0))
                q = (x + r * math.sin(c), y + r * math.cos(c))
                if self._inside(*q, -1.0) and self._deep(world, *q, 60.0) and all(distance(*q, s.x, s.y) >= lo for s in busy) \
                        and (b.id not in held or distance(*q, *held[b.id]) >= far):
                    ring.append((r, q))
            spots.append(ring)
        ways = [(r1 + r2, q1, q2) for r1, q1 in spots[0] for r2, q2 in spots[1] if lo <= distance(*q1, *q2) <= hi]
        return min(ways)[1:] if ways else None

    # ------------------------------------------------------------------ medan det pågår
    def _coop_task(self, p: Pair, boat_id: str) -> Task | None:
        """Båtens del av uppdraget, om den inte är avgjord."""
        a = self.assignments.get(boat_id)
        return a.task if a is not None and a.task is not None and a.task.n == p.tasks.get(boat_id) else None

    def _coop_result(self, p: Pair, boat_id: str) -> str | None:
        """Hur båtens del slutade (None: den pågår, eller nådde den aldrig)."""
        return next((d["result"] for d in self.assignments[boat_id].done if d.get("task") == p.tasks.get(boat_id)), None)

    def _coop_watch(self, world: World, p: Pair) -> None:
        from .kamrater import SOLVED
        from .uppdrag import TaskReply
        here = {b.id for b in world.boats}
        for b in p.boats:                   # båda räknas: också den vars kamrat redan är klar med sin del kan gå bort (GU1)
            p.away[b] = 0 if b in here and self._at_sea(world, b) else p.away.get(b, 0) + STEP_S
        self._coop_done(world, p)
        lead = p.boats[0]
        if p.kind == CONVOY and p.done_t is not None and lead not in p.let_go and self._company(lead) is None:
            p.let_go.append(lead)           # anfallet är avgjort: han väntar inte på att spanaren får veta det (två som seglar ihop: `paret.py`)
        for b in p.boats:
            mine, other = self._coop_task(p, b), p.mate(b)
            a = self.assignments[b]
            if mine is None or a.told_t is None or b in p.told_alone:
                continue
            done = self._coop_result(p, other)
            gone = self._coop_task(p, other) is None and done not in SOLVED or self._coop_gone(world, p, other)
            if mine.kind == DECOY and (gone or done is not None):       # det finns ingen att avleda för
                n = a.n
                self._resolve_for(world, a, "inställd")
                a.queue.append(TaskReply(f"FRÅN HUVUDSTABEN. UPPGIFT {n}: AVLEDNINGEN BEHÖVS INTE LÄNGRE. FORTSÄTT PATRULLERA.",
                                         ("patrull",), urgent=True))
                continue
            if mine.kind == SPOT and done not in (None, "inställd"):       # anfallet är avgjort: ingen väntar på rapporten
                if self._coop_quiet(world, p):
                    continue                        # … men det vet staben inte än
                n, what = a.n, "ANFALLET PÅ KONVOJEN ÄR GENOMFÖRT. " if done in SOLVED else "ANFALLET PÅ KONVOJEN LYCKADES INTE. "
                if not self._coop_known(world, p):
                    what = ""                       # hördes han aldrig av: inte ett ord om hur det gick
                self._resolve_for(world, a, "genomförd" if all(v.sunk for v in mine.targets) else "inställd")
                a.free = False                      # telegrammet säger redan att han ska patrullera
                a.queue.append(TaskReply(f"FRÅN HUVUDSTABEN. UPPGIFT {n}: " + what + "ER RAPPORT BEHÖVS INTE LÄNGRE. FORTSÄTT PATRULLERA.",
                                         ("patrull",), urgent=True))
                continue
            if gone:
                p.told_alone.append(b)
                a.queue.append(TaskReply(f"FRÅN HUVUDSTABEN. {self._coop_name(world, other)} ÄR INTE LÄNGRE MED I DET GEMENSAMMA UPPDRAGET. "
                                         f"UPPGIFT {a.n} GÄLLER, NI HAR DEN ENSAM.", urgent=True))
        if any(self._coop_task(p, b) is not None and not self._coop_gone(world, p, b) for b in p.boats) or self._company_waits_for_report(world, p):
            self._coop_waited(world, p)
            return
        self._coop_close(world, p)

    def _coop_close(self, world: World, p: Pair) -> None:
        from .kamrater import SOLVED
        p.state = "slut"
        self._part_word_back(world, p)
        got = [self._coop_result(p, b) for b in p.boats]
        solved = got[0] in SOLVED if p.kind != GUARD else any(r in SOLVED for r in got)
        self._coop_note(world, p, "löst" if solved else "missat")

    def _coop_gone(self, world: World, p: Pair, boat_id: str) -> bool:
        """Vet staben att båten inte är med längre? En förlorad båt har bara tystnat: det märks först efter `AWAY_S`, som när en kapten loggat ut."""
        return p.away.get(boat_id, 0) >= AWAY_S or not self._at_sea(world, boat_id) and not self._company_silent(world, boat_id)

    def _coop_note(self, world: World, p: Pair, result: str) -> None:
        world.mission.setdefault("coop", []).append(
            {"n": p.n, "kind": p.kind, "boats": list(p.boats), "result": result, "t": world.time, "alone": list(p.told_alone),
             "parts": [self._coop_result(p, b) for b in p.boats]})

    def _judge_coop(self, world: World, boat: OwnShip, a: Assignment) -> None:
        """Spanarens rapport om konvojen, och avledarens rapport från platsen."""
        from .uppdrag import post_done
        t, now = a.task, world.time
        sent = [r for r in world.mission.get("report_truth", []) if r["t"] >= a.told_t and r.get("boat") == boat.id]
        if t.kind == DECOY:
            if post_done(world, a, DECOY) is not None:
                self._resolve_for(world, a, "genomförd")
            elif now - a.told_t >= DECOY_MAX_S:
                self._resolve_for(world, a, "missad")
            return
        convoy = next((x for x in self.tasks if x.kind == "anfall" and x.targets == t.targets), None)
        ids = self._ship_ids(convoy) if convoy is not None else {v.id for v in t.targets}
        if any(c.get("id") in ids for r in sent for c in r["contacts"]):
            self._resolve_for(world, a, "rapporterad")
        elif all(v.sunk for v in t.targets):                # anfallaren hann före: konvojen är borta
            p = self._pair_of(boat.id)
            if p is None or boat.id in p.told_alone:        # annars får han veta det när staben gör det (`_coop_watch`)
                self._resolve_for(world, a, "genomförd")
        elif t.result is not None or now - a.told_t >= SPOT_MAX_S:
            self._resolve_for(world, a, "missad")

    # ------------------------------------------------------------------ telegrammen
    def _ask_message(self, world: World, boat: OwnShip, item: CoopAsk) -> RadioMessage | None:
        p = next((p for p in self.pairs if p.n == item.n), None)
        if p is None or p.state != "frågar":
            return None
        mate = self._coop_name(world, p.mate(boat.id))
        return RadioMessage(f"FRÅN HUVUDSTABEN. KAN NI TA ETT UPPDRAG TILLSAMMANS MED {mate}? {WAR_ASK[p.kind]}. "
                            f"SVARA STABEN JA ELLER STABEN NEJ INOM {ANSWER_S // 60} MINUTER.",
                            ask=(p.n, mate, p.kind, world.time + ANSWER_S))

    def _coop_words(self, world: World, boat: OwnShip, t: Task) -> str:
        """Det en vanlig order säger om den andra båten, sist i telegrammet."""
        p = self._pair_of(boat.id)
        if p is None or p.state != "pågår" or p.tasks.get(boat.id) != t.n or t.kind in COOP_KINDS or p.mate(boat.id) in p.told_alone:
            return ""
        mate = self._coop_name(world, p.mate(boat.id))
        theirs = self._coop_task(p, p.mate(boat.id))
        if theirs is None or theirs.at is None:
            return f" {mate} SPANAR OCH RAPPORTERAR KONVOJEN. LÄGG ER I DESS VÄG." if p.kind == CONVOY else ""
        mine = t.at or (self._plan(t) or (0.0, 0.0))[:2]
        where = f"CIRKA {round(distance(*mine, *theirs.at))} SJÖMIL {_compass(bearing_to(*mine, *theirs.at))}"
        if p.kind == GUARD:
            return (f" {p.instead_of.upper()} GÅR INTE NU." if p.instead_of else "") + f" {mate} BEVAKAR DEN ANDRA DELEN AV SPÄRREN, {where} OM ER POST."
        return f" {mate} DRAR FIENDEN TILL SIG {where} OM MÅLET OCH SÄNDER DÄRIFRÅN."

    def _coop_message(self, world: World, boat: OwnShip, a: Assignment, t: Task) -> RadioMessage | None:
        """Ordern till spanaren och avledaren."""
        plan, p = self._plan(t), self._pair_of(boat.id)
        if t.result is not None or plan is None:
            return None
        mate = self._coop_name(world, p.mate(boat.id)) if p is not None else "EN ANNAN BÅT"
        ox, oy, words = self._origin(world, boat, a)
        head = f"FRÅN HUVUDSTABEN. UPPGIFT {a.n}. "
        fire = "FIENDENS ÖRLOGSFARTYG FÅR ANGRIPAS NÄR RAPPORTEN ÄR SÄND." if self.at_war else "ANFALL FÅR INTE SKE."

        def at(x: float, y: float) -> str:
            return f"CIRKA {round(distance(ox, oy, x, y))} SJÖMIL {_compass(bearing_to(ox, oy, x, y))} {words}"
        if t.kind == DECOY:
            until = world.time + DECOY_MAX_S
            return RadioMessage(
                head + f"DRA FIENDEN TILL ER MEDAN {mate} NÄRMAR SIG SITT MÅL. GÅ TILL EN PLATS {at(*t.at)} OCH SÄND EN FULL RAPPORT DÄRIFRÅN "
                f"SENAST KL {self._clock(until)}. FIENDEN SKA PEJLA DEN. GÅ SEDAN DJUPT OCH LÄMNA PLATSEN. {fire}",
                {"tasks": ("rapport", DECOY), "report_requested": True, "task_until": until}, (t.name, *t.at, DECOY_SIGMA_NM, world.time))
        rng = random.Random(f"{t.n}:{world.time}")
        mx, my, course, speed = plan
        mx, my = mx + rng.gauss(0, SPOT_SIGMA_NM), my + rng.gauss(0, SPOT_SIGMA_NM)
        c10, kn = int(round(course / 10.0) * 10) % 360, int(round(speed))
        return RadioMessage(
            head + f"KONVOJ UNDER ESKORT KL {self._clock(world.time)} {at(mx, my)}, KURS CIRKA {c10:03d}, FART {kn} KNOP. SÖK UPP DEN UTAN ATT "
            f"UPPTÄCKAS OCH RAPPORTERA DESS LÄGE, KURS OCH FART. {mate} LIGGER I DESS VÄG OCH ANFALLER PÅ ER RAPPORT. "
            "ANFALL INTE SJÄLV FÖRRÄN RAPPORTEN ÄR SÄND.",
            {"tasks": ("rapport",), "report_requested": True}, (t.name, mx, my, SPOT_SIGMA_NM, world.time), (float(c10), float(kn)))
