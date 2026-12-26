"""Bombade på grunt vatten i världens hav (AN1:s punkt 2, "fara utan råd"): inte till botten bland laddningarna, och upp från den där
språnget inte går."""
import random

import pytest

from sim.events import ChargeHeard, HuntSigns
from sim.game import Game
from sim.reports import Quality
from sim.scenario import build_scenario
from sim.stations.base import Station
from sim.stations.engineering import EngineeringStation
from sim.stations.navigation import NavigationStation
from sim.stations.navigation.bottom import CHARGED_LATELY_S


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


@pytest.mark.parametrize("limit, lifts", [(45.0, False), (50.0, False), (60.0, True), (90.0, True)])
def test_the_lift_is_never_an_order_that_the_watch_officer_refuses(monkeypatch, limit, lifts):
    from sim.stations.officer import OfficerStation
    g = _game(monkeypatch, limit=limit, speed=0.0)
    g.boat.sys.on_bottom = True
    _bombed(g)
    found = g.station(EngineeringStation)._lift_order()
    assert (found is not None) is lifts and not (found and g.station(OfficerStation).vetoes(found[0]))


@pytest.mark.parametrize("world", [True, False])
def test_no_sprint_while_we_are_settling(monkeypatch, world):
    g = _game(monkeypatch, world, limit=300.0)
    g.boat.sys.settle = True
    assert g.station(EngineeringStation).sprint() is None
