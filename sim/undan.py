"""Patrullbåten som står i vägen för ett inträde (UT8): sista utvägen när ingen plats är fri från fienden (`entry.place`, `firm`).

Skild från `entry.py`, som kunskapslagret når: här läses sanningen (vad varje spelares båt kan se och höra).
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from . import acoustics
from .entry import enemy_nm, place
from .geo import distance
from .medbatar import players
from .ownship import PERISCOPE_DEPTH

if TYPE_CHECKING:
    from .campaign import WorldTheatre
    from .entities import Vessel
    from .world import World

SIGHT_NM = 6.0                      # en patrullbåt som tas hem är längre bort än så från varje spelare (och än sikten) …
UNHEARD_DB = -3.0                   # … och hörs inte ombord: så långt under bruset, också pingarna …
ESM_NM = 30.0                       # … och ingen radarvarnare tar dess radar (räckvidden i `stations/officer.py`)


def unnoticed(world: World, v: Vessel, ping_db: float | None) -> bool:
    """Märker ingen spelare om fartyget försvinner nu? Ingen båt har det inom synhåll (också om masterna är nere just nu), och ingen kan
    höra det, eller dess pingar (`ping_db`, None: det lyssnar bara), eller har dess radar på radarvarnaren."""
    s, sight = v.state, max(SIGHT_NM, world.env.visibility_nm(world.time))
    for b in players(world):
        if distance(b.state.x, b.state.y, s.x, s.y) <= sight and world.in_sight(s.x, s.y, boat=b):
            return False
        if v.has_radar and b.state.depth <= PERISCOPE_DEPTH + 1 and distance(b.state.x, b.state.y, s.x, s.y) <= ESM_NM:
            return False
        if world.raw_signal_excess(v, boat=b) > UNHEARD_DB:
            return False
        if ping_db is not None and ping_db - world.tl_to_own(s.x, s.y, 5.0, boat=b) \
                - acoustics.power_sum(world.background_at_own(boat=b), b.self_noise()) > UNHEARD_DB:
            return False
    return True


def make_way(theatre: WorldTheatre, world: World, got: tuple[float, float, float], rest: tuple) -> tuple[float, float, float]:
    """Sista utvägen i ett hav där avståndet alltid ska hålla (`FIRM`): når ingen plats dit tas patrullbåtarna i vägen hem i hamn, som
    när beredskapen sjunker, och beredskapen skickar en ny från basen. Bara de som inte söker eller har någon och inte är med i
    ett uppdrag, och bara när ingen spelare kan märka det (`unnoticed`); annars står platsen kvar."""
    clear = rest[4]
    if enemy_nm(world, *got[:2]) >= clear:
        return got
    tasks = (*theatre.tasks, *(a.task for a in theatre.assignments.values() if a.task is not None))
    wanted = {i for t in tasks if t.result is None for i in theatre._ship_ids(t)}
    idle = [g for g in theatre.patrols if wanted.isdisjoint(v.id for v in g.vessels) and all(ai.datum is None and not ai.aware() and unnoticed(
        world, ai.vessel, None if ai.quiet_patrol else ai.PING_LEVEL) for ai in g.ais)]
    skip = frozenset(v.id for g in idle for v in g.vessels)
    if not skip:
        return got
    new = place(world, *got, *rest, firm=True, skip=skip)
    if enemy_nm(world, *new[:2], skip) < clear:
        return got
    for g in idle:
        if any(distance(*new[:2], v.state.x, v.state.y) < clear for v in g.vessels):
            theatre.patrols.remove(g)
            theatre._remove(world, g.vessels, g.ais, [])
    return new
