"""Buggjakt (sensorer): regressionstester."""
import random

from sim.events import BearingObserved, ContactDetected
from sim.game import Game
from sim.reports import Quality
from sim.scenario import build_scenario
from sim.stations.plot import PlotTeam
from sim.tma import BearingObs


def _clyde_with(designation: str, classification: str):
    g = Game(build_scenario("clyde-in", random.Random(1)), seed=1, warm_up=False)
    plot = g.station(PlotTeam)
    now = g.world.time
    ox, oy = g.own_position_estimate()
    c = g.world.own.state.course
    g.bus.publish(ContactDetected(now, designation, 45.0, classification, Quality.GOD))
    for i in range(40):
        t = now - 400 + i * 10
        g.bus.publish(BearingObserved(t, BearingObs(t, 45.0 + 0.02 * i, 1.0, ox, oy, c,
                                                    designation=designation)))
    tr = g.knowledge.tracks[designation]
    plot._resolve(tr)
    plot._last_leg_t = -10**9      # LEG_GAP_S har gått (tystnaden före vakthavandes initiativ)
    return g, plot, tr


def test_idle_leg_not_proposed_on_recording_target():
    """Plottets tomgångsförslag föreslår inget ben bort från bandets mål (som update() redan)."""
    g, plot, tr = _clyde_with("S-9", "Polarisubåt i ytläge")
    assert plot._recording_target(tr)
    assert "inspelning" in g.knowledge.order_tasks
    assert not [p for p in plot.idle_proposals() if p.key == "idle_turnS-9"]


def test_idle_leg_still_proposed_on_other_contact():
    """Kontroll: samma läge med en kontakt som inte är bandets mål ger ett benförslag."""
    g, plot, tr = _clyde_with("S-9", "Handelsfartyg")
    assert not plot._recording_target(tr)
    assert [p for p in plot.idle_proposals() if p.key == "idle_turnS-9"]


def test_idle_leg_not_proposed_on_convoy_sibling(monkeypatch):
    """Bara konvojens första fartyg får benförslag, också på vakthavandes initiativ."""
    g, plot, tr = _clyde_with("S-9", "Handelsfartyg")
    monkeypatch.setattr(plot, "_convoy_sibling", lambda t: t.designation == "S-9")
    assert not [p for p in plot.idle_proposals() if p.key == "idle_turnS-9"]
