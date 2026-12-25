"""Passen mellan världens hav som spelade områden (V4): byggaren och ordern. Skådeplatsen är `passteatern.PassTheatre`.

`pass_room` gör ett pass med lediga båtar som väntar på någon som kommer över (`varld.renewed_boat` med packningen,
`inpassering.pack`): ingen börjar här. Ordern (`pass_scenario`, när båten går in) säger vart, vid vilken kant, och vad staben
tror om bevakningen. Inga sambandstider: det viktiga kommer på långvåg (`PassTheatre.urgent`).
"""
from __future__ import annotations

import dataclasses
import random

from .. import skiktet
from ..air import AirPatrol
from ..area import AreaDef
from ..epok import CRISIS, PEACE, Epoch, date_text
from ..goals import OwnBoatSunk, PeaceShot
from ..overfart import AREA_NAMES, TASK, leg
from ..ownship import BOAT_NAMES, OwnShip, boat_id
from ..passteatern import PassTheatre
from ..theatre import TheatreDef
from ..traffic import TrafficGenerator
from ..world import World
from .common import Scenario, _crew

BOATS = 4                           # båtar i ett pass samtidigt
AWAY = 10**9                        # ingen patrulltid: staben kallar aldrig hem från ett pass

PHASE_LINE = {"fred": "FRED.", "kris": "KRIS. USA HAR SATT KUBA I KARANTÄN.", "krig": "KRIG MED USA OCH NATO.",
              "avtal": "KRISEN ÄR LÖST. BÅTARNA KALLAS HEM."}
PASS_ORDER = """\
STRÄNGT HEMLIGT — ENDAST FÖR BEFÄLHAVAREN
FRÅN: MARINENS HUVUDSTAB, MOSKVA
TILL: BEFÄLHAVARE, UBÅT K-114
DATUM: {date}

1. {phase}
2. K-114 GÅR GENOM
   {area}
   TILL {to}, I UNDERVATTENSLÄGE
   OCH OUPPTÄCKT. LÄMNA PASSET VID
   {edge}.
3. FIENDEN KAN HA HYDROFONER PÅ BOTTEN
   TVÄRS PASSET, UNGEFÄR MITT I DET.
   UPPGIFTEN ÄR OSÄKER. BEVAKNINGSFARTYG
   OCH SPANINGSFLYG FINNS I OMRÅDET.
4. RADIOTYSTNAD. VIKTIGA ORDER KOMMER PÅ
   LÅNGVÅG, UTAN ATT NI BEHÖVER GÅ UPP.
5. {fire}
   KÄRNVAPEN FÅR INTE ANVÄNDAS.
   NEUTRAL SJÖFART FÅR INTE ANGRIPAS.

SLUT
"""


def pass_order(epoch: Epoch, to: str | None, now: int) -> str:
    """Ordern åt en båt på väg till `to` (None: ingen har tagit båten än)."""
    from .varld import HOLD_FIRE, OPEN_FIRE
    way = leg(epoch.key, to) if to is not None else None
    return PASS_ORDER.format(date=date_text(epoch.day(now)), phase=PHASE_LINE[epoch.phase], area=epoch.adef.name.upper(),
                             to=AREA_NAMES[to].upper() if to else "NÄSTA HAV",
                             edge=way.edge.upper() if way is not None else "ANDRA KANTEN",
                             fire=OPEN_FIRE if epoch.at_war else HOLD_FIRE)


def pass_scenario(world: World, scenario: Scenario) -> Scenario:
    """Scenariot åt en båt som går in nu (`PassTheatre.brief`)."""
    from .varld import ALONE, with_comrades
    ep, bag = world.epoch, scenario.arrival or {}
    order = pass_order(ep, bag.get("final") or bag.get("transfer"), world.time)
    return dataclasses.replace(scenario, secret_order=with_comrades(world, scenario, order.replace(ALONE, scenario.boat_name)),
                               at_war=ep.at_war, start_day=ep.day(0))


def pass_room(rng: random.Random, adef: AreaDef, boats: int = BOATS, led: bool = False,
              state: dict | None = None, number: int | None = None) -> list[Scenario]:
    """Passet i världens läge `state` (ordern `varlden`; None: världens första dag), ett `Scenario` per plats."""
    from .varld import _clear_start, _outcomes, _start_state
    ep = Epoch.begin(adef.key, led=led, state=state, number=number)
    ground, adef = adef, ep.adef
    end = ep.end() if state is None else state["slut_w"] - ep.base_s
    horizon = max(ep.horizon() if ep.phase in (PEACE, CRISIS) else end, 86400)      # som i haven (`world_patrol_room`)
    seabed, chart = ground.make_seabed(random.Random(rng.random()))
    # ingen börjar i ett pass: de lediga platserna har namn som ingen båt på väg hit har
    away = set((state or {}).get("namn") or ())
    names = [n for n in reversed(BOAT_NAMES) if n not in away][:boats]
    own = [OwnShip(_start_state(adef, rng), id=boat_id(n)) for n in names]
    world = World(boats=own, env=adef.environment(seabed=seabed), rng=random.Random(rng.random()), size_nm=adef.size_nm,
                  patrol_end=None, open_ended=True, separate=True, sea_end=end, epoch=ep)
    air = AirPatrol(adef.air, random.Random(rng.random()), area=adef.size_nm)
    theatre = PassTheatre(TheatreDef(recall_after_s=AWAY), random.Random(rng.random()), adef.size_nm, adef.name,
                          adef.start_clock, [], air, adef=adef, calendar=adef.calendar(random.Random(rng.random()), horizon),
                          at_war=ep.at_war, names_away=list(away),
                          news_read=[i["id"] for i in (state or {}).get("nyheter", ())])
    theatre.populate(world)
    ep.open(world, theatre)
    skiktet.step(world, adef.key)
    start_rng = random.Random(rng.random())
    for k, b in enumerate(own):
        _clear_start(b, world, start_rng, own[:k], adef)
    world.spawners.append(theatre)
    n = 1
    for tr in adef.trawls:
        tr.populate(world, rng, seabed, first=n)
        n += tr.n
    traffic = TrafficGenerator(adef.traffic, random.Random(rng.random()))
    traffic.populate(world)
    world.spawners += [traffic, air]
    world.goals += [PeaceShot(), OwnBoatSunk()]
    order = pass_order(ep, None, 0)
    return [Scenario(world, _crew(), order.replace("K-114", name), adef.start_clock, chart_seabed=chart,
                     area_name=adef.name, boat_name=name, tasks=(TASK,), nuclear_order="forbidden", at_war=ep.at_war,
                     theatre=theatre, known_positions=[theatre.line_mark(0)], outcome_text=_outcomes(adef.name, name, adef),
                     start_day=ep.day(0))
            for name in names]


