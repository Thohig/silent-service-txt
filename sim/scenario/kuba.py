"""Kvadrat 7 (kuba) och sambandsfönstret (kuba-kort); Kuba-trafiken och flyget som andra scenarier lånar."""
from __future__ import annotations

from ..clyde import DepthBand

import math
import random
from typing import Any

from ..air import AirDef, AirPatrol
from ..area import KUBA_AIR, KUBA_TRAFFIC, KVADRAT7
from ..enemy import DestroyerAI
from ..entities import Vessel
from ..goals import ReportGoal
from ..ownship import OwnShip
from ..ship import ShipState
from ..traffic import TrafficGenerator
from ..world import World
from ..fishing import add_fleet
from ..foxtrot import add_foxtrot
from ..helo import HeloDef, HeloPatrol
from .common import RadioMessage, Scenario, Warmup, _crew

__all__ = ["KUBA_AIR", "KUBA_TRAFFIC"]      # Kuba-trafiken och flyget bor i området (`area.py`, 7.3)

SECRET_ORDER = """\
STRÄNGT HEMLIGT — ENDAST FÖR BEFÄLHAVAREN
FRÅN: MARINENS HUVUDSTAB, MOSKVA
TILL: BEFÄLHAVARE, UBÅT K-114
DATUM: 24 OKTOBER 1962

1. INTA STÄLLNING I OPERATIONSOMRÅDE KVADRAT 7.
2. FÖRBLI OUPPTÄCKT. UNDVIK KONTAKT MED
   AMERIKANSKA ÖRLOGSFARTYG.
3. RAPPORTERA FARTYGSRÖRELSER VID NÄSTA
   SAMBANDSTILLFÄLLE.
4. VAPEN FÅR ENDAST ANVÄNDAS PÅ ORDER FRÅN MOSKVA.

VÄDER: OSTLIG VIND 3, TILLTAGANDE TILL 4
UNDER FÖRMIDDAGEN.

SLUT
"""

RADIO_MESSAGES = [
    RadioMessage("FRÅN HUVUDSTABEN. AMERIKANSKA STYRKOR UPPRÄTTHÅLLER KARANTÄN. "
                 "FARTYG KAN ANVÄNDA SMÅ SIGNALSJUNKBOMBER FÖR ATT TVINGA UPP UBÅTAR. "
                 "FÖRBLI OUPPTÄCKT. SVARA EJ."),
    RadioMessage("FRÅN HUVUDSTABEN. RAPPORTERA OBSERVERADE FARTYGSRÖRELSER "
                 "VID FÖRSTA MÖJLIGA SAMBANDSTILLFÄLLE.", {"report_requested": True}),
    RadioMessage("FRÅN HUVUDSTABEN. INGEN ÄNDRING. VAPENANVÄNDNING EJ AUKTORISERAD.",
                 {"nuclear": "order_only"}),
]

FLEET_BOX_NM = 8.0                     # fiskeflottans ruta: nordöstra hörnet med bankkanten


def quarantine_destroyer(rng: random.Random, ox: float, oy: float, vid: str = "DD1") -> Vessel:
    """Karantänjagaren, 12–13 nm i nordväst om båten på (ox, oy) och på väg förbi. Delas med världens upplägg
    (`varldsupplagg.py`)."""
    return Vessel(vid, "destroyer",
                  ShipState(x=ox - 9.0 + rng.uniform(-0.5, 0.5), y=oy + 9.0 + rng.uniform(-1.5, 1.5),
                            course=100 + rng.uniform(-10, 10), speed=15 + rng.uniform(-2, 2),
                            turn_rate=2.0, accel=0.3, max_speed=32),
                  side="enemy", has_radar=True)


