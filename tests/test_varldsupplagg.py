"""Scenariernas upplägg i världen runt en båt (9.1, `sim/scenario/varldsupplagg.py`): rätt kring båten, resten av världen
orörd, bara när världen passar, och sedan världens egna rörelser."""
import json
import math
import random

import pytest

from sim.area import AREAS
from sim.campaign import WorldTheatre
from sim.game import Game
from sim.geo import angle_diff, bearing_to, distance
from sim.scenario import varldsupplagg as vu
from sim.scenario.varld import world_patrol_room
from sim.sea import Sea

PAIRS = [(k, a) for k, s in vu.SETUPS.items() for a in s.areas]


def _room(area: str, seed: int = 1, boats: int = 2) -> tuple[list[Game], WorldTheatre]:
    scs = world_patrol_room(random.Random(seed), AREAS[area], boats=boats)
    sea = Sea(scs[0].world)
    return [Game(sc, seed=seed, sea=sea) for sc in scs], scs[0].theatre


def _fit(games: list[Game], th: WorldTheatre, key: str) -> None:
    """Gör världen sådan att upplägget får läggas ut runt den första båten."""
    s, w, o = vu.SETUPS[key], games[0].world, games[0].boat.state
    th.at_war = th.at_war or s.war
    if s.moving:
        o.speed = o.ordered_speed = 6.0
    if s.night:
        w.time = next(t for t in range(0, 86400, 900) if vu.dark(w, t, t))


def _rest(games: list[Game], th: WorldTheatre, old: list) -> list:
    """Allt i världen som upplägget inte får röra."""
    w = games[0].world
    states = [(v.id, v.state.x, v.state.y, v.state.course, v.state.speed, v.state.depth, v.sunk)
              for v in [*old, *w.all_boats]]
    return [states, w.time, w.rng.getstate(), th.rng.getstate(), repr(th.calendar), repr(th.readiness),
            repr(th.assignments), repr(th.line), len(th.patrols), len(th.hunters), len(th.pickets),
            [g.rng.getstate() for g in games]]


@pytest.mark.parametrize("key,area", PAIRS)
def test_a_setup_lies_round_its_boat_and_the_rest_of_the_world_is_untouched(key, area):
    laid = 0
    for seed in range(1, 4):
        games, th = _room(area, seed)
        _fit(games, th, key)
        w, me, other = games[0].world, games[0].boat, games[1].boat
        old, ais, moves = list(w.contacts), list(w.ais), list(th.tasks)
        before = _rest(games, th, old)
        task = vu.lay_out(th, w, me, key)
        assert _rest(games, th, old) == before, f"frö {seed}"
        if task is None:                            # ryms inte: ingenting har lagts till
            assert w.contacts == old and w.ais == ais and th.tasks == moves
            continue
        laid += 1
        assert w.contacts[:len(old)] == old and w.contacts[len(old):] == task.vessels
        assert w.ais[len(ais):] == task.ais and th.tasks == [*moves, task]
        assert len({v.id for v in w.contacts}) == len(w.contacts)
        assert (task.setup, task.boat, task.result) == (key, me.id, None)
        o = me.state
        near = min(distance(o.x, o.y, v.state.x, v.state.y) for v in task.vessels)
        least = 1.4 if key == "svansen" else 3.9 if task.kind == "jaktubåt" else 7.0
        assert near >= least, f"frö {seed}: {near:.1f} nm"
        assert key in ("polaris", "packisen") or near <= 18.0, f"frö {seed}: {near:.1f} nm"     # inom räckhåll
        for v in task.vessels:
            assert distance(other.state.x, other.state.y, v.state.x, v.state.y) >= 4.0
            assert w.env.seabed is None or w.env.seabed.depth_at(v.state.x, v.state.y) > v.state.depth
    assert laid >= 2


