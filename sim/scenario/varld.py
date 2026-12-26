"""Världspatrullen (karibien): ett område som värld, lokalt (M3, `docs/historik/PLAN_VARLDEN_D3.md`).

Krig, 28 oktober 1962. K-114 patrullerar kvadraterna norr om Kuba (`area.KARIBIEN`, 60 × 60 nm) i två dygn.
Ingenting i havet är lagt ut för oss: konvojerna, styrkorna och ankarplatsens fartyg kommer efter områdets
kalender (`area.Calendar`), och staben väljer vid sambandstillfällena det vi kan nå (`campaign.WorldTheatre`).
Ordern säger bara: patrullera. När staben kallar hem oss gäller utvägen, som i krigspatrullen.
"""
from __future__ import annotations

import random
import re
import textwrap

from .. import skiktet
from ..air import AirPatrol
from ..arctic import IceCamps
from ..area import KARIBIEN, AreaDef
from ..campaign import LINE_NAME, WorldTheatre
from ..epok import AGREEMENT, CRISIS, EPOCH_AREAS, PEACE, Epoch, date_text, next_start
from ..goals import OwnBoatSunk, PatrolGoal, PeaceShot
from ..helo import HeloDef, HeloPatrol
from ..entities import Vessel
from ..entry import entries_for, neighbours, place
from ..overfart import PASS_AREAS, Leg
from ..ownship import BOAT_NAMES, OwnShip, boat_id, boat_name, home_names
from ..ship import ShipState
from ..theatre import TheatreDef
from ..traffic import TrafficGenerator
from ..world import World
from ..world_map import fleet_text
from .common import Scenario, _crew
from .hamnen import harbor_room, moored_boat
from .inpassering import armament, fit, free_name, way_in, without_log
from .passen import pass_room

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
# världens epok (7.8): Karibien och Norska havet i fred och kris (kriget är ordrarna ovan)
KARIBIEN_PEACE_ORDER = """\
STRÄNGT HEMLIGT — ENDAST FÖR BEFÄLHAVAREN
FRÅN: MARINENS HUVUDSTAB, MOSKVA
TILL: BEFÄLHAVARE, UBÅT K-114
DATUM: {date}

1. FRED. AMERIKANSKA FLOTTAN ÖVAR NORR OM
   KUBA. VID GUANTÁNAMO ÄR DET LUGNT.
2. K-114 SPANAR I {area}
   I TVÅ DYGN, I UNDERVATTENSLÄGE OCH
   OUPPTÄCKT.
3. UPPGIFTER SÄNDS VID SAMBANDSTILLFÄLLENA,
   FÖRSTA KL {first}, SEDAN VAR {every}:E MINUT.
   LÄGESRAPPORT (KORT RAPPORT) KL
   {reports},
   ELLER VID ETT TILLFÄLLE FÖRE.
4. VAPEN FÅR ENDAST ANVÄNDAS I SJÄLVFÖRSVAR.
   KÄRNVAPEN FÅR INTE ANVÄNDAS.
5. NÄR STABEN KALLAR HEM ER: LÄMNA
   OMRÅDET I UNDERVATTENSLÄGE.

VÄDER: OSTLIG VIND 4, 3–5.

SLUT
"""
NORSKA_PEACE_ORDER = """\
STRÄNGT HEMLIGT — ENDAST FÖR BEFÄLHAVAREN
FRÅN: MARINENS HUVUDSTAB, MOSKVA
TILL: BEFÄLHAVARE, UBÅT K-114
DATUM: {date}

1. FRED. NATO:S FLOTTOR ÖVAR I HAVET VÄSTER
   OM NORDNORGE.
2. K-114 SPANAR I {area}
   I TVÅ DYGN, I UNDERVATTENSLÄGE OCH
   OUPPTÄCKT.
3. UPPGIFTER SÄNDS VID SAMBANDSTILLFÄLLENA,
   FÖRSTA KL {first}, SEDAN VAR {every}:E MINUT.
   LÄGESRAPPORT (KORT RAPPORT) KL
   {reports},
   ELLER VID ETT TILLFÄLLE FÖRE.
4. VAPEN FÅR ENDAST ANVÄNDAS I SJÄLVFÖRSVAR.
   KÄRNVAPEN FÅR INTE ANVÄNDAS.
5. AMERIKANSKA ATOMUBÅTAR SKUGGAR VÅRA
   UBÅTAR AKTERIFRÅN. LYSSNA AKTERUT.
6. NÄR STABEN KALLAR HEM ER: LÄMNA
   OMRÅDET I UNDERVATTENSLÄGE.

VÄDER: VÄSTLIG VIND 4, 3–6.

SLUT
"""
PEACE_ORDERS = {"karibien": KARIBIEN_PEACE_ORDER, "clyde": CLYDE_WORLD_ORDER, "nord3": ICE_WORLD_ORDER,
                "norska": NORSKA_PEACE_ORDER}
