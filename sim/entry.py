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

from .geo import distance

if TYPE_CHECKING:
    from .area import AreaDef
    from .overfart import Leg
    from .ownship import OwnShip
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
          avoid: list[float] | None = None) -> tuple[float, float, float]:
    """(x, y, kurs) där båten går in: där den står om det går bra, annars en slumpad inträdesplats (utan sådana var som
    helst i området) med `clear_nm` till närmaste fientliga fartyg och `apart_nm` till närmaste båt. Går det inte, den av de
    prövade platserna som är närmast att uppfylla båda, alltid i djupt vatten om något prövat är det.
    Jaktubåten (3.12) räknas inte i `clear_nm`: den tysta ubåten i närheten är inget båten börjar mitt i. Men den är aldrig
    närmare än `RETURN_CLEAR_NM` (som när en båt kommer tillbaka ur vilan) om något prövat är längre bort, hur det än är med
    de andra kraven: annars började patrullen inom skotthåll innan sonar hört något.
    avoid: (x, y) där kaptenens förra båt slutade (SF1): minst `AVOID_NM` därifrån går före fienden och de andra båtarna, och
    når havet inte så långt blir det den plats som ligger längst bort."""
    enemies = [v.state for v in world.enemy_ships if v.kind != "submarine" and not v.sunk]
    subs = [v.state for v in world.enemy_ships if v.kind == "submarine" and not v.sunk]
    n = world.size_nm

    def score(x: float, y: float) -> float:
        if not in_water(world, x, y):
            return -2.0
        sub = min((distance(x, y, s.x, s.y) for s in subs), default=math.inf)
        if sub < RETURN_CLEAR_NM:
            return sub / RETURN_CLEAR_NM - 1.0          # sämre än varje plats fri från jaktubåten
        if avoid is not None and (off := distance(x, y, *avoid)) < AVOID_NM:
            return 0.001 * off / AVOID_NM               # sämre än varje plats långt nog bort, bättre ju längre
        enemy = min((distance(x, y, s.x, s.y) for s in enemies), default=math.inf)
        apart = min((distance(x, y, b.state.x, b.state.y) for b in others), default=math.inf)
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
    return best[1:]