def test_the_setups_have_the_geometry_of_their_scenarios():
    # svansen: i den döda sektorn, samma kurs och fart
    games, th = _room("norska")
    _fit(games, th, "svansen")
    o = games[0].boat.state
    s = vu.lay_out(th, games[0].world, games[0].boat, "svansen").targets[0].state
    assert abs(angle_diff(bearing_to(o.x, o.y, s.x, s.y), o.course + 180.0)) <= 6.1
    assert s.course == o.course and s.speed == o.speed and th.subs.ais[-1].state == "shadow"
    # konvojen: går förbi båten på ledens sida, inte rakt över och inte utom synhåll
    for seed in (1, 2, 3):
        games, th = _room("karibien", seed)
        _fit(games, th, "konvoj")
        o = games[0].boat.state
        task = vu.lay_out(th, games[0].world, games[0].boat, "konvoj")
        x, y, course, speed = th._plan(task)
        off = distance(x, y, o.x, o.y) * abs(math.sin(math.radians(
            angle_diff(bearing_to(x, y, o.x, o.y), course))))
        assert off < 7.0 and speed > 5.0 and abs(angle_diff(bearing_to(x, y, o.x, o.y), course)) < 45.0
    # jagade: två jagare på väg mot en grov pejling, inte mot sanningen
    games, th = _room("karibien", 2)
    o = games[0].boat.state
    task = vu.lay_out(th, games[0].world, games[0].boat, "jagade")
    assert len(task.ais) == 2 and task.ais[0].partners == [task.ais[1]]
    d = task.ais[0].datum
    assert 0.0 < distance(d.x, d.y, o.x, o.y) < 5.0 and d.sigma >= 1.0


def test_a_setup_is_laid_out_only_when_the_world_fits():
    games, th = _room("karibien")
    w, me = games[0].world, games[0].boat
    n, tasks = len(w.contacts), len(th.tasks)
    th.at_war = False
    assert vu.refusal(th, w, me, "konvoj") == "krig" and vu.lay_out(th, w, me, "konvoj") is None
    assert vu.refusal(th, w, me, "svansen") == "område" and "konvoj" not in vu.possible(th, w, me)
    assert len(w.contacts) == n and len(th.tasks) == tasks
    th.at_war = True
    assert vu.lay_out(th, w, me, "karantän") is not None
    assert vu.refusal(th, w, me, "konvoj") == "pågår" and vu.refusal(th, w, games[1].boat, "konvoj") is None
    w.boat_outcomes[games[1].boat.id] = {"key": "patrol_done"}
    assert vu.refusal(th, w, games[1].boat, "konvoj") == "båten"
    games, th = _room("norska")
    games[0].boat.state.speed = 3.0
    assert vu.refusal(th, games[0].world, games[0].boat, "svansen") == "fart"


def test_the_polaris_boat_goes_out_only_when_the_night_is_long_enough():
    games, th = _room("clyde")
    w, me = games[0].world, games[0].boat
    night = [t for t in range(0, 36 * 3600, 900) if vu.dark(w, t, t)]
    day = next(t for t in range(night[0], 36 * 3600, 900) if t not in night)
    w.time = day
    assert vu.refusal(th, w, me, "polaris") == "natt"
    w.time = day - 1800                             # natt nu, men gryning innan den hunnit förbi
    assert vu.refusal(th, w, me, "polaris") is None and vu.lay_out(th, w, me, "polaris") is None
    w.time = night[0]
    task = vu.lay_out(th, w, me, "polaris")
    assert task is not None and task.kind == "ssbn" and w.time < task.ais[0].depart_t <= w.time + 20 * 60
    assert vu.refusal(th, w, games[1].boat, "polaris") is None and vu.lay_out(th, w, games[1].boat, "polaris") is None  # en i taget


def test_the_staff_gives_a_setup_only_to_its_own_boat():
    games, th = _room("karibien", 1)
    w, (me, other) = games[0].world, (g.boat for g in games)
    th.at_war = True
    for t in th.tasks:                              # inget annat att välja på
        t.result = "borta"
    other.state.x, other.state.y = me.state.x + 1.0, me.state.y     # staben vet: båda når den
    th.assignments.clear()
    task = vu.lay_out(th, w, me, "ankarplatsen")
    if task is None:                                # för nära den andra båten
        other.state.x += 14.0 if other.state.x < 30 else -14.0
        th.assignments.clear()
        task = vu.lay_out(th, w, me, "ankarplatsen")
    a, b = th.assignment(me), th.assignment(other)
    b.known = a.known
    assert th._choose(w, me, a) is task and th._choose(w, other, b) is None
    text = th._text(w, me, a, task).text
    assert "BEVAKADE AV EN PATRULLBÅT" in text
    w.boat_outcomes[me.id] = {"key": "patrol_done"}     # båten är hemma: då får en annan den
    assert th._choose(w, other, b) is task