# krisens och (Clyde och Barents) krigets order ur fredens
IN_PEACE = "1. FRED. "
IN_CRISIS = "1. KRIS. USA HAR UTLYST KARANTÄN MOT KUBA.\n   "
# … och till en båt som går in en senare dag: när det var, för inget telegram säger det
SINCE_CRISIS = "1. KRIS. USA SATTE KUBA I KARANTÄN DEN\n   22 OKTOBER, OCH FIENDENS STRIDSKRAFTER\n   HAR HÖJT BEREDSKAPEN.\n   "
SINCE_CRISIS_LINE = ("1. KRIS. USA SATTE KUBA I KARANTÄN DEN\n   22 OKTOBER. KARANTÄNLINJEN GÅR SEDAN\n"
                     "   DEN 24 GENOM OMRÅDETS NORRA DEL.\n   JAGARE STOPPAR FARTYG MOT KUBA DÄR.\n   ")
AFTER = "1. KRISEN ÄR LÖST. BÅTARNA KALLAS HEM.\n   "          # överenskommelsen den 28 (E3)
IN_WAR = "1. KRIG MED USA OCH NATO.\n   "
ORDER_WIDTH = 44
CALM = " VID GUANTÁNAMO ÄR DET LUGNT."       # bara i fred
HOLD_FIRE = "VAPEN FÅR ENDAST ANVÄNDAS I SJÄLVFÖRSVAR."
OPEN_FIRE = "FIENDENS ÖRLOGSFARTYG FÅR ANGRIPAS."
# områdets nyckel (`AreaDef.key`)
WORLD_ORDERS = {"karibien": WORLD_ORDER, "clyde": CLYDE_WORLD_ORDER, "nord3": ICE_WORLD_ORDER,
                "norska": NORSKA_WORLD_ORDER}


def _clear_start(own: OwnShip, world: World, rng: random.Random, others: list[OwnShip], adef: AreaDef,
                 leg: Leg | None = None) -> None:
    """Båten börjar inte mitt i något (`entry.place`): inget fientligt fartyg nära (det som redan var på väg när området
    började ligger var kalendern lagt det), djupt vatten runt om, och långt från de andra båtarna."""
    st = own.state
    st.x, st.y, st.course = place(world, st.x, st.y, st.course, others, rng, entries_for(adef, leg), adef.apart_nm,
                                  adef.start_clear_nm, firm=adef.clear_firm)
    st.ordered_course = st.course


def _report_clocks(start: int, reports: tuple[int, ...]) -> str:
    """Sambandstidernas klockslag i ordern, ett dygns tider i tidsordning ("01.30, 07.30, 13.30 OCH 19.30")."""
    clocks = sorted({_clock(start, t) for t in reports})
    return ", ".join(clocks[:-1]) + " OCH " + clocks[-1] if len(clocks) > 1 else clocks[0]


ALONE = "K-114"                     # en ensam båt i världen (mätningen, scenariot `karibien`) heter som i scenarierna


