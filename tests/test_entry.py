"""Var båtarna går in i världens områden (7.9, `sim/entry.py`): långt isär, i djupt vatten, också sent."""
import random
import statistics
from itertools import combinations

import pytest

from sim.area import AREAS, CLYDE, KARIBIEN, NORD3, NORSKA
from sim.entry import AVOID_NM, FIRM, FLOOR_NM, enemy_nm, in_water, neighbours
from sim.entities import ShipState, Vessel
from sim.events import Boarded, ReportDelivered
from sim.harbor import PatrolBoatAI
from sim.game import Game
from sim.geo import distance
from sim.overfart import LEGS
from sim.scenario.varld import renewed_boat, world_patrol_room
from sim.sea import RETURN_CLEAR_NM, Sea
from sim.stations.navigation import NavigationStation
from sim.theatre import HunterGroup
from sim.undan import unnoticed
from sim.uppdrag import FOLLOW

SEEDS = range(1, 21)
# (området, som minst mellan två av åtta båtar, i median över fröna). Nord-3 har åtta platser åt åtta båtar: ligger
# jaktubåten vid en av dem går avståndet till den före, och två båtar får dela på resten (målet är 5,5)
APART = [(KARIBIEN, 11.0, 13.5), (NORSKA, 10.0, 14.5), (CLYDE, 4.5, 4.6), (NORD3, 4.5, 5.7)]


def _apart(boats) -> float:
    return min(distance(a.state.x, a.state.y, b.state.x, b.state.y) for a, b in combinations(boats, 2))


@pytest.mark.parametrize("adef,least,median", APART, ids=lambda v: getattr(v, "key", None))
def test_eight_boats_start_far_apart_in_deep_water(adef, least, median):
    got = []
    for seed in SEEDS:
        w = world_patrol_room(random.Random(seed), adef, boats=8)[0].world
        got.append(_apart(w.boats))
        for b in w.boats:
            assert in_water(w, b.state.x, b.state.y), f"frö {seed}"
            assert 1.0 <= b.state.x <= w.size_nm - 1.0 and 1.0 <= b.state.y <= w.size_nm - 1.0
            assert b.state.ordered_course == b.state.course
    assert min(got) >= least and statistics.median(got) >= median, [round(g, 1) for g in got]


def test_the_entries_lie_apart_in_deep_water_and_off_the_enemys_boxes():
    for (a, b), entries in {**{(k, k): d.entries for k, d in AREAS.items()},
                            **{k: leg.entries for k, leg in LEGS.items()}}.items():
        w = world_patrol_room(random.Random(1), AREAS[b], boats=2)[0].world if entries else None
        for e in entries:
            assert in_water(w, e.x, e.y), (a, b, e)
        for p, q in combinations(entries, 2):
            assert distance(p.x, p.y, q.x, q.y) - 2 * p.half_nm * 2 ** 0.5 >= min(AREAS[b].apart_nm - 1.0, 8.0), (a, b, p, q)
    x0, y0, x1, y1 = NORD3.subs[0].box
    assert not any(x0 <= e.x <= x1 and y0 <= e.y <= y1 for e in NORD3.entries)
    assert all(e.y + e.half_nm + CLYDE.start_clear_nm < min(b[1] for b in CLYDE.guard.boxes) for e in CLYDE.entries)


def _room(adef, seed: int) -> tuple[Sea, list[Game]]:
    """Havet som servern har det innan någon kommit: alla båtar vilar."""
    scs = world_patrol_room(random.Random(seed), adef, boats=8)
    sea = Sea(scs[0].world)
    games = [Game(sc, seed=seed, sea=sea) for sc in scs]
    for n in range(8):
        sea.rest(n)
    return sea, games


