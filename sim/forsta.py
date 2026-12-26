"""Det första uppdraget (FU1): ett ensamt handelsfartyg som staben vill veta mer om, åt en ny kapten. Sanning.

`uppdrag.TaskingMixin` ärver delen här. Uppdraget är ett av båtens egna (`OWN_KINDS`) men väljs aldrig av staben själv: bara
när kaptenen sagt ja till starpom, eller sagt `första uppdraget` (`stations/first_mission.py`, genom `stations/passage.py`), eller inte
svarat på frågan på en minut (`HarborOfficer._no_answer`).

**Fartyget** läggs ut när ordern ges, 4–5 sjömil från båten och på väg förbi den, långt från fiendens örlogsfartyg och från de
andra båtarna och deras uppdrag. Det är ett vanligt handelsfartyg: det hörs, ses och går vidare som de andra. Under packisen finns
inget sådant: där är uppdraget råken (9.5), som den är.

**Klart** när en rapport bär fartyget (eller ett annat handelsfartyg just där: ombord går de inte att skilja åt). Bär den bara
andra fartyg säger staben det, och uppdraget står kvar. Staben svarar på samma frekvens (`duellen.awaits_answer`)."""
from __future__ import annotations

import random
from typing import TYPE_CHECKING, Any

from .epok import WAR
from .geo import distance, velocity
from .medbatar import give_way
from .radiogram import RadioMessage

if TYPE_CHECKING:
    from .campaign import Assignment
    from .ownship import OwnShip
    from .theatre import Task
    from .world import World

FIRST = "första"
FIRST_NM = (4.0, 5.0)           # så långt bort börjar fartyget …
FIRST_WIDE_NM = (3.5, 6.5)      # … eller så, i trånga vatten
FIRST_KN = (13.0, 15.0)         # fort och därför högljutt: det ska höras på det avståndet, och möta oss i tid
FIRST_AHEAD_DEG = 60.0          # helst föröver: akterut hör vi nästan inget
FIRST_SIGMA_NM = 0.7            # stabens läge
FIRST_MAX_S = int(2.5 * 3600)   # inte rapporterat på så lång tid: missat
FIRST_CLEAR_NM = 10.0           # inget örlogsfartyg så här nära fartyget när det läggs ut …
FIRST_CLEAR_LEAST_NM = 6.0      # … eller åtminstone så här
FIRST_AWAY_S = (0, 900, 1800)   # … inte heller nära båten den närmaste halvtimmen, som de går nu
FIRST_APART_NM = 5.0            # … och ingen annans uppdrag
FIRST_SAME_NM = 3.0             # ett annat handelsfartyg så nära: ombord är det samma svar på stabens fråga
FIRST_TRIES = 12
WARSHIPS = ("destroyer", "patrol", "submarine")


