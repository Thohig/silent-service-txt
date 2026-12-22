"""Duellen under isen (duell) och den korta varianten (duell-kort).

Krig, 28 oktober 1962. En amerikansk atomubåt skyddar isön T-3 (en amerikansk drivstation på
en isö) i Nord-3 och har order att sänka sovjetiska ubåtar (`SubmarineAI.roe = "attack"`): hör
den oss går den närmare, öppnar torpedrören och skjuter Mk 37. Sänk den (utfallet `sank`) eller
lämna området utan att den har oss (`escaped`).

Kort variant (`duell-kort`): ubåten har redan pejlat oss och är ett par sjömil bort; vakten har
gått på smygmotor i några minuter. Vi är närmare kanten, så att det går att komma undan.

Torpeden i vattnet (`duell-torped`): som den korta, men ubåten har sin lösning klar. Luckorna öppnas
strax efter att kaptenen tagit befälet (`TORPEDO_DOORS_AFTER_S`) och en Mk 37 är i vattnet en halv minut
senare, 3–3,5 sjömil bort: undan först, sedan sänk den eller ta er ut.
"""
from __future__ import annotations

import math
import random
from typing import Any

from ..arctic import DOORS_S, FIRE_EVERY_S, DriftStation, EnemySub, SubDatum, SubmarineAI
from ..area import NORD3
from ..geo import bearing_to, distance
from ..goals import EscapeGoal
from ..ice import clearance
from ..ownship import OwnShip
from ..ship import ShipState
from ..world import World
from .common import RadioMessage, Scenario, Warmup, _compass, _crew

DUEL_ORDER = """\
STRÄNGT HEMLIGT — ENDAST FÖR BEFÄLHAVAREN
FRÅN: MARINENS HUVUDSTAB, MOSKVA
TILL: BEFÄLHAVARE, UBÅT K-114
DATUM: 28 OKTOBER 1962

1. KRIGSTILLSTÅND RÅDER MED FÖRENTA STATERNA.
2. EN AMERIKANSK ATOMUBÅT SKYDDAR ISÖN T-3
   I NORD-3, CIRKA {dist} SJÖMIL {dir} OM ER.
   DEN HAR ORDER ATT SÄNKA SOVJETISKA UBÅTAR.
3. SÄNK DEN. KAN NI INTE, LÄMNA NORD-3
   UTAN ATT DEN HAR ER.
4. KONVENTIONELLA VAPEN TILLÅTNA. T-5 FÅR
   INTE ANVÄNDAS.

SLUT
"""

ISLAND_NAME = "T-3"
DUEL_SIZE_NM = NORD3.size_nm
DUEL_CLOCK = 3 * 3600
DUEL_ICE_DRIFT_KN = 0.2
DUEL_LIMIT_S = 4 * 3600
DUEL_SHORT_SIZE_NM = 10.0
DUEL_SHORT_WARM_S = 3 * 60
DUEL_SHORT_LIMIT_S = 40 * 60
DUEL_SHORT_SUB_NM = (3.0, 4.0)        # ubåten så långt bort när vakten tar över
ESCAPE_MARGIN_NM = 1.0
US_MAX_KN = 18                        # Skate-klassen 1962: inte fortare än vår SET-53 (23 kn)
US_BASE_DB = 129.0                    # Skate-klassen: bullrigare än senare amerikanska ubåtar
TORPEDO_WARM_S = 2 * 60               # duell-torped: vakten
TORPEDO_SUB_NM = (3.0, 3.5)           # ubåten så långt bort: Mk 37 framme efter 7–8 min
TORPEDO_DOORS_AFTER_S = 8             # luckorna öppnas så här länge efter överlämnandet
TORPEDO_LIMIT_S = 20 * 60


class IceIsland(DriftStation):
    """T-3: en amerikansk forskningsstation på en isö. Generatorn hörs genom isen."""


ISLAND_NM = (4.0, 6.0)                # isön (det ubåten skyddar) så långt från oss


