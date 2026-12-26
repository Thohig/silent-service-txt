"""Bombade på grunt vatten i världens hav (AN1:s punkt 2, "fara utan råd"): inte till botten bland laddningarna, upp från den där språnget
inte går, och en gir när djupet och farten redan är rätt. Och helikoptern som doppar nära håller rapporten (HE1)."""
import random

import pytest

from sim.events import ChargeHeard, HuntSigns
from sim.game import Game
from sim.geo import angle_diff
from sim.reports import Quality
from sim.scenario import build_scenario
from sim.stations.base import Station
from sim.stations.engineering import EngineeringStation
from sim.stations.evasion import JINK_AGAIN_S, JINK_DEG
from sim.stations.navigation import NavigationStation
from sim.stations.navigation.bottom import CHARGED_LATELY_S
from sim.stations.officer import OfficerStation
from sim.stations.sonar_room import SonarRoom


def _game(monkeypatch, world=True, limit=90.0, depth=85.0, speed=7.0, seed=1):
    g = Game(build_scenario("jagad", random.Random(seed)), seed=seed, warm_up=False)
    monkeypatch.setattr(Station, "in_world", property(lambda self: world))
    g.world.ais.clear()
    g.world.contacts.clear()
    nav, st = g.station(NavigationStation), g.boat.state
    monkeypatch.setattr(nav, "depth_limit", lambda *a, **k: limit)
    st.depth = st.ordered_depth = depth
    st.speed = st.ordered_speed = speed
    st.course = st.ordered_course = 90.0
    g.boat.sys.propulsion = "turbine"
    return g


def _bombed(g, near=True):
    g.bus.publish(HuntSigns(g.now, "ping"))
    g.bus.publish(ChargeHeard(g.now, True, Quality.GOD, near, "sonar", 90.0))


@pytest.mark.parametrize("world", [True, False])
def test_not_to_the_bottom_while_the_charges_fall_a_little_way_off(monkeypatch, world):
    """Fyrarna frö 9: laddningarna föll en bit bort två minuter tidigare, och navigatören bad oss avbryta undanmanövern och lägga oss vid vraket."""
    g = _game(monkeypatch, world)
    nav, k, wreck = g.station(NavigationStation), g.knowledge, object()
    nav._dive_forbidden_here, k.threat_held, nav._wreck_proposal = lambda: False, lambda: True, lambda: wreck
    _bombed(g, near=False)
    assert nav._settle_proposal() is (None if world else wreck)
    g.world.time += CHARGED_LATELY_S + 1
    g.bus.publish(HuntSigns(g.now, "ping"))
    assert nav._settle_proposal() is wreck


@pytest.mark.parametrize("power", [True, False])
def test_bombed_on_the_bottom_in_shallow_water_the_engineer_lifts(monkeypatch, power):
    for world in (True, False):
        g = _game(monkeypatch, world, speed=0.0)
        eng, sys = g.station(EngineeringStation), g.boat.sys
        sys.on_bottom = True
        monkeypatch.setattr(type(g.boat), "power", property(lambda self: power), raising=False)
        found = eng._lift_order()
        if not world:
            assert found is None
            continue
        order, data = found
        assert data["depth"] <= 90 and data["speed"] > 0 and ("turbin" in order) is power
        for part in order.split(", "):
            assert g.registry.parse(part) is not None, part


def test_deep_and_fast_enough_a_turn_out_of_the_pattern_and_not_again_at_once(monkeypatch):
    for seed in range(1, 5):
        g = _game(monkeypatch, seed=seed)
        off = g.station(OfficerStation)
        nav = off._nav()
        monkeypatch.setattr(nav, "course_safe", lambda c: True)
        monkeypatch.setattr(nav, "chart_ahead", lambda c: None)
        monkeypatch.setattr(off._sonar(), "pinger_bearing", lambda: 60.0)
        monkeypatch.setattr(off._sonar(), "evasive_target", lambda: None)
        monkeypatch.setattr(g.station(EngineeringStation), "sprint", lambda **k: None)
        _bombed(g)
        order, data = off._shake_plan("charges")
        assert order == f"kurs {data['course']:03d}" and abs(angle_diff(data["course"], 90.0)) >= JINK_DEG
        assert abs(angle_diff(data["course"], 240.0)) <= 5            # rakt bort från den som pingar
        off._jinked_t = g.now
        assert off._shake_plan("charges") is None
        g.world.time += JINK_AGAIN_S
        monkeypatch.setattr(nav, "course_safe", lambda c: False)      # land åt alla håll: ingen gir
        assert off._shake_plan("charges") is None


# --- helikoptern och rapporten (HE1) -----------------------------------------------------------------
def _reporting(monkeypatch, world=True, tasks=("rapport",), until=None):
    from sim.stations.radio import RadioStation
    g = _game(monkeypatch, world, depth=85.0, speed=4.0)
    radio, k = g.station(RadioStation), g.knowledge
    monkeypatch.setattr(radio, "_task_target", lambda: ("S-1", Quality.GOD))
    for name in ("_too_near_to_report", "_attacking", "_iced_over"):
        monkeypatch.setattr(radio, name, lambda *a: False)
    k.order_tasks, k.order_until = frozenset(tasks), until
    asked = []
    monkeypatch.setattr(radio, "suggest", lambda key, type, data=None, order="", **kw: asked.append((key, order)) or True)

    def up():
        """Föreslår radion vägen upp nu, när jakten (`hunted`) inte längre håller den?"""
        asked.clear()
        monkeypatch.setattr(k, "hunted", lambda *a, **kw: False)
        radio._task_report_advice()
        return ("task_report_up", "periskopdjup") in asked
    return g, up


def _dip(g, near=True, bearing=40.0):
    from sim.sonar import TransientHeard
    from sim.stations.sonar_room import PING_NEAR_RL
    g.station(SonarRoom)._on_sound(TransientHeard("dip_ping", bearing, 60.0, None, rl=PING_NEAR_RL + (5 if near else -20)))


def test_the_report_waits_while_a_helicopter_dips_near_but_never_for_long(monkeypatch):
    from sim.stations.sonar_room import DIP_FRESH_S, HELO_MAX_S, HELO_NEAR_S
    g, up = _reporting(monkeypatch)
    assert up()
    _dip(g, near=False)
    assert up()                                         # långt bort: ingen väntan
    _dip(g)
    assert not up()
    g.world.time += HELO_NEAR_S + 1
    assert up()                                         # tyst längre än mellan två dopp
    t0 = g.now
    _dip(g)
    assert not up()
    while g.now - t0 < 2 * HELO_MAX_S:                  # samma helikopter doppar om och om igen: väntan tar slut
        g.world.time += 240
        _dip(g)
    assert up()
    g.world.time += DIP_FRESH_S + 1                     # … och en ny räknas för sig
    _dip(g)
    assert not up()


def test_the_report_does_not_wait_for_the_helicopter_when_the_clock_does_not(monkeypatch):
    for kw in ({"world": False}, {"tasks": ("rapport", "duell")}, {"until": 1800}):
        g, up = _reporting(monkeypatch, **kw)
        _dip(g)
        assert up(), kw
