"""Ordern `under skiktet` (knappen i instrumentvyn): kaptenen säger vart, sonar väljer djupet ur språngskiktet, botten
och skrovet. Den blir en vanlig djuporder, och sonar säger varför när det inte går."""
import random

import pytest

from sim import phrases
from sim.events import ReportDelivered
from sim.game import Game, build_registry
from sim.scenario import build_scenario, default_scenario
from sim.stations import DEFAULT_STATIONS, NavigationStation
from sim.stations.sonar_room import LAYER_CLEAR_M, BelowLayer, SonarRoom

LAYER = 60.0


def _game(depth=40.0, seed=3, scenario=None):
    g = Game(scenario or default_scenario(random.Random(seed)), seed=seed)
    g.boat.state.depth = depth
    g.boat.state.order_depth(depth)
    reports = []
    g.bus.subscribe(ReportDelivered, lambda e: reports.append(e.report))
    return g, reports


def _said(g, reports, order="under skiktet", seconds=25):
    reports.clear()
    g.command(order)
    for _ in range(seconds):
        g.tick()
    return {r.type: r for r in reports}


@pytest.mark.parametrize("text", ["under skiktet", "gå under skiktet", "gå ned under skiktet", "under språngskiktet"])
def test_the_order_parses(text):
    assert build_registry(DEFAULT_STATIONS).parse(text) == BelowLayer()


def test_sonar_picks_the_depth_and_the_navigator_answers_as_for_a_depth_order():
    g, reports = _game()
    said = _said(g, reports)
    assert g.boat.state.ordered_depth == LAYER + 60
    assert "Språngskiktet ligger på 60 meter. 120 meter" in said["sonar.layer.go"].text
    assert any(t.startswith("nav.") for t in said)
    assert g.station(SonarRoom)._under is None              # inget kvar till nästa djuporder
    assert "sonar.layer.go" not in _said(g, reports, "djup 130")


def test_the_navigator_answers_the_same_as_for_the_written_depth():
    a, ra = _game()
    b, rb = _game()
    one, two = _said(a, ra), _said(b, rb, "djup 120")
    nav = {k: r.text for k, r in one.items() if k.startswith("nav.")}
    assert nav and nav == {k: r.text for k, r in two.items() if k.startswith("nav.")}


@pytest.mark.parametrize("bottom, limited", [(150, False), (120, True), (85, None)])
def test_the_bottom_limits_the_depth(monkeypatch, bottom, limited):
    g, reports = _game()
    monkeypatch.setattr(NavigationStation, "known_bottom", lambda self: (float(bottom), 0.0, True))
    limit = g.station(NavigationStation).depth_limit()
    said = _said(g, reports, seconds=15)
    if limited is None:                                 # inte plats nog under skiktet
        assert limit < LAYER + LAYER_CLEAR_M
        assert g.boat.state.ordered_depth == 40
        assert "för grunt" in said["sonar.layer.refused"].text
    else:
        assert (limit < LAYER + 60) is limited
        assert g.boat.state.ordered_depth == min(LAYER + 60, limit)
        assert "sonar.layer.go" in said


def test_a_damaged_hull_says_no():
    g, reports = _game()
    g.boat.test_depth = lambda: 90.0
    said = _said(g, reports, seconds=15)
    assert "Skrovet tål inte" in said["sonar.layer.refused"].text
    assert g.boat.state.ordered_depth == 40


def test_already_below_changes_nothing():
    g, reports = _game(150.0)
    said = _said(g, reports)
    assert "redan under" in said["sonar.layer.already"].text
    assert g.boat.state.ordered_depth == 150
    g, reports = _game()
    g.command("djup 100")
    said = _said(g, reports)
    assert "redan på väg ned till 100" in said["sonar.layer.already"].text
    assert g.boat.state.ordered_depth == 100


def test_the_emergency_blow_is_the_navigators_answer_alone():
    g, reports = _game()
    g.boat.sys.blowing = True
    g.boat.state.order_depth(0)
    said = _said(g, reports, seconds=10)
    assert "nav.depth.blowing" in said and "sonar.layer.go" not in said


@pytest.mark.parametrize("damage", ["steam_leak", "propulsion"])
def test_the_status_carries_the_speed_the_navigator_accepts(damage):
    g, reports = _game()
    if damage == "steam_leak":
        g.boat.sys.steam_leak = True
    else:
        g.boat.sys.health["propulsion"] = 0.4
    top = int(g.status().max_speed)                     # fartmätaren och telegrafen i klienten avrundar nedåt
    assert g.status().max_speed == g.boat.max_speed() < 28
    assert "nav.limit" in _said(g, reports, f"fart {top + 1}", seconds=10)
    assert "nav.limit" not in _said(g, reports, f"fart {top}", seconds=10)
    assert g.boat.state.ordered_speed == top


def test_no_layer_under_the_ice_and_none_on_the_bottom():
    g, reports = _game(100.0, scenario=build_scenario("arktis", random.Random(3)))
    said = _said(g, reports)
    assert "inget språngskikt" in said["sonar.layer.refused"].text
    assert g.boat.state.ordered_depth == 100
    g, reports = _game()
    g.boat.sys.on_bottom = True
    assert "på botten" in _said(g, reports, seconds=10)["sonar.layer.refused"].text


def test_the_question_in_the_fjord_is_asked_as_for_a_depth_order(monkeypatch):
    g, _ = _game()
    monkeypatch.setattr(NavigationStation, "_dive_forbidden_here", lambda self: True)
    g.command("under skiktet")
    assert g.boat.state.ordered_depth == 40
    assert g.active_question() is not None
    g.command("ja")
    assert g.boat.state.ordered_depth == LAYER + 60


def test_every_answer_has_russian_speech():
    for why in ("none", "bottom", "shallow", "hull"):
        d = {"why": why, "layer": LAYER}
        assert phrases.PHRASES["sonar.layer.refused"](d)
        assert not any("a" <= c.lower() <= "z" for c in phrases.RU_PHRASES["sonar.layer.refused"](d))