def _outcomes(name: str, boat: str, adef: AreaDef = KARIBIEN) -> dict[str, str]:
    if not adef.at_war:         # fred (7.1, Clyde)
        return {
            "patrol_done": f"Staben har kallat hem {boat} och ni har lämnat {name} i undervattensläge. "
                           "Spaningen är slut.",
            "patrol_end": f"Tiden är ute och {boat} har inte lämnat {name}. Staben stryker båten ur sina planer.",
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
        "neutral_sunk": f"{boat} har sänkt ett neutralt fartyg. Huvudstaben kallar hem befälhavaren för att "
                        "stå till svars.",
        "lost": f"{boat} är förlorad {'norr om Kuba' if adef.key == 'karibien' else f'i {name}'} med hela besättningen.",
        "quit": f"Kaptenen har avbrutit. {boat} lämnar {name}.",
        "own_boat_sunk": f"{boat} har sänkt en egen ubåt. Staben har kallat hem {boat} till Poljarnyj; "
                         "befälhavaren ska stå till svars.",
    }


# Världspatrullerna som går att mäta och prova med en båt (`kalibrering/varld.py`, tester): nyckeln → området.
# På servern är de haven i menyn (`server.omrade.WORLD_AREAS`, H2). Kolafjorden (7.6) är verkstadens hamn och ingen
# patrull (`hamnen.py`, scenariot `provtur`).
WORLD_SCENARIOS = {"karibien": "karibien", "clyde-varld": "clyde", "barents-varld": "nord3", "norska-varld": "norska"}


def build_world(key: str, rng: random.Random) -> Scenario:
    """Världspatrullen med en båt i området bakom `key` (`WORLD_SCENARIOS`)."""
    from ..area import AREAS
    return world_patrol_scenario(rng, AREAS[WORLD_SCENARIOS[key]])


def world_patrol_scenario(rng: random.Random, adef: AreaDef = KARIBIEN) -> Scenario:
    """Världspatrullen i området `adef` med en båt: kalendern och staben, utan något lagt ut för oss."""
    return world_patrol_room(rng, adef, boats=1)[0]