def default_scenario(rng: random.Random) -> Scenario:
    """Kvadrat 7: havet är området (`area.KVADRAT7`: platsen, vädret med prognosen i ordern, trafiken, flyget, botten
    och kortet); här står dramat: jagaren, fiskebåtarna och spaningstrålaren, B-36, sambandet och ordern."""
    area = KVADRAT7
    start_clock = area.start_clock
    env = area.environment()
    own = OwnShip(ShipState(x=10.0, y=3.0, course=0, speed=5, depth=100, max_depth=400))
    dd = quarantine_destroyer(rng, own.state.x, own.state.y)
    world = World(boats=[own], contacts=[dd], env=env, rng=random.Random(rng.random()),
                  patrol_end=int(3.5 * 3600))
    world.ais.append(DestroyerAI(dd, random.Random(rng.random()), area=world.size_nm))
    traffic = TrafficGenerator(area.traffic, random.Random(rng.random()))
    traffic.populate(world)
    world.spawners.append(traffic)
    world.spawners.append(AirPatrol(area.air, random.Random(rng.random()), area=world.size_nm))
    # helikoptrar med doppingsonar från hangarfartyget, när jagaren har ett färskt läge (egen
    # slump, sätts nedan ur botten-strömmen så att den följer fröet utan att flytta något annat)
    helos = HeloPatrol(HeloDef(), random.Random(0), area=world.size_nm)
    world.spawners.append(helos)

    crew = _crew()
    # sambandstillfällen kl 05:00, 06:30 och 07:30 (det sista stänger 07:50, före patrullens slut 08:00)
    windows = [(c - start_clock) for c in (5 * 3600, 6 * 3600 + 1800, 7 * 3600 + 1800)]
    # botten sist, så att den inte flyttar övriga slumpdragningar
    sb_rng = random.Random(rng.random())
    env.seabed, chart = area.make_seabed(sb_rng, world.size_nm, start=(own.state.x, own.state.y))
    # B-36, staben och helikoptrarna: egna strömmar ur fröet, dragna sist ur botten-strömmen
    extra = random.Random(sb_rng.random())
    helos.rng = random.Random(extra.random())
    # fiskebåtar på banken och en sovjetisk spaningstrålare, som jagaren skuggar en stund i taget (egen slump)
    sb = env.seabed
    # Flottan dras ur fröet (ur botten-strömmen, sist, så att inget annat flyttas): botten är ett fast utsnitt sedan
    # 7.3 (2), så `sb.base` var samma i varje spel. Banken är bara kanten i nordost (~5 % av kvadraten), så rutan
    # är hörnet där den ligger: 30 försök i hela kvadraten lade ofta en trålare på djupt vatten.
    n = world.size_nm
    fleet = add_fleet(world, sb_rng.random(), 3, (n - FLEET_BOX_NM, n - FLEET_BOX_NM, n - 0.5, n - 0.5),
                      DepthBand(sb, 40, 250), spy=True)
    world.ais[0].shadow = fleet[-1]
    # en sovjetisk ubåt (B-36) i östra delen; staben meddelar ungefär var i första radiogrammet
    boat = add_foxtrot(world, extra.random(), (12.0, 4.0, world.size_nm - 1.0, world.size_nm - 4.0))
    msgs = list(RADIO_MESSAGES)
    bx, by = boat.state.x + random.Random(extra.random()).gauss(0, 1.5), boat.state.y
    msgs[0] = RadioMessage(msgs[0].text + " B-36 PATRULLERAR ÖSTRA DELEN AV KVADRAT 7. SKJUT EJ PÅ "
                           "OIDENTIFIERADE UBÅTAR.", msgs[0].flags, waypoint=("B-36", bx, by, 3.0, 0))
    return Scenario(world, crew, SECRET_ORDER, start_clock,
                    radio_windows=windows, radio_messages=msgs,
                    chart_seabed=chart, area_name=area.name)

KUBA_SHORT_WARM_S = 15 * 60            # vakten före kaptenen: 04:30–04:45
KUBA_SHORT_WINDOW_IN_S = 5 * 60        # sambandstillfället öppnar så här långt efter överlämnandet
KUBA_SHORT_WINDOW_S = 15 * 60
KUBA_SHORT_AFTER_S = 10 * 60           # efter fönstret: så länge att bryta kontakten
KUBA_SHORT_DD_NM = (3.0, 4.0)
KUBA_SHORT_CONTACT_SIGMA_NM = 0.5      # jagaren "har oss" bara med ett så skarpt datum
KUBA_SHORT_TURN_S = 7 * 60             # vakten girar för plottets skull


