"""«Клайд» – in i Firth of Clyde (`clyde`) och den korta varianten (`clyde-in`).

20 oktober 1962, natt. In i undervattensläge förbi Pladda upp mot Cumbraeöarna, spela in en
amerikansk Polarisubåt som går ut från Holy Loch, och kom ut söder om Pladda oupptäckta före
gryningen. Navigeringen är motståndet: tidvattnet i sunden, fyrar som bara syns ibland, moln som
stänger stjärnorna, patrullbåtar och en hydrofonlinje i västra rännan, fiskebåtar och handelsfartyg.

Ingen minering: 1962 var det fred i Clyde. Largs-rännan öster om Great Cumbrae är obevakad men
under en sjömil bred och 30–45 m djup: smitvägen.
"""
from __future__ import annotations

import random
from dataclasses import replace
from typing import Any

from ..area import CLYDE
from ..clyde import POLARIS_ROUTE, TransitAI
from ..entities import Vessel
from ..environment import TidalStream
from ..geo import bearing_to, distance
from ..goals import EscapeGoal, GroundingFails, RecordGoal
from ..ownship import OwnShip
from ..seabed import CLYDE_HOLY_LOCH, CLYDE_LIGHTS
from ..ship import ShipState
from ..world import World
from .common import RadioMessage, Scenario, Warmup, _crew

CLYDE_PLACE = CLYDE.place             # mitt i firthen (havet: `area.CLYDE`)
CLYDE_START_CLOCK = CLYDE.start_clock
CLYDE_DAWN_CLOCK = 7 * 3600 + 30 * 60  # borgerlig gryning: då ska vi vara ute
CLYDE_DEPART_CLOCK = 24 * 3600 + 30 * 60   # Polarisbåten lämnar Holy Loch ungefär 00:30
CLYDE_DEPART_SPREAD_S = 30 * 60
CLYDE_ESCAPE_Y = 2.0                  # ute: söder om Pladda
CLYDE_MISS_Y = -3.0                   # Polarisbåten så långt söderut: den är borta

CLYDE_ORDER = """\
STRÄNGT HEMLIGT — ENDAST FÖR BEFÄLHAVAREN
FRÅN: MARINENS HUVUDSTAB, MOSKVA
TILL: BEFÄLHAVARE, UBÅT K-114
DATUM: 20 OKTOBER 1962

1. GÅ IN I FIRTH OF CLYDE I UNDERVATTENSLÄGE
   FÖRBI PLADDA MOT CUMBRAEÖARNA.
2. EN AMERIKANSK UBÅT AV TYP POLARIS VÄNTAS
   LÄMNA HOLY LOCH I NATT. SPELA IN DESS LJUD
   MED SONAREN: TIO MINUTER GOTT LJUD.
3. LÄMNA FIRTHEN SÖDER OM PLADDA OUPPTÄCKT
   FÖRE GRYNINGEN. FYRARNA PLADDA, HOLY ISLE,
   LITTLE CUMBRAE OCH TOWARD POINT LYSER.
4. BRITTISKA OCH AMERIKANSKA PATRULLBÅTAR
   OCH EN HYDROFONLINJE VID CUMBRAE. VAPEN
   FÅR ENDAST ANVÄNDAS I SJÄLVFÖRSVAR.

SLUT
"""

CLYDE_RADIO = [
    RadioMessage("FRÅN HUVUDSTABEN. POLARISBÅTEN HAR BUNKRAT VID DEPÅFARTYGET. AVGÅNG "
                 "TROLIG EFTER MIDNATT. INSPELNINGEN ÄR AV STÖRSTA VIKT."),
    RadioMessage("FRÅN HUVUDSTABEN. INGEN ÄNDRING. FÖRBLI OUPPTÄCKT.",
                 {"nuclear": "order_only"}),
]

OUTCOMES = {
    "clyde_done": "K-114 har lämnat Firth of Clyde med inspelningen av Polarisbåten. Bandet "
                  "går till Moskva med första tillfälle.",
    "recorded": "Inspelningen av Polarisbåten är klar. Nu återstår vägen ut förbi Pladda.",
    "record_missed": "Polarisbåten har passerat Pladda och gått ut till havs. K-114 fick ingen "
                     "användbar inspelning.",
    "grounded": "K-114 har gått på grund i Firth of Clyde. Hon måste upp, och upptäckten är "
                "ett faktum.",
    "patrol_end": "Det ljusnar över Arran. K-114 är fortfarande inne i firthen.",
    "forced": "K-114 har gått till ytan i Firth of Clyde. Besättningen lever, men uppdraget har "
              "misslyckats och Sovjetunionen har en diplomatisk kris till.",
    "sank": "Ett fartyg i Firth of Clyde är sänkt. Det är krig.",
    "peace_broken": "Ett fartyg i Firth of Clyde är sänkt. Det är krig.",
    "quit": "Kaptenen har avbrutit. K-114 lämnar firthen i förtid.",
    "lost": "K-114 är förlorad i Firth of Clyde med hela besättningen.",
}