@pytest.mark.parametrize("adef", [KARIBIEN, NORSKA, CLYDE, NORD3], ids=lambda a: a.key)
def test_a_boat_that_enters_late_starts_far_from_those_already_there(adef):
    """Den första båten har gått till den plats den andra fick när havet skapades: den andra går in någon annanstans."""
    for seed in range(1, 5):
        sea, games = _room(adef, seed)
        sea.wake(0, fresh=True)
        a, b = games[0].boat, games[1].boat
        a.state.x, a.state.y = b.state.x, b.state.y
        out = []
        games[1].bus.subscribe(ReportDelivered, lambda e: out.append(e.report))
        sea.world.time = 3 * 3600
        sea.wake(1, fresh=True)
        assert distance(a.state.x, a.state.y, b.state.x, b.state.y) >= adef.apart_nm, f"frö {seed}"
        assert in_water(sea.world, b.state.x, b.state.y)
        # besättningen vet var båten är, och ingen säger att den flyttats: annars vore flytten ett tecken på en annan båt
        nav = games[1].station(NavigationStation)
        assert distance(nav.est_x, nav.est_y, b.state.x, b.state.y) < 0.01 and len(nav.dr_track) == 1
        for _ in range(30):
            for g in games[:2]:
                g.tick()
        assert not any("moved" in str(r.data) for r in out)


@pytest.mark.parametrize("adef", [KARIBIEN, NORSKA, NORD3], ids=lambda a: a.key)
def test_a_boat_that_enters_late_never_starts_next_to_a_hunting_submarine(adef):
    """Jaktubåten har gått till den lediga båtens plats: båten går in någon annanstans, och ingen säger varför."""
    tried = 0
    for seed in range(1, 9):
        sea, games = _room(adef, seed)
        w, b = sea.world, games[1].boat
        subs = [v for v in w.enemy_ships if v.kind == "submarine"]
        if not subs:
            continue
        tried += 1
        subs[0].state.x, subs[0].state.y = b.state.x + 0.4, b.state.y
        out = []
        games[1].bus.subscribe(ReportDelivered, lambda e: out.append(e.report))
        w.time = 3 * 3600
        sea.wake(1, fresh=True)
        assert all(distance(b.state.x, b.state.y, v.state.x, v.state.y) >= RETURN_CLEAR_NM for v in subs), f"frö {seed}"
        assert in_water(w, b.state.x, b.state.y)
        for _ in range(30):
            games[1].tick()
        assert not any("moved" in str(r.data) for r in out)
    assert tried >= 3


@pytest.mark.parametrize("adef", [KARIBIEN, NORSKA, NORD3], ids=lambda a: a.key)
def test_no_boat_starts_next_to_a_hunting_submarine_when_the_sea_is_made(adef):
    for seed in SEEDS:
        w = world_patrol_room(random.Random(seed), adef, boats=8)[0].world
        for v in w.enemy_ships:
            if v.kind == "submarine":
                assert min(distance(b.state.x, b.state.y, v.state.x, v.state.y) for b in w.boats) >= RETURN_CLEAR_NM, seed


def test_a_free_boat_and_a_finished_one_do_not_count_but_a_resting_captains_does():
    sea, games = _room(NORD3, 1)
    w = sea.world
    assert neighbours(w, games[0].boat) == []
    sea.wake(1, fresh=True)
    sea.wake(2, fresh=True)
    sea.rest(2)
    assert neighbours(w, games[0].boat) == [games[1].boat, games[2].boat]
    w.boat_outcomes[games[2].boat.id] = {"outcome": "lost", "t": 0}
    assert neighbours(w, games[0].boat) == [games[1].boat]


def test_boats_arriving_one_after_another_from_the_same_harbour_spread_out():
    """Åtta båtar från Kolafjorden i Norska havet, tätt efter varandra."""
    sea, games = _room(NORSKA, 2)
    bag = {"from": "kola", "to": "norska", "mode": "djupt", "hours": 36.0, "detected": False, "seed": 1, "name": "B-59",
           "hull": 1.0, "health": {}, "cap": {}, "eroded_db": 0.0, "sea_h": 40.0, "fired": 0, "bound": None,
           "armament": None}
    for n in range(8):
        old = games[n]
        boat, sc = renewed_boat(old.scenario, random.Random(n), n, old.boat, {**bag, "name": old.scenario.boat_name})
        games[n] = sea.renew(n, boat, lambda sc=sc: Game(sc, seed=2, sea=sea), idle=True)
        got = []
        games[n].bus.subscribe(Boarded, got.append)
        sea.wake(n, fresh=True)
        assert got
        sea.world.time += 60
    assert len(sea.world.boats) == 8 and _apart(sea.world.boats) >= 10.0