def _kuba_watch_pilot(game: Any, t: int) -> None:
    """Vakten: smygmotor på 100 m och en gir efter sju minuter, så att plottet får avstånd."""
    if t == 0:
        game.command("smygmotor, fart 3")
    elif t == KUBA_SHORT_TURN_S:
        game.command(f"kurs {int(game.boat.state.course + 70) % 360:03d}")


def kuba_short_scenario(rng: random.Random) -> Scenario:
    """Kvadrat 7, kort: jagaren patrullerar 3–4 nm bort, vakten har plottat den i en kvart.
    Sambandstillfället öppnar fem minuter efter överlämnandet; rapporten ska sändas och
    ingen får ha oss när fönstret stänger."""
    sc = default_scenario(rng)
    w = sc.world
    r2 = random.Random(rng.random())
    o = w.boats[0].state
    dd = next(v for v in w.contacts if v.id == "DD1")
    b, r = r2.uniform(0, 360), r2.uniform(*KUBA_SHORT_DD_NM)
    dd.state.x = o.x + r * math.sin(math.radians(b))
    dd.state.y = o.y + r * math.cos(math.radians(b))
    dd.state.course = dd.state.ordered_course = (b + 90 + r2.uniform(-40, 40)) % 360
    w0 = KUBA_SHORT_WARM_S + KUBA_SHORT_WINDOW_IN_S
    air = AirDef(first_s=(KUBA_SHORT_WARM_S + 5 * 60, KUBA_SHORT_WARM_S + 10 * 60))
    w.spawners = [sp for sp in w.spawners if not isinstance(sp, (AirPatrol, HeloPatrol))]
    # den korta varianten: ingen B-36 (staben nämner den inte heller)
    w.contacts = [v for v in w.contacts if v.kind != "foxtrot"]
    w.ais = [a for a in w.ais if getattr(a, "vessel", None) is None or a.vessel.kind != "foxtrot"]
    sc.radio_messages = list(RADIO_MESSAGES)
    w.spawners.append(AirPatrol(air, random.Random(r2.random()), area=w.size_nm))
    sc.radio_windows = [w0]
    sc.radio_window_len = KUBA_SHORT_WINDOW_S
    sc.report_required = True
    sc.tasks = ("rapport",)
    w.goals.append(ReportGoal(w0, w0 + KUBA_SHORT_WINDOW_S, "reported", "report_missed",
                              contact_sigma_nm=KUBA_SHORT_CONTACT_SIGMA_NM))
    w.patrol_end = w0 + KUBA_SHORT_WINDOW_S + KUBA_SHORT_AFTER_S
    sc.warmup = Warmup(KUBA_SHORT_WARM_S, _kuba_watch_pilot)
    open_at = sc.start_clock + w0
    close_at = open_at + KUBA_SHORT_WINDOW_S
    hm = lambda c: f"{c // 3600:02d}.{c % 3600 // 60:02d}"
    sc.secret_order += (f"\nVAKTJOURNALEN, {hm(sc.start_clock + KUBA_SHORT_WARM_S)}: EN JAGARE\n"
                        "PATRULLERAR NÄRA. VAKTHAVANDE HAR GÅTT PÅ\n"
                        "SMYGMOTOR OCH PLOTTAT DEN. KAPTENEN TAR BEFÄLET.\n"
                        f"RAPPORTEN SKA SÄNDAS VID SAMBANDSTILLFÄLLET\n"
                        f"{hm(open_at)}–{hm(close_at)}.\n")
    sc.outcome_text.update({
        "reported": "Rapporten är sänd och kvitterad, och jagaren söker på fel ställe. "
                    "Huvudstaben vet nu var de amerikanska fartygen går.",
        "report_missed": "Sambandstillfället stängde utan rapport från K-114. Huvudstaben "
                         "vet inte var de amerikanska fartygen går.",
        "patrol_end": "Rapporten gick fram, men jagaren har fortfarande K-114. Kvadrat 7 "
                      "är förlorad som spaningsområde.",
    })
    return sc
