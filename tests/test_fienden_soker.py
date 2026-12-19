"""Fienden söker (M3b 3.11, `campaign.WorldTheatre._search`, `enemy.RingSearch`): efter en pejling eller en sänkning
söker en jaktgrupp i en växande ring kring fiendens bild av platsen och ger upp efter beredskapens tid."""
import random

import pytest

from sim.enemy import DestroyerAI, Datum, RingSearch
from sim.entities import Emission, Vessel
from sim.game import Game
from sim.geo import angle_diff, distance
from sim.scenario import build_scenario
from sim.ship import ShipState


def _game(seed: int = 1, key: str = "karibien") -> Game:
    return Game(build_scenario(key, random.Random(seed)), seed=seed)


def _destroyer(x: float = 0.0, y: float = 0.0) -> DestroyerAI:
    v = Vessel("X1", "destroyer", ShipState(x=x, y=y, course=0.0, speed=12.0, turn_rate=2.0, accel=0.3,
                                             max_speed=32), side="enemy")
    return DestroyerAI(v, random.Random(1))


def _send(g: Game, x: float, y: float, duration: float = 60.0) -> None:
    """En sändning från (x, y) som pejlas (60 s: alltid)."""
    g.world.emissions.append(Emission("hf", x, y, g.boat.id, g.now, duration=duration))
    g.scenario.theatre._hunt_consequences(g.world)


def test_the_ring_grows_with_time_up_to_its_limit_and_starts_over_round_a_lost_contact():
    rs = RingSearch(10.0, 10.0, t0=100, r0=2.0, grow_kn=4.0, r_max=12.0)
    assert rs.radius(0) == 2.0 and rs.radius(100) == 2.0
    assert rs.radius(100 + 3600) == pytest.approx(6.0)
    assert rs.radius(100 + 10 * 3600) == 12.0
    x0, y0, x1, y1 = rs.box(100 + 3600)
    assert (x1 - x0) / 2 == pytest.approx(7.0) and (x0 + x1) / 2 == pytest.approx(10.0)
    rs.restart(20.0, 5.0, 5000)
    assert (rs.x, rs.y, rs.t0) == (20.0, 5.0, 5000) and rs.radius(5000) == pytest.approx(1.0)


def test_a_destroyer_on_the_ring_steers_along_it_in_its_own_direction():
    for turn in (1, -1):
        ai = _destroyer(0.0, 5.0)          # 5 nm norr om mitten, på ringen
        ai.search = RingSearch(0.0, 0.0, t0=0, r0=5.0, grow_kn=0.0, turn=turn)
        ai._ring(0)
        c = ai.vessel.state.ordered_course
        assert abs(angle_diff(c, 90.0 if turn == 1 else 270.0)) < 30.0      # tvärs, medurs österut
        assert ai.box == ai.search.box(0)
    ai = _destroyer(0.0, 1.0)              # innanför: utåt mot ringen
    ai.search = RingSearch(0.0, 0.0, t0=0, r0=5.0, grow_kn=0.0)
    ai._ring(0)
    assert abs(angle_diff(ai.vessel.state.ordered_course, 0.0)) < 30.0


def test_only_the_world_patrols_destroyers_run_in_faster_than_the_submarine():
    from sim.enemy import OVERTAKE_AFTER_S
    ai = _destroyer()
    ai.datum = Datum(1.0, 1.0, 200.0, 0.1, 0, vx=13.0, vy=0.0)
    assert ai._attack_speed(0) == DestroyerAI.SPEED_ATTACK        # scenarierna: som förut
    assert ai._attack_speed(10**5) == DestroyerAI.SPEED_ATTACK and "held_t" not in vars(ai)
    ai.overtake_kn = 12.0
    assert ai._attack_speed(100) == DestroyerAI.SPEED_ATTACK      # först efter en stund utan att komma åt
    assert ai._attack_speed(100 + OVERTAKE_AFTER_S) == pytest.approx(25.0)
    ai.datum = Datum(1.0, 1.0, 200.0, 0.1, 0, vx=30.0, vy=0.0)
    assert ai._attack_speed(100 + OVERTAKE_AFTER_S) == ai.vessel.state.max_speed


