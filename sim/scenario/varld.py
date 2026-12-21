"""Världspatrullen (karibien): ett område som värld, lokalt (M3, `docs/PLAN_VARLDEN_D3.md`).

Krig, 28 oktober 1962. K-114 patrullerar kvadraterna norr om Kuba (`area.KARIBIEN`, 60 × 60 nm) i två dygn.
Ingenting i havet är lagt ut för oss: konvojerna, styrkorna och ankarplatsens fartyg kommer efter områdets
kalender (`area.Calendar`), och staben väljer vid sambandstillfällena det vi kan nå (`campaign.WorldTheatre`).
Ordern säger bara: patrullera. När staben kallar hem oss gäller utvägen, som i krigspatrullen.
"""
from __future__ import annotations

import math
import random
import re

from ..air import AirPatrol
from ..arctic import IceCamps
from ..area import KARIBIEN, AreaDef
from ..campaign import WorldTheatre
from ..geo import distance
from ..goals import OwnBoatSunk, PatrolGoal
from ..helo import HeloDef, HeloPatrol
from ..entities import Vessel
from ..overfart import LEGS, Leg
from ..ownship import BOAT_NAMES, OwnShip
from ..ship import ShipState
from ..theatre import TheatreDef
from ..traffic import TrafficGenerator
from ..world import World
from .common import Scenario, _crew
from .hamnen import harbor_room, moored_boat
from .inpassering import armament, fit, free_name

PATROL_S = 48 * 3600                # två dygn: sedan kallar staben hem oss
LIMIT_S = PATROL_S + 12 * 3600      # tiden är ute (har vi inte gått hem)
SEA_S = 7 * 24 * 3600               # flera båtar (världens områden, M5.4): havets egen tid. Patrullen (48 h, gränsen
                                    # 60 h) räknas från båtens inträde, högst hit; sedan slutar havet och börjar om
WINDOW_FIRST_S = 60 * 60            # första sambandstillfället 07.30
WINDOW_EVERY_S = 90 * 60
REPORT_EVERY = 4                    # var fjärde är en sambandstid med lägesrapport (var 6:e timme, 3.10)
ESCAPE_NM = 2.0
AT_WAR = True                       # ordern säger krig; samma värde till scenariot och skådeplatsen (jaktubåten);
                                    # områden i fred (`AreaDef.at_war` falskt, 7.1 Clyde) är i fred ändå
START_CLEAR_NM = 12.0               # inget fientligt fartyg närmare vid start
START_MARGIN_NM = 10.0              # och så långt innanför kanten
START_DEPTH_M = 40.0                # kustområdena (7.1): så djupt där båten börjar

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


