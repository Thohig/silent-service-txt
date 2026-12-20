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
from ..goals import OwnBoatSunk, PatrolGoal
from ..helo import HeloDef, HeloPatrol
from ..ownship import BOAT_NAMES, OwnShip
from ..seabed import kuba_seabed
from ..ship import ShipState
from ..theatre import TheatreDef
from ..traffic import TrafficGenerator
from ..world import World
from .common import Scenario, _crew

PATROL_S = 48 * 3600                # två dygn: sedan kallar staben hem oss
LIMIT_S = PATROL_S + 12 * 3600      # tiden är ute (har vi inte gått hem)
SEA_S = 7 * 24 * 3600               # flera båtar (världens områden, M5.4): havets egen tid. Patrullen (48 h, gränsen
                                    # 60 h) räknas från båtens inträde, högst hit; sedan slutar havet och börjar om
WINDOW_FIRST_S = 60 * 60            # första sambandstillfället 07.30
WINDOW_EVERY_S = 90 * 60
REPORT_EVERY = 4                    # var fjärde är en sambandstid med lägesrapport (var 6:e timme, 3.10)
ESCAPE_NM = 2.0
AT_WAR = True                       # ordern säger krig; samma värde till scenariot och skådeplatsen (jaktubåten)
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
   LÄGESRAPPORT (KORT RAPPORT) KL
   {reports},
   ELLER VID ETT TILLFÄLLE FÖRE.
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


def _clear_start(own: OwnShip, world: World, rng: random.Random, others: list[OwnShip] = ()) -> None:
    """Båten börjar inte mitt i något: inget fientligt fartyg inom `START_CLEAR_NM` (det som redan var på väg
    när området började ligger var kalendern lagt det), och helst `BOAT_APART_NM` från de andra båtarna. Jaktubåten
    (3.12) räknas inte: den tysta ubåten i närheten är inget båten börjar mitt i, och starten är densamma som utan den."""
    def ok(x: float, y: float, strict: bool) -> bool:
        enemy = min((distance(x, y, v.state.x, v.state.y) for v in world.enemy_ships if v.kind != "submarine"),
                    default=math.inf)
        boat = min((distance(x, y, b.state.x, b.state.y) for b in others), default=math.inf)
        return enemy >= START_CLEAR_NM and (not strict or boat >= BOAT_APART_NM)
    st = own.state
    m = START_MARGIN_NM
    for i in range(100):
        if ok(st.x, st.y, i < 60):
            return
        st.x, st.y = rng.uniform(m, world.size_nm - m), rng.uniform(m, world.size_nm - m)


def _report_clocks(start: int, reports: tuple[int, ...]) -> str:
    """Sambandstidernas klockslag i ordern, ett dygns tider i tidsordning ("01.30, 07.30, 13.30 OCH 19.30")."""
    clocks = sorted({_clock(start, t) for t in reports})
    return ", ".join(clocks[:-1]) + " OCH " + clocks[-1] if len(clocks) > 1 else clocks[0]


NAMES = BOAT_NAMES
BOAT_APART_NM = 15.0                # flera båtar: så långt isär vid start (om det går)


def _outcomes(name: str, boat: str) -> dict[str, str]:
    return {
        "patrol_done": f"Staben har kallat hem {boat} och ni har lämnat {name} i undervattensläge. "
                       "Patrullen är slut.",
        "patrol_end": f"Tiden är ute och {boat} har inte lämnat {name}. Staben stryker båten ur sina planer.",
        "forced": f"{boat} har tvingats till ytan av jagarna. Besättningen tas till fånga.",
        "neutral_sunk": f"{boat} har sänkt ett neutralt fartyg. Huvudstaben kallar hem befälhavaren för att "
                        "stå till svars.",
        "lost": f"{boat} är förlorad norr om Kuba med hela besättningen.",
        "quit": f"Kaptenen har avbrutit. {boat} lämnar {name}.",
        "own_boat_sunk": f"{boat} har sänkt en egen ubåt. Staben har kallat hem {boat} till Poljarnyj; "
                         "befälhavaren ska stå till svars.",
    }


def world_patrol_scenario(rng: random.Random, adef: AreaDef = KARIBIEN) -> Scenario:
    """Världspatrullen i området `adef` med en båt: kalendern och staben, utan något lagt ut för oss."""
    return world_patrol_room(rng, adef, boats=1)[0]


