"""Hamnen och provturen (7.6): båtarna vid kajen i Poljarnyj, och ut genom Kolafjorden.

Kolafjorden (`area.KOLA`) som område: en ny båt ligger förtöjd vid kajen, starpom erbjuder en rundtur
(`stations/harbor_officer.py`), och ordern är en provtur: ut genom fjorden i ytläge, dykning utanför mynningen, en fix,
provdjup och kontakt med ett eget bevakningsfartyg (övningsledarens steg, `stations/training.py`). När den är klar är
båten klar för patrull.

Hamnen är verkstad sedan H2: spelarna börjar i ett av haven. Provturen går att köra som scenario, och hamnen med upp till åtta
båtar på en lokal server (`server.omrade.HARBOR_ENV`); där säger stabens nästa order Norska havet och vidare (överfarten, 7.7,
`sim/overfart.py`). Båtarna ligger i samma fjord (`varld.world_patrol_room`), eller en ensam (scenariot `provtur`).

Fred: inga fiender, ingen stab som ger uppgifter (`campaign.WorldTheatre`) och bara övningstorpeder ombord.
"""
from __future__ import annotations

import random

from ..area import KOLA
from ..exercise import make_exercise_ship
from ..geo import bearing_to
from ..goals import OwnBoatSunk, TrialGoal
from ..ownship import BOAT_NAMES, OwnShip
from ..ship import ShipState
from ..world import World
from .common import Scenario, _crew
from .ovning import TRAINING_AREA, TRAINING_AREA_OUT_NM, TRAINING_AREA_SIDE_NM, TRAINING_SHIP_R_NM, TRAINING_START_Y

TRIAL_STEPS = ("dyk", "fix", "framme", "provdjup", "lyssna")
TRIAL_ARMAMENT = {"tubes": {1: "övning", 2: "övning"}, "inventory": {"övning": 0}}
TRIAL_LIMIT_S = 12 * 3600           # en ensam båt; i världen har provturen ingen tidsgräns (havets tid, `varld.SEA_S`)
QUAY_Y = 0.55                       # den sydligaste platsen vid kajen (nm norr om kortets kant)
QUAY_STEP_NM = 0.1                  # och så långt mellan båtarna
QUAY_SIDE_F = 0.80                  # så nära västra stranden (andel av fjordens halva bredd)

TRIAL_ORDER = """\
ORDER — ENDAST FÖR BEFÄLHAVAREN
FRÅN: STABEN, NORRA FLOTTAN, SEVEROMORSK
TILL: BEFÄLHAVARE, UBÅT {boat}
DATUM: {date}

1. {boat} LIGGER VID KAJEN I POLJARNYJ.
   FÖRSTA UPPGIFTEN ÄR EN PROVTUR.
2. GÅ UT GENOM KOLAFJORDEN I YTLÄGE. HÅLL
   STYRBORDS SIDA AV FARLEDEN. DYKNING ÄR
   TILLÅTEN FÖRST UTANFÖR MYNNINGEN.
3. DYK, TA EN FIX I PERISKOPET OCH GÅ TILL
   ÖVNINGSOMRÅDET NORR OM MYNNINGEN. GÅ
   TILL PROVDJUP, 300 METER.
4. TA KONTAKT MED BEVAKNINGSFARTYGET
   SKR-112 PÅ UNDERVATTENSTELEFONEN OCH
   ANMÄL NÄR PROVTUREN ÄR KLAR.
5. INGA SKARPA VAPEN. TUB 1 OCH 2
   LADDADE MED ÖVNINGSTORPEDER.
6. DÄREFTER ÄR BÅTEN KLAR FÖR PATRULL.
   NÄSTA ORDER GES NÄR PROVTUREN ÄR
   ANMÄLD.

SLUT
"""


def berth(seabed, n: int) -> ShipState:
    """Plats n vid kajen: i ytläge längs västra stranden, fören mot farledens första punkt framför oss."""
    fj = seabed.features[0]
    (ax, ay), (bx, by) = fj.path[0], fj.path[1]
    y = QUAY_Y + n * QUAY_STEP_NM
    f = (y - ay) / (by - ay)
    half = fj.half_w[0] + (fj.half_w[1] - fj.half_w[0]) * f
    x = ax + (bx - ax) * f - QUAY_SIDE_F * half
    return ShipState(x=x, y=y, course=bearing_to(x, y, bx, by), speed=0.0, depth=0.0, max_depth=400)


