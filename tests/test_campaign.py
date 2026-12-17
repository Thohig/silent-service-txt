"""Krigsskådeplatsen i världen (`sim/campaign.py`) och världspatrullen (`scenario/varld.py`), M3."""
import random

import pytest

from sim.campaign import WorldTheatre
from sim.events import ReportDelivered
from sim.game import Game
from sim.scenario import build_scenario


def _game(seed: int = 1) -> Game:
    return Game(build_scenario("karibien", random.Random(seed)), seed=seed)


def _run(g: Game, seconds: int, yes: bool = False) -> None:
    """Spela `seconds` s; `yes`: ja 20 s efter varje förslag (ja-boten)."""
    due: list[int] = []
    if yes:
        g.bus.subscribe(ReportDelivered, lambda e: e.report.kind == "suggest" and due.append(g.now + 20))
    for _ in range(seconds):
        if g.over:
            break
        g.tick()
        if due and g.now >= due[0]:
            due.pop(0)
            if g.active_suggestion():
                g.command("ja")


def _telegrams(g: Game) -> list[str]:
    from sim.stations.radio.station import RadioStation
    return g.station(RadioStation).delivered


def _moves(g: Game) -> list:
    th = g.scenario.theatre
    return [(t.n, t.kind, t.t_spawn, round(t.targets[0].state.x, 6) if t.t_spawn == 0 else None)
            for t in th.tasks]


def test_the_world_patrol_is_open_ended_and_starts_with_traffic_on_its_routes():
    g = _game(1)
    th = g.scenario.theatre
    assert isinstance(th, WorldTheatre) and g.world.open_ended and g.world.size_nm == 60.0
    assert "patrull" in g.knowledge.order_tasks and g.scenario.known_positions == []
    # det som avgick före start är redan på väg: något rör sig i området från början (alla frön)
    for seed in range(6):
        assert build_scenario("karibien", random.Random(seed)).theatre.tasks, f"frö {seed}"


def test_the_boat_does_not_start_next_to_the_enemy():
    from sim.geo import distance
    from sim.scenario.varld import START_CLEAR_NM
    for seed in range(12):
        sc = build_scenario("karibien", random.Random(seed))
        o = sc.world.boats[0].state
        assert all(distance(o.x, o.y, v.state.x, v.state.y) >= START_CLEAR_NM
                   for v in sc.world.enemy_ships), f"frö {seed}"


def test_what_moves_follows_the_calendar_not_the_boat():
    """Samma frö med båten i ett annat hörn: samma konvojer, samma tider och samma startlägen."""
    a, b = _game(2), _game(2)
    b.boat.state.x, b.boat.state.y = 3.0, 57.0
    _run(a, 6 * 3600)
    _run(b, 6 * 3600)
    assert _moves(a) == _moves(b) and len(_moves(a)) >= 3


def test_the_staff_gives_what_the_boat_can_reach_and_numbers_it_for_the_boat():
    g = _game(1)
    th = g.scenario.theatre
    _run(g, 2 * 3600, yes=True)
    a = th.assignment(g.boat)
    given = [t for t in th.tasks if t.n in a.given]
    assert given, "staben gav ingen uppgift fast konvojer går genom området"
    first = given[0]
    assert first.n > 1 and first.result is None             # rörelsens nummer är inte båtens
    tasks = [m for m in _telegrams(g) if "UPPGIFT" in m]
    assert tasks and "UPPGIFT 1." in tasks[0] and "KONVOJ" in tasks[0] or "STYRKA" in tasks[0]
    assert "anfall" in g.knowledge.order_tasks or "rapport" in g.knowledge.order_tasks or \
        "foto" in g.knowledge.order_tasks


def test_what_has_left_the_area_is_taken_out_of_the_world():
    g = _game(3)
    th = g.scenario.theatre
    _run(g, 12 * 3600)
    gone = [t for t in th.tasks if t.result == "borta"]
    assert gone and any(t.removed for t in gone)
    for t in gone:
        if t.removed:
            assert not any(v in g.world.contacts for v in t.vessels)


@pytest.mark.slow
def test_the_boat_is_recalled_when_its_torpedoes_are_nearly_out():
    """Torpederna nästan slut för båten: staben kallar hem den vid nästa tillfälle, och ordern blir ut."""
    g = _game(4)
    th = g.scenario.theatre
    th._torpedoes[g.boat.id] = [f"T{i}" for i in range(13)]
    _run(g, 6 * 3600, yes=True)
    a = th.assignment(g.boat)
    assert a.recall_queued and a.recalled and a.task is None
    assert "ut" in g.knowledge.order_tasks and g.recalled()
    assert any("PATRULLEN ÄR SLUT" in m for m in _telegrams(g))