def world_patrol_room(rng: random.Random, adef: AreaDef = KARIBIEN, boats: int = 2) -> list[Scenario]:
    """Världspatrullen med flera båtar i samma område (ett `Scenario` per båt, samma `World`; `sim/sea.py`).
    Staben ger var och en sina order (`campaign.Assignment`), och patrullen slutar för var och en för sig
    (`goals.PatrolGoal`). Inte i menyn och inte ett rum än (M5): provas i `tests/test_campaign.py`."""
    env = adef.environment()
    size = adef.size_nm
    own = []
    for k in range(boats):
        ox, oy = size / 2 + rng.uniform(-6.0, 6.0), size / 2 + rng.uniform(-6.0, 6.0)
        own.append(OwnShip(ShipState(x=ox, y=oy, course=rng.choice((0, 90, 180, 270)), speed=5, depth=80,
                                     max_depth=400), id="OWN" if k == 0 else f"OWN{k + 1}"))
    separate = boats > 1                            # varje båt slutar för sig (M5.4)
    horizon = SEA_S if separate else LIMIT_S        # havet räcker för en båt som går in sent
    world = World(boats=own, env=env, rng=random.Random(rng.random()), size_nm=size,
                  patrol_end=LIMIT_S, open_ended=True, separate=separate, sea_end=SEA_S if separate else None)
    windows = list(range(WINDOW_FIRST_S, horizon, WINDOW_EVERY_S))
    reports = tuple(windows[::REPORT_EVERY])
    air = AirPatrol(adef.air, random.Random(rng.random()), area=size)
    calendar = adef.calendar(random.Random(rng.random()), horizon)
    theatre = WorldTheatre(TheatreDef(recall_after_s=PATROL_S), random.Random(rng.random()), size,
                           adef.name, adef.start_clock, windows, air, adef=adef, calendar=calendar,
                           report_windows=reports, at_war=AT_WAR)
    theatre.populate(world)
    start_rng = random.Random(rng.random())
    for k, b in enumerate(own):
        _clear_start(b, world, start_rng, own[:k])
    world.spawners.insert(0, theatre)               # före konvojerna (de läggs till efter)
    traffic = TrafficGenerator(adef.traffic, random.Random(rng.random()))
    traffic.populate(world)
    world.spawners.append(traffic)
    world.spawners.append(air)
    helos = HeloPatrol(HeloDef(first_s=(60 * 60, 120 * 60)), random.Random(rng.random()), area=size)
    world.spawners.append(helos)
    world.goals.append(PatrolGoal(ESCAPE_NM))
    if separate:
        world.goals.append(OwnBoatSunk())          # skytten som sänkt en annan spelares båt kallas hem (7.0)
    sb_rng = random.Random(rng.random())
    env.seabed = kuba_seabed(sb_rng, (own[0].state.x, own[0].state.y), size)
    chart = env.seabed.chart_copy(sb_rng, err_nm=0.5)
    order = WORLD_ORDER.format(date=adef.date, area=adef.name.upper(),
                               first=_clock(adef.start_clock, windows[0]),
                               every=WINDOW_EVERY_S // 60, reports=_report_clocks(adef.start_clock, reports))
    name = adef.name
    return [Scenario(world, _crew(), order.replace("K-114", NAMES[k]), adef.start_clock,
                     radio_windows=windows, report_windows=reports, chart_seabed=chart, area_name=name, boat_name=NAMES[k],
                     tasks=("patrull",), nuclear_order="forbidden", at_war=AT_WAR,
                     escape_margin_nm=ESCAPE_NM, escape_task="ut", theatre=theatre,
                     outcome_text=_outcomes(name, NAMES[k]))
            for k in range(boats)]


def renewed_boat(scenario: Scenario, rng: random.Random, n: int) -> tuple[OwnShip, Scenario]:
    """En ny båt på plats n i ett område där den förra är slut (`Sea.renew`, M5.4): samma namn och order, en ny
    besättning, ett eget id (det gamla utfallet står kvar under det gamla), och en start mitt i området som de andra,
    inte mitt i något."""
    import dataclasses
    world = scenario.world
    size = world.size_nm
    base = "OWN" if n == 0 else f"OWN{n + 1}"
    taken = {b.id for b in world.all_boats} | set(world.boat_outcomes)
    k = 2
    while f"{base}-{k}" in taken:
        k += 1
    boat = OwnShip(ShipState(x=size / 2 + rng.uniform(-6.0, 6.0), y=size / 2 + rng.uniform(-6.0, 6.0),
                             course=rng.choice((0, 90, 180, 270)), speed=5, depth=80, max_depth=400), id=f"{base}-{k}")
    _clear_start(boat, world, rng, list(world.all_boats))
    return boat, dataclasses.replace(scenario, crew=_crew())