CLYDE_WORLD_ORDER = """\
STRÄNGT HEMLIGT — ENDAST FÖR BEFÄLHAVAREN
FRÅN: MARINENS HUVUDSTAB, MOSKVA
TILL: BEFÄLHAVARE, UBÅT K-114
DATUM: {date}

1. FRED. AMERIKANSKA UBÅTAR AV TYP POLARIS
   GÅR UT FRÅN HOLY LOCH OCH IN IGEN.
2. K-114 SPANAR I {area}
   I TVÅ DYGN, I UNDERVATTENSLÄGE OCH
   OUPPTÄCKT.
3. UNDERRÄTTELSER SÄNDS VID SAMBANDSTILLFÄLLENA,
   FÖRSTA KL {first}, SEDAN VAR {every}:E MINUT.
   LÄGESRAPPORT (KORT RAPPORT) KL
   {reports},
   ELLER VID ETT TILLFÄLLE FÖRE.
4. VAPEN FÅR ENDAST ANVÄNDAS I SJÄLVFÖRSVAR.
   KÄRNVAPEN FÅR INTE ANVÄNDAS.
5. FYRARNA PLADDA, HOLY ISLE, LITTLE CUMBRAE
   OCH TOWARD POINT LYSER. BRITTISKA PATRULL-
   BÅTAR OCH EN HYDROFONLINJE VID CUMBRAE.
6. NÄR STABEN KALLAR HEM ER: LÄMNA
   FIRTHEN SÖDER OM PLADDA I UNDERVATTENSLÄGE.

SLUT
"""
ICE_WORLD_ORDER = """\
STRÄNGT HEMLIGT — ENDAST FÖR BEFÄLHAVAREN
FRÅN: MARINENS HUVUDSTAB, MOSKVA
TILL: BEFÄLHAVARE, UBÅT K-114
DATUM: {date}

1. FRED. AMERIKANSKA ATOMUBÅTAR
   PATRULLERAR UNDER PACKISEN VID
   DERAS ISÖ T-3.
2. K-114 SPANAR I {area}
   UNDER ISEN I TVÅ DYGN, OUPPTÄCKT.
   VÅR DRIVSTATION NORD-7 DRIVER I
   OMRÅDET.
3. UNDERRÄTTELSER SÄNDS VID SAMBANDSTILLFÄLLENA,
   FÖRSTA KL {first}, SEDAN VAR {every}:E MINUT.
   LÄGESRAPPORT (KORT RAPPORT) KL
   {reports},
   ELLER VID ETT TILLFÄLLE FÖRE.
4. VAPEN FÅR ENDAST ANVÄNDAS I SJÄLVFÖRSVAR.
   KÄRNVAPEN FÅR INTE ANVÄNDAS.
5. ISEN DRIVER MOT SYDVÄST. SÄND BARA
   FRÅN VAKAR OCH RÅKAR.
6. NÄR STABEN KALLAR HEM ER: LÄMNA
   OMRÅDET UNDER ISEN.

SLUT
"""
NORSKA_WORLD_ORDER = """\
STRÄNGT HEMLIGT — ENDAST FÖR BEFÄLHAVAREN
FRÅN: MARINENS HUVUDSTAB, MOSKVA
TILL: BEFÄLHAVARE, UBÅT K-114
DATUM: {date}

1. KRIG. NATO FÖR TRUPPER OCH MATERIEL
   ÖVER HAVET TILL NORDNORGE.
2. K-114 PATRULLERAR {area}
   I TVÅ DYGN. KONVOJER OCH STYRKOR GÅR
   GENOM OMRÅDET MOT NORDOST OCH ÖSTER.
3. UPPGIFTER SÄNDS VID SAMBANDSTILLFÄLLENA,
   FÖRSTA KL {first}, SEDAN VAR {every}:E MINUT.
   LÄGESRAPPORT (KORT RAPPORT) KL
   {reports},
   ELLER VID ETT TILLFÄLLE FÖRE.
4. KÄRNVAPEN FÅR INTE ANVÄNDAS.
   NEUTRAL SJÖFART OCH FISKEBÅTAR
   FÅR INTE ANGRIPAS.
5. AMERIKANSKA ATOMUBÅTAR SKUGGAR VÅRA
   UBÅTAR AKTERIFRÅN. LYSSNA AKTERUT.
6. NÄR STABEN KALLAR HEM ER: LÄMNA
   OMRÅDET I UNDERVATTENSLÄGE.

VÄDER: VÄSTLIG VIND 4, 3–6.

SLUT
"""
# områdets nyckel (`AreaDef.key`)
WORLD_ORDERS = {"karibien": WORLD_ORDER, "clyde": CLYDE_WORLD_ORDER, "nord3": ICE_WORLD_ORDER,
                "norska": NORSKA_WORLD_ORDER}


def _in_water(world: World, x: float, y: float) -> bool:
    """Djupt nog att börja i (kustområdena, 7.1): utan botten (Karibien) alltid."""
    sb = world.env.seabed
    return sb is None or sb.depth_at(x, y) > START_DEPTH_M


