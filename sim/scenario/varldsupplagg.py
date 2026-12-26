"""Scenariernas upplägg i världen runt en båt (M9, 9.1, `docs/historik/PLAN_VARLDEN_D3.md`): sanning.

Ett scenario är ett hav och ett drama. Havet är ett område sedan M7; här läggs dramat, scenariots styrkor, ut i den
levande världen runt en båt, med scenariernas egna byggare (`konvoj.convoy_force`, `kuba.quarantine_destroyer`,
`jagad.hunting_pair`, `sundet.anchored_ships`, `clyde.polaris_boat`, `arktis.sub_bound_for`, `duell.guard_sub`,
`svansen.tail_sub`, och krigspatrullens `Theatre._sail`). Scenarierna själva är oförändrade.

- **Världens tid och väder.** Upplägget börjar nu, i det väder och ljus som råder. Det som behöver något av världen
  (krig, natt, en båt i fart) läggs bara ut när det stämmer (`refusal` säger annars vad som saknas).
- **Runt båten.** Geometrin är scenariots kring båtens sanna läge. Punktstyrkorna vrids kring båten tills de får plats, och
  konvojerna går åt det håll områdets egna rutter går. Inget dyker upp inom hörhåll (`NEAR_NM`; svansen ligger i den döda
  sektorn, som scenariots), nära en annan spelares båt eller ovanpå ett annat fartyg. Ryms det inte läggs inget ut.
- **Resten av världen är orörd.** Kalendern, beredskapen, trafiken och de andra båtarnas order flyttas inte, och
  slumpen kommer ur en egen ström (som `campaign.WorldTheatre.entry_place`). Undantaget är Polarisbåten: det går bara en i
  taget, så kalenderns nästa avgång blir uppläggets när den annars hade gått medan uppläggets båt är på väg.
- **Sedan är det världens.** Upplägget är en rörelse som de andra (`Theatre.tasks`, `Task.setup`), reserverad för båten
  (`Task.boat`): staben ger den aldrig till någon annan så länge båten är till sjöss. Konvojen går ut ur området,
  jagarna går hem (`WorldTheatre.guests`) och ubåtarna går ut (`subpatrol.SubFleet`) efter världens regler; det som
  lämnat havet tas bort när ingen båt är nära. Sänkt är sänkt.

Vem som får vad och när är stabens sak (9.2, `sim/uppdrag.py`); orderna som inte finns än (jagarna, ubåtarna) hör till
9.3–9.6. Prova med lägesbyggaren (`kalibrering/lage.py`, `-a "upplägg konvoj B1"`).
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Callable, Iterable

from ..enemy import RingSearch, DestroyerAI
from ..entities import Vessel
from ..entry import neighbours
from ..geo import bearing_to, distance, norm360
from ..medbatar import players
from ..subpatrol import SSN_DEPTH_M, PatrolSSN
from ..theatre import HUNT_BOX_NM, HUNT_LEASH_NM, HunterGroup, Task
from .arktis import ARCTIC_SUB_NM, sub_bound_for
from .clyde import polaris_boat
from .duell import ISLAND_NM, guard_sub, island_place
from .jagad import hunting_ais, hunting_pair
from .konvoj import convoy_force, convoy_track
from .kuba import quarantine_destroyer
from .sundet import anchored_ships, harbor_patrol
from .svansen import TAIL_ATTACK_MIN, on_the_tail, tail_sub

if TYPE_CHECKING:
    from ..campaign import WorldTheatre
    from ..ownship import OwnShip
    from ..world import World

TRIES = 60                          # så många platser prövas
TURN_DEG = 30.0                     # punktstyrkorna vrids kring båten i sådana steg
NEAR_NM = 8.0                       # inget fartyg på ytan dyker upp närmare båten än så (vi hör en jagare på 5–6 nm)
SUB_NEAR_NM = 4.0                   # ingen ubåt närmare (som `entry.RETURN_CLEAR_NM`), utom svansen
CROWD_NM = 1.5                      # inte ovanpå ett annat fartyg
SHIP_DEPTH_M = 15.0                 # djupt nog för ett fartyg …
SUB_KEEL_M = 30.0                   # … och så mycket vatten under ubåten
TRACK_AHEAD_NM = 6.0                # konvojen: vattnet prövas så här långt förbi båten
# konvojen närmare än i `konvoj` (16–20 nm) men längre bort än hörhåll: som `konvoj-kort` till `konvoj`
CONVOY_RUN_IN_NM = (13.0, 20.0)
ROUTE_SPREAD_DEG = 20.0             # åt samma håll som områdets rutt, ± så mycket (`konvoj`: 190–230°)
GUEST_S = 3 * 3600                  # jagarna stannar så här länge (som krigsskådeplatsens jaktgrupper) och går sedan hem
HUNT_FIRST_NM = (9.0, 11.0)         # jagade: paret kommer utifrån, inte 2–3 nm bort mitt i jakten som i scenariot …
HUNT_SECOND_NM = (12.0, 14.0)
HUNT_SIGMA_NM = 1.0                 # … med en grov pejling på båten
HUNT_KN = 20.0
ANCHOR_NM = (9.0, 13.0)             # ankarplatsen så här långt från båten, på det grundaste av det som prövats
ANCHOR_STAY_S = 6 * 3600
SUB_STAY_S = 6 * 3600               # ubåtarna i sin ruta, sedan ut ur området
SUB_BOX_NM = 4.0                    # rutans halva sida
TAIL_MIN_KN = 3.5                   # svansen kräver en båt i fart: annars ligger ingen i dess döda sektor (vid sambandstiden går den ofta 4)
NIGHT_STEP_S = 15 * 60
POLARIS_WAIT_S = (5 * 60, 20 * 60)  # Polarisbåten går ut så långt efter att den lagts ut
POLARIS_AFTER_S = 30 * 60           # natten ska räcka tills den passerat båten, och så länge till
POLARIS_CLEAR_S = 30 * 60           # så länge efter att den är ute ur området kan nästa Polarisbåt gå
MOORED_DEPTH_M = 12.0               # ankarplatsens fartyg och patrullbåten (`sundet.anchored_ships`)
SUB_DEPTH_MARGIN_M = 20.0           # svansen följer båten i djup, men håller sig så här långt över sitt största djup


@dataclass(frozen=True)
class Setup:
    """Ett scenarios upplägg i världen: nyckeln, scenariot, områdena det hör hemma i och vad det kräver av världen."""
    key: str
    scenario: str
    kind: str                       # rörelsens slag (`Task.kind`): "anfall", "spaning" och "foto" kan staben ge som uppgift
    areas: tuple[str, ...]
    build: Callable[[Ground], Task | None]
    war: bool = False
    night: bool = False
    moving: bool = False
    captains: int = 1               # så många båtar med egna kaptener i havet (9.2): 2 för ett uppdrag åt två


@dataclass
class Ground:
    """Platsen för ett upplägg medan det byggs: världen, båten och uppläggets egen slump."""
    theatre: WorldTheatre
    world: World
    boat: OwnShip
    rng: random.Random
    n: int                          # rörelsens nummer (`Task.n`)

    def __post_init__(self) -> None:
        self.o = self.boat.state
        self.others = [b.state for b in neighbours(self.world, self.boat)]
        self.ships = [v.state for v in self.world.contacts if v.is_ship and not v.sunk]
        adef = self.theatre.adef
        self.clear_nm = min(adef.apart_nm, adef.start_clear_nm)     # så långt från de andra spelarnas båtar

    def deep(self, x: float, y: float, depth_m: float) -> bool:
        sb = self.world.env.seabed
        return sb is None or float(sb.depth_at(x, y)) >= depth_m

    def free(self, x: float, y: float, near_nm: float, depth_m: float, margin_nm: float = 0.0) -> bool:
        """Kan en enhet börja på (x, y)? I området (eller `margin_nm` utanför), i djupt nog vatten, minst `near_nm` från
        båten, långt från de andra båtarna och inte ovanpå ett annat fartyg."""
        return (self.theatre._inside(x, y, margin_nm)
                and distance(x, y, self.o.x, self.o.y) >= near_nm
                and all(distance(x, y, s.x, s.y) >= self.clear_nm for s in self.others)
                and all(distance(x, y, s.x, s.y) >= CROWD_NM for s in self.ships)
                and self.deep(x, y, depth_m))

    def fits(self, vessels: Iterable[Vessel], depth_m: float, margin_nm: float = 0.0) -> bool:
        """Får alla ytfartygen plats där de ligger, vart och ett (`free`, minst `NEAR_NM` från båten)?"""
        return all(self.free(v.state.x, v.state.y, NEAR_NM, depth_m, margin_nm) for v in vessels)

    def turns(self) -> Iterable[float]:
        """Vridningarna kring båten: scenariots egen först, sedan de andra på måfå."""
        rest = [i * TURN_DEG for i in range(1, int(360 / TURN_DEG))]
        self.rng.shuffle(rest)
        return [0.0, *rest]

    def turned(self, v: Vessel, deg: float) -> None:
        """Vrid ett fartyg kring båten."""
        s = v.state
        r, b = distance(self.o.x, self.o.y, s.x, s.y), math.radians(bearing_to(self.o.x, self.o.y, s.x, s.y) + deg)
        s.x, s.y = self.o.x + r * math.sin(b), self.o.y + r * math.cos(b)
        s.course = s.ordered_course = norm360(s.course + deg)

    def box(self, x: float, y: float, half: float) -> tuple[float, float, float, float]:
        size = self.world.size_nm
        return max(0.0, x - half), max(0.0, y - half), min(size, x + half), min(size, y + half)

    def task(self, kind: str, targets: list[Vessel], ais: list[Any], rest: Iterable[Vessel] = ()) -> Task:
        """Lägg fartygen och deras AI i världen som en rörelse."""
        vessels = [*targets, *rest]
        self.world.contacts += vessels
        self.world.ais += ais
        return Task(self.n, kind, self.name(kind), self.world.time, targets, vessels, list(ais), [])

    def name(self, kind: str) -> str:
        from ..campaign import NAME
        return f"{NAME[kind]} {self.n}"

    def hunters(self, vessels: list[Vessel], ais: list[DestroyerAI]) -> Task:
        """Jagare på besök: världens regler för en jakt, och hem efter `GUEST_S`."""
        for ai in ais:
            self.theatre.world_rules(ai)
        self.theatre.guests.append(HunterGroup(list(vessels), list(ais), self.world.time + GUEST_S))
        return self.task("jagare", vessels, ais)

    def submarine(self, v: Vessel, box: tuple[float, float, float, float], provoked: bool = False) -> tuple[Task, PatrolSSN]:
        """Scenariots ubåt som en jaktubåt i världen (`subpatrol.PatrolSSN`): sin ruta, och ut ur området till sist.
        `provoked`: den har order att skjuta (duellen och svansen i krig)."""
        size, s = self.world.size_nm, v.state
        # ut ur området över den närmaste kanten
        edge = min(((s.x, (-6.0, s.y)), (size - s.x, (size + 6.0, s.y)), (s.y, (s.x, -6.0)), (size - s.y, (s.x, size + 6.0))),
                   key=lambda e: e[0])
        ai = PatrolSSN(v, random.Random(self.rng.random()), box, self.world.time + SUB_STAY_S, edge[1])
        ai.provoked = provoked
        ai.roe = "attack" if provoked else "observe"
        self.theatre.subs.ais.append(ai)
        return self.task("jaktubåt", [v], [ai]), ai

    def sub_id(self) -> str:
        self.theatre.subs.n += 1
        return f"SSN-{self.theatre.subs.n}"


# ------------------------------------------------------------------ uppläggen
def _route_courses(g: Ground, kind: str) -> list[float]:
    """Hållen områdets rutter går åt: de för slaget först, annars alla."""
    routes = g.theatre.adef.routes
    return [bearing_to(*r.start, *r.end) for r in ([r for r in routes if r.kind == kind] or routes)]


def _sail(g: Ground, kind: str, draw: Callable[[tuple[float, float]], tuple[float, float, float]],
          build: Callable[[float, float, float], Task]) -> Task | None:
    """En konvoj eller styrka på sin väg: `draw(kursens gränser)` och `build(x, y, baskurs)` är scenariots byggare. Varje
    fartyg fritt och i området, och vatten hela vägen förbi båten. Ryms formationen inte tas den ur världen igen."""
    from ..campaign import OUT_NM
    w, courses = g.world, _route_courses(g, kind)
    for _ in range(TRIES):
        c = g.rng.choice(courses)
        x, y, base = draw((c - ROUTE_SPREAD_DEG, c + ROUTE_SPREAD_DEG))
        base = norm360(base)
        if not g.free(x, y, CONVOY_RUN_IN_NM[0] - 1.0, SHIP_DEPTH_M, OUT_NM - 2.0):
            continue
        ux, uy = math.sin(math.radians(base)), math.cos(math.radians(base))
        run = distance(x, y, g.o.x, g.o.y) + TRACK_AHEAD_NM
        if not all(g.deep(x + k * ux, y + k * uy, SHIP_DEPTH_M) for k in range(int(run) + 1)):
            continue
        before = len(w.contacts), len(w.ais), len(w.spawners)
        task = build(x, y, base)
        if g.fits(task.vessels, SHIP_DEPTH_M, OUT_NM):
            return _sailed(g, task)
        del w.contacts[before[0]:], w.ais[before[1]:], w.spawners[before[2]:]
    return None


def _convoy(g: Ground) -> Task | None:
    w = g.world

    def build(x: float, y: float, base: float) -> Task:
        before = len(w.contacts), len(w.ais), len(w.spawners)
        convoy = convoy_force(w, g.rng, (x, y), base, prefix=f"U{g.n}K", escort_prefix=f"U{g.n}E")
        return Task(g.n, "anfall", g.name("anfall"), w.time, list(convoy.vessels), w.contacts[before[0]:],
                    w.ais[before[1]:], w.spawners[before[2]:])
    return _sail(g, "anfall", lambda course: convoy_track(g.rng, g.o.x, g.o.y, CONVOY_RUN_IN_NM, course=course), build)


def _force(g: Ground) -> Task | None:
    th = g.theatre
    return _sail(g, "spaning", lambda course: th._track(g.rng, g.o.x, g.o.y, course),
                 lambda x, y, base: th._sail(g.world, g.n, g.name("spaning"), "spaning", g.rng, x, y, base))


def _sailed(g: Ground, task: Task) -> Task:
    """Eskorten efter världens insatsregler, som kalenderns avgångar."""
    from ..campaign import OVERTAKE_KN
    for ai in task.ais:
        if isinstance(ai, DestroyerAI):
            ai.overtake_kn, ai.roe = OVERTAKE_KN, g.theatre._roe()
    return task


def _quarantine(g: Ground) -> Task | None:
    for deg in g.turns():
        dd = quarantine_destroyer(g.rng, g.o.x, g.o.y, f"U{g.n}D1")
        g.turned(dd, deg)
        if g.free(dd.state.x, dd.state.y, NEAR_NM, SHIP_DEPTH_M):
            # i scenariot är kvadraten 20 nm och jagaren patrullerar hela: här en lika stor ruta kring båten
            ai = DestroyerAI(dd, random.Random(g.rng.random()), area=g.world.size_nm, box=g.box(g.o.x, g.o.y, 10.0))
            return g.hunters([dd], [ai])
    return None


def _hunted(g: Ground) -> Task | None:
    from ..campaign import SEARCH_GROW_KN
    now, ids = g.world.time, (f"U{g.n}D1", f"U{g.n}D2")
    for deg in g.turns():
        pair = hunting_pair(g.rng, g.o.x, g.o.y, HUNT_FIRST_NM, HUNT_SECOND_NM, ids)
        for v in pair:
            g.turned(v, deg)
            v.state.speed = v.state.ordered_speed = HUNT_KN
        if all(g.free(v.state.x, v.state.y, NEAR_NM, SHIP_DEPTH_M, 3.0) for v in pair):
            break
    else:
        return None
    # en gemensam pejling på båten, grov: de vet inte var den är
    fx, fy = g.o.x + g.rng.gauss(0, HUNT_SIGMA_NM), g.o.y + g.rng.gauss(0, HUNT_SIGMA_NM)
    ais = hunting_ais(g.rng, *pair, g.world.size_nm, leash_nm=HUNT_LEASH_NM, box=g.box(fx, fy, HUNT_BOX_NM))
    task = g.hunters(list(pair), list(ais))
    for i, ai in enumerate(ais):
        ai.start_hunt(fx, fy, 50.0, HUNT_SIGMA_NM + 1.0, t=now)
        ai.search = RingSearch(fx, fy, now, HUNT_SIGMA_NM + 1.0, grow_kn=SEARCH_GROW_KN, turn=1 if i == 0 else -1)
    return task


def _anchorage(g: Ground) -> Task | None:
    sb = g.world.env.seabed
    spots = []
    for _ in range(TRIES):
        r, b = g.rng.uniform(*ANCHOR_NM), math.radians(g.rng.uniform(0.0, 360.0))
        x, y = g.o.x + r * math.sin(b), g.o.y + r * math.cos(b)
        if g.free(x, y, NEAR_NM, SHIP_DEPTH_M, -3.0):
            spots.append((float(sb.depth_at(x, y)), x, y))
    for _, ax, ay in sorted(spots):
        ships = anchored_ships(g.rng, ax, ay, sb, prefix=f"U{g.n}A")
        guard = harbor_patrol(g.rng, (ax - 2.0, ay - 2.0, ax + 2.0, ay + 1.0), g.world.size_nm, vid=f"U{g.n}G1")
        if ships and g.fits([*ships, guard.vessel], MOORED_DEPTH_M):
            break
    else:
        return None
    g.theatre.anchor_rules(guard)           # vid ankarplatsen lyssnar den, som världens andra vakter
    task = g.task("foto", ships, [guard], [guard.vessel])
    task.t_done = g.world.time + ANCHOR_STAY_S      # då lättar de
    return task


def _polaris_passes(g: Ground, ai: Any) -> int | None:
    """När Polarisbåten går förbi båtens latitud (simtid); None: båten ligger norr om eller i farledens början."""
    s = ai.vessel.state
    x, y, t = s.x, s.y, float(ai.depart_t)
    for i, (wx, wy) in enumerate(ai.route):
        t += distance(x, y, wx, wy) / (ai.slow_speed if i < ai.slow_legs else ai.speed) * 3600.0
        x, y = wx, wy
        if i >= ai.slow_legs and wy <= g.o.y:
            return int(t)
    return None


def _polaris_out(ai: Any) -> int:
    """När Polarisbåten gått hela sin väg (simtid)."""
    s = ai.vessel.state
    t, x, y = float(ai.depart_t), s.x, s.y
    for i, (wx, wy) in enumerate(ai.route):
        t += distance(x, y, wx, wy) / (ai.slow_speed if i < ai.slow_legs else ai.speed) * 3600.0
        x, y = wx, wy
    return int(t)


def _polaris(g: Ground) -> Task | None:
    now = g.world.time
    if any(v.kind == "ssbn" and not v.sunk for v in g.world.contacts):
        return None                         # kalenderns Polarisbåt är redan på väg
    ai = polaris_boat(now + g.rng.randint(*POLARIS_WAIT_S), f"U{g.n}P1")
    passes = _polaris_passes(g, ai)
    s = ai.vessel.state
    # den ligger förtöjd bland de andra fartygen i Holy Loch (`CROWD_NM` gäller inte): bara båtarna räknas
    if passes is None or distance(s.x, s.y, g.o.x, g.o.y) < NEAR_NM \
            or any(distance(s.x, s.y, b.x, b.y) < g.clear_nm for b in g.others) or not dark(g.world, now, passes + POLARIS_AFTER_S):
        return None
    # kalenderns Polarisbåtar medan den är på väg: en utgående är den här båten, tidigare; en ingående får komma först
    cal, until = g.theatre.calendar, _polaris_out(ai) + POLARIS_CLEAR_S
    kinds = {tr.name: tr.kind for tr in g.theatre.adef.transits}
    soon = [e for e in cal.events[cal.next_i:] if e.kind == "transit" and e.t <= until and kinds[e.where] == "ssbn"]
    if any(e.where != "ut" for e in soon):
        return None
    cal.events = [e for e in cal.events if not any(e is x for x in soon)]
    g.theatre._transit_of[g.n] = "ut"
    return g.task("ssbn", [ai.vessel], [ai])


def _ice_sub(g: Ground) -> Task | None:
    camp = next((c for c in g.world.contacts if c.kind == "station" and c.id.startswith("NORD7")), None)
    if camp is None:
        return None
    sx, sy = camp.state.x, camp.state.y
    vid = f"SSN-{g.theatre.subs.n + 1}"
    for i in range(TRIES):
        us = sub_bound_for(g.rng, sx, sy, ARCTIC_SUB_NM, vid)
        # scenariots håll är öster; ryms det inte där vrids det kring stationen, inte båten
        b = math.radians(bearing_to(sx, sy, us.state.x, us.state.y) + (i // 5) * TURN_DEG)
        us.state.x, us.state.y = sx + ARCTIC_SUB_NM * math.sin(b), sy + ARCTIC_SUB_NM * math.cos(b)
        us.state.course = us.state.ordered_course = bearing_to(us.state.x, us.state.y, sx, sy)
        if g.free(us.state.x, us.state.y, SUB_NEAR_NM, us.state.depth + SUB_KEEL_M, 1.0):
            g.sub_id()
            return g.submarine(us, g.box(sx, sy, SUB_BOX_NM / 2))[0]
    return None


def _duel(g: Ground, provoked: bool = True) -> Task | None:
    camp = next((c for c in g.world.contacts if c.kind == "station" and c.id.startswith("T3")
                 and distance(c.state.x, c.state.y, g.o.x, g.o.y) <= 2 * ISLAND_NM[1]), None)
    vid = f"SSN-{g.theatre.subs.n + 1}"
    for i in range(TRIES):
        if camp is not None:
            ix, iy = camp.state.x, camp.state.y         # isön T-3 finns redan i havet
        else:                                           # annars skyddar den en punkt, som svansens ubåt
            ix, iy = island_place(g.rng, g.o.x, g.o.y)
        us = guard_sub(g.rng, ix, iy, g.o.x, g.o.y, vid)
        if camp is None:
            g.turned(us, (i // 5) * TURN_DEG)
            b = math.radians(bearing_to(g.o.x, g.o.y, ix, iy) + (i // 5) * TURN_DEG)
            r = distance(g.o.x, g.o.y, ix, iy)
            ix, iy = g.o.x + r * math.sin(b), g.o.y + r * math.cos(b)
        if g.free(us.state.x, us.state.y, SUB_NEAR_NM, SSN_DEPTH_M + SUB_KEEL_M):
            g.sub_id()
            return g.submarine(us, g.box(ix, iy, SUB_BOX_NM), provoked=provoked)[0]
    return None


def _sub_guard(g: Ground) -> Task | None:
    """Duellens ubåt utan order att skjuta (9.6: fred och kris)."""
    return _duel(g, provoked=False)


def _tail(g: Ground) -> Task | None:
    vid = f"SSN-{g.theatre.subs.n + 1}"
    for _ in range(TRIES):
        us = tail_sub(g.rng, g.o, vid)
        s = us.state
        # båten kan gå grunt eller på periskopdjup, och djupare än ubåten klarar
        s.depth = s.ordered_depth = min(max(s.depth, 50.0), s.max_depth - SUB_DEPTH_MARGIN_M)
        s.speed = s.ordered_speed = min(s.speed, s.max_speed)
        if g.free(s.x, s.y, 0.0, s.depth + SUB_KEEL_M):
            g.sub_id()
            task, ai = g.submarine(us, g.box(g.o.x, g.o.y, SUB_BOX_NM), provoked=g.theatre.at_war)
            now = g.world.time
            on_the_tail(ai, g.o, now, now + 60 * g.rng.randint(*TAIL_ATTACK_MIN))
            return task
    return None


SETUPS: dict[str, Setup] = {s.key: s for s in (
    Setup("konvoj", "konvoj", "anfall", ("karibien", "norska"), _convoy, war=True),
    Setup("styrkan", "krig", "spaning", ("karibien", "norska"), _force),
    Setup("karantän", "kuba", "jagare", ("karibien",), _quarantine),
    Setup("jagade", "jagad", "jagare", ("karibien",), _hunted),
    Setup("ankarplatsen", "sundet", "foto", ("karibien",), _anchorage),
    Setup("polaris", "clyde", "ssbn", ("clyde",), _polaris, night=True),
    Setup("packisen", "arktis", "jaktubåt", ("nord3",), _ice_sub),
    Setup("duellen", "duell", "jaktubåt", ("norska", "nord3"), _duel, war=True),
    Setup("jakten", "duell", "jaktubåt", ("norska",), _sub_guard),
    Setup("svansen", "svansen", "jaktubåt", ("norska",), _tail, moving=True),
)}


# ------------------------------------------------------------------ vägen in
def dark(world: World, t0: int, t1: int) -> bool:
    """Är det natt i området hela tiden från `t0` till `t1` (solen under horisonten med marginal: varken dag eller
    borgerlig skymning)? Ur almanackan, så att framtiden går att fråga om."""
    return all(world.env.light(t).phase not in ("dag", "skymning")
               for t in [*range(t0, t1, NIGHT_STEP_S), t1])


def refusal(theatre: WorldTheatre, world: World, boat: OwnShip, key: str) -> str | None:
    """Varför upplägget inte kan läggas ut runt båten nu: "båten" (inte i havet, eller slut), "pågår" (båten har ett
    redan), "område", "krig", "natt",
    "fart" eller "kaptener" (för få båtar i havet). None: det går, om det ryms."""
    s = SETUPS[key]
    if theatre.adef is None or theatre.adef.key not in s.areas:
        return "område"
    if not any(b is boat for b in world.boats) or boat.sunk or world.boat_outcome(boat.id) is not None:
        return "båten"
    if any(t.boat == boat.id and t.setup and t.result is None for t in theatre.tasks):
        return "pågår"
    if s.war and not theatre.at_war:
        return "krig"
    if s.night and not dark(world, world.time, world.time):
        return "natt"
    if s.moving and boat.state.speed < TAIL_MIN_KN:
        return "fart"
    if sum(1 for b in players(world) if not b.sunk and world.boat_outcome(b.id) is None) < s.captains:
        return "kaptener"
    return None


def possible(theatre: WorldTheatre, world: World, boat: OwnShip) -> list[str]:
    """Uppläggen som kan läggas ut runt båten nu (om de ryms)."""
    return [k for k in SETUPS if refusal(theatre, world, boat, k) is None]


def lay_out(theatre: WorldTheatre, world: World, boat: OwnShip, key: str) -> Task | None:
    """Lägg ut scenariots styrkor runt båten nu, reserverade för den. None: det går inte (`refusal`) eller ryms inte, och
    då är världen oförändrad."""
    if refusal(theatre, world, boat, key) is not None:
        return None
    n = len(theatre.tasks) + 1
    rng = random.Random(f"upplägg:{key}:{boat.id}:{world.time}:{n}:{boat.state.x:.4f}:{boat.state.y:.4f}")
    task = SETUPS[key].build(Ground(theatre, world, boat, rng, n))
    if task is None:
        return None
    task.setup, task.boat = key, boat.id
    theatre.tasks.append(task)
    world.mission.setdefault("setups", []).append({"key": key, "boat": boat.id, "t": world.time, "n": n})
    return task
