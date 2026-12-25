"""Servern för mobilvyns prov av en bruten förbindelse mitt i en jakt (`e2e/mobil.spec.ts`), bara för proven.

    uv run python web/client/e2e/jaktserver.py PORT

Rummet i menyns utvecklingsläge är här scenariot `jagad` (jagaren har oss från början) med en båt till långt bort, så att
havet går vidare medan den jagade båtens kapten är borta. Starpom tar befälet efter `GRACE_S` = 6 s i stället för 120."""
import asyncio
import dataclasses
import random
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

import sim.net  # noqa: E402
from server.app import run  # noqa: E402
from server.granser import lift  # noqa: E402
from sim.ownship import OwnShip  # noqa: E402
from sim.scenario import ROOMS, register_room  # noqa: E402
from sim.scenario.common import Scenario  # noqa: E402
from sim.scenario.jagad import hunted_scenario  # noqa: E402
from sim.ship import ShipState  # noqa: E402


def hunted_room(rng: random.Random) -> list[Scenario]:
    sc = hunted_scenario(random.Random(3))                 # samma jakt varje gång
    world = sc.world
    world.boats.append(OwnShip(ShipState(x=world.size_nm - 2, y=world.size_nm - 2, course=0, speed=3, depth=100,
                                         max_depth=400), id="OWN2"))
    return [sc, dataclasses.replace(sc, boat_name="K-119")]


if __name__ == "__main__":
    sim.net.GRACE_S = 6.0
    lift()                                     # alla telefoner i provet kommer från samma adress
    register_room(dataclasses.replace(ROOMS["duell-ovning"], build=hunted_room))
    asyncio.run(run(port=int(sys.argv[1]), origins=None, data=Path(tempfile.mkdtemp()), choose_sea=True))   # proven väljer hav (UT9)