def _sim_t(clock_s: int, start_clock: int) -> int:
    return (clock_s - start_clock) % 86400


def polaris_boat(depart_t: int, vid: str = "SSBN") -> TransitAI:
    """Polarisbåten vid depåfartyget i Holy Loch, som går ut längs farleden vid `depart_t` (simtid). Delas med världens
    upplägg (`varldsupplagg.py`)."""
    hx, hy = CLYDE_HOLY_LOCH
    ssbn = Vessel(vid, "ssbn", ShipState(x=hx + 0.1, y=hy - 0.05, course=110.0, speed=0,
                                         turn_rate=1.5, accel=0.05, max_speed=16),
                  side="enemy", has_radar=True)
    return TransitAI(ssbn, POLARIS_ROUTE, depart_t)


def clyde_scenario(rng: random.Random, short: bool = False) -> Scenario:
    """Firth of Clyde: in, spela in Polarisbåten, ut före gryningen. short: `clyde-in`.

    Havet är området (`area.CLYDE`: botten och kortet, tidvattnet, molnen, bevakningen, fisket, trafiken); här står
    dramat: Polarisbåten och när den går, vår plats, målen, ordern och sambandet. Fröets dragningar i samma ordning
    som när allt stod här (fingeravtrycket)."""
    area = CLYDE
    start_clock = CLYDE_IN_CLOCK if short else CLYDE_START_CLOCK
    seabed, chart = area.make_seabed(random.Random(rng.random()))
    depart_clock = CLYDE_DEPART_CLOCK + rng.randint(-CLYDE_DEPART_SPREAD_S, CLYDE_DEPART_SPREAD_S)
    # tidvattnet: floden sätter uppför firthen (den korta varianten flyttar stiltjen, _short)
    tide = area.tide.draw(rng)
    clouds = area.clouds.draw(random.Random(rng.random()), 12 * 3600)
    env = area.environment(start_clock, seabed=seabed, tide=tide, clouds=clouds)
    own = OwnShip(ShipState(x=16.8 + rng.uniform(-0.4, 0.4), y=2.6 + rng.uniform(-0.3, 0.3),
                            course=10.0, speed=6, depth=60, max_depth=400))
    patrol_end = _sim_t(CLYDE_DAWN_CLOCK, start_clock)
    world = World(boats=[own], env=env, rng=random.Random(rng.random()), size_nm=area.size_nm,
                  patrol_end=patrol_end)

    # Polarisbåten vid depåfartyget i Holy Loch
    hx, hy = CLYDE_HOLY_LOCH
    depart_t = _sim_t(depart_clock, start_clock)
    polaris = polaris_boat(depart_t)
    world.contacts.append(polaris.vessel)
    world.ais.append(polaris)
    world.contacts.append(Vessel("M1", "moored", ShipState(x=hx - 0.15, y=hy + 0.05, course=290.0,
                                                           speed=0), side="enemy", has_radar=False))

    # områdets bevakning (hydrofonlinjen, patrullbåtarna), fiskebåtarna och trafiken
    area.guard.populate(world, rng)
    for tr in area.trawls:
        tr.populate(world, rng, seabed)
    traffic = area.make_traffic(random.Random(rng.random()), start_clock)
    traffic.populate(world)
    world.spawners.append(traffic)

    record = RecordGoal("SSBN", None if not short else "recorded", "record_missed", CLYDE_MISS_Y)
    world.goals.append(record)
    world.goals.append(GroundingFails("grounded"))
    if not short:
        world.goals.append(EscapeGoal(0.5, "clyde_done", y_below=CLYDE_ESCAPE_Y,
                                      requires_record="SSBN"))

    known = [("Holy Loch", hx + rng.gauss(0, 0.05), hy + rng.gauss(0, 0.05), 0.1, 0)]
    sc = Scenario(world, _crew(), CLYDE_ORDER, start_clock,
                  radio_windows=[w for w in (_sim_t(23 * 3600, start_clock),
                                             _sim_t(3 * 3600, start_clock)) if w > 1800],
                  radio_messages=list(CLYDE_RADIO), known_positions=known, chart_seabed=chart,
                  tide_table=tide.table_copy(random.Random(rng.random())),
                  area_name="Firth of Clyde", light_list=CLYDE_LIGHTS,
                  escape_margin_nm=None if short else 0.5,
                  escape_y_below=None if short else CLYDE_ESCAPE_Y,
                  escape_requires_record=not short,
                  tasks=("inspelning",) if short else ("inspelning", "ut"),
                  outcome_text=OUTCOMES)
    if short:
        _short(sc, rng, polaris, tide)
    return sc


