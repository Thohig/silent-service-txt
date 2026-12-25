"""Övningsduellen (rummet `duell-ovning`): två sovjetiska atomubåtar mot varandra i Barents hav.

Två spelare, var sin båt (K-114 och K-119), i samma värld (`sim/sea.py`). Ingen fiende, ingen trafik:
bara den andra båten, som för besättningen är en okänd ubåt som alla andra. Båda har övningstorpeder
(ingen stridsspets, går under målet). En torped under den andra båtens skrov är en träff, och första
träffen avgör (`DuelGoal`); utan träff när övningstiden är ute slutar det oavgjort. Båda vet ungefär var
den andra börjar (stabens övningsplan) och inget mer.

Byggs med `build_room("duell-ovning", rng)`, som ger ett `Scenario` per båt (samma `World`).
"""
from __future__ import annotations

import math
import random

from ..environment import Environment
from ..goals import DuelGoal
from ..ownship import OwnShip
from ..ship import ShipState
from ..weather import Showers
from ..world import World
from .common import KOLA_PLACE, Scenario, _compass, _crew, _place

DUEL_DRILL_ORDER = """\
ORDER — ENDAST FÖR BEFÄLHAVAREN
FRÅN: STABEN, NORRA FLOTTAN, SEVEROMORSK
TILL: BEFÄLHAVARE, UBÅT {name}
DATUM: 12 OKTOBER 1962

1. ÖVNINGSDUELL MOT UBÅT {other} I
   ÖVNINGSOMRÅDE {area}, BARENTS HAV.
2. {other} BÖRJAR CIRKA {dist} SJÖMIL {dir}
   OM ER. DEN SÖKER ER PÅ SAMMA SÄTT.
3. FINN DEN OCH SKJUT EN ÖVNINGSTORPED SOM
   GÅR UNDER DESS SKROV, INNAN DEN GÖR DET
   MOT ER. ÖVNINGSLEDNINGEN RÄKNAR.
4. INGA SKARPA VAPEN. TUB 1 OCH 2 LADDADE
   MED ÖVNINGSTORPEDER, TVÅ I RESERV.
5. ÖVNINGEN SLUTAR KL {end}.

SLUT
"""

NAMES = ("K-114", "K-119")
AREA = "SEVER-4"
DRILL_CLOCK = 9 * 3600
DRILL_SIZE_NM = 16.0
DRILL_LIMIT_S = 50 * 60
DRILL_APART_NM = (3.0, 4.5)        # båtarna så långt isär vid start (5 kn hörs ~1,3 nm, kavitation ~6)
DRILL_DEPTH_M = 80.0
DRILL_SIGMA_NM = 1.5               # övningsplanens startplats för den andra båten …
OTHER_OFF_NM = 1.0                 # … som stämmer med ordern: så här nära avståndet där, och i samma väderstreck
DRILL_ARMAMENT = {"tubes": {1: "övning", 2: "övning"}, "inventory": {"övning": 2}}


def _staff_place(rng: random.Random, me: tuple[float, float], other: tuple[float, float]) -> tuple[float, float]:
    """Stabens startplats för den andra båten: det sanna läget med övningsplanens fel, draget om tills det stämmer med ordern
    (avståndet och väderstrecket). Förut kunde platsen hamna nästan på oss, och navigatören föreslog kurs mot vårt eget läge."""
    def way(x: float, y: float) -> tuple[float, str]:
        dx, dy = x - me[0], y - me[1]
        return math.hypot(dx, dy), _compass(math.degrees(math.atan2(dx, dy)))
    dist, wind = way(*other)
    while True:
        x, y = other[0] + rng.gauss(0, DRILL_SIGMA_NM), other[1] + rng.gauss(0, DRILL_SIGMA_NM)
        d, w = way(x, y)
        if w == wind and abs(d - round(dist)) <= OTHER_OFF_NM:
            return x, y


def duel_drill_room(rng: random.Random) -> list[Scenario]:
    """Övningsduellen: ett scenario per båt, samma värld."""
    env = Environment(showers=Showers(rain_per_h=0.1, fog_per_h=0.05), clock_start=DRILL_CLOCK,
                      sea_state=3, background_noise=63.0, bottom_depth=280.0, current_set=60.0, current_kn=0.2,
                      **_place((71.5, 36.0), 3.0))
    size = DRILL_SIZE_NM
    c = size / 2
    a = rng.uniform(0, 360)
    half = rng.uniform(*DRILL_APART_NM) / 2
    pts = [(c + half * math.sin(math.radians(a + k * 180)), c + half * math.cos(math.radians(a + k * 180)))
           for k in (0, 1)]
    boats = []
    for k, (x, y) in enumerate(pts):
        ox, oy = pts[1 - k]
        course = (math.degrees(math.atan2(ox - x, oy - y)) + rng.uniform(-60, 60)) % 360
        boats.append(OwnShip(ShipState(x=x, y=y, course=course, speed=5, depth=DRILL_DEPTH_M,
                                       max_depth=400), id="OWN" if k == 0 else f"OWN{k + 1}"))
    world = World(boats=boats, env=env, rng=random.Random(rng.random()), size_nm=size,
                  patrol_end=DRILL_LIMIT_S)
    world.goals.append(DuelGoal())
    end = DRILL_CLOCK + DRILL_LIMIT_S
    scenarios = []
    for k in (0, 1):
        name, other = NAMES[k], NAMES[1 - k]
        (x, y), (ox, oy) = pts[k], pts[1 - k]
        r2 = random.Random(rng.random())
        kx, ky = _staff_place(r2, (x, y), (ox, oy))
        order = DUEL_DRILL_ORDER.format(
            name=name, other=other, area=AREA, dist=round(math.hypot(ox - x, oy - y)),
            dir=_compass(math.degrees(math.atan2(ox - x, oy - y))),
            end=f"{end // 3600:02d}.{end % 3600 // 60:02d}")
        scenarios.append(Scenario(
            world, _crew(), order, DRILL_CLOCK,
            known_positions=[(f"{other} vid start", kx, ky, DRILL_SIGMA_NM, 0, None, True)],
            area_name=f"övningsområde {AREA}", boat_name=name, armament=DRILL_ARMAMENT, drill=True, nuclear_order="forbidden",
            outcome_text={
                "duel_won": f"Övningsledningen: {name}s övningstorped gick under {other}. "
                            f"{name} har vunnit övningsduellen.",
                "duel_lost": f"Övningsledningen: {other}s övningstorped gick under {name}. "
                             f"{other} har vunnit övningsduellen.",
                "patrol_end": f"Övningstiden är ute. Ingen av båtarna fick en träff; duellen är oavgjord.",
                "lost": f"{name} är förlorad i Barents hav med hela besättningen.",
                "lost_other": f"{other} är förlorad i Barents hav. Övningen avbryts.",
                "quit": f"Kaptenen på {name} har avbrutit övningen.",
                "quit_other": f"Kaptenen på {other} har avbrutit övningen.",
            }))
    return scenarios