def _clear_start(own: OwnShip, world: World, rng: random.Random, others: list[OwnShip] = (),
                 box: tuple[float, float, float, float] | None = None) -> None:
    """Båten börjar inte mitt i något: inget fientligt fartyg inom `START_CLEAR_NM` (det som redan var på väg
    när området började ligger var kalendern lagt det), och helst `BOAT_APART_NM` från de andra båtarna; går det
    inte (en liten startruta, många båtar) den av de prövade platserna som ligger längst från dem. Jaktubåten
    (3.12) räknas inte: den tysta ubåten i närheten är inget båten börjar mitt i, och starten är densamma som utan den."""
    def clear(x: float, y: float) -> bool:
        enemy = min((distance(x, y, v.state.x, v.state.y) for v in world.enemy_ships if v.kind != "submarine"),
                    default=math.inf)
        return enemy >= START_CLEAR_NM and _in_water(world, x, y)
    st = own.state
    m = START_MARGIN_NM
    x0, y0, x1, y1 = box if box is not None else (m, m, world.size_nm - m, world.size_nm - m)
    best: tuple[float, float, float] | None = None          # avståndet till närmaste båt, platsen
    for i in range(100):
        if clear(st.x, st.y):
            apart = min((distance(st.x, st.y, b.state.x, b.state.y) for b in others), default=math.inf)
            if apart >= BOAT_APART_NM:
                return
            if best is None or apart > best[0]:
                best = (apart, st.x, st.y)
        if i >= 59 and best is not None:
            _, st.x, st.y = best
            return
        st.x, st.y = rng.uniform(x0, x1), rng.uniform(y0, y1)


def _report_clocks(start: int, reports: tuple[int, ...]) -> str:
    """Sambandstidernas klockslag i ordern, ett dygns tider i tidsordning ("01.30, 07.30, 13.30 OCH 19.30")."""
    clocks = sorted({_clock(start, t) for t in reports})
    return ", ".join(clocks[:-1]) + " OCH " + clocks[-1] if len(clocks) > 1 else clocks[0]


ALONE = "K-114"                     # en ensam båt i världen (mätningen, scenariot `karibien`) heter som i scenarierna
BOAT_APART_NM = 15.0                # flera båtar: så långt isär vid start (om det går)


def _outcomes(name: str, boat: str, adef: AreaDef = KARIBIEN) -> dict[str, str]:
    if not adef.at_war:         # fred (7.1, Clyde)
        return {
            "patrol_done": f"Staben har kallat hem {boat} och ni har lämnat {name} i undervattensläge "
                           "oupptäckta. Spaningen är slut.",
            "patrol_end": f"Tiden är ute och {boat} har inte lämnat {name}. Staben stryker båten ur sina planer.",
            "forced": f"{boat} har tvingats till ytan i {name}. Besättningen lever, men Sovjetunionen har en "
                      "diplomatisk kris till.",
            "peace_broken": f"{boat} har sänkt ett fartyg i {name} i fred. Staben har kallat hem {boat}; "
                            "befälhavaren ska stå till svars.",
            "neutral_sunk": f"{boat} har sänkt ett neutralt fartyg i {name}. Huvudstaben kallar hem befälhavaren "
                            "för att stå till svars.",
            "lost": f"{boat} är förlorad i {name} med hela besättningen.",
            "quit": f"Kaptenen har avbrutit. {boat} lämnar {name}.",
            "own_boat_sunk": f"{boat} har sänkt en egen ubåt. Staben har kallat hem {boat} till Poljarnyj; "
                             "befälhavaren ska stå till svars.",
        }
    return {
        "patrol_done": f"Staben har kallat hem {boat} och ni har lämnat {name} i undervattensläge. "
                       "Patrullen är slut.",
        "patrol_end": f"Tiden är ute och {boat} har inte lämnat {name}. Staben stryker båten ur sina planer.",
        "forced": f"{boat} har tvingats till ytan av jagarna. Besättningen tas till fånga.",
        "neutral_sunk": f"{boat} har sänkt ett neutralt fartyg. Huvudstaben kallar hem befälhavaren för att "
                        "stå till svars.",
        "lost": f"{boat} är förlorad {'norr om Kuba' if adef.key == 'karibien' else f'i {name}'} med hela besättningen.",
        "quit": f"Kaptenen har avbrutit. {boat} lämnar {name}.",
        "own_boat_sunk": f"{boat} har sänkt en egen ubåt. Staben har kallat hem {boat} till Poljarnyj; "
                         "befälhavaren ska stå till svars.",
    }