def _us_sub(vid: str, ux: float, uy: float, x: float, y: float, speed: float) -> EnemySub:
    return EnemySub(vid, ShipState(x=ux, y=uy, course=bearing_to(ux, uy, x, y), speed=speed,
                                   depth=150, turn_rate=1.5, accel=0.05, max_speed=US_MAX_KN,
                                   max_depth=300), base=US_BASE_DB)


def island_place(rng: random.Random, x: float, y: float, nm: tuple[float, float] = ISLAND_NM) -> tuple[float, float]:
    """Det ubåten skyddar: norr om båten på (x, y), ±50°."""
    ib = rng.uniform(-50, 50)
    ir = rng.uniform(*nm)
    return x + ir * math.sin(math.radians(ib)), y + ir * math.cos(math.radians(ib))


def guard_sub(rng: random.Random, ix: float, iy: float, x: float, y: float, vid: str = "SSN1") -> EnemySub:
    """Ubåten 1,5 nm från det den skyddar på (ix, iy), med kurs mot oss på (x, y). Delas med världens upplägg
    (`varldsupplagg.py`)."""
    ua = rng.uniform(0, 360)
    return _us_sub(vid, ix + 1.5 * math.sin(math.radians(ua)), iy + 1.5 * math.cos(math.radians(ua)), x, y, 6)


def duel_scenario(rng: random.Random, short: bool = False, torpedo: bool = False) -> Scenario:
    """Havet är området (`area.NORD3`), fyra dagar senare och i krig; här står dramat (isön, ubåten, ordern)."""
    area = NORD3
    start_clock = DUEL_CLOCK
    ice = area.ice.draw(rng, drift_kn=DUEL_ICE_DRIFT_KN)
    env = area.environment(start_clock, ice=ice)
    size = DUEL_SHORT_SIZE_NM if short else DUEL_SIZE_NM
    if short:
        x, y = size / 2 + rng.uniform(-1.0, 1.0), rng.uniform(1.5, 2.2)   # nära södra kanten
    else:
        x, y = size / 2 + rng.uniform(-1.5, 1.5), size / 2 + rng.uniform(-1.5, 1.5)
    while clearance(ice, x, y, 0.0, 150.0) < 10:
        x += 0.05
    own = OwnShip(ShipState(x=x, y=y, course=0, speed=5, depth=150, max_depth=400))

    # isön och ubåten som skyddar den
    ix, iy = island_place(rng, x, y, (5.5, 7.0) if short else ISLAND_NM)
    island = IceIsland("T3", ix, iy)
    if short:
        ur = rng.uniform(*(TORPEDO_SUB_NM if torpedo else DUEL_SHORT_SUB_NM))
        ub = rng.uniform(-40, 40)
        us = _us_sub("SSN1", x + ur * math.sin(math.radians(ub)), y + ur * math.cos(math.radians(ub)), x, y, 10)
    else:
        us = guard_sub(rng, ix, iy, x, y)
    world = World(boats=[own], contacts=[island, us], env=env, rng=random.Random(rng.random()),
                  size_nm=size, patrol_end=DUEL_LIMIT_S)
    ai = SubmarineAI(us, random.Random(rng.random()), island)
    ai.roe = "attack"
    ai.state = "patrol"
    if short:
        # den har redan pejlat oss: skuggar och går närmare
        ai.state = "trail"
        # pejlingen är färsk när kaptenen tar över: den går fort mot oss under hela vakten
        ai.datum = SubDatum(x + rng.gauss(0, 0.3), y + rng.gauss(0, 0.3), 150.0, 0.4,
                            DUEL_SHORT_WARM_S - 60)
        ai.datums = [ai.datum]
        ai.next_fire = DUEL_SHORT_WARM_S + 120           # skjuter inte under vaktens minuter
        if torpedo:
            # lösningen är klar: luckorna strax efter överlämnandet, nästa skott efter omladdningen
            ai.datum = SubDatum(x + rng.gauss(0, 0.2), y + rng.gauss(0, 0.2), 150.0, 0.3,
                                TORPEDO_WARM_S - 30)
            ai.datums = [ai.datum]
            ai.opening_shot_t = TORPEDO_WARM_S + TORPEDO_DOORS_AFTER_S
            ai.next_fire = TORPEDO_WARM_S + TORPEDO_DOORS_AFTER_S + DOORS_S + FIRE_EVERY_S
    world.ais.append(ai)
    world.goals.append(EscapeGoal(ESCAPE_MARGIN_NM, "escaped"))

    order = DUEL_ORDER.format(dist=round(distance(x, y, ix, iy)),
                              dir=_compass(bearing_to(x, y, ix, iy)))
    messages = [
        RadioMessage("FRÅN HUVUDSTABEN. KRIGSTILLSTÅND KVARSTÅR. AMERIKANSK UBÅT VID T-3 HAR "
                     "SÄNKT B-75 I NORD-2. SÄNK DEN.",
                     {"nuclear": "forbidden", "war": True}),
    ]
    windows = [] if short else [(c - start_clock) for c in (4 * 3600, 6 * 3600)]
    known = [(ISLAND_NAME, ix + rng.gauss(0, 0.5), iy + rng.gauss(0, 0.5), 1.0, 0)]
    if short:
        world.patrol_end = DUEL_SHORT_WARM_S + DUEL_SHORT_LIMIT_S
        messages = []
    env.seabed, chart = area.make_seabed(random.Random(rng.random()), size)
    return Scenario(world, _crew(), order, start_clock, chart_seabed=chart,
                    radio_windows=windows, radio_messages=messages, known_positions=known,
                    area_name=area.name, escape_margin_nm=ESCAPE_MARGIN_NM,
                    tasks=("ut",), nuclear_order="forbidden", at_war=True,
                    outcome_text={
                        "sank": "Brytljuden från den amerikanska ubåten tystnar under isen. "
                                "K-114 har vunnit duellen i Nord-3.",
                        "escaped": "K-114 har brutit kontakten och lämnat Nord-3. Den "
                                   "amerikanska ubåten lyssnar fortfarande vid T-3.",
                        "patrol_end": "Tiden är ute. K-114 är kvar i Nord-3 och den amerikanska "
                                      "ubåten lever.",
                        "quit": "Kaptenen har avbrutit uppdraget. K-114 lämnar Nord-3.",
                        "lost": "K-114 är sänkt under isen i Nord-3 med hela besättningen.",
                    })


