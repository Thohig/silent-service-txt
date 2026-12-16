"""Buggjakt (navigatören): styruppdrag som beordrar fart medan vi ligger på botten lättar först."""
import random
from types import SimpleNamespace

import pytest

from sim.events import ContactDetected, ReportDelivered
from sim.game import Game
from sim.reports import Quality
from sim.scenario import build_scenario
from sim.stations import NavigationStation
from sim.tma import BearingObs


def _game_on_bottom(seed=3):
    """Kuba, ubåten satt på botten direkt (snabbt: ingen färd till banken)."""
    g = Game(build_scenario("kuba", random.Random(seed)), seed=seed)
    reports = []
    g.bus.subscribe(ReportDelivered, lambda e: reports.append(e.report))
    own = g.world.own
    own.state.halt()
    own.sys.on_bottom = own.sys.bottom_contact = True
    return g, reports


def _follow_s9(g):
    g.bus.publish(ContactDetected(g.now, "S-9", 90.0, "ytfartyg"))
    g.tick()
    st = g.world.own.state
    tr = g.knowledge.track("S-9")
    tr.observations.append(BearingObs(g.now, 90.0, 2.0, st.x, st.y, st.course, 10.0, "S-9"))
    tr.solution = SimpleNamespace(quality=Quality.GOD, t=g.now, speed=6.0)
    g.command("följ S-9")
    tr.solution = None
    return tr


def test_follow_on_the_bottom_lifts_us_off():
    g, reports = _game_on_bottom()
    _follow_s9(g)
    own = g.world.own
    assert own.state.ordered_speed == 6
    assert not own.sys.on_bottom and not own.sys.settle
    for _ in range(30):
        g.tick()
    types = [r.type for r in reports]
    assert "nav.settle.lift" in types and "nav.follow" in types
    assert types.index("nav.settle.lift") < types.index("nav.follow")   # lättar, sedan kvittensen


def test_steering_speed_zero_does_not_lift():
    g, reports = _game_on_bottom()
    nav = g.station(NavigationStation)
    nav._order_ahead(0)
    assert g.world.own.sys.on_bottom
    nav._order_ahead(3.0)
    assert not g.world.own.sys.on_bottom and g.world.own.state.ordered_speed == 3.0


@pytest.mark.slow
def test_follow_after_settling_on_the_bank_moves_us():
    from test_seabed import _on_bank, _settle
    g, reports = _on_bank()
    _settle(g)
    own = g.world.own
    assert own.sys.on_bottom
    tr = _follow_s9(g)
    s = own.state
    x, y = s.x, s.y
    for _ in range(300):
        if g.now % 15 == 0:
            tr.observations.append(BearingObs(g.now, 90.0, 2.0, s.x, s.y, s.course, 10.0, "S-9"))
        g.tick()
    assert not own.sys.on_bottom
    assert s.speed > 2 and (s.x, s.y) != (x, y)
    assert any(r.type == "nav.settle.lift" for r in reports)
