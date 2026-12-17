"""Världspatrullen (karibien): ett område som värld, lokalt (M3, `docs/PLAN_VARLDEN_D3.md`).

Krig, 28 oktober 1962. K-114 patrullerar kvadraterna norr om Kuba (`area.KARIBIEN`, 60 × 60 nm) i två dygn.
Ingenting i havet är lagt ut för oss: konvojerna, styrkorna och ankarplatsens fartyg kommer efter områdets
kalender (`area.Calendar`), och staben väljer vid sambandstillfällena det vi kan nå (`campaign.WorldTheatre`).
Ordern säger bara: patrullera. När staben kallar hem oss gäller utvägen, som i krigspatrullen.
"""
from __future__ import annotations

import math
import random

from ..air import AirPatrol
from ..area import KARIBIEN, AreaDef
from ..campaign import WorldTheatre
from ..geo import distance
from ..goals import EscapeGoal
from ..helo import HeloDef, HeloPatrol
from ..ownship import OwnShip
from ..seabed import kuba_seabed
from ..ship import ShipState
from ..theatre import TheatreDef
from ..traffic import TrafficGenerator
from ..world import World
from .common import Scenario, _crew

PATROL_S = 48 * 3600                # två dygn: sedan kallar staben hem oss
LIMIT_S = PATROL_S + 12 * 3600      # tiden är ute (har vi inte gått hem)
WINDOW_FIRST_S = 60 * 60            # första sambandstillfället 07.30
WINDOW_EVERY_S = 90 * 60
ESCAPE_NM = 2.0
START_CLEAR_NM = 12.0               # inget fientligt fartyg närmare vid start
START_MARGIN_NM = 10.0              # och så långt innanför kanten

WORLD_ORDER = """\
STRÄNGT HEMLIGT — ENDAST FÖR BEFÄLHAVAREN
FRÅN: MARINENS HUVUDSTAB, MOSKVA
TILL: BEFÄLHAVARE, UBÅT K-114
DATUM: {date}

1. KRIG. AMERIKANSKA STYRKOR GÅR MOT
   KUBA FÖR LANDSTIGNING.
2. K-114 PATRULLERAR {area}
   I TVÅ DYGN. KONVOJER OCH STYRKOR GÅR
   GENOM OMRÅDET MOT KUBA.
3. UPPGIFTER SÄNDS VID SAMBANDSTILLFÄLLENA,
   FÖRSTA KL {first}, SEDAN VAR {every}:E MINUT.
4. KÄRNVAPEN FÅR INTE ANVÄNDAS.
   NEUTRAL SJÖFART FÅR INTE ANGRIPAS.
5. NÄR STABEN KALLAR HEM ER: LÄMNA
   OMRÅDET I UNDERVATTENSLÄGE.

VÄDER: OSTLIG VIND 4, 3–5.

SLUT
"""


def _clock(start: int, t: int) -> str:
    c = (start + t) % 86400
    return f"{c // 3600:02d}.{c % 3600 // 60:02d}"


def _clear_start(own: OwnShip, world: World, rng: random.Random) -> None:
    """Båten börjar inte mitt i något: inget fientligt fartyg inom `START_CLEAR_NM` (det som redan var på väg
    när området började ligger var kalendern lagt det)."""
    def nearest(x: float, y: float) -> float:
        return min((distance(x, y, v.state.x, v.state.y) for v in world.enemy_ships), default=math.inf)
    st = own.state
    m = START_MARGIN_NM
    for _ in range(50):
        if nearest(st.x, st.y) >= START_CLEAR_NM:
            return
        st.x, st.y = rng.uniform(m, world.size_nm - m), rng.uniform(m, world.size_nm - m)


def world_patrol_scenario(rng: random.Random, adef: AreaDef = KARIBIEN) -> Scenario:
    """Världspatrullen i området `adef`: kalendern och staben, utan något lagt ut för oss."""
    env = adef.environment()
    size = adef.size_nm
    ox, oy = size / 2 + rng.uniform(-6.0, 6.0), size / 2 + rng.uniform(-6.0, 6.0)
    own = OwnShip(ShipState(x=ox, y=oy, course=rng.choice((0, 90, 180, 270)), speed=5, depth=80,
                            max_depth=400))
    world = World(boats=[own], env=env, rng=random.Random(rng.random()), size_nm=size,
                  patrol_end=LIMIT_S, open_ended=True)
    windows = list(range(WINDOW_FIRST_S, LIMIT_S, WINDOW_EVERY_S))
    air = AirPatrol(adef.air, random.Random(rng.random()), area=size)
    calendar = adef.calendar(random.Random(rng.random()), LIMIT_S)
    theatre = WorldTheatre(TheatreDef(recall_after_s=PATROL_S), random.Random(rng.random()), size,
                           adef.name, adef.start_clock, windows, air, adef=adef, calendar=calendar)
    theatre.populate(world)
    _clear_start(own, world, random.Random(rng.random()))
    world.spawners.insert(0, theatre)               # före konvojerna (de läggs till efter)
    traffic = TrafficGenerator(adef.traffic, random.Random(rng.random()))
    traffic.populate(world)
    world.spawners.append(traffic)
    world.spawners.append(air)
    helos = HeloPatrol(HeloDef(first_s=(60 * 60, 120 * 60)), random.Random(rng.random()), area=size)
    world.spawners.append(helos)
    world.goals.append(EscapeGoal(ESCAPE_NM, "patrol_done", requires_flag="recalled"))
    sb_rng = random.Random(rng.random())
    env.seabed = kuba_seabed(sb_rng, (ox, oy), size)
    chart = env.seabed.chart_copy(sb_rng, err_nm=0.5)
    order = WORLD_ORDER.format(date=adef.date, area=adef.name.upper(),
                               first=_clock(adef.start_clock, windows[0]),
                               every=WINDOW_EVERY_S // 60)
    name = adef.name
    return Scenario(world, _crew(), order, adef.start_clock, radio_windows=windows,
                    chart_seabed=chart, area_name=name, tasks=("patrull",),
                    nuclear_order="forbidden", at_war=True, escape_margin_nm=ESCAPE_NM,
                    escape_task="ut", theatre=theatre,
                    outcome_text={
                        "patrol_done": f"Staben har kallat hem K-114 och ni har lämnat {name} i "
                                       "undervattensläge. Patrullen är slut.",
                        "patrol_end": f"Tiden är ute och K-114 har inte lämnat {name}. Staben "
                                      "stryker båten ur sina planer.",
                        "forced": "K-114 har tvingats till ytan av jagarna. Besättningen tas "
                                  "till fånga.",
                        "neutral_sunk": "K-114 har sänkt ett neutralt fartyg. Huvudstaben kallar "
                                        "hem befälhavaren för att stå till svars.",
                        "lost": "K-114 är förlorad norr om Kuba med hela besättningen.",
                        "quit": f"Kaptenen har avbrutit. K-114 lämnar {name}.",
                    })