def test_the_staff_says_nothing_of_the_hunters():
    games, th = _room("karibien", 1)
    w = games[0].world
    for t in th.tasks:
        t.result = "borta"
    assert vu.lay_out(th, w, games[0].boat, "karantän") is not None
    for g in games:
        a = th.assignment(g.boat)
        assert th._choose(w, g.boat, a) is None and th._intel(w, g.boat, a) == []


def test_the_visiting_destroyers_go_home_and_leave_the_world():
    games, th = _room("karibien", 1)
    w = games[0].world
    task = vu.lay_out(th, w, games[0].boat, "jagade")
    group = th.guests[0]
    assert all(ai.give_up_s is not None and ai.roe == th._roe() for ai in task.ais)
    for ai in task.ais:
        ai.datum, ai.state = None, "patrol"
    w.time = group.until
    th._cleanup(w)
    assert group.leaving and all(ai.box[0] > w.size_nm for ai in task.ais) and task.result is None      # båten är nära
    for v in task.vessels:                          # långt från alla båtar
        v.state.x, v.state.y = -30.0, -30.0
    th._cleanup(w)
    th._cleanup(w)
    assert not th.guests and task.result == "borta" and task.removed
    assert not any(v in w.contacts for v in task.vessels) and not any(ai in w.ais for ai in task.ais)
    assert vu.refusal(th, w, games[0].boat, "jagade") is None       # båten kan få ett nytt


def test_a_sunken_hunter_leaves_its_wreck():
    games, th = _room("norska", 1)
    _fit(games, th, "duellen")
    w = games[0].world
    task = vu.lay_out(th, w, games[0].boat, "duellen")
    task.targets[0].sunk = True
    th._moves_on(w)
    th._cleanup(w)
    assert task.result == "sänkt" and task.targets[0] in w.contacts


@pytest.mark.parametrize("key,area", PAIRS)
def test_a_setup_saves_and_loads_to_the_same_sea(key, area):
    games, th = _room(area, 2)
    _fit(games, th, key)
    task = vu.lay_out(th, games[0].world, games[0].boat, key)
    assert task is not None
    sea2 = Sea.from_state(json.loads(json.dumps(games[0].sea.to_state())))
    th2 = next(s for s in sea2.world.spawners if isinstance(s, WorldTheatre))
    t2 = th2.tasks[-1]
    assert (t2.setup, t2.boat) == (key, games[0].boat.id) and len(th2.guests) == len(th.guests)
    assert all(any(v is c for c in sea2.world.contacts) for v in t2.vessels)      # samma fartyg, inte kopior
    for _ in range(60):
        for g in [*games, *sea2.games]:
            g.tick()
    a, b = games[0].sea.to_state(), sea2.to_state()
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


@pytest.mark.slow
@pytest.mark.parametrize("seed", (1, 2, 3))
@pytest.mark.parametrize("key", ("konvoj", "jagade"))
def test_a_setup_reaches_its_boat_and_then_leaves_the_world(key, seed):
    """Kaptenen gör ingenting: jagarna hörs, och styrkorna är borta ur världen inom nio timmar."""
    from sim.stations.sonar_room import SonarRoom
    sc = world_patrol_room(random.Random(seed), AREAS["karibien"], boats=1)[0]
    g = Game(sc, seed=seed)
    task = vu.lay_out(sc.theatre, g.world, g.boat, key)
    sensor, heard = g.station(SonarRoom).sensor, False
    for _ in range(9 * 3600):
        if g.over or task.removed:
            break
        g.tick()
        if not heard and g.now % 60 == 0:
            heard = any(sensor.designation_of(v.id) in g.knowledge.tracks for v in task.vessels)
    assert g.over or task.removed and not any(v in g.world.contacts for v in task.vessels)
    assert heard or key == "konvoj"         # den kan gå förbi ohörd när ingen lyssnar åt rätt håll