# Världspatrullerna som går att mäta och prova med en båt (`kalibrering/varld.py`, tester): nyckeln → området.
# "karibien" är också scenariot i menyn; Kolafjorden (7.6) är hamnen och
# ingen patrull (`hamnen.py`, scenariot `provtur`). Clydes
# värld (7.1), Barents (7.2, packisen i Nord-3) och Norska havet (7.4) står inte i menyn och inte på servern (`WORLD_AREAS`).
WORLD_SCENARIOS = {"karibien": "karibien", "clyde-varld": "clyde", "barents-varld": "nord3", "norska-varld": "norska"}


def build_world(key: str, rng: random.Random) -> Scenario:
    """Världspatrullen med en båt i området bakom `key` (`WORLD_SCENARIOS`)."""
    from ..area import AREAS
    return world_patrol_scenario(rng, AREAS[WORLD_SCENARIOS[key]])


def world_patrol_scenario(rng: random.Random, adef: AreaDef = KARIBIEN) -> Scenario:
    """Världspatrullen i området `adef` med en båt: kalendern och staben, utan något lagt ut för oss."""
    return world_patrol_room(rng, adef, boats=1)[0]


def world_patrol_room(rng: random.Random, adef: AreaDef = KARIBIEN, boats: int = 2) -> list[Scenario]:
    """Världspatrullen med flera båtar i samma område (ett `Scenario` per båt, samma `World`; `sim/sea.py`).
    Staben ger var och en sina order (`campaign.Assignment`), och patrullen slutar för var och en för sig
    (`goals.PatrolGoal`). Inte i menyn och inte ett rum än (M5): provas i `tests/test_campaign.py`."""
    if adef.key == "kola":                          # hamnen och provturen (7.6): ingen patrull, ingen fiende
        return harbor_room(rng, boats)
    size = adef.size_nm
    separate = boats > 1                            # varje båt slutar för sig (M5.4)
    horizon = SEA_S if separate else LIMIT_S        # havet räcker för en båt som går in sent
    # kustområdena (7.1, Clyde): botten och kortet (fast kort), tidvattnet och molnen ur området, först; Karibiens
    # botten (fast kort sedan 7.3) dras sist, som förut
    coast = bool(adef.seabed) and not adef.seabed_last
    extra, tide, chart = {}, None, None
    if coast:
        extra["seabed"], chart = adef.make_seabed(random.Random(rng.random()))
        if adef.tide is not None:
            extra["tide"] = tide = adef.tide.draw(rng)
        if adef.clouds is not None:
            extra["clouds"] = adef.clouds.draw(random.Random(rng.random()), horizon)
        if adef.ice is not None:                    # packisen (7.2, Nord-3)
            extra["ice"] = adef.ice.draw(rng)
    env = adef.environment(**extra)
    own = [OwnShip(_start_state(adef, rng), id="OWN" if k == 0 else f"OWN{k + 1}") for k in range(boats)]
    world = World(boats=own, env=env, rng=random.Random(rng.random()), size_nm=size,
                  patrol_end=LIMIT_S, open_ended=True, separate=separate, sea_end=SEA_S if separate else None)
    windows = list(range(WINDOW_FIRST_S, horizon, WINDOW_EVERY_S))
    reports = tuple(windows[::REPORT_EVERY])
    air = AirPatrol(adef.air, random.Random(rng.random()), area=size) if adef.air is not None else None
    calendar = adef.calendar(random.Random(rng.random()), horizon)
    theatre = WorldTheatre(TheatreDef(recall_after_s=PATROL_S), random.Random(rng.random()), size,
                           adef.name, adef.start_clock, windows, air, adef=adef, calendar=calendar,
                           report_windows=reports, at_war=AT_WAR and adef.at_war)
    theatre.populate(world)
    start_rng = random.Random(rng.random())
    for k, b in enumerate(own):
        _clear_start(b, world, start_rng, own[:k], adef.start_box)
    world.spawners.insert(0, theatre)               # före konvojerna (de läggs till efter)
    if coast:                                       # den fasta bevakningen, de förtöjda och trålarna (7.1)
        if adef.guard is not None:
            adef.guard.populate(world, rng)
            theatre.adopt_guard(world)
        for i, (mx, my, mc) in enumerate(adef.moored, start=1):
            world.contacts.append(Vessel(f"M{i}", "moored", ShipState(x=mx, y=my, course=mc, speed=0),
                                         side="enemy", has_radar=False))
        n = 1
        for tr in adef.trawls:
            tr.populate(world, rng, env.seabed, first=n)
            n += tr.n
        if adef.stations:                           # stationerna på isen (7.2)
            camps = IceCamps(adef.stations, size)
            camps.populate(world)
            world.spawners.append(camps)
    if adef.lane_until:
        traffic = adef.make_traffic(random.Random(rng.random()), world=True)
    else:
        traffic = TrafficGenerator(adef.traffic, random.Random(rng.random()))
    traffic.populate(world)
    world.spawners.append(traffic)
    if air is not None:
        world.spawners.append(air)
    if adef.helos:
        helos = HeloPatrol(HeloDef(first_s=(60 * 60, 120 * 60)), random.Random(rng.random()), area=size)
        world.spawners.append(helos)
    world.goals.append(PatrolGoal(ESCAPE_NM))
    if separate:
        world.goals.append(OwnBoatSunk())          # skytten som sänkt en annan spelares båt kallas hem (7.0)
    if not coast:                                   # Karibiens fasta kort (7.3 (2)), dragen sist som förut
        env.seabed, chart = adef.make_seabed(random.Random(rng.random()))
    tide_table = tide.table_copy(random.Random(rng.random())) if tide is not None else None
    known = [(name, x, y, 0.1, 0) for name, x, y in adef.places] + _camp_positions(world)
    order = WORLD_ORDERS.get(adef.key, WORLD_ORDER).format(
        date=adef.date, area=adef.name.upper(), first=_clock(adef.start_clock, windows[0]),
        every=WINDOW_EVERY_S // 60, reports=_report_clocks(adef.start_clock, reports))
    name = adef.name
    names = BOAT_NAMES if separate else (ALONE,)
    return [Scenario(world, _crew(), order.replace("K-114", names[k]), adef.start_clock,
                     radio_windows=windows, report_windows=reports, chart_seabed=chart, area_name=name, boat_name=names[k],
                     tasks=("patrull",), nuclear_order="forbidden", at_war=AT_WAR and adef.at_war,
                     escape_margin_nm=ESCAPE_NM, escape_task="ut", theatre=theatre,
                     known_positions=list(known), tide_table=tide_table, light_list=adef.lights,
                     outcome_text=_outcomes(name, names[k], adef))
            for k in range(boats)]


def _start_state(adef: AreaDef, rng: random.Random, leg: Leg | None = None) -> ShipState:
    """Där en båt börjar: i områdets ruta för inträdet (7.1, `AreaDef.start_box`, kursen `start_course`), annars mitt i
    området med en av de fyra kurserna (Karibien, som förut). Med `leg` (7.7) vid kanten mot området båten kom från."""
    if leg is not None and leg.box is not None:
        x0, y0, x1, y1 = leg.box
        return ShipState(x=rng.uniform(x0, x1), y=rng.uniform(y0, y1), course=leg.course, speed=5, depth=80, max_depth=400)
    if adef.start_box is not None:
        x0, y0, x1, y1 = adef.start_box
        x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
    else:
        size = adef.size_nm
        x, y = size / 2 + rng.uniform(-6.0, 6.0), size / 2 + rng.uniform(-6.0, 6.0)
    course = adef.start_course if adef.start_course is not None else rng.choice((0, 90, 180, 270))
    return ShipState(x=x, y=y, course=course, speed=5, depth=80, max_depth=400)


def _camp_positions(world: World) -> list[tuple]:
    """Stationerna på isen i ordern (7.2 (3)): där de ligger när båten går in. Isen driver dem vidare, och osäkerheten
    växer som för Arktis drivstation (`Knowledge.Waypoint`, `WAYPOINT_DRIFT_KN`)."""
    camps = next((sp for sp in world.spawners if isinstance(sp, IceCamps)), None)
    if camps is None:
        return []
    return [(name, x, y, 0.1, world.time) for name, x, y in camps.positions(world)]


def _called(scenario: Scenario, name: str) -> dict:
    """Scenariots texter med båtens namn bytt till `name` (en båt från ett annat område behåller sitt, 7.7)."""
    if name == scenario.boat_name:
        return {}
    old = re.compile(rf"\b{re.escape(scenario.boat_name)}\b")
    return {"boat_name": name, "secret_order": old.sub(name, scenario.secret_order),
            "outcome_text": {k: old.sub(name, v) for k, v in scenario.outcome_text.items()}}


def renewed_boat(scenario: Scenario, rng: random.Random, n: int, old: OwnShip | None = None,
                 arrival: dict | None = None) -> tuple[OwnShip, Scenario]:
    """En ny båt på plats n i ett område där den förra är slut (`Sea.renew`, M5.4): samma namn och order, en ny
    besättning, ett eget id (det gamla utfallet står kvar under det gamla), och en start mitt i området som de andra,
    inte mitt i något. Med `arrival` (7.7, packningen ur `inpassering.pack`) kommer båten från ett annat område: in vid
    kanten mot det, med sitt namn, sina skador och sina torpeder. `old`: båten på platsen, som försvinner."""
    import dataclasses
    world = scenario.world
    # hamnens båtar har platsernas namn: dit kommer ingen från ett annat område
    name = BOAT_NAMES[n] if scenario.trial else free_name(world, arrival["name"] if arrival is not None else BOAT_NAMES[n], old)
    i = BOAT_NAMES.index(name)                      # namnet följer av id:t (`ownship.boat_name`)
    base = "OWN" if i == 0 else f"OWN{i + 1}"
    taken = {b.id for b in world.all_boats} | set(world.boat_outcomes) | set(world.mission.get("boarded_t", {}))
    k = 2
    while f"{base}-{k}" in taken:
        k += 1
    if scenario.trial:                              # en ny båt vid kajen, på sin plats (7.6)
        return moored_boat(world.env.seabed, n, f"{base}-{k}"), dataclasses.replace(scenario, crew=_crew())
    adef = scenario.theatre.adef if scenario.theatre is not None and scenario.theatre.adef is not None else KARIBIEN
    leg = LEGS[(arrival["from"], arrival["to"])] if arrival is not None else None
    boat = OwnShip(_start_state(adef, rng, leg), id=f"{base}-{k}")
    _clear_start(boat, world, rng, list(world.all_boats), leg.box if leg is not None and leg.box else adef.start_box)
    if arrival is not None:
        fit(boat, arrival)
        arrival = {**arrival, "renamed": arrival["name"] if arrival["name"] != name else None}
        scenario.theatre.arrivals[boat.id] = arrival        # staben läser den när båten går in (`WorldTheatre.boarded`)
    known = scenario.known_positions
    if any(isinstance(sp, IceCamps) for sp in world.spawners):     # stationerna har drivit sedan havet började (7.2)
        names = {c.name for c in adef.stations}
        known = [k for k in known if k[0] not in names] + _camp_positions(world)
    return boat, dataclasses.replace(scenario, crew=_crew(), known_positions=known, arrival=arrival,
                                     armament=armament(arrival) if arrival is not None else None,
                                     **_called(scenario, name))
