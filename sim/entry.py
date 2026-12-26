"""Var en båt går in i ett av världens områden (7.9): inträdesplatserna och valet av en ledig (`place`).

En båt börjar aldrig mitt i något: inget fientligt fartyg nära, djupt vatten runt om, och långt från de andra båtarna.
Områdena har flera inträdesplatser (`area.AreaDef.entries`, och `overfart.Leg.entries` för den som kommer från ett visst
håll), lagda så långt isär som vattnet tillåter. Valet går mellan de lediga på måfå, så att platsen inte säger mer om de
andra än att de inte är där. Det händer när båten går in (`Sea.wake`, `campaign.WorldTheatre.entry_place`), inte bara
när havet skapas: då har de andra gått någon annanstans.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .geo import bearing_to, distance

if TYPE_CHECKING:
    from .area import AreaDef
    from .overfart import Leg
    from .ownship import OwnShip
    from .ship import ShipState
    from .world import World

START_DEPTH_M = 100.0               # så djupt där båten börjar (den går på 80 m) …
START_FREE_NM = 1.0                 # … och så långt runt om
RETURN_CLEAR_NM = 4.0               # inget fientligt fartyg, ingen jaktubåt och ingen annan båt närmare när en båt kommer
                                    # tillbaka ur vilan (`sea.Sea.safe_place`); en ny båt: ingen jaktubåt närmare
MARGIN_NM = 10.0                    # områden utan inträdesplatser (Karibien): så långt innanför kanten
MARGIN_SHARED_NM = 5.0              # … och med andra båtar i havet, så att de får plats
AVOID_NM = 30.0                     # så långt från platsen där kaptenens förra båt slutade (SF1, `server/nybat.py`)
ROUNDS = 6                          # så många försök per inträdesplats, sedan runt dem
TRIES = 150
FIRM = frozenset({"clyde"})         # haven där avståndet till fienden alltid håller, också när båtarna ligger tätt (`place`, firm)
FLOOR_NM = 1.5                      # … och så långt från en annan båt också när platsen ska vara långt från den förra båtens slut
BESIDE_NM = (8.0, 15.0)             # kamraten som bjudits in går in så långt från den som bjöd in (BK1, `place_beside`)
SWEEP_NM = 0.5                      # … hittar försöken ingen bra plats prövas hela vattnet kring inträdesplatserna, så tätt


@dataclass(frozen=True)
class Entry:
    """En inträdesplats: mitten, kursen in, och hur långt från mitten båten kan börja (en ruta)."""
    x: float
    y: float
    course: float
    half_nm: float = 1.0

    def draw(self, rng: random.Random, spread: float = 0.0) -> tuple[float, float]:
        r = self.half_nm + spread
        return self.x + rng.uniform(-r, r), self.y + rng.uniform(-r, r)


# Inträdet från nordost i de stora haven (60 nm; Norska havet, och Karibien från Clyde): norra och östra
# halvan, 17 nm mellan platserna (minst 15 mellan två båtar)
NORTHEAST = tuple(Entry(x, y, 225.0) for x, y in (
    (56.0, 56.0), (39.0, 56.0), (56.0, 39.0), (39.0, 39.0), (22.0, 56.0), (56.0, 22.0), (22.0, 39.0), (39.0, 22.0),
    (56.0, 5.0)))


def in_water(world: World, x: float, y: float) -> bool:
    """Djupt nog att börja i, här och en sjömil runt om (utan botten alltid)."""
    sb = world.env.seabed
    return sb is None or all(sb.depth_at(x + r * math.sin(math.radians(b)), y + r * math.cos(math.radians(b)))
                             > START_DEPTH_M for r, b in ((0.0, 0), *((START_FREE_NM, b) for b in range(0, 360, 45))))


def entries_for(adef: AreaDef, leg: Leg | None = None) -> tuple[Entry, ...]:
    """Inträdesplatserna: överfartens egna (7.7), annars områdets (tomt: mitt i området, Karibien)."""
    return leg.entries if leg is not None and leg.entries else adef.entries


def neighbours(world: World, boat: OwnShip) -> list[OwnShip]:
    """De andra båtarna som räknas: de i havet, och de som vilar medan kaptenen är borta (de kommer tillbaka där de
    låg). En ledig båt som ingen haft och en vars patrull är slut är inte i havet."""
    had = world.mission.get("boarded_t", {})
    return [b for b in world.boats if b is not boat and not b.sunk] + \
        [b for b in world.resting if b is not boat and b.id in had and b.id not in world.boat_outcomes]


def place(world: World, x: float, y: float, course: float, others: list[OwnShip], rng: random.Random,
          entries: tuple[Entry, ...], apart_nm: float, clear_nm: float,
          avoid: list[float] | None = None, firm: bool = False,
          skip: frozenset[str] = frozenset()) -> tuple[float, float, float]:
    """(x, y, kurs) där båten går in: där den står om det går bra, annars en slumpad inträdesplats (utan sådana var som
    helst i området) med `clear_nm` till närmaste fientliga fartyg och `apart_nm` till närmaste båt. Går det inte, den av de
    prövade platserna som är närmast att uppfylla båda, alltid i djupt vatten om något prövat är det.
    Jaktubåten (3.12) räknas inte i `clear_nm`: den tysta ubåten i närheten är inget båten börjar mitt i. Men den är aldrig
    närmare än `RETURN_CLEAR_NM` (som när en båt kommer tillbaka ur vilan) om något prövat är längre bort, hur det än är med
    de andra kraven: annars började patrullen inom skotthåll innan sonar hört något.
    avoid: (x, y) där kaptenens förra båt slutade (SF1): minst `AVOID_NM` därifrån går före fienden och de andra båtarna (men se firm), och
    når havet inte så långt blir det den plats som ligger längst bort.
    firm: `clear_nm` går före avståndet till de andra båtarna (`AreaDef.clear_firm`, Clyde): en plats närmare fienden än så
    är sämre än varje plats som inte är det, de andra båtarna går före platserna där deras uppdrag pågår, och räcker
    inte försöken prövas hela vattnet kring inträdesplatserna.
    Med `avoid` går en plats så långt bort före, om ingen båt är inom `FLOOR_NM`; annars väger båtarna mer än slutplatsen.
    skip: fartygen (id) som inte räknas (`undan.make_way`)."""
    enemies = [v.state for v in world.enemy_ships if v.kind != "submarine" and not v.sunk and v.id not in skip]
    subs = [v.state for v in world.enemy_ships if v.kind == "submarine" and not v.sunk]
    n = world.size_nm

    def score(x: float, y: float) -> float:
        if not in_water(world, x, y):
            return -2.0
        sub = min((distance(x, y, s.x, s.y) for s in subs), default=math.inf)
        if sub < RETURN_CLEAR_NM:
            return sub / RETURN_CLEAR_NM - 1.0          # sämre än varje plats fri från jaktubåten
        enemy = min((distance(x, y, s.x, s.y) for s in enemies), default=math.inf)
        if firm and enemy < clear_nm:
            return 1e-6 * enemy / clear_nm
        off = distance(x, y, *avoid) if avoid is not None else math.inf
        if off < AVOID_NM and not firm:
            return 0.001 * off / AVOID_NM               # sämre än varje plats långt nog bort, bättre ju längre
        apart = min((distance(x, y, b.state.x, b.state.y) for b in others), default=math.inf)
        if firm:                                        # trångt: båtarna går före platserna där deras uppdrag pågår (`uppdrag.Busy`)
            boats = min((distance(x, y, b.state.x, b.state.y) for b in others if hasattr(b, "id")), default=math.inf)
            rest = off / AVOID_NM if avoid is not None else apart / apart_nm
            s = 0.9 * min(1.0, boats / apart_nm) + 0.1 * min(1.0, rest)
            # `avoid`: långt nog bort går först, om ingen båt ligger där. Når inget så långt (det mesta av Clyde) går båtarna före:
            # platsen längst bort är densamma för alla som förlorat en båt
            return s if avoid is None or off >= AVOID_NM and boats >= FLOOR_NM else 0.3 * s
        return min(1.0, enemy / clear_nm, apart / apart_nm)

    best = (score(x, y), x, y, course)
    order = rng.sample(entries, len(entries))
    m = MARGIN_SHARED_NM if others or avoid is not None else MARGIN_NM
    for i in range(TRIES):
        if best[0] >= 1.0:
            break
        if order:
            e = order[i % len(order)]
            x, y = e.draw(rng, 0.0 if i < ROUNDS * len(order) else apart_nm / 2)
            x, y, course = min(max(x, 1.0), n - 1.0), min(max(y, 1.0), n - 1.0), e.course
        else:
            x, y = rng.uniform(m, n - m), rng.uniform(m, n - m)
        if (s := score(x, y)) > best[0]:
            best = (s, x, y, course)
    if firm and best[0] < 1.0:
        for x, y, course in _sweep(entries, apart_nm / 2, n):
            if (s := score(x, y)) > best[0]:
                best = (s, x, y, course)
    return best[1:]


def place_beside(world: World, host: ShipState, others: list[OwnShip], rng: random.Random, entries: tuple[Entry, ...], apart_nm: float,
                 clear_nm: float, avoid: list[float] | None = None) -> tuple[float, float, float] | None:
    """(x, y, kurs) för kamraten som bjudits in (BK1): helst `BESIDE_NM` från `host`, med kursen mot den, i djupt vatten och inom kraven som
    `place` har mot fienden, jaktubåtarna, de andra båtarna (`others`, utan `host`: mot den gäller bara `BESIDE_NM`) och platsen där kamratens förra båt
    slutade. Kraven går före närheten: är vattnet runt `host` för trångt blir det den plats som är närmast avståndet. Haven där båtarna ligger
    tätare än så (Clyde, under isen) är trånga och har vatten där ingen ska börja: där bara kring inträdesplatserna. None: ingen plats
    uppfyller kraven, och då gäller `place`."""
    enemies = [v.state for v in world.enemy_ships if v.kind != "submarine" and not v.sunk]
    subs = [v.state for v in world.enemy_ships if v.kind == "submarine" and not v.sunk]
    n, (lo, hi) = world.size_nm, BESIDE_NM
    small = bool(entries) and apart_nm < lo
    if small:
        spots = [(x, y) for x, y, _ in _sweep(entries, apart_nm / 2, n)]
        rng.shuffle(spots)
    else:
        m = MARGIN_SHARED_NM
        ring = [(rng.uniform(lo, hi), rng.uniform(0.0, 2 * math.pi)) for _ in range(TRIES)]
        spots = [(host.x + r * math.sin(b), host.y + r * math.cos(b)) for r, b in ring]
        spots = [(x, y) for x, y in spots if m <= x <= n - m and m <= y <= n - m]
        spots += [(rng.uniform(m, n - m), rng.uniform(m, n - m)) for _ in range(2 * TRIES)]
    best, at = math.inf, None
    for x, y in spots:
        off = distance(x, y, host.x, host.y)
        miss = max(lo - off, off - hi, 0.0)
        if miss >= best or off < apart_nm and small:
            continue
        if min((distance(x, y, s.x, s.y) for s in enemies), default=math.inf) < clear_nm \
                or min((distance(x, y, s.x, s.y) for s in subs), default=math.inf) < RETURN_CLEAR_NM \
                or min((distance(x, y, b.state.x, b.state.y) for b in others), default=math.inf) < apart_nm \
                or avoid is not None and distance(x, y, *avoid) < AVOID_NM or not in_water(world, x, y):
            continue
        best, at = miss, (x, y, bearing_to(x, y, host.x, host.y))
        if miss == 0.0:
            break
    return at


def _sweep(entries: tuple[Entry, ...], spread: float, size_nm: float) -> list[tuple[float, float, float]]:
    """Vattnet kring inträdesplatserna i ett rutnät (`SWEEP_NM`), med kursen från den närmaste."""
    out, steps = [], range(math.ceil(1.0 / SWEEP_NM), math.floor((size_nm - 1.0) / SWEEP_NM) + 1)
    for x, y in ((i * SWEEP_NM, j * SWEEP_NM) for i in steps for j in steps):
        if any(max(abs(x - e.x), abs(y - e.y)) <= e.half_nm + spread for e in entries):
            out.append((x, y, min(entries, key=lambda e: distance(x, y, e.x, e.y)).course))
    return out


def enemy_nm(world: World, x: float, y: float, skip: frozenset[str] = frozenset()) -> float:
    """Till det närmaste fientliga fartyget (inte jaktubåtarna, som i `place`)."""
    return min((distance(x, y, v.state.x, v.state.y) for v in world.enemy_ships
                if v.kind != "submarine" and not v.sunk and v.id not in skip), default=math.inf)