def test_the_choice_of_a_place_does_not_touch_the_seas_own_chance():
    sea, games = _room(CLYDE, 3)
    sea.wake(0, fresh=True)
    b = games[1].boat.state
    games[0].boat.state.x, games[0].boat.state.y = b.x, b.y
    theatre = games[0].scenario.theatre
    before = sea.world.rng.getstate(), theatre.rng.getstate()
    sea.wake(1, fresh=True)
    assert before == (sea.world.rng.getstate(), theatre.rng.getstate())


def _patrol(sea: Sea, games: list[Game], x: float, y: float, quiet: bool = True) -> HunterGroup:
    """En av beredskapens patrullbåtar i Clyde, på patrull i sin ruta."""
    w, theatre = sea.world, games[0].scenario.theatre
    v = Vessel(f"PD9{len(theatre.patrols)}", "patrol", ShipState(x=x, y=y, course=0.0, speed=10.0, max_speed=24), side="enemy")
    ai = PatrolBoatAI(v, random.Random(1), area=w.size_nm, patrol_speed=10.0, box=(16.0, 4.0, 24.0, 10.0))
    ai.quiet_patrol = quiet
    w.contacts.append(v)
    w.ais.append(ai)
    theatre.patrols.append(HunterGroup([v], [ai], 10**9))
    return theatre.patrols[-1]


def test_the_enemy_is_never_within_the_limit_in_clyde_however_crowded_the_firth_is():
    """Ett begagnat krigshav: tre patrullbåtar i sina rutor bland båtarna, och hela firthens mynning full av båtar. Avståndet till
    fienden håller alltid (UT8), och de andra båtarna är ändå inte nära."""
    assert FIRM == {"clyde"} and CLYDE.clear_firm and not any(a.clear_firm for k, a in AREAS.items() if k != "clyde")
    short, near = [], []
    for seed in range(1, 7):
        sea, games = _room(CLYDE, seed)
        r = random.Random(seed)
        for x0, y0, x1, y1 in CLYDE.patrol.boxes[:2] + CLYDE.patrol.boxes[:1]:
            _patrol(sea, games, r.uniform(x0, x1), r.uniform(y0, y1), quiet=False)
        for n in range(8):
            sea.wake(n, fresh=True)
            s = games[n].boat.state
            assert in_water(sea.world, s.x, s.y)
            if (d := enemy_nm(sea.world, s.x, s.y)) < CLYDE.start_clear_nm:
                short.append((seed, n, round(d, 1)))
        near.append(_apart(sea.world.boats))
    assert not short and min(near) >= 1.5, (short, [round(d, 1) for d in near])


def _blocked(quiet: bool) -> tuple[Sea, list[Game], HunterGroup, list[Vessel]]:
    """Fyra jagare och en patrullbåt som tillsammans täcker hela mynningen."""
    sea, games = _room(CLYDE, 1)
    ships = []
    for i, (x, y) in enumerate(((19.5, 12.0), (11.0, 1.5), (23.5, 11.0), (17.0, 4.5))):
        ships.append(Vessel(f"HG{i}", "destroyer", ShipState(x=x, y=y, course=0.0, speed=10.0, max_speed=32), side="enemy"))
    sea.world.contacts += ships
    return sea, games, _patrol(sea, games, 23.5, 3.5, quiet), ships


def test_a_patrol_boat_nobody_can_notice_goes_home_when_no_place_is_left():
    sea, games, patrol, ships = _blocked(quiet=True)
    w, b = sea.world, games[1].boat
    sea.wake(1, fresh=True)
    assert patrol not in games[0].scenario.theatre.patrols and patrol.vessels[0] not in w.contacts
    assert not any(ai.vessel is patrol.vessels[0] for ai in w.ais) and all(v in w.contacts for v in ships)
    assert enemy_nm(w, b.state.x, b.state.y) >= CLYDE.start_clear_nm and in_water(w, b.state.x, b.state.y)