def test_after_a_bearing_the_hunting_group_searches_round_the_enemys_fix_until_readiness_lets_it_go():
    from sim.campaign import OVERTAKE_KN, SEARCH_BASE_S, SEARCH_PER_LEVEL_S
    g = _game(1)
    th = g.scenario.theatre
    o = g.boat.state
    _send(g, o.x, o.y)
    assert len(th.hunters) == 1 and th.readiness.log[-1][1] == "pejlad"
    grp = th.hunters[0]
    level = th.readiness.at(g.now)
    assert grp.until == g.now + int(SEARCH_BASE_S + SEARCH_PER_LEVEL_S * level)
    rings = [ai.search for ai in grp.ais]
    assert all(r is not None for r in rings) and {r.turn for r in rings} == {1, -1}
    cx, cy = rings[0].x, rings[0].y
    assert (cx, cy) != (o.x, o.y)                  # fiendens fix, inte vårt sanna läge
    assert grp.ais[0].datum.x == cx and grp.ais[0].datum.y == cy
    assert all(ai.overtake_kn == OVERTAKE_KN for ai in grp.ais)


def test_a_new_bearing_moves_the_search_of_the_group_already_out_and_keeps_it_longer():
    g = _game(2)
    th = g.scenario.theatre
    o = g.boat.state
    _send(g, o.x, o.y)
    grp = th.hunters[0]
    until = grp.until
    g.world.time += 1800
    _send(g, o.x + 10.0, o.y + 5.0)
    assert len(th.hunters) == 1 and grp.until > until
    assert all(distance(ai.search.x, ai.search.y, o.x + 10.0, o.y + 5.0) < 10.0 for ai in grp.ais)
    assert all(ai.search.t0 == g.now for ai in grp.ais)
    assert g.world.mission["war_search_moved"] == 1


def test_a_sinking_brings_a_hunting_group_to_where_the_ship_went_down():
    g = _game(3)
    th = g.scenario.theatre
    for _ in range(30):
        g.tick()
    assert not th.hunters
    v = next(c for c in g.world.contacts if c.side == "enemy" and c.is_ship and not c.sunk)
    v.sunk = True
    for _ in range(20):
        g.tick()
    assert th.readiness.log[-1][1] == "sänkt"
    assert len(th.hunters) == 1
    rs = th.hunters[0].ais[0].search
    assert (rs.x, rs.y) == (v.state.x, v.state.y)


def test_the_old_war_patrol_keeps_its_hunting_group_as_before():
    g = _game(1, "krig")
    th = g.scenario.theatre
    o = g.boat.state
    g.world.emissions.append(Emission("hf", o.x, o.y, g.boat.id, g.now, duration=60.0))
    th._hunt_consequences(g.world)
    assert th.hunters
    assert all(ai.search is None and ai.overtake_kn is None for grp in th.hunters for ai in grp.ais)


@pytest.mark.slow
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_the_search_widens_outward_and_the_group_gives_up_when_its_time_is_out(seed):
    """Båten långt bort: jaktgruppen söker utåt kring fixet (avståndet till mitten växer med ringen) och går hem."""
    g = _game(seed)
    th = g.scenario.theatre
    o = g.boat.state
    fx, fy = 15.0, 15.0
    _send(g, fx, fy)
    o.x, o.y = 55.0, 55.0                       # båten är inte där fienden söker
    grp = th.hunters[0]
    dists = {}
    for _ in range(grp.until - g.now + 1200):
        g.tick()
        if g.now % 600 == 0 and not grp.leaving:
            dists[g.now] = [distance(fx, fy, v.state.x, v.state.y) for v in grp.vessels]
            rs = grp.ais[0].search
            if g.now - rs.t0 > 2 * 3600:        # framme sedan länge: på ringen
                r = rs.radius(g.now)
                assert all(abs(d - r) < 2.5 for d in dists[g.now]), (g.now, r, dists[g.now])
    ts = sorted(dists)
    late = [t for t in ts if t - ts[0] > 7200]
    assert late and max(dists[late[-1]]) > max(dists[late[0]]) - 0.5
    assert grp.leaving and all(ai.search is None for ai in grp.ais)