class FirstTaskMixin:
    """Del av `uppdrag.TaskingMixin`."""

    def no_first(self, world: World, boat: OwnShip) -> str | None:
        """Varför staben inte kan ge det första uppdraget nu (nyckel i `first_mission.WHY`), None: den kan."""
        if world.epoch is None:
            return "mission"
        a = self.assignment(boat)
        if self.world_ending or a.recalled or a.recall_queued or a.transfer is not None or a.bound is not None:
            return "order"
        if self._pair_of(boat.id) is not None or a.task is not None and a.told_t is not None and a.task.rival:
            return "pair"               # en annan kapten räknar med oss
        if self._company(boat.id) is not None:
            return "company"            # två som seglar ihop (BK2): den gemensamma ordern går före
        return None

    def first_orders(self, world: World, boat: OwnShip, known: tuple[float, float, float]) -> tuple[str | None, list[RadioMessage]]:
        """Det första uppdraget, begärt av kaptenen: (varför inte, telegrammen). `known`: båtens läge så som den själv vet det.
        Går det inte att lägga ut får den som just gått in sin vanliga första uppgift."""
        from .campaign import CrisisNews
        why = self.no_first(world, boat)
        if why is not None:
            return why, []
        a = self.assignment(boat)
        entry, a.entry = a.entry, False
        a.known = (*known, world.time)
        t = self._ice_task(world, boat, a) if self.under_ice else self._first_task(world, boat)
        if t is None:
            if entry:
                self._entry_task(world, boat, a)
            return "none", self.deliver(world, boat) if entry and a.task is not None else []
        if a.task is not None:
            self._resolve_for(world, a, "utbytt")       # inte mottagen: den dras tillbaka utan ett ord
        self._give(a, t)
        a.first = True
        if not self.under_ice:                          # uppgiften läses först, före det om egna ubåtar (men efter kriget)
            a.queue.insert(sum(isinstance(x, CrisisNews) and x.kind == WAR for x in a.queue), a.queue.pop())
        give_way(self, world, a)
        return None, self.deliver(world, boat)

    def first_ready(self, world: World, boat: OwnShip, x: float, y: float) -> bool:
        """Kan staben lägga ut uppdraget nu, så som det ser ut runt båten? `x`, `y`: läget så som den själv vet det. Lägger inte ut något."""
        if self.no_first(world, boat) is not None:
            return False
        if self.under_ice:
            return world.env.ice is not None and self._ice_spot(world, boat, x, y) is not None
        return self._first_way(world, boat, random.Random(f"första:{boat.id}:{world.time}")) is not None

    def _first_task(self, world: World, boat: OwnShip) -> Task | None:
        rng = random.Random(f"första:{boat.id}:{world.time}")
        way = self._first_way(world, boat, rng)
        return None if way is None else self._own(world, boat, FIRST, [self._sail_past(world, rng, way, FIRST_KN)], world.time + FIRST_MAX_S)

    def _first_way(self, world: World, boat: OwnShip, rng: random.Random) -> Any:
        """Vägen fartyget ska gå, None: här finns ingen plats för ett lugnt uppdrag nu."""
        foes = [v.state for v in world.enemy_ships if v.kind in WARSHIPS and not v.sunk]
        others = [b.state for b in self.busy_places(world, boat)]
        o, spots = boat.state, []
        for h in (s / 3600.0 for s in FIRST_AWAY_S):
            spots += [(s.x + vx * h, s.y + vy * h) for s in foes for vx, vy in (velocity(s.course, s.speed),)]
        lonely = min((distance(o.x, o.y, *p) for p in spots), default=99.0)
        if lonely < FIRST_CLEAR_LEAST_NM:
            return None                 # här blir det inget lugnt uppdrag nu
        for nm, clear in ((FIRST_NM, FIRST_CLEAR_NM), (FIRST_NM, FIRST_CLEAR_LEAST_NM), (FIRST_WIDE_NM, FIRST_CLEAR_LEAST_NM)):
            for _ in range(FIRST_TRIES):
                ahead = boat.state.course + rng.uniform(-FIRST_AHEAD_DEG, FIRST_AHEAD_DEG)
                way = self._line_past(world, boat, rng, nm, ahead) or self._line_past(world, boat, rng, nm)
                if way is None:
                    break
                x, y = way[0]
                if any(distance(x, y, s.x, s.y) < clear for s in foes) or any(distance(x, y, s.x, s.y) < FIRST_APART_NM for s in others):
                    continue
                return way
        return None

    def _judge_first(self, world: World, boat: OwnShip, a: Assignment) -> None:
        from .uppdrag import TaskReply
        t = a.task
        since = max(a.told_t, t.read_t + 1)
        new = [(r, by) for r, by in zip(world.mission.get("reports", []), world.mission.get("report_truth", []))
               if by["t"] >= since and by.get("boat") == boat.id and by["contacts"]]
        if not new:
            if world.time - a.told_t >= FIRST_MAX_S:
                self._resolve_for(world, a, "missad")
            return
        t.read_t = max(by["t"] for _, by in new)
        s = t.targets[0].state
        right = {v.id for v in world.contacts if v.kind == "merchant" and distance(v.state.x, v.state.y, s.x, s.y) <= FIRST_SAME_NM}
        words = {c["designation"] for _, by in new for c in by["contacts"] if c["id"] in right}
        if not words:
            a.queue.append(TaskReply("FRÅN HUVUDSTABEN. RAPPORTEN MOTTAGEN, MEN DET ÄR INTE FARTYGET VI SÖKER. UPPGIFTEN GÄLLER.",
                                     ("rapport", FIRST)))
            return
        known = any("handelsfartyg" in c.classification for r, _ in new for c in r.contacts if c.designation in words)
        what = "ETT HANDELSFARTYG" if known else "LÄGET OCH KURSEN RÄCKER"
        n = a.n
        self._resolve_for(world, a, "rapporterad")
        self._first_reply(a, f"RAPPORTEN OM FARTYGET MOTTAGEN: {what}. UPPGIFT {n} LÖST.")

    def _first_reply(self, a: Assignment, text: str) -> None:
        """Stabens svar på rapporten: uppgiften är löst, och ordern är patrullen tills nästa uppgift."""
        from .uppdrag import TaskReply
        a.first = a.free = False
        a.queue.append(TaskReply(f"FRÅN HUVUDSTABEN. {text} BRA ARBETE. FORTSÄTT PATRULLERA {self.area_name.upper()}.", ("patrull",)))

    def _first_message(self, world: World, t: Task, rng: random.Random, head: str, at: Any) -> RadioMessage:
        v = t.targets[0].state
        x, y = v.x + rng.gauss(0, FIRST_SIGMA_NM), v.y + rng.gauss(0, FIRST_SIGMA_NM)
        return RadioMessage(
            head + f"ETT ENSAMT, OKÄNT FARTYG LÅG KL {self._clock(world.time)} {at(x, y)}. TA REDA PÅ VAD DET ÄR UTAN ATT UPPTÄCKAS OCH "
            "RAPPORTERA LÄGE, KURS OCH FART. ANFALL FÅR INTE SKE.",
            {"tasks": ("rapport", FIRST), "report_requested": True}, (t.name, x, y, FIRST_SIGMA_NM, world.time))

