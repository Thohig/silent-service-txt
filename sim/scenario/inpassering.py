"""Överfarten mellan världens områden (7.7): båten packas när den lämnat det ena havet och går in i det andra.

Packningen är en dict av rena JSON-värden: servern för den mellan områdenas processer, och rummets journal har den, så att
uppspelningen får samma båt. Resan själv (tiden, passet, om vi hördes) är räknad av `overfart.resolve` när båten gick ut.
Under vägen hinner besättningen med det som går till sjöss: tuberna laddas, vattnet länsas, och skadorna lagas så långt de
kan (`DamageState.cap`). Skrovet blir inte helt av det, och förbrukade torpeder är förbrukade; bara från hamnen (Kolafjorden,
där tuberna har övningstorpeder) går båten ut med full stridslast.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from ..ownship import BOAT_NAMES, OwnShip, boat_name

if TYPE_CHECKING:
    from ..game import Game
    from ..world import World

# tomma tuber laddas som från början, så långt förrådet räcker (7 och 8 är tomma då också)
TUBE_TYPE = {1: "53-61", 2: "53-61", 3: "53-61", 4: "53-61", 5: "SET-53", 6: "SET-53"}
STOCK = ("53-61", "SET-53", "53-62T")       # kärnladdningen laddas aldrig av sig själv


def pack(game: Game) -> dict:
    """Packningen för en båt vars utfall är `transferred`."""
    from ..stations.council import NuclearCouncil
    from ..stations.torpedo_room import TorpedoRoom
    w, boat, sc = game.world, game.boat, game.scenario
    o = w.boat_outcomes[boat.id]
    trip = dict(o["trip"])
    before = sc.arrival or {}
    bag = {**trip, "name": sc.boat_name, "hull": round(boat.sys.hull, 4),
           "health": {}, "cap": dict(boat.sys.dmg.cap), "eroded_db": boat.sys.dmg.eroded_db,
           "sea_h": round(before.get("sea_h", 0.0) + (o["t"] - w.boarded_t(boat.id)) / 3600 + trip["hours"], 2),
           "fired": before.get("fired", 0), "bound": None, "armament": None,
           "asked": before.get("asked", False) or game.station(NuclearCouncil).raised_t is not None}   # en gång per patrull (B1)
    for c, h in boat.sys.health.items():
        bag["health"][c] = round(max(h, bag["cap"].get(c, 1.0)), 4)
    if not sc.trial:
        theatre = sc.theatre
        bag["bound"] = theatre.assignment(boat).bound
        bag["fired"] += len(theatre._torpedoes.get(boat.id, ()))
        room = game.station(TorpedoRoom)
        stock = dict(room.inventory)
        tubes = []
        for t in room.tubes:
            if t.loading is not None:
                stock[t.loading] = stock.get(t.loading, 0) + 1
            load = t.load
            if load is None and t.n in TUBE_TYPE:
                want = (TUBE_TYPE[t.n], *STOCK)
                load = next((k for k in want if stock.get(k, 0) > 0), None)
                if load is not None:
                    stock[load] -= 1
            tubes.append([t.n, load])
        bag["armament"] = {"tubes": tubes, "inventory": stock, "decoys": room.decoys}
    return bag


def fit(boat: OwnShip, bag: dict) -> None:
    """Båten som den var när den lämnade det förra havet, efter besättningens arbete på vägen."""
    s = boat.sys
    s.hull = bag["hull"]
    s.health.update({c: h for c, h in bag["health"].items() if c in s.health})
    s.dmg.cap = dict(bag["cap"])
    s.dmg.eroded_db = bag["eroded_db"]


def armament(bag: dict) -> dict | None:
    """`Scenario.armament` ur packningen (None: standardlasten, från hamnen)."""
    a = bag["armament"]
    return None if a is None else {"tubes": {n: k for n, k in a["tubes"]}, "inventory": dict(a["inventory"]),
                                   "decoys": a["decoys"]}


def free_name(world: World, want: str, old: OwnShip | None) -> str:
    """Båtens namn i det här havet: sitt eget, om ingen annan båt här har det, annars det första lediga. `old`: båten
    på platsen, som försvinner."""
    taken = {boat_name(b.id) for b in world.all_boats
             if b is not old and not b.sunk and b.id not in world.boat_outcomes}
    return want if want not in taken else next(n for n in BOAT_NAMES if n not in taken)
