"""Överfarten mellan världens områden (7.7): båten packas när den lämnat det ena havet och går in i det andra.

Packningen är en dict av rena JSON-värden: servern för den mellan områdenas processer, och rummets journal har den, så att
uppspelningen får samma båt. Resan själv (tiden, passet, om vi hördes) är räknad av `overfart.resolve` när båten gick ut.
Under vägen hinner besättningen med det som går till sjöss: tuberna laddas, vattnet länsas, och skadorna lagas så långt de
kan (`DamageState.cap`) och hinner (`overfart.mend`: halva vägen till ett pass är halva tiden, V4). Skrovet blir inte helt av det, och förbrukade torpeder är förbrukade; bara från hamnen (Kolafjorden,
där tuberna har övningstorpeder) går båten ut med full stridslast.

Patrullens logg (LB3) följer med som en packad text (`LOG`), och går direkt till den nya båtens loggbok (`bring_log`): den står aldrig i
scenariot eller i journalen (`without_log`), för spelet läser den inte.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Iterable

from ..broadcasts import first_day
from ..overfart import AREA_NAMES, PASS_AREAS, Leg, leg, mend
from ..ownship import BOAT_NAMES, OwnShip, boat_name

if TYPE_CHECKING:
    from ..game import Game
    from ..world import World

# tomma tuber laddas som från början, så långt förrådet räcker (7 och 8 är tomma då också)
LIVE = {"övning": "53-61"}       # en övningstorped är en 53-61 med övningsspets
TUBE_TYPE = {1: "53-61", 2: "53-61", 3: "53-61", 4: "53-61", 5: "SET-53", 6: "SET-53"}
STOCK = ("53-61", "SET-53", "53-62T")       # kärnladdningen laddas aldrig av sig själv
LOG = "log"
HOME_S = 12 * 3600      # så lång tid har båten kvar av patrullen efter en ombyggnad: den ligger långt från kanten igen


def pack(game: Game) -> dict:
    """Packningen för en båt vars utfall är `transferred`: skicket (`condition`) och resan."""
    w, boat, sc = game.world, game.boat, game.scenario
    o = w.boat_outcomes[boat.id]
    trip = dict(o["trip"])
    bag = {**trip, **condition(game, o["t"], trip["hours"])}
    if not sc.trial:
        a = sc.theatre.assignment(boat)
        bag["bound"], bag["requested"] = a.bound, a.requested
    return bag


def rebuilt(game: Game) -> dict:
    """Packningen för en båt vars hav byggs om på världens dag (V2, `server/omrade.py`): samma skick, och ingen resa.
    Patrulltiden den använt räknas av i det nya havet (`World.used_s`), men minst `HOME_S` är kvar, och hemkallelsen eller
    ordern om ett annat område ges igen, genast (`WorldTheatre.standing_orders`). En båt vars
    kapten inte varit inne sedan den förra ombyggnaden har det packningen sade då."""
    from ..stations.passage import PassageStation
    w, boat, sc = game.world, game.boat, game.scenario
    if boat.id in (waiting := sc.theatre.arrivals):
        return {**{k: v for k, v in waiting[boat.id].items() if k != "renamed"}, "rebuilt": True, LOG: _log(game)}
    a = sc.theatre.assignment(boat)
    entered = w.mission.get("boarded_t", {}).get(boat.id)
    used = w.used_s(boat.id) + (w.time - entered if entered is not None else 0)
    # i ett pass (V4) är båten mitt i en resa: den går in igen vid kanten den kom ifrån, och har fienden märkt den vet de det
    came = sc.arrival if w.epoch is not None and w.epoch.key in PASS_AREAS and sc.arrival else None
    trip = {k: came[k] for k in ("from", "to", "final", "mode", "hours", "seed") if k in came} | \
        {"detected": bool(sc.theatre.detected(w, boat))} if came else {}
    return {**condition(game, w.time), **trip, "rebuilt": True, "bound": a.bound, "transfer": a.transfer,
            "requested": a.requested,
            "recalled": a.recalled or "recall" in a.queue, "moved": game.station(PassageStation).moved,
            "used_s": min(used, w.patrol_end - HOME_S) if w.patrol_end is not None else used}


def condition(game: Game, t: int, h: float | None = None) -> dict:
    """Båtens skick vid `t`: namnet, skadorna så långt de går att laga till sjöss på `h` timmar (`overfart.mend`), lasten och
    tiden till sjöss."""
    from ..stations.council import NuclearCouncil
    from ..stations.sonar_room import SonarRoom
    from ..stations.torpedo_room import TorpedoRoom
    w, boat, sc = game.world, game.boat, game.scenario
    before = sc.arrival or {}
    bag = {"name": sc.boat_name, "hull": round(boat.sys.hull, 4),
           "health": {}, "cap": dict(boat.sys.dmg.cap), "eroded_db": boat.sys.dmg.eroded_db,
           # resan räknas inte: haven har samma datum, och båten är framme på världens dag (V2)
           "sea_h": round(before.get("sea_h", 0.0) + (t - w.boarded_t(boat.id)) / 3600, 2),
           "fired": before.get("fired", 0), "bound": None, "armament": None,
           "animals": game.station(SonarRoom).animals_on_patrol(),     # djuren sonar nämnt: högst några på en patrull
           "asked": before.get("asked", False) or game.station(NuclearCouncil).raised_t is not None}   # en gång per patrull (B1)
    bag[LOG] = _log(game)
    bag["health"] = mend(boat.sys.health, bag["cap"], h)
    if not sc.trial:
        bag["fired"] += len(sc.theatre._torpedoes.get(boat.id, ()))
        room = game.station(TorpedoRoom)
        stock = dict(room.inventory)
        stock["53-61"] = stock.get("53-61", 0) + stock.pop("övning", 0)     # övningsspetsarna av (ÖT)
        tubes = []
        for tube in room.tubes:
            if tube.loading is not None:
                stock[LIVE.get(tube.loading, tube.loading)] = stock.get(LIVE.get(tube.loading, tube.loading), 0) + 1
            load = LIVE.get(tube.load, tube.load)
            if load is None and tube.n in TUBE_TYPE:
                want = (TUBE_TYPE[tube.n], *STOCK)
                load = next((k for k in want if stock.get(k, 0) > 0), None)
                if load is not None:
                    stock[load] -= 1
            tubes.append([tube.n, load])
        bag["armament"] = {"tubes": tubes, "inventory": stock, "decoys": room.decoys}
    return bag


def _base(game: Game) -> int:
    """Havets början (simtid 0) i sekunder från den 1 oktober: haven har samma kalender men olika början."""
    return ((first_day(game.scenario) or 1) - 1) * 86400 + game.start_clock


def _sea(game: Game) -> str:
    """Havets namn i loggen."""
    epoch = game.world.epoch
    return AREA_NAMES.get(epoch.key, "") if epoch is not None else ""


def _log(game: Game) -> str:
    from ..stations.radio import RadioStation
    return game.logbook.log.pack(_base(game), game.knowledge.telegrams, game.station(RadioStation)._garbled_whole, _sea(game))


def bring_log(game: Game, bag: dict | None) -> None:
    """Loggen ur packningen till den nya båten; en packning från före LB3 har ingen."""
    if bag is not None and bag.get(LOG):
        from ..stations.radio import RadioStation
        game.station(RadioStation).keep_whole(game.logbook.log.bring(bag[LOG], _base(game), _sea(game)))


def without_log(bag: dict | None) -> dict | None:
    return None if bag is None else {k: v for k, v in bag.items() if k != LOG}


def way_in(bag: dict | None) -> Leg | None:
    """Vägen båten kom (None: ingen, den går in på områdets vanliga platser)."""
    return leg(bag["from"], bag["to"]) if bag is not None and "from" in bag else None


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


def free_name(world: World, want: str, old: OwnShip | None, home: tuple[str, ...] = BOAT_NAMES,
              away: Iterable[str] = (), own: bool = False) -> str:
    """Båtens namn i det här havet: `want`, om ingen annan båt har det, annars det första lediga, helst ett av havets egna
    (`home`). `away`: namnen i världens andra hav och på väg (V2); `own`: `want` är namnet båten redan har. `old`: båten på
    platsen, som försvinner."""
    taken = {boat_name(b.id) for b in world.all_boats
             if b is not old and not b.sunk and b.id not in world.boat_outcomes}
    if world.epoch is not None and world.epoch.key in PASS_AREAS:       # i ett pass seglar ingen ledig båt: dess namn är fritt
        had = world.mission.get("boarded_t", {})
        taken = {boat_name(b.id) for b in world.all_boats if b is not old and not b.sunk and b.id in had
                 and b.id not in world.boat_outcomes}
    if want not in taken and (own or want not in away):
        return want
    names = [n for n in (*home, *BOAT_NAMES) if n not in taken]
    return next((n for n in names if n not in away), names[0])