@pytest.mark.parametrize("quiet,at,seen", [(True, (22.5, 7.0), True), (False, (12.0, 1.5), True), (True, (12.0, 1.5), False)])
def test_a_patrol_boat_another_player_sees_or_hears_stays(quiet, at, seen):
    """Inom synhåll, eller när dess pingar hörs, är den kvar; den som bara lyssnar långt bort kan gå hem."""
    sea, games, patrol, _ = _blocked(quiet)
    w = sea.world
    sea.wake(0, fresh=True, stay=True)
    games[0].boat.state.x, games[0].boat.state.y = at
    v, ai = patrol.vessels[0], patrol.ais[0]
    assert unnoticed(w, v, None if quiet else ai.PING_LEVEL) is not seen
    sea.wake(1, fresh=True)
    assert (v in w.contacts) is seen


def test_a_patrol_boat_that_hunts_stays():
    sea, games, patrol, _ = _blocked(quiet=True)
    patrol.ais[0].start_hunt(20.0, 5.0, 50.0, 1.0, t=sea.world.time)
    sea.wake(1, fresh=True)
    assert patrol.vessels[0] in sea.world.contacts


def test_captains_who_lost_their_boats_in_clyde_do_not_enter_at_the_same_spot():
    """Nästan ingen plats når 30 nm från slutplatsen, och den längst bort är densamma för alla: de andra båtarna räknas ändå."""
    near = []
    for seed in range(1, 7):
        sea, games = _room(CLYDE, seed)
        r = random.Random(seed)
        for n in range(3):
            sea.world.mission.setdefault("avoid", {})[games[n].boat.id] = [r.uniform(15.0, 22.0), r.uniform(5.0, 20.0)]
            sea.wake(n, fresh=True)
        near.append(_apart(sea.world.boats))
        assert all(enemy_nm(sea.world, b.state.x, b.state.y) >= CLYDE.start_clear_nm for b in sea.world.boats)
    assert min(near) >= 3.0, [round(d, 1) for d in near]


def test_the_place_is_far_from_the_lost_boat_where_clyde_is_large_enough():
    """Slutade båten längst upp i firthen räcker havet till, och servern håller det öppet (`nybat.can_avoid`): 30 nm håller då, utan att
    båtarna hamnar på varandra."""
    for seed in range(1, 5):
        sea, games = _room(CLYDE, seed)
        for n in range(2):
            sea.world.mission.setdefault("avoid", {})[games[n].boat.id] = [23.0, 31.0]
            sea.wake(n, fresh=True)
            s = games[n].boat.state
            assert distance(s.x, s.y, 23.0, 31.0) >= AVOID_NM, (seed, n)
        assert _apart(sea.world.boats) >= FLOOR_NM, seed


def test_a_patrol_boat_somebody_has_orders_to_follow_stays():
    sea, games, patrol, _ = _blocked(quiet=True)
    w, theatre, v = sea.world, games[0].scenario.theatre, patrol.vessels[0]
    sea.wake(0, fresh=True, stay=True)
    b = games[0].boat
    b.state.x, b.state.y = 12.0, 1.5
    theatre.assignment(b).task = theatre._own(w, b, FOLLOW, [v], w.time + 3 * 3600)
    assert unnoticed(w, v, None)
    sea.wake(1, fresh=True)
    assert v in w.contacts and patrol in theatre.patrols


@pytest.mark.parametrize("depth,noticed", [(9.0, True), (80.0, False)])
def test_a_patrol_boat_whose_radar_a_player_can_pick_up_stays(depth, noticed):
    """Radarvarnaren går på periskopdjup och tar en radar på 30 nm, långt utanför sikten."""
    sea, games, patrol, _ = _blocked(quiet=True)
    w, v = sea.world, patrol.vessels[0]
    v.has_radar = True
    sea.wake(0, fresh=True, stay=True)
    st = games[0].boat.state
    st.x, st.y, st.depth = 12.0, 1.5, depth
    assert unnoticed(w, v, None) is not noticed
    sea.wake(1, fresh=True)
    assert (v in w.contacts) is noticed