# --- kort variant: söder om Little Cumbrae, Polarisbåten på väg ------------------------------
CLYDE_IN_CLOCK = 1 * 3600 + 20 * 60
CLYDE_IN_WARM_S = 8 * 60
CLYDE_IN_LIMIT_S = 40 * 60
CLYDE_IN_SIGMA_NM = 1.0               # besticket vid överlämnandet: sedan Pladda utan fix
CLYDE_IN_SHIP_NM = (3.0, 4.0)         # Polarisbåten så långt norr om oss vid överlämnandet
CLYDE_IN_SIDE_NM = (1.9, 2.6)         # vi så långt vid sidan av dess väg


def _route_x(route, y: float) -> float:
    """Farledens x där den korsar y (vägen går söderut)."""
    for (ax, ay), (bx, by) in zip(route, route[1:]):
        if by <= y <= ay:
            return ax + (bx - ax) * (y - ay) / (by - ay)
    return route[-1][0]


def _short(sc: Scenario, rng: random.Random, polaris: TransitAI, tide: TidalStream) -> None:
    w = sc.world
    r2 = random.Random(rng.random())
    o = w.boats[0].state
    route = list(POLARIS_ROUTE)
    # vid sidan av farleden: Polarisbåten går förbi för långt bort för bandet om vi blir kvar
    y0 = 13.6 + r2.uniform(-0.4, 0.4)
    tx = _route_x(route, y0)
    o.x, o.y = tx + r2.choice((-1.0, 1.0)) * r2.uniform(*CLYDE_IN_SIDE_NM), y0
    o.depth = o.ordered_depth = 50.0
    o.speed = o.ordered_speed = 3.0
    o.course = o.ordered_course = 0.0
    # Polarisbåten redan på väg: längs farleden så långt norr om oss när vakten lämnar över
    ahead = r2.uniform(*CLYDE_IN_SHIP_NM)
    v = polaris.vessel
    # gå bakåt längs vägen från farledens punkt tvärs om oss
    pts = [(tx, y0)] + [p for p in route if p[1] > y0][::-1]
    left = ahead + polaris.speed * CLYDE_IN_WARM_S / 3600
    px, py = pts[0]
    for qx, qy in pts[1:]:
        d = distance(px, py, qx, qy)
        if d >= left:
            f = left / d
            px, py = px + (qx - px) * f, py + (qy - py) * f
            break
        left -= d
        px, py = qx, qy
    v.state.x, v.state.y = px, py
    v.state.speed = polaris.speed
    polaris.route = [p for p in route if p[1] < py - 0.1]
    polaris.depart_t = 0
    polaris.passed = polaris.slow_legs
    v.state.course = v.state.ordered_course = bearing_to(px, py, *polaris.route[0])
    # tidvattnet vänder strax: stiltje ungefär vid överlämnandet
    tide = replace(tide, phase_s=CLYDE_IN_WARM_S + r2.uniform(5, 15) * 60 - tide.period_s / 4)
    w.env.tide = tide
    sc.tide_table = tide.table_copy(random.Random(rng.random()))
    w.patrol_end = CLYDE_IN_WARM_S + CLYDE_IN_LIMIT_S
    sc.start_fix_sigma = CLYDE_IN_SIGMA_NM
    sc.radio_windows = []
    sc.radio_messages = []
    sc.warmup = Warmup(CLYDE_IN_WARM_S, _clyde_watch_pilot)
    sc.secret_order = CLYDE_ORDER + (
        "\nVAKTJOURNALEN, 01.28: SÖDER OM LITTLE CUMBRAE\n"
        "PÅ 50 METER, ÖVER SKIKTET, SMYGMOTOR. INGEN FIX\nSEDAN PLADDA.\n"
        "SONAR HAR ETT YTFARTYG I NORR, EN AXEL.\n")


def _clyde_watch_pilot(game: Any, t: int) -> None:
    """Vakten: smygmotor, sakta norrut mot farleden, så att sonar och plott får Polarisbåten."""
    if t == 0:
        game.command("smygmotor, fart 3, kurs 000")


def clyde_in_scenario(rng: random.Random) -> Scenario:
    return clyde_scenario(rng, short=True)
