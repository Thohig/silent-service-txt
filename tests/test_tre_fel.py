"""Tre fel i besättningens råd som botkaptenen hittade (2026-12-22): "lämna platsen" räknar med botten, farten som
avbryter nedläggningen på botten tar med sig ett säkert djup, och navigatören föreslår inte botten när de redan har oss."""
import random

import pytest

from sim.events import ContactDetected, ReportDelivered
from sim.game import Game
from sim.ownship import PERISCOPE_DEPTH
from sim.scenario import build_scenario
from sim.seabed import Seabed
from sim.stations import NavigationStation
from sim.stations.navigation.common import SHOAL_MARGIN_M
from sim.stations.radio.station import RadioStation


def _game(depth: float, key: str = "karibien", chart: float | None = None, own_depth: float = 18.0) -> tuple[Game, list]:
    """Båten över en flat botten på `depth` m; kortet visar detsamma, eller `chart`."""
    g = Game(build_scenario(key, random.Random(1)), seed=1)
    g.world.env.seabed = Seabed(depth)
    g.knowledge.bathymetry = Seabed(chart or depth)
    g.world.env.current_kn = 0.0
    s = g.boat.state
    s.depth = s.ordered_depth = own_depth
    reports: list = []
    g.bus.subscribe(ReportDelivered, lambda e: reports.append(e.report))
    return g, reports


def _leave(g: Game, reports: list):
    """Rapporten sänds på riktigt; radions förslag efteråt."""
    g.command("sänd kort rapport")
    for _ in range(90):
        g.tick()
    assert g.station(RadioStation).sent
    return next(r for r in reports if r.type == "radio.suggest.leave")


# --- 1: radions "lämna platsen" ------------------------------------------------------------
def test_the_radio_leaves_the_place_under_the_layer_where_the_water_is_deep():
    g, reports = _game(900.0)
    g.boat.sys.propulsion = "turbine"
    r = _leave(g, reports)
    assert r.data["order"] == "djup 100, fart 8" and "under skiktet" in r.text


@pytest.mark.parametrize("bottom", [50.0, 75.0, 110.0])
def test_the_radio_never_suggests_a_depth_near_the_charted_bottom(bottom):
    g, reports = _game(bottom)
    r = _leave(g, reports)
    assert PERISCOPE_DEPTH < r.data["depth"] <= bottom - SHOAL_MARGIN_M
    assert r.data["order"].startswith(f"djup {r.data['depth']}, fart ")
    assert "under skiktet" not in r.text and "слой" not in r.speech


def test_the_radio_goes_by_the_chart_and_not_the_truth():
    g, reports = _game(50.0, chart=900.0)
    assert _leave(g, reports).data["depth"] == 100


def test_the_radio_leaves_at_periscope_depth_when_there_is_no_water_below():
    g, reports = _game(42.0)
    g.boat.sys.propulsion = "turbine"
    r = _leave(g, reports)
    assert r.data["order"] == "fart 6"              # 8 knop hade kaviterat på periskopdjup
    assert "periskopdjup" in r.text and "перископной" in r.speech


@pytest.mark.parametrize("bottom", [50.0, 75.0])
def test_yes_to_leaving_the_place_keeps_us_off_the_ground(bottom):
    g, reports = _game(bottom)
    _leave(g, reports)
    g.command("ja")
    for _ in range(600):
        g.tick()
    assert g.boat.sys.hull == 1.0 and not any(r.type.startswith("bottom.") for r in reports)


# --- 2: farten efter botten ----------------------------------------------------------------
def _going_down() -> tuple[Game, list]:
    """På väg ned mot botten på 120 m, just förbi 100."""
    g, reports = _game(120.0, "kuba", own_depth=60.0)
    g.boat.state.speed = g.boat.state.ordered_speed = 1.0
    g.command("botten")
    while g.boat.state.depth < 100:
        g.tick()
    assert g.boat.sys.settle and not g.boat.sys.on_bottom and g.boat.state.ordered_depth > 120
    return g, reports


@pytest.mark.parametrize("order", ["smygmotor, fart 4", "back 2"])
def test_speed_on_the_way_down_to_the_bottom_levels_off_and_says_so(order):
    g, reports = _going_down()
    s = g.boat.state
    was = s.depth
    g.command(order)
    assert s.ordered_depth <= min(was, 120 - SHOAL_MARGIN_M)
    for _ in range(600):
        g.tick()
    said = next(r for r in reports if r.type == "nav.settle.aborted")
    assert f"{s.ordered_depth:.0f} meter" in said.text and "грунт" in said.speech
    assert abs(s.depth - s.ordered_depth) < 3 and s.speed > 1.5
    assert g.boat.sys.hull == 1.0 and not any(r.type.startswith("bottom.") for r in reports)


def test_a_steering_task_on_the_way_down_levels_off_too():
    g, _ = _going_down()
    g.station(NavigationStation)._order_ahead(4.0)
    assert g.boat.state.ordered_depth <= 120 - SHOAL_MARGIN_M


@pytest.mark.parametrize("chart", [120.0, 200.0])
def test_speed_off_the_bottom_takes_us_up_with_the_margin_even_when_the_chart_is_wrong(chart):
    g, reports = _game(120.0, "kuba", chart=chart, own_depth=120.0)
    g.boat.state.halt()
    g.boat.sys.on_bottom = g.boat.sys.bottom_contact = True
    g.command("fart 4")
    assert g.boat.state.ordered_depth == 120 - SHOAL_MARGIN_M
    for _ in range(600):
        g.tick()
    assert any(r.type == "nav.settle.lift" and "upp till 90 meter" in r.text for r in reports)
    assert g.boat.state.depth < 95 and g.boat.state.speed > 3
    assert not any(r.type.startswith("bottom.") for r in reports)


def test_the_captains_own_depth_goes_before_the_navigators():
    for order in ("djup 60, fart 4", "fart 4, djup 60"):
        g, _ = _going_down()
        g.command(order)
        assert g.boat.state.ordered_depth == 60 and not g.boat.sys.settle


def test_a_refused_depth_does_not_stop_us_from_lying_down():
    g, reports = _going_down()
    aim = g.boat.state.ordered_depth
    g.command("djup 900")
    assert g.boat.sys.settle and g.boat.state.ordered_depth == aim


# --- 3: botten under jakt ------------------------------------------------------------------
def test_the_navigator_suggests_the_bottom_only_before_they_have_us():
    g, _ = _game(120.0, "kuba", own_depth=60.0)
    nav, k = g.station(NavigationStation), g.knowledge
    g.bus.publish(ContactDetected(g.now, "S-9", 90.0, "ytfartyg"))
    k.hunt_t = -10 ** 9
    assert not k.hunted(g.now) and nav._settle_proposal().order == "botten"
    k.hunt_t = g.now
    assert k.hunted(g.now) and nav._settle_proposal() is None
