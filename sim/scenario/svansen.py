"""Svansen (svansen-kort): en amerikansk ubåt ligger i vår döda sektor akterut.

Krig, 28 oktober 1962, Norska havet om natten. Vi går på turbinen i 10 knop under språngskiktet mot
patrullområdet. En amerikansk Skate-ubåt skuggar oss `SHADOW_START_NM` akterut i döda sektorn
(`OwnShip.baffle_deg`, bara här; modellen i sim/sonar.py) och har order att sänka oss när den har sin
lösning (`SubmarineAI.shadow_until`). Vakten har gått rakt i åtta minuter: sonar vill strax lyssna
akterut (sim/stations/baffles.py). Sänk den (`sank`) eller skaka av den (`ShakeGoal`, `shaken`).
"""
from __future__ import annotations

import math
import random
from typing import Any

from ..arctic import DriftStation, EnemySub, SubDatum, SubmarineAI
from ..goals import ShakeGoal
from ..ownship import OwnShip
from ..ship import ShipState
from ..world import World
from ..area import NORSKA_SVANSEN
from .common import Scenario, Warmup, _crew

TAIL_ORDER = """\
STRÄNGT HEMLIGT — ENDAST FÖR BEFÄLHAVAREN
FRÅN: MARINENS HUVUDSTAB, MOSKVA
TILL: BEFÄLHAVARE, UBÅT K-114
DATUM: 28 OKTOBER 1962

1. KRIGSTILLSTÅND RÅDER MED FÖRENTA STATERNA.
2. FORTSÄTT TILL PATRULLOMRÅDET, KURS {course}.
3. AMERIKANSKA ATOMUBÅTAR ÄR RAPPORTERADE
   I NORSKA HAVET. DE SKUGGAR VÅRA UBÅTAR
   AKTERIFRÅN OCH SKJUTER NÄR DE HAR LÖSNING.
4. KONVENTIONELLA VAPEN TILLÅTNA. T-5 FÅR
   INTE ANVÄNDAS.

SLUT

VAKTJOURNALEN, 02.51: SVAGT METALLISKT LJUD
AKTERUT, GICK INTE ATT FÖLJA. TURBIN, 10 KNOP,
100 METER. KAPTENEN TAR BEFÄLET.
"""

NORWEGIAN_SEA_PLACE = NORSKA_SVANSEN.place
TAIL_SIZE_NM = NORSKA_SVANSEN.size_nm
TAIL_WARM_S = 8 * 60                  # vakten går rakt: sonar vill lyssna akterut strax efter
TAIL_LIMIT_S = 25 * 60
TAIL_SPEED_KN = 10
TAIL_DEPTH_M = 100.0
SHADOW_START_NM = (1.6, 1.9)
TAIL_ATTACK_MIN = (12, 16)            # minuter efter överlämnandet: den har sin lösning
SHAKE_QUIET_S = 600
US_BASE_DB = 131.0                    # Skate-klassen, i marschfart (bullrigare än i duellens smygläge)
US_MAX_KN = 18


def _tail_watch_pilot(game: Any, t: int) -> None:
    """Vakten: rakt mot patrullområdet på turbinen, under skiktet."""
    if t == 0:
        st = game.boat.state
        game.command(f"kurs {round(st.course) % 360:03d}, fart {TAIL_SPEED_KN}, "
                     f"djup {TAIL_DEPTH_M:.0f}")


def tail_sub(rng: random.Random, o: ShipState, vid: str = "SSN1") -> EnemySub:
    """Ubåten i båtens döda sektor akterut, med samma kurs och fart som båten (`o`). Delas med världens upplägg
    (`varldsupplagg.py`)."""
    r = rng.uniform(*SHADOW_START_NM)
    b = math.radians(o.course + 180.0 + rng.uniform(-6, 6))
    ux, uy = o.x + r * math.sin(b), o.y + r * math.cos(b)
    return EnemySub(vid, ShipState(x=ux, y=uy, course=o.course, speed=o.speed,
                                   depth=o.depth + rng.uniform(-10, 20), turn_rate=1.5,
                                   accel=0.05, max_speed=US_MAX_KN, max_depth=300),
                    base=US_BASE_DB)


def on_the_tail(ai: SubmarineAI, o: ShipState, now: int, until: int) -> None:
    """Ubåten har båten (`o`) sedan `now` och skuggar den till `until`, då den har sin lösning."""
    ai.state = "shadow"
    ai.datum = SubDatum(o.x, o.y, o.depth, 0.3, now)
    ai.datums = [ai.datum]
    ai.shadow_until = until
    ai.next_fire = 0


def tail_short_scenario(rng: random.Random) -> Scenario:
    """Havet är området (`area.NORSKA_SVANSEN`, mitten av Norska havet: natten, sjön, strömmen, botten och kortet); här
    står dramat: ubåten akterut, ordern och vakten."""
    area = NORSKA_SVANSEN
    start_clock = area.start_clock                    # 02:43, vakten lämnar över 02:51
    env = area.environment()
    size = TAIL_SIZE_NM
    course = rng.uniform(200.0, 250.0)
    x, y = size / 2 + rng.uniform(-2, 2), size / 2 + rng.uniform(-2, 2)
    own = OwnShip(ShipState(x=x, y=y, course=course, speed=TAIL_SPEED_KN, depth=TAIL_DEPTH_M,
                            max_depth=400))

    # ubåten rakt akterut, samma kurs och fart
    us = tail_sub(rng, own.state)
    world = World(boats=[own], contacts=[us], env=env, rng=random.Random(rng.random()),
                  size_nm=size, patrol_end=TAIL_WARM_S + TAIL_LIMIT_S)
    # dit den går om den tappar oss (ingen station i vattnet: bara en punkt att patrullera kring)
    ai = SubmarineAI(us, random.Random(rng.random()), DriftStation("PAT", x, y))
    ai.roe = "attack"
    on_the_tail(ai, own.state, 0, TAIL_WARM_S + 60 * rng.randint(*TAIL_ATTACK_MIN))
    world.ais.append(ai)
    world.goals.append(ShakeGoal("shaken", SHAKE_QUIET_S, since_t=TAIL_WARM_S))

    env.seabed, chart = area.make_seabed(random.Random(rng.random()), size)
    order = TAIL_ORDER.format(course=f"{round(course) % 360:03d}")
    sc = Scenario(world, _crew(), order, start_clock, chart_seabed=chart,
                  area_name=area.name, tasks=("patrull",), nuclear_order="forbidden",
                  at_war=True,
                  outcome_text={
                      "sank": "Brytljuden från den amerikanska ubåten tystnar akter om er. "
                              "K-114 fortsätter mot patrullområdet utan svans.",
                      "shaken": "Den amerikanska ubåten har tappat K-114. Ni fortsätter mot "
                                "patrullområdet utan svans.",
                      "patrol_end": "Tiden är ute. Den amerikanska ubåten har fortfarande "
                                    "kontakt med K-114.",
                      "quit": "Kaptenen har avbrutit uppdraget.",
                      "lost": "K-114 är sänkt i Norska havet med hela besättningen.",
                  })
    sc.warmup = Warmup(TAIL_WARM_S, _tail_watch_pilot)
    return sc
