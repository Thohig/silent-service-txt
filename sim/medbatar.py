"""Medbåtarna i haven (M10.2): våra båtar under stabens befäl, när det är få kaptener i havet.

En medbåt är en hel ubåt med eget `Game`, stationer och besättning, och en botkapten i stället för en spelare
(`sim/botkapten/`). Servern bestämmer hur många och när (`server/medbatar.py`); här står det havet behöver veta om dem.

- **Vilka de är:** båtens id i `World.mission["staff_boats"]`. Id:t är unikt i havet, och en kapten tar aldrig över en
  medbåt (hennes plats får en ny båt, `Sea.renew`), så listan växer bara. Ett hav från en äldre version saknar den.
- **Spelarna går före:** staben räknar medbåtarna som luft när den väljer uppdrag åt en spelare (`others`), och tar tillbaka
  uppgiften från en medbåt som har samma mål (`give_way`).
- **De skjuter** bara i krig, på en egen anfallsorder som ingen spelare har (`weapons_free`), prövat vid varje skott.
- **De får** det som blir över ur kalendern, och de lugna uppdragen (`WAYS`): aldrig ett upplägg eller ett fartyg som staben
  lägger ut för en båts skull.

Rena funktioner: rummet (`net.Room`) för in dem, stegar botkaptenerna och kallar hem dem, i journalen.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .geo import distance

if TYPE_CHECKING:
    from .botkapten import Botkapten
    from .campaign import Assignment, WorldTheatre
    from .world import World

KEY = "staff_boats"
SILENT_WINDOWS = 2              # en sänkt medbåt: så många sambandstillfällen utan svar innan staben säger det
NEAR_NM = 10.0                  # en medbåts post helst så långt från närmaste spelare (stabens bild): jakten på henne hörs …
CLEAR_NM = 8.0                  # … och aldrig närmare, varken båten eller hennes uppdrag
FAR_NM = 14.0                   # längre bort än så från alla spelare: en post före kalendern
POST_FAR_NM = 12.0              # så långt får hon gå till den
SHOT_NM = 5.0                   # en spelares anfallsmål så nära medbåten: hon skjuter inte (`stil.skott_nm`, högst 4)
ENTRIES = 12                    # så många inträdesplatser prövas
WAYS = ("följ", "bevakning")    # stabens egna uppdrag åt dem, utöver kalenderns rörelser


def ids(world: World) -> tuple[str, ...]:
    return tuple(world.mission.get(KEY, ()))


def is_staff(world: World, boat_id: str | None) -> bool:
    """Är båten en medbåt (nu, eller var den det)?"""
    return boat_id in world.mission.get(KEY, ())


def mark(world: World, boat_id: str) -> None:
    if not is_staff(world, boat_id):
        world.mission.setdefault(KEY, []).append(boat_id)


def players(world: World) -> list[Any]:
    """Båtarna i havet som är spelarnas."""
    staff = world.mission.get(KEY, ())
    return [b for b in world.boats if b.id not in staff]


def ranks(world: World, boat_id: str, other_id: str) -> bool:
    """Räknas `other_id` när staben väljer åt `boat_id`? En medbåt räknas inte för en spelare; allt annat räknas."""
    return is_staff(world, boat_id) or not is_staff(world, other_id)


def give_way(theatre: WorldTheatre, world: World, a: Assignment) -> None:
    """Spelaren `a` har fått en uppgift: medbåtarna som har samma rörelse eller något av dess fartyg lämnar sin."""
    if a.task is None or is_staff(world, a.boat_id):
        return
    ships = theatre._ship_ids(a.task)
    for bid, o in theatre.assignments.items():
        if o.task is None or o is a or not is_staff(world, bid) or theatre.mates(bid, a.boat_id):     # ett gemensamt uppdrag (KM2), också när spelaren är klar med sin del (GU3)
            continue
        if o.task is a.task or not ships.isdisjoint(theatre._ship_ids(o.task)) \
                or o.task.kind == "anfall" and theatre._sent_same(a.task, o.task):      # målet ur en rapport (RA1)
            theatre.take_back(world, o)


def far_off(theatre: WorldTheatre, world: World, boat: Any) -> bool:
    """Är medbåten långt från alla spelare (stabens bild)? Då får hon en post närmare dem före något ur kalendern."""
    x, y, _ = theatre._staff_picture(world, boat, theatre.assignment(boat))
    return min((distance(x, y, *theatre._staff_picture(world, b, theatre.assignment(b))[:2]) for b in players(world)
                if theatre._at_sea(world, b.id)), default=0.0) > FAR_NM


def draws_hunters(theatre: WorldTheatre, world: World, boat_id: str, x: float, y: float) -> bool:
    """Får en pejling på (x, y) kalla dit jaktgruppen och flyget? En medbåts bara en bit från spelarna, och aldrig i de små
    haven: där hittade gruppen spelaren också, för en rapport den båten inte sänt (mätt i Clyde 2026-12-23)."""
    if not is_staff(world, boat_id):
        return True
    return theatre.adef.apart_nm >= NEAR_NM and all(distance(x, y, b.state.x, b.state.y) >= NEAR_NM for b in players(world))


def beside(world: World, got: tuple[float, float, float], rest: tuple, firm: bool = False) -> tuple[float, float, float]:
    """Var en medbåt går in: bland några platser som `entry.place` godtar, den närmast en spelares båt."""
    from .entry import place
    crowd = [b.state for b in players(world)]
    apart = rest[3]

    def near(p: tuple[float, float, float]) -> float:
        return min((distance(p[0], p[1], s.x, s.y) for s in crowd), default=0.0)
    more = [place(world, s.x, s.y, 0.0, *rest, firm=firm) for s in crowd[:1] for _ in range(ENTRIES)]     # platsen är tagen: en annan dras
    return min((p for p in (got, *more) if near(p) >= 1.2 * apart), key=near, default=got)


def post_beside(theatre: WorldTheatre, world: World, boat: Any, places: list[tuple[float, float]]) -> tuple[float, float] | None:
    """Platsen för en medbåts post bland de möjliga: i rutan bredvid en spelares, så att havet hörs vara i bruk, men inte i den."""
    crowd = [theatre._staff_picture(world, b, theatre.assignment(b))[:2] for b in players(world) if theatre._at_sea(world, b.id)]
    if not crowd:
        return None
    tasks = [(p.state.x, p.state.y) for p in theatre.busy_places(world, boat)]
    mates = [(b.state.x, b.state.y) for b in world.boats if b is not boat and is_staff(world, b.id)]
    clear = min(CLEAR_NM, theatre.adef.apart_nm) if theatre.under_ice else CLEAR_NM     # under isen drar hon inga jagare dit
    best = NEAR_NM * clear / CLEAR_NM

    def near(p: tuple[float, float], some: list[tuple[float, float]]) -> float:
        return min((distance(*p, *o) for o in some), default=best)
    ok = [p for p in places if min(near(p, crowd), near(p, tasks), near(p, mates)) >= clear]
    return min(ok, key=lambda p: abs(near(p, crowd) - best), default=None)


def weapons_free(theatre: WorldTheatre | None, world: World, boat_id: str) -> bool:
    """Får medbåten skjuta nu? I krig, på en anfallsorder den hört, vars mål ingen spelare har order om."""
    a = theatre.assignments.get(boat_id) if theatre is not None else None
    if a is None or not theatre.at_war or a.task is None or a.task.kind != "anfall" or a.told_t is None:
        return False
    ships, me = theatre._ship_ids(a.task), next(b.state for b in world.boats if b.id == boat_id)
    for bid, o in theatre.assignments.items():
        if o.task is None or is_staff(world, bid) or not theatre._at_sea(world, bid):
            continue
        if o.task is a.task or not ships.isdisjoint(theatre._ship_ids(o.task)):
            return False
        # botkaptenen väljer målet ur plottet: är en spelares anfallsmål inom skotthåll kan det bli det
        if (o.task.kind == "anfall" or a.task.origin is not None) and any(not v.sunk and distance(me.x, me.y, v.state.x, v.state.y) <= SHOT_NM for v in o.task.vessels):
            return False
    return True


# ------------------------------------------------------------------ rummets steg (`net.Room`)
def board(game: Any, n: int, seed: int | str) -> Botkapten:
    """Båten på plats n, ledig och i vila, går ut under stabens befäl. Märkt innan den går in, så att staben vet det."""
    from .botkapten import Botkapten
    world, bid = game.world, game.boat.id
    mark(world, bid)
    game.sea.wake(n, fresh=True)
    bot = Botkapten.ny(seed, bid)
    bot.vapen = False
    bot.ta_befal(game)
    return bot


def step(bot: Botkapten, game: Any) -> None:
    """Botkaptenen efter en sekund i havet."""
    bot.vapen = weapons_free(game.scenario.theatre, game.world, game.boat.id)
    if not bot.vapen:
        from .stations.torpedo_room import TorpedoRoom
        game.station(TorpedoRoom).drop_waiting_shot()
    bot.step(game)


def recall(game: Any) -> None:
    """Staben kallar hem medbåten: ordern genast på radion, och den går ut själv."""
    from .stations.radio import RadioStation
    theatre = game.scenario.theatre
    for msg in theatre.recall_now(game.world, game.boat):
        game.station(RadioStation).relayed(msg)


def held_by(game: Any, boat_id: str) -> bool:
    """Har båtens sonar medbåten nu? Serverns fråga innan den tas ur havet."""
    from .stations.sonar_room import SonarRoom
    track = game.station(SonarRoom).sensor._tracks.get(boat_id)
    return track is not None and track.held