def moored_boat(seabed, n: int, id: str) -> OwnShip:
    boat = OwnShip(berth(seabed, n), id=id)
    boat.sys.moored = True
    return boat


def _outcomes(boat: str) -> dict[str, str]:
    return {
        "trial_done": f"Provturen är genomförd. {boat} och besättningen är klara för patrull. Staben i Severomorsk "
                      "är nöjd.",
        "patrol_end": f"Tiden är ute och {boat} har inte anmält provturen. Staben i Severomorsk vill ha en förklaring.",
        "neutral_sunk": f"Ett sovjetiskt fartyg har sänkts under provturen. {boat} går in till Poljarnyj, och befälhavaren "
                        "kallas till staben.",
        "quit": f"Kaptenen har avbrutit provturen. {boat} går tillbaka till kajen i Poljarnyj.",
        "lost": f"{boat} är förlorad i Barents hav med hela besättningen.",
        "lost_other": f"En annan av våra båtar är förlorad. {boat} går tillbaka till Poljarnyj.",
    }


def harbor_room(rng: random.Random, boats: int = 1) -> list[Scenario]:
    """Kolafjorden med `boats` båtar vid kajen, ett `Scenario` per båt i samma värld."""
    from .varld import ALONE, SEA_S
    area, separate = KOLA, boats > 1
    seabed, chart = area.make_seabed(random.Random(rng.random()))
    fj, cfj = seabed.features[0], chart.features[0]
    tide = area.tide.draw(rng)
    own = [moored_boat(seabed, k, "OWN" if k == 0 else f"OWN{k + 1}") for k in range(boats)]
    world = World(boats=own, env=area.environment(seabed=seabed, tide=tide), rng=random.Random(rng.random()),
                  size_nm=area.size_nm, patrol_end=None if separate else TRIAL_LIMIT_S, open_ended=True,
                  separate=separate, sea_end=SEA_S if separate else None)
    world.spawners.append(area.make_fairway_traffic(random.Random(rng.random()), seabed))
    ax = fj.path[-1][0] + rng.choice((-1.0, 1.0)) * rng.uniform(*TRAINING_AREA_SIDE_NM)
    ay = fj.shore_y + TRAINING_AREA_OUT_NM
    ship, ship_ai = make_exercise_ship(random.Random(rng.random()), (ax, ay), TRAINING_SHIP_R_NM)
    world.contacts.append(ship)
    world.ais.append(ship_ai)
    world.goals.append(TrialGoal("trial_done"))
    if separate:
        world.goals.append(OwnBoatSunk())
    fairway = [p for p in cfj.path if p[1] > TRAINING_START_Y + 0.3]
    known = [(TRAINING_AREA, ax, ay, 0.1, 0),
             ("Poljarnyj", fj.path[0][0] - fj.half_w[0] - 0.4, TRAINING_START_Y, 0.05, 0)]
    table = tide.table_copy(random.Random(rng.random()))
    names = BOAT_NAMES if separate else (ALONE,)
    return [Scenario(world, _crew(), TRIAL_ORDER.format(boat=names[k], date=area.date), area.start_clock,
                     known_positions=list(known), chart_seabed=chart, tide_table=table, area_name=area.name,
                     boat_name=names[k], fairway=fairway, fairway_to=TRAINING_AREA, training=TRIAL_STEPS,
                     training_area=TRAINING_AREA, trial=True, no_dive_in_fjord=True, armament=TRIAL_ARMAMENT,
                     tasks=("övning",), nuclear_order="forbidden", outcome_text=_outcomes(names[k]))
            for k in range(boats)]


def trial_scenario(rng: random.Random) -> Scenario:
    """Provturen med en ensam båt (scenariot `provtur`: utvecklingen, proven och kalibreringen)."""
    return harbor_room(rng)[0]