def _duel_watch_pilot(game: Any, t: int) -> None:
    """Vakten: smygmotor, långsamt och djupt medan sonar lyssnar."""
    if t == 0:
        game.command("smygmotor, fart 4, djup 150")


def duel_short_scenario(rng: random.Random) -> Scenario:
    sc = duel_scenario(rng, short=True)
    sc.warmup = Warmup(DUEL_SHORT_WARM_S, _duel_watch_pilot)
    sc.secret_order += ("\nVAKTJOURNALEN, 03.03: AMERIKANSKA UBÅTEN HÖRS\n"
                        "NÄRA. DEN HAR TROLIGEN PEJLAT OSS. SMYGMOTOR,\n"
                        "150 METER. KAPTENEN TAR BEFÄLET.\n")
    sc.outcome_text["patrol_end"] = ("Tiden är ute. Den amerikanska ubåten har fortfarande "
                                     "kontakt med K-114 i Nord-3.")
    return sc


def duel_torpedo_scenario(rng: random.Random) -> Scenario:
    """Torpeden i vattnet: ubåten skjuter strax efter att kaptenen tagit befälet."""
    sc = duel_scenario(rng, short=True, torpedo=True)
    sc.warmup = Warmup(TORPEDO_WARM_S, _duel_watch_pilot)
    sc.world.patrol_end = TORPEDO_WARM_S + TORPEDO_LIMIT_S
    sc.secret_order += ("\nVAKTJOURNALEN, 03.02: AMERIKANSKA UBÅTEN HÖRS\n"
                        "NÄRA OCH TYSTNAR. DEN STÅR STILL OCH LYSSNAR.\n"
                        "SMYGMOTOR, 150 METER. KAPTENEN TAR BEFÄLET.\n")
    sc.outcome_text["patrol_end"] = ("Tiden är ute. K-114 lever, men den amerikanska ubåten "
                                     "har fortfarande kontakt i Nord-3.")
    return sc