def _order_text(template: str, adef: AreaDef, date: str, windows: list[int], reports: tuple[int, ...], now: int = 0) -> str:
    first = next((w for w in windows if w >= now), windows[-1])
    return template.format(date=date, area=adef.name.upper(), first=_clock(adef.start_clock, first),
                           every=WINDOW_EVERY_S // 60, reports=_report_clocks(adef.start_clock, reports))


def epoch_order(epoch: Epoch, windows: list[int], reports: tuple[int, ...], now: int, line: bool = False) -> str:
    """Ordern åt en båt som går in vid `now` i ett hav med en epok (7.8): efter läget och med dagens datum. `line`:
    karantänlinjen ligger i området."""
    key, date = epoch.key, date_text(epoch.day(now))
    if epoch.at_war and WORLD_ORDERS[key] is not PEACE_ORDERS[key]:
        text = WORLD_ORDERS[key]
    else:
        text = PEACE_ORDERS[key]
        if epoch.at_war:
            text = text.replace(IN_PEACE, IN_WAR).replace(HOLD_FIRE, OPEN_FIRE)
        elif epoch.phase == AGREEMENT:
            text = text.replace(IN_PEACE, AFTER)
        elif epoch.phase == CRISIS:
            since = SINCE_CRISIS_LINE if line else SINCE_CRISIS
            text = text.replace(IN_PEACE, since if epoch.quarantine_known(now) else IN_CRISIS).replace(CALM, "")
    return _order_text(text, epoch.adef, date, windows, reports, now)


def epoch_scenario(world: World, scenario: Scenario) -> Scenario:
    """Scenariot åt en båt som går in nu (`WorldTheatre.brief`, 7.8): ordern, datumet och krig eller fred efter läget."""
    import dataclasses
    ep = world.epoch
    order = epoch_order(ep, list(scenario.radio_windows), scenario.report_windows, world.time,
                        line=scenario.theatre is not None and scenario.theatre.line_mark(world.time) is not None)
    return dataclasses.replace(scenario, secret_order=with_comrades(world, scenario, order.replace(ALONE, scenario.boat_name)),
                               at_war=ep.at_war, start_day=ep.day(0))


def with_comrades(world: World, scenario: Scenario, order: str) -> str:
    """Ordern med världens andra båtar sist (V3), det som kartan ombord visar från början."""
    boat = next((b for b in world.all_boats if boat_name(b.id) == scenario.boat_name and not b.sunk), None)
    if boat is None or not (boats := scenario.theatre.order_word(world, boat).boats):
        return order
    text = textwrap.fill(fleet_text(boats), ORDER_WIDTH, break_on_hyphens=False)
    return order.replace("\nSLUT\n", f"\nVÅRA ANDRA BÅTAR:\n{text}\n\nSLUT\n")


def with_reason(order: str, why: str) -> str:
    """Ordern med stabens skäl till att båten är i just det här havet (IN1), sist före SLUT."""
    text = textwrap.fill(why.upper(), ORDER_WIDTH, break_on_hyphens=False)
    return order.replace("\nSLUT\n", f"\nVARFÖR HIT:\n{text}\n\nSLUT\n")


def epoch_outcomes(name: str, boat: str, adef: AreaDef, at_war: bool, agreed: bool = False) -> dict[str, str]:
    """Sluttexterna i ett hav med en epok (7.8), efter läget när patrullen slutade. `agreed`: krisen löstes (E3)."""
    import dataclasses
    out = _outcomes(name, boat, dataclasses.replace(adef, at_war=False))
    if at_war:
        out |= _outcomes(name, boat, dataclasses.replace(adef, at_war=True))
    day, phase = next_start()
    return out | {
        "peace_shot": f"{boat} har skjutit skarpt i {name} utan att vara angripen, mot stabens order. Staben har kallat hem "
                      f"{boat} till Poljarnyj; befälhavaren ska stå till svars.",
        "went_up": f"{boat} gick upp till ytan i {name} sedan jagarna signalerat med övningsladdningar. De omringade båten, och "
                   f"ingen sköt. Patrullen är slut för {boat}, men läget i havet är lugnare.",
        "nuclear": f"{boat} har avfyrat en kärnladdning i {name}, mot stabens uttryckliga order. Eldklotet syntes på många "
                   f"sjömils håll. Staben har kallat hem {boat} till Poljarnyj; befälhavaren ska stå till svars.",
        "epoch_over": f"Krisen är löst och freden bevarad. Staben har kallat hem alla båtar i alla hav, {boat} i {name} med "
                      f"dem. Världen börjar om den {day}, i {phase}." if agreed else
                      f"Kriget har pågått i en vecka. Staben kallar hem alla båtar i alla hav, {boat} i {name} med dem. "
                      f"Världen börjar om den {day}, i {phase}.",
    }


def world_patrol_room(rng: random.Random, adef: AreaDef = KARIBIEN, boats: int = 2, epoch: bool = False,
                      led: bool = False, state: dict | None = None, number: int | None = None) -> list[Scenario]:
    """Världspatrullen med flera båtar i samma område (ett `Scenario` per båt, samma `World`; `sim/sea.py`).
    Staben ger var och en sina order (`campaign.Assignment`), och patrullen slutar för var och en för sig
    (`goals.PatrolGoal`). Inte i menyn och inte ett rum än (M5): provas i `tests/test_campaign.py`. `epoch` (7.8, haven på
    servern): havet börjar när världen gör det, i fred, och följer epoken (`sim/epok.py`) i stället för områdets dag i
    scenarierna. `led`: lobbyn bestämmer läget (`Epoch.led`). `state` (V2, ordern `varlden`): havet börjar på världens dag,
    med dess läge och steg, och båtarna får namn som ingen har i världens andra hav. `number`: ett hav utan
    lobby drar kriget som ingen spelare styr ur det (`utbrottet.plan`); None: det kommer inte."""
    if adef.key == "kola":                          # hamnen och provturen (7.6): ingen patrull, ingen fiende
        return harbor_room(rng, boats)
    if adef.key in PASS_AREAS:                      # ett pass på vägen (V4): ingen stab, ingen patrull
        return pass_room(rng, adef, boats, led=led, state=state, number=number)
    ground = adef                                   # botten och kortet är desamma i epoken (och byggda en gång)
    ep = Epoch.begin(adef.key, led=led, state=state, number=number) if epoch else None
    if ep is not None:
        if boats < 2:
            raise ValueError("epoken finns bara i ett hav med flera båtar")
        adef = ep.adef
    size = adef.size_nm
    separate = boats > 1                            # varje båt slutar för sig (M5.4)
    # havet räcker för en båt som går in sent
    horizon = ep.horizon() if ep is not None else SEA_S if separate else LIMIT_S
    sea_end = ep.end() if ep is not None else horizon
    if state is not None:                           # är världen nästan slut har havet ändå en dags kalender
        sea_end = state["slut_w"] - ep.base_s
        # ett krig som spelarna tippar flyttar fram slutet (`Epoch.end`): kalendern och sambandstiderna räcker dit
        horizon = max(ep.horizon() if ep.phase in (PEACE, CRISIS) else sea_end, 86400)
    at_war = ep.at_war if ep is not None else AT_WAR and adef.at_war
    away = list((state or {}).get("namn") or ())
    if ep is not None:
        free = [n for n in dict.fromkeys((*home_names(adef.key), *BOAT_NAMES)) if n not in away]
        names = tuple(sorted(free[:boats], key=BOAT_NAMES.index))
    else:
        names = BOAT_NAMES if separate else (ALONE,)
    # kustområdena (7.1, Clyde): botten och kortet (fast kort), tidvattnet och molnen ur området, först; Karibiens
    # botten (fast kort sedan 7.3) dras sist, som förut
    coast = bool(adef.seabed) and not adef.seabed_last
    extra, tide, chart = {}, None, None
    if coast:
        extra["seabed"], chart = ground.make_seabed(random.Random(rng.random()))
        if adef.tide is not None:
            extra["tide"] = tide = adef.tide.draw(rng)
        if adef.clouds is not None:
            extra["clouds"] = adef.clouds.draw(random.Random(rng.random()), horizon)
        if adef.ice is not None:                    # packisen (7.2, Nord-3)
            extra["ice"] = adef.ice.draw(rng)
    env = adef.environment(**extra)
    own = [OwnShip(_start_state(adef, rng), id=boat_id(names[k]) if separate else "OWN") for k in range(boats)]
    world = World(boats=own, env=env, rng=random.Random(rng.random()), size_nm=size,
                  patrol_end=LIMIT_S, open_ended=True, separate=separate, sea_end=sea_end if separate else None,
                  epoch=ep)
    windows = list(range(WINDOW_FIRST_S, horizon, WINDOW_EVERY_S))
    reports = tuple(windows[::REPORT_EVERY])
    air = AirPatrol(adef.air, random.Random(rng.random()), area=size) if adef.air is not None else None
    calendar = adef.calendar(random.Random(rng.random()), horizon)
    theatre = WorldTheatre(TheatreDef(recall_after_s=PATROL_S), random.Random(rng.random()), size,
                           adef.name, adef.start_clock, windows, air, adef=adef, calendar=calendar,
                           report_windows=reports, at_war=at_war, names_away=away,
                           news_read=[i["id"] for i in (state or {}).get("nyheter", ())])     # från före havets början
    theatre.hear_deeds(world, (state or {}).get("bragder") or [], own=True)      # för epokens slutrapport: ingen får dem som nyheter
    theatre.populate(world)
    if ep is not None:
        ep.open(world, theatre)
        skiktet.step(world, adef.key)
    start_rng = random.Random(rng.random())
    for k, b in enumerate(own):
        _clear_start(b, world, start_rng, own[:k], adef)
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
    traffic.soviet_turned = theatre.soviet_turned
    traffic.populate(world)
    world.spawners.append(traffic)
    if air is not None:
        world.spawners.append(air)
    if adef.helos:
        helos = HeloPatrol(HeloDef(first_s=(60 * 60, 120 * 60)), random.Random(rng.random()), area=size)
        world.spawners.append(helos)
    world.goals.append(PatrolGoal(ESCAPE_NM))
    if separate:
        if ep is not None:
            world.goals.append(PeaceShot())        # och den som skjuter skarpt i fred (7.8)
        world.goals.append(OwnBoatSunk())          # skytten som sänkt en annan spelares båt kallas hem (7.0)
    if not coast:                                   # Karibiens fasta kort (7.3 (2)), dragen sist som förut
        env.seabed, chart = ground.make_seabed(random.Random(rng.random()))
    tide_table = tide.table_copy(random.Random(rng.random())) if tide is not None else None
    known = [(name, x, y, 0.1, 0) for name, x, y in adef.places] + _camp_positions(world)
    if (mark := theatre.line_mark(0)) is not None:      # karantänlinjen när havet börjar efter den (K1)
        known.append(mark)
    if ep is not None:
        order = epoch_order(ep, windows, reports, 0)
    else:
        order = _order_text(WORLD_ORDERS.get(adef.key, WORLD_ORDER), adef, adef.date, windows, reports)
    name = adef.name
    return [Scenario(world, _crew(), order.replace("K-114", names[k]), adef.start_clock,
                     radio_windows=windows, report_windows=reports, chart_seabed=chart, area_name=name, boat_name=names[k],
                     tasks=("patrull",), nuclear_order="forbidden", at_war=at_war,
                     escape_margin_nm=ESCAPE_NM, escape_task="ut", theatre=theatre,
                     known_positions=list(known), tide_table=tide_table, light_list=adef.lights,
                     outcome_text=_outcomes(name, names[k], adef))
            for k in range(boats)]


def _start_state(adef: AreaDef, rng: random.Random, leg: Leg | None = None) -> ShipState:
    """Där en båt börjar: på en av inträdesplatserna, annars mitt i området med en av de fyra kurserna (Karibien, som
    förut). Med `leg` (7.7) vid kanten mot området båten kom från."""
    if entries := entries_for(adef, leg):
        e = rng.choice(entries)
        x, y = e.draw(rng)
        course = e.course
    else:
        size = adef.size_nm
        x, y = size / 2 + rng.uniform(-6.0, 6.0), size / 2 + rng.uniform(-6.0, 6.0)
        course = rng.choice((0, 90, 180, 270))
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
    home = home_names(scenario.theatre.adef.key) if world.epoch is not None else BOAT_NAMES
    name = BOAT_NAMES[n] if scenario.trial else free_name(world, arrival["name"] if arrival is not None else home[n], old, home,
                                                          scenario.theatre.names_away, own=arrival is not None)
    base = boat_id(name)                            # namnet följer av id:t (`ownship.boat_name`)
    taken = {b.id for b in world.all_boats} | set(world.boat_outcomes) | set(world.mission.get("boarded_t", {}))
    k = 2
    while f"{base}-{k}" in taken:
        k += 1
    if scenario.trial:                              # en ny båt vid kajen, på sin plats (7.6)
        return moored_boat(world.env.seabed, n, f"{base}-{k}"), dataclasses.replace(scenario, crew=_crew())
    adef = scenario.theatre.adef if scenario.theatre is not None and scenario.theatre.adef is not None else KARIBIEN
    leg = way_in(arrival)
    boat = OwnShip(_start_state(adef, rng, leg), id=f"{base}-{k}")
    _clear_start(boat, world, rng, neighbours(world, boat), adef, leg)
    if arrival is not None:
        fit(boat, arrival)
        arrival = {**without_log(arrival), "renamed": arrival["name"] if arrival["name"] != name else None}
        scenario.theatre.arrivals[boat.id] = arrival        # staben läser den när båten går in (`WorldTheatre.boarded`)
        if arrival.get("used_s"):
            world.mission.setdefault("used_s", {})[boat.id] = arrival["used_s"]
    known = scenario.known_positions
    if any(isinstance(sp, IceCamps) for sp in world.spawners):     # stationerna har drivit sedan havet började (7.2)
        names = {c.name for c in adef.stations}
        known = [k for k in known if k[0] not in names] + _camp_positions(world)
    if world.epoch is not None and (mark := scenario.theatre.line_mark(world.time)) is not None:
        known = [k for k in known if k[0] != LINE_NAME] + [mark]       # den kom efter att havet började, och kan ha flyttats
    return boat, dataclasses.replace(scenario, crew=_crew(), known_positions=known, arrival=arrival,
                                     armament=armament(arrival) if arrival is not None else None,
                                     **_called(scenario, name))
