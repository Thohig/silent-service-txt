"""Buggjakt i scenarierna: regressionstester för det som var fel."""
from __future__ import annotations

import random

import pytest

from sim.events import ReportDelivered
from sim.foxtrot import Foxtrot
from sim.game import Game
from sim.helo import HeloPatrol
from sim.scenario import build_scenario


def _b36(sc):
    return next(v for v in sc.world.contacts if isinstance(v, Foxtrot))


def _helo_draw(sc) -> float:
    helos = next(sp for sp in sc.world.spawners if isinstance(sp, HeloPatrol))
    return random.Random(helos.rng.random()).random()


def test_b36_follows_the_seed():
    """B-36:s läge och stabens läge i radiogrammet följde inte fröet (fast strängslump)."""
    places = set()
    waypoints = set()
    for seed in (1, 2, 3, 42):
        sc = build_scenario("kuba", random.Random(seed))
        b = _b36(sc)
        places.add((round(b.state.x, 3), round(b.state.y, 3), round(b.state.course, 1)))
        waypoints.add(sc.radio_messages[0].waypoint)
    assert len(places) == 4
    assert len(waypoints) == 4
    # samma frö: samma B-36
    a, b = (_b36(build_scenario("kuba", random.Random(7))) for _ in range(2))
    assert (a.state.x, a.state.y, a.state.course) == (b.state.x, b.state.y, b.state.course)


@pytest.mark.parametrize("key", ["kuba", "jagad", "krig"])
def test_helicopters_follow_the_seed(key):
    """Helikoptrarnas slump (första ankomst, pauser) var densamma i alla spel."""
    draws = {_helo_draw(build_scenario(key, random.Random(seed))) for seed in (1, 2, 3)}
    assert len(draws) == 3
    assert _helo_draw(build_scenario(key, random.Random(5))) == \
        _helo_draw(build_scenario(key, random.Random(5)))


def test_kuba_windows_close_before_patrol_end():
    """Det tredje sambandstillfället öppnade i samma tick som patrullen tog slut."""
    sc = build_scenario("kuba", random.Random(1))
    assert len(sc.radio_windows) == len(sc.radio_messages) == 3
    for w0 in sc.radio_windows:
        assert w0 + sc.radio_window_len <= sc.world.patrol_end


def test_ovning_kort_journal_matches_clock():
    """Vaktjournalen sa 11.10 men klockan var 10.04 vid överlämnandet, efter avgång 10.00."""
    sc = build_scenario("ovning-kort", random.Random(3))
    assert sc.world.env.clock_start == sc.start_clock
    c = sc.start_clock + sc.warmup.seconds
    assert f"VAKTJOURNALEN, {c // 3600:02d}.{c % 3600 // 60:02d}:" in sc.secret_order
    assert sc.start_clock > 10 * 3600 + 30 * 60        # ordern: lämna Poljarnyj kl 10.00


@pytest.mark.slow
def test_konvoj_mot_retries_target_after_neutral_warning():
    """Frö 3: alla stora fartyg hade ett neutralt i banan en gång och prövades aldrig igen."""
    sc = build_scenario("konvoj-mot", random.Random(3))
    g = Game(sc, seed=3, warm_up=False)
    g.warm_up()
    assert g.world.mission.get("hostile_act")
    said = []
    g.bus.subscribe(ReportDelivered, lambda e: said.append(e.report.type))
    for _ in range(10):
        g.tick()
    assert "off.salvo_away" in said and "off.no_salvo" not in said


@pytest.mark.slow
def test_konvoj_mot_without_salvo_says_so():
    """Frö 11: vakten fick aldrig skjuta; ordern påstod ändå att torpederna var på väg."""
    sc = build_scenario("konvoj-mot", random.Random(11))
    g = Game(sc, seed=11, warm_up=False)
    g.warm_up()
    if g.world.mission.get("hostile_act"):
        pytest.skip("vakten sköt i detta frö")
    said = []
    g.bus.subscribe(ReportDelivered, lambda e: said.append(e.report.type))
    for _ in range(10):
        g.tick()
    assert "off.no_salvo" in said and "off.salvo_away" not in said


def test_konvoj_mot_order_says_nothing_of_the_salvo_before_the_watch():
    """Gränssnittet skriver ut game.secret_order innan uppvärmningen körts (ui/app.py, _begin):
    ordern påstod att salvan var skjuten innan vakten ens försökt."""
    g = Game(build_scenario("konvoj-mot", random.Random(11)), seed=11, warm_up=False)
    text = g.secret_order
    assert "VAKTJOURNALEN" in text
    assert "SALVA" not in text and "TORPEDERNA" not in text
