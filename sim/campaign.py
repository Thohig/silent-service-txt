"""Krigsskådeplatsen i världen (sanning): det som rör sig efter kalendern, och stabens order per båt.

Krigspatrullen (`theatre.Theatre`) lägger ut en uppgift i taget för sin båt. I världen (`docs/VARLDEN.md` § 4,
`scenario/varld.py`) är det tvärtom: det som rör sig finns oavsett båtarna, och staben väljer ur det.

- **Kalendern** (`area.Calendar`, dragen ur områdets frö): konvojerna och styrkorna avgår längs rutterna och
  fartygen ankrar på ankarplatsen när tiden kommer, var båtarna än är. Det som redan var på väg när området
  började läggs ut så långt fram på sin rutt som det hunnit. Det som lämnat området tas bort när ingen båt
  är nära (`Movement`, `Theatre.tasks`).
- **Staben** ger varje båt order för sig (`Assignment`, en per båt-id), strax före båtens sambandstillfälle:
  det närmaste som båten kan nå och inte redan haft, med stabens fel i läget som i krigspatrullen. Finns
  inget sänds inget. Telegrammen numreras per båt.
- **Avgörandet** per båt och uppgift läser sanningen som i krigspatrullen (`_judge`); det skrivs i
  `mission["war_tasks"]` med båtens id.
- **Hemkallelsen** per båt: när båtens torpeder nästan är slut, skrovet skadat eller patrullen
  (`TheatreDef.recall_after_s`) är slut.
- **Följderna** (jaktgrupp efter pejling, flyg efter sänkning) gäller alla båtar.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from .area import AreaDef, Calendar, Event, Readiness
from .convoy import ConvoyDef, ConvoyShip, make_convoy, make_escorts
from .enemy import DestroyerAI, df_probability, df_sigma
from .entities import Vessel
from .geo import bearing_to, distance
from .radiogram import RadioMessage
from .reports import Quality
from .ship import ShipState
from .theatre import (CLEAR_S, FOTO_MAX_S, HULL_RECALL, HUNT_FAR_NM, HUNT_GAP_S, REMOVE_NM, STEP_S,
                      TASK_MAX_S, TONNAGE, TORPEDO_RESERVE, HunterGroup, Task, Theatre)
from .weapons import Torpedo

if TYPE_CHECKING:
    from .world import World

OUT_NM = 5.0                # det som gått så här långt ut ur området är borta
REACH_S = 4 * 3600          # staben ger en konvoj som går förbi oss inom så här lång tid …
REACH_CPA_NM = 20.0         # … och så här nära
FOTO_REACH_NM = 30.0        # ankarplatsen ges en båt inom så här långt
CONVOY_KN = {"anfall": (10.0, 12.0), "spaning": (13.0, 15.0)}
SHIPS = {                   # (sort, kolumn, rad); skapas nya för varje konvoj (`_ships`)
    "anfall": (("transport", -1, 0), ("tanker", 1, 0), ("transport", 0, 1), ("transport", 0, 2)),
    "spaning": (("transport", -1, 0), ("transport", 1, 0)),
}


def _ships(kind: str) -> tuple[ConvoyShip, ...]:
    """Konvojens fartyg, egna objekt (delade konstanter i en modultabell blir kopior när världen sparas,
    och då skulle sparfilen före och efter en inläsning skilja sig)."""
    return tuple(ConvoyShip(*s) for s in SHIPS[kind])
NAME = {"anfall": "konvoj", "spaning": "styrkan", "foto": "ankarplatsen"}
PATROL = "patrol"           # i kön: ingen ny uppgift, fortsätt patrullera (ordern blir patrull)

# beredskapen (`area.Readiness`) och vad den styr
PATROL_CHECK_S = 10 * 60    # så ofta ses patrullerna över
PATROL_BASE = 1             # jagare som patrullerar området i lugn …
PATROL_MAX = 4              # … och högst, en till för varje `PATROL_STEP` i beredskapen
PATROL_STEP = 1.5
SEEN_GAP_S = 60 * 60        # att jägarna får oss höjer beredskapen högst så här ofta
PATROL_BOX_NM = 30.0        # varje patrull söker i en ruta så stor (sidan)
PATROL_KN = 15.0
AIR_GAP_S = 4 * 3600        # flyget kommer senast så här länge efter förra, delat med 1 + beredskapen
HUNT_FASTER = 0.5           # jaktgruppens spärrtid delas med 1 + detta · beredskapen …
HUNT_CLOSER = 0.15          # … och den kommer så mycket närmare per steg (högst 60 %)
NOTICE_AT = (1.5, 3.0)      # stabens telegram: ökad, stark (hysteres `NOTICE_HYST`)
NOTICE_HYST = 0.5
NOTICES = (
    "FRÅN HUVUDSTABEN. UBÅTSJAKTVERKSAMHETEN I {area} HAR MINSKAT.",
    "FRÅN HUVUDSTABEN. ÖKAD UBÅTSJAKTVERKSAMHET I {area}: FLYG OCH JAGARE SÖKER EFTER UBÅTAR.",
    "FRÅN HUVUDSTABEN. STARK UBÅTSJAKTVERKSAMHET I {area}. FIENDEN HAR FÖRSTÄRKT MED FLER JAGARE "
    "OCH FLYG. SÄND BARA DET NÖDVÄNDIGA.",
)


@dataclass(frozen=True)
class Notice:
    """Ett telegram från staben utan uppgift (beredskapen): bara text."""
    text: str


@dataclass
class Assignment:
    """Stabens order till en båt (sanning: staben här är krigsskådeplatsens, inte `headquarters.py`)."""
    boat_id: str
    task: Task | None = None        # det staben gett båten och som inte är avgjort
    n: int = 0                      # uppgifternas nummer för båten (telegrammet)
    told_t: int | None = None       # när radion tog emot den
    queue: list[Any] = field(default_factory=list)     # Task eller "recall": sänds vid nästa tillfälle
    next_at: int | None = None
    given: list[int] = field(default_factory=list)     # rörelserna båten haft (Task.n)
    done: list[dict] = field(default_factory=list)
    recall_queued: bool = False
    recalled: bool = False
    free: bool = False              # uppgiften är avgjord och ordern säger det inte än


@dataclass
class WorldTheatre(Theatre):
    """Krigsskådeplatsen som motor för ett område (se modulens text). `tasks` är rörelserna i havet."""
    adef: AreaDef | None = None
    calendar: Calendar = field(default_factory=Calendar)
    assignments: dict[str, Assignment] = field(default_factory=dict)
    _torpedoes: dict[str, list[str]] = field(default_factory=dict)   # båtens id → dess torpeder
    readiness: Readiness = field(default_factory=Readiness)
    patrols: list[HunterGroup] = field(default_factory=list)
    notice: int = 0                     # stabens senaste telegram om beredskapen (index i NOTICES)
    _aware: set = field(default_factory=set)        # jägare som har en båt (fartygets id)
    _patrol_n: int = 0
    _seen_t: int = -10**9
    _sunk_n: int = 0

    # ------------------------------------------------------------------ rörelserna
    def populate(self, world: World) -> None:
        """Det kalendern lagt ut före start (det som redan är på väg), framräknat till nu."""
        self._spawn_due(world)

    def _spawn_due(self, world: World) -> None:
        for ev in self.calendar.due(world.time):
            if ev.kind == "foto":
                a = next(a for a in self.adef.anchorages if a.name == ev.where)
                if ev.t + ev.stay_s > world.time:
                    self._anchor(world, ev, a.at)
            else:
                r = next(r for r in self.adef.routes if r.name == ev.where)
                self._depart(world, ev, r)

    def _depart(self, world: World, ev: Event, route) -> None:
        rng = random.Random(ev.seed)
        base = bearing_to(*route.start, *route.end) + rng.uniform(-5.0, 5.0)
        ux, uy = math.sin(math.radians(base)), math.cos(math.radians(base))
        side = rng.gauss(0.0, route.side_nm)
        speed = rng.uniform(*CONVOY_KN[ev.kind])
        run = speed * max(0, world.time - ev.t) / 3600.0      # så långt den hunnit
        cx = route.start[0] + side * uy + run * ux
        cy = route.start[1] - side * ux + run * uy
        if not self._inside(cx, cy, OUT_NM):
            return                                           # redan förbi och ute
        n = len(self.tasks) + 1
        before = (len(world.contacts), len(world.ais), len(world.spawners))
        convoy = make_convoy(world, ConvoyDef(start=(cx, cy), base_course=base, speed=speed,
                                              ships=_ships(ev.kind)), rng, prefix=f"U{n}K")
        make_escorts(world, convoy, rng, prefix=f"U{n}E")
        self.tasks.append(Task(n, ev.kind, f"{NAME[ev.kind]} {n}", world.time, list(convoy.vessels),
                               world.contacts[before[0]:], world.ais[before[1]:],
                               world.spawners[before[2]:]))

    def _anchor(self, world: World, ev: Event, at: tuple[float, float]) -> None:
        rng = random.Random(ev.seed)
        n = len(self.tasks) + 1
        ax, ay = at
        targets = []
        for i in range(3):
            v = Vessel(f"U{n}A{i + 1}", "moored",
                       ShipState(x=ax + rng.uniform(-0.3, 0.3), y=ay + rng.uniform(-0.3, 0.3),
                                 course=rng.uniform(0, 360), speed=0.0), side="enemy")
            targets.append(v)
            world.contacts.append(v)
        g = Vessel(f"U{n}G1", "destroyer",
                   ShipState(x=ax + 1.5, y=ay, course=0.0, speed=10.0, turn_rate=2.0, accel=0.3,
                             max_speed=32), side="enemy", has_radar=True)
        h = 2.5
        guard = DestroyerAI(g, random.Random(rng.random()), area=self.area, patrol_speed=10.0,
                            leash_nm=4.0, box=(ax - h, ay - h, ax + h, ay + h))
        guard.roe = "lethal"
        guard.quiet_patrol = True
        world.contacts.append(g)
        world.ais.append(guard)
        task = Task(n, "foto", f"{NAME['foto']} {n}", world.time, targets, targets + [g], [guard], [])
        task.t_done = ev.t + ev.stay_s          # då lättar de (rörelsen är slut)
        self.tasks.append(task)

    def _inside(self, x: float, y: float, margin: float) -> bool:
        return -margin <= x <= self.area + margin and -margin <= y <= self.area + margin

    def _moves_on(self, world: World) -> None:
        """Rörelser som är slut: allt sänkt, konvojen ute ur området, ankarplatsens tid ute."""
        for t in self.tasks:
            if t.result is not None:
                continue
            alive = [v for v in t.targets if not v.sunk]
            if not alive:
                t.result = "sänkt"
            elif t.kind == "foto" and world.time >= (t.t_done or 0):
                t.result = "borta"
            elif t.kind != "foto" and not any(self._inside(v.state.x, v.state.y, OUT_NM) for v in alive):
                t.result = "borta"

    # ------------------------------------------------------------------ staben
    def assignment(self, boat) -> Assignment:
        a = self.assignments.get(boat.id)
        if a is None:
            a = self.assignments[boat.id] = Assignment(boat.id)
        return a

    def _choose(self, world: World, boat, a: Assignment) -> Task | None:
        """Det närmaste båten kan nå och inte redan haft (staben läser läget, med sitt fel i telegrammet)."""
        o = boat.state
        best, best_d = None, math.inf
        for t in self.tasks:
            alive = [v for v in t.targets if not v.sunk]
            if t.result is not None or t.n in a.given or not alive:
                continue
            mx = sum(v.state.x for v in alive) / len(alive)
            my = sum(v.state.y for v in alive) / len(alive)
            d = distance(o.x, o.y, mx, my)
            if t.kind == "foto":
                if d > FOTO_REACH_NM or world.time > (t.t_done or 0) - 2 * 3600:
                    continue
            else:
                course, speed = t.moving()
                ux, uy = math.sin(math.radians(course)), math.cos(math.radians(course))
                ahead = (o.x - mx) * ux + (o.y - my) * uy          # nm längs konvojens kurs till oss
                if ahead < 0 or ahead / max(speed, 1.0) * 3600 > REACH_S:
                    continue
                if abs((o.x - mx) * uy - (o.y - my) * ux) > REACH_CPA_NM:
                    continue
            if d < best_d:
                best, best_d = t, d
        return best

    def _boat_torpedoes(self, world: World) -> None:
        for c in world.contacts:
            if isinstance(c, Torpedo):
                seen = self._torpedoes.setdefault(c.owner_id or "", [])
                if c.id not in seen:
                    seen.append(c.id)

    def _recall_due_for(self, world: World, boat) -> bool:
        fired = len(self._torpedoes.get(boat.id, ()))
        return (self.tdef.torpedoes - fired <= TORPEDO_RESERVE or boat.sys.hull < HULL_RECALL
                or world.time >= self.tdef.recall_after_s)

    def _judge_for(self, world: World, boat, a: Assignment) -> None:
        """Krigspatrullens avgörande (`Theatre._judge`) för båtens uppgift."""
        task, now, o = a.task, world.time, boat.state
        sunk = [v for v in task.targets if v.sunk]
        alive = [v for v in task.targets if not v.sunk]
        if task.result == "borta":
            self._resolve_for(world, a, "sänkt" if sunk else "missad")
            return
        hunted = any(world._hunting_us(ai, boat=boat) for ai in task.ais if isinstance(ai, DestroyerAI))
        if task.kind == "spaning" and a.told_t is not None:
            ids = {v.id for v in task.vessels}
            if any(c.get("id") in ids for r in world.mission.get("report_truth", [])
                   if r["t"] >= a.told_t and r.get("boat", boat.id) == boat.id for c in r["contacts"]):
                self._resolve_for(world, a, "rapporterad")
                return
        if task.kind == "foto" and a.told_t is not None:
            if any(p[0] >= a.told_t and p[1] >= int(Quality.OSAKER) and (len(p) < 3 or p[2] == boat.id)
                   for p in world.mission.get("photos", [])):
                self._resolve_for(world, a, "fotograferad")
                return
        if sunk and (not alive or now - world.mission.get("last_sink_t", 0) >= CLEAR_S and not hunted):
            if task.kind != "spaning" or not alive:
                self._resolve_for(world, a, "sänkt")
                return
        if task.kind != "foto" and alive and all(
                distance(o.x, o.y, v.state.x, v.state.y) > self.tdef.passed_nm
                and (o.x - v.state.x) * math.sin(math.radians(v.state.course))
                + (o.y - v.state.y) * math.cos(math.radians(v.state.course)) < 0
                for v in alive):
            self._resolve_for(world, a, "sänkt" if sunk else "missad")
            return
        limit = FOTO_MAX_S if task.kind == "foto" else TASK_MAX_S
        if a.told_t is not None and now - a.told_t >= limit:
            self._resolve_for(world, a, "sänkt" if sunk else "missad")

    def _resolve_for(self, world: World, a: Assignment, result: str) -> None:
        task = a.task
        if a.told_t is None:                # telegrammet har inte nått båten: inget att avgöra
            self._withdraw(a)
            return
        sunk = [v for v in task.targets if v.sunk]
        entry = {"n": a.n, "kind": task.kind, "name": task.name, "boat": a.boat_id,
                 "given": self._clock(a.told_t) if a.told_t is not None else None,
                 "done": self._clock(world.time), "result": result,
                 "sunk": len(sunk), "tons": sum(TONNAGE.get(v.kind, 5000) for v in sunk)}
        a.done.append(entry)
        world.mission.setdefault("war_tasks", []).append(entry)
        if task in a.queue:
            a.queue.remove(task)
        a.task, a.told_t = None, None
        a.free = result != "inställd"       # säg "fortsätt patrullera" om inget nytt finns vid nästa

    @staticmethod
    def _withdraw(a: Assignment) -> None:
        """Uppgiften har inte nått båten: staben drar tillbaka den utan ett ord (numret återanvänds)."""
        if a.task in a.queue:
            a.queue.remove(a.task)
        a.task, a.n = None, a.n - 1

    def _staff(self, world: World) -> None:
        now = world.time
        for boat in world.boats:
            if boat.sunk:
                continue
            a = self.assignment(boat)
            if a.task is not None:
                self._judge_for(world, boat, a)
            if a.recall_queued:
                continue
            if self._recall_due_for(world, boat):
                a.recall_queued = True
                if a.task is not None and a.told_t is None:          # inte sänd: ställs in tyst
                    self._withdraw(a)
                a.queue.append("recall")
                continue
            if a.task is None:
                if a.next_at is None:
                    a.next_at = self._next_slot(now)
                if a.next_at is not None and now >= a.next_at:
                    a.next_at = None
                    t = self._choose(world, boat, a)
                    if t is not None:
                        a.n += 1
                        a.task, a.told_t = t, None
                        a.given.append(t.n)
                        a.queue.append(t)
                        a.free = False
                    elif a.free:
                        a.free = False
                        a.queue.append(PATROL)

    # ------------------------------------------------------------------ telegrammen
    def _for(self, world: World, boat) -> tuple[Any, Assignment]:
        boat = boat if boat is not None else world.boats[0]
        return boat, self.assignment(boat)

    def _text(self, world: World, boat, a: Assignment, item: Any) -> RadioMessage | None:
        if item == PATROL:
            return RadioMessage(f"FRÅN HUVUDSTABEN. INGEN NY UPPGIFT. FORTSÄTT PATRULLERA "
                                f"{self.area_name.upper()}.", {"tasks": ("patrull",)})
        if isinstance(item, Notice):
            return RadioMessage(item.text)
        if item == "recall":
            return self._message(world, item, boat)
        m = self._message(world, item, boat, n=a.n)
        if m is not None and any(o.task is item for o in self.assignments.values() if o is not a):
            m = RadioMessage(m.text + " EN EGEN UBÅT OPERERAR I OMRÅDET.", m.flags, m.waypoint, m.motion)
        return m

    def pending(self, world: World, boat=None) -> list[RadioMessage]:
        boat, a = self._for(world, boat)
        return [m for item in a.queue if (m := self._text(world, boat, a, item)) is not None]

    def deliver(self, world: World, boat=None) -> list[RadioMessage]:
        boat, a = self._for(world, boat)
        out = []
        for item in a.queue:
            m = self._text(world, boat, a, item)
            if m is None:
                continue
            out.append(m)
            if isinstance(item, Notice) or item == PATROL:
                pass
            elif item == "recall":
                a.recalled = True
                world.mission.setdefault("recalled_boats", []).append(boat.id)
                if a.task is not None:
                    self._resolve_for(world, a, "inställd")
            else:
                a.told_t = world.time
        a.queue = []
        return out

    # ------------------------------------------------------------------ steget
    def step(self, world: World) -> None:
        if self.tdef.hunt:
            self._hunt_consequences(world)
        if world.time % STEP_S:
            return
        self._spawn_due(world)
        self._boat_torpedoes(world)
        self._moves_on(world)
        self._staff(world)
        self._sinkings(world)
        self._seen(world)
        self._readiness_acts(world)
        self._cleanup(world)

    def _near_any(self, world: World, vessels: list, ais: list) -> bool:
        for b in world.boats:
            o = b.state
            if any(not v.sunk and distance(o.x, o.y, v.state.x, v.state.y) < REMOVE_NM for v in vessels):
                return True
            if any(world._hunting_us(ai, boat=b) for ai in ais if isinstance(ai, DestroyerAI)):
                return True
        return False

    def _cleanup(self, world: World) -> None:
        held = {id(a.task) for a in self.assignments.values() if a.task is not None}
        for t in self.tasks:
            if t.result is None or t.removed or id(t) in held:
                continue
            if self._near_any(world, t.vessels, t.ais):
                continue
            t.removed = True
            self._remove(world, t.vessels, t.ais, t.spawners)
        for g in list(self.hunters):
            if not g.leaving and world.time >= g.until and \
                    not any(world._hunting_us(ai, boat=b) for ai in g.ais for b in world.boats):
                g.leaving = True
                far = self.area + 30.0
                for ai in g.ais:
                    ai.box = (far, far, far + 1, far + 1)
                    ai.datum, ai.state = None, "patrol"
            if g.leaving and not self._near_any(world, g.vessels, []):
                self.hunters.remove(g)
                self._remove(world, g.vessels, g.ais, [])

    # ------------------------------------------------------------------ beredskapen
    def _seen(self, world: World) -> None:
        """Tecknen på oss som höjer beredskapen: att jägarna får en båt (högst en gång per `SEEN_GAP_S`, hur
        många de än är), ett flygplan som själv hittar en båt (en gång per plan), och det som sänkts."""
        now = world.time
        for ai in world.ais:
            vid = ai.vessel.id
            if getattr(ai.vessel, "airborne", False):
                if getattr(ai, "found", False) and vid not in self._aware:
                    self._aware.add(vid)
                    self.readiness.rise(now, "flyg")
                continue
            has = not ai.vessel.sunk and any(world._hunting_us(ai, boat=b) for b in world.boats)
            if has and vid not in self._aware:
                self._aware.add(vid)
                if now - self._seen_t >= SEEN_GAP_S:
                    self._seen_t = now
                    self.readiness.rise(now, "sedd")
            elif not has:
                self._aware.discard(vid)
        sunk = len(self._sunk_seen)
        if sunk > self._sunk_n:
            self.readiness.rise(now, "sänkt", sunk - self._sunk_n)
            self._sunk_n = sunk

    def _readiness_acts(self, world: World) -> None:
        """Det beredskapen styr: patrullerna, hur fort flyget kommer igen, stabens telegram."""
        now = world.time
        level = self.readiness.at(now)
        if self.air is not None and self.air.current is None and self.air.next_t >= 0:
            self.air.next_t = min(self.air.next_t, now + int(AIR_GAP_S / (1.0 + level)))
        if now % PATROL_CHECK_S == 0:
            self._patrol(world, level)
        state = self.notice
        while state + 1 < len(NOTICES) and level >= NOTICE_AT[state]:
            state += 1
        while state > 0 and level < NOTICE_AT[state - 1] - NOTICE_HYST:
            state -= 1
        if state != self.notice:
            self.notice = state
            text = NOTICES[state].format(area=self.area_name.upper())
            for b in world.boats:
                if b.sunk:
                    continue
                a = self.assignment(b)
                a.queue = [i for i in a.queue if not isinstance(i, Notice)] + [Notice(text)]

    def _patrol(self, world: World, level: float) -> None:
        """Så många jagare patrullerar området som beredskapen säger; de som blir över går hem."""
        want = min(PATROL_MAX, PATROL_BASE + int(level / PATROL_STEP))
        active = [g for g in self.patrols if not g.leaving]
        for g in active:            # i lugn lyssnar de bara; pingar när de söker eller beredskapen är ökad
            for ai in g.ais:
                ai.quiet_patrol = level < NOTICE_AT[0]
        if len(active) < want:
            self._send_patrol(world)
        elif len(active) > want:
            idle = [g for g in active if not any(ai.aware() for ai in g.ais)]
            if idle:
                g = idle[-1]
                g.leaving = True
                far = self.area + 30.0
                for ai in g.ais:
                    ai.box = (far, far, far + 1, far + 1)
                    ai.datum, ai.state = None, "patrol"
        for g in list(self.patrols):
            if g.leaving and not self._near_any(world, g.vessels, []):
                self.patrols.remove(g)
                self._remove(world, g.vessels, g.ais, [])

    def _send_patrol(self, world: World) -> None:
        """En jagare kommer in från Kubasidan (söder) och patrullerar en ruta i området."""
        self._patrol_n += 1
        rng = random.Random(self.rng.random())
        side = PATROL_BOX_NM
        x0, y0 = rng.uniform(0.0, self.area - side), rng.uniform(0.0, self.area - side)
        sx = rng.uniform(0.2, 0.8) * self.area
        v = Vessel(f"PD{self._patrol_n}", "destroyer",
                   ShipState(x=sx, y=-3.0, course=bearing_to(sx, -3.0, x0 + side / 2, y0 + side / 2),
                             speed=PATROL_KN, turn_rate=2.0, accel=0.3, max_speed=32),
                   side="enemy", has_radar=True)
        ai = DestroyerAI(v, random.Random(rng.random()), area=self.area, patrol_speed=PATROL_KN,
                         box=(x0, y0, x0 + side, y0 + side))
        ai.roe = "lethal"
        ai.quiet_patrol = self.readiness.at(world.time) < NOTICE_AT[0]
        world.contacts.append(v)
        world.ais.append(ai)
        self.patrols.append(HunterGroup([v], [ai], 10**9))

    # ------------------------------------------------------------------ följderna
    def _hunt_consequences(self, world: World) -> None:
        """Som krigspatrullens, för varje båt i området."""
        now = world.time
        ids = {b.id for b in world.boats}
        for em in world.emissions:
            if em.kind != "hf" or em.source_id not in ids or (em.t, em.x) in self._seen_hf:
                continue
            self._seen_hf.add((em.t, em.x))
            if self.rng.random() >= df_probability(em.duration):
                continue
            sigma = df_sigma(em.duration)
            fx, fy = em.x + self.rng.gauss(0, sigma), em.y + self.rng.gauss(0, sigma)
            world.mission["war_df"] = world.mission.get("war_df", 0) + 1
            level = self.readiness.at(now)              # före pejlingen: så redo var de
            self.readiness.rise(now, "pejlad")
            self._cue_air(world, fx, fy, sigma + 0.5)
            gap = HUNT_GAP_S / (1.0 + HUNT_FASTER * level)
            if now - self.last_hunt_t >= gap and not any(not g.leaving for g in self.hunters):
                self.last_hunt_t = now
                k = max(0.4, 1.0 - HUNT_CLOSER * level)
                self._send_hunters(world, fx, fy, sigma, far=(HUNT_FAR_NM[0] * k, HUNT_FAR_NM[1] * k))
        self._air_follow(world)

    def _air_follow(self, world: World) -> None:
        from .enemy import Datum
        now = world.time
        if self.air_cue is not None and self.air is not None:
            t0, x, y, sigma = self.air_cue
            cur = self.air.current
            if cur is None and self.air.next_t > t0:
                self.air.next_t = t0
            elif cur is not None and now >= t0 and not cur.vessel.gone and cur.state != "leave":
                if cur.datum is None or cur.datum.sigma > sigma or now - cur.datum.t > 600:
                    cur.datum = Datum(x, y, 50.0, sigma, now)
                self.air_cue = None
