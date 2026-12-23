"""Tre fel i besättningens råd som botkaptenen hittade (2026-12-22): "lämna platsen" räknar med botten, farten som
avbryter nedläggningen på botten tar med sig ett säkert djup, och navigatören föreslår inte botten när de redan har oss."""
import random

import pytest

from sim.events import ContactDetected, ReportDelivered
from sim.game import Game
from sim.ownship import PERISCOPE_DEPTH
from sim.reports import Report
from sim.scenario import build_scenario
from sim.seabed import Bank, Seabed, Wreck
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


def _lying() -> tuple[Game, list]:
    g, reports = _game(120.0, "kuba", own_depth=120.0)
    g.boat.state.halt()
    g.boat.sys.on_bottom = g.boat.sys.bottom_contact = True
    return g, reports


@pytest.mark.parametrize("order", ["fart 40", "back 40"])
def test_a_refused_speed_neither_lifts_us_nor_stops_us_from_lying_down(order):
    g, reports = _going_down()
    aim = g.boat.state.ordered_depth
    g.command(order)
    assert g.boat.sys.settle and g.boat.state.ordered_depth == aim
    g, reports = _lying()
    aim = g.boat.state.ordered_depth
    g.command(order)
    for _ in range(60):
        g.tick()
    assert g.boat.sys.on_bottom and g.boat.state.ordered_depth == aim and g.boat.state.depth == 120
    assert any(r.type == "nav.limit" for r in reports)
    assert not any(r.type == "nav.settle.lift" for r in reports)


@pytest.mark.parametrize("start, type", [(_going_down, "nav.settle.aborted"), (_lying, "nav.settle.lift")])
def test_the_navigator_never_says_a_depth_the_captain_has_replaced(start, type):
    g, reports = start()
    g.command("fart 4, djup 60")
    for _ in range(30):
        g.tick()
    said = next(r for r in reports if r.type == type)
    assert g.boat.state.ordered_depth == 60
    assert "meter" not in said.text and "метр" not in said.speech


def _bank_ahead(hunted: bool, bank: float = 40.0) -> tuple[Game, list]:
    """På väg ned mot botten på 142 m, på 103 m, med ett grund 0,6 nm framåt på kortet och i verkligheten."""
    g, reports = _game(142.0, "kuba", own_depth=103.0)
    s, nav = g.boat.state, g.station(NavigationStation)
    s.course = s.ordered_course = 0.0
    s.speed = s.ordered_speed = 1.0
    nav.est_x, nav.est_y = s.x, s.y
    g.world.env.seabed = g.knowledge.bathymetry = Seabed(142.0, features=(Bank(180.0, -(s.y + 0.6), 0.1, bank),))
    g.command("botten")
    g.knowledge.hunt_t = g.now if hunted else -10 ** 9
    assert g.boat.sys.settle and nav.depth_limit() <= 50
    return g, reports


@pytest.mark.parametrize("bank", [40.0, 80.0])
def test_hunted_we_stay_under_the_layer_and_turn_away_from_the_shoal(bank):
    g, reports = _bank_ahead(True, bank)
    s = g.boat.state
    g.command("fart 4")
    assert s.ordered_depth == 103
    for _ in range(1500):
        g.knowledge.hunt_t = g.now
        g.tick()
        if (sug := g.active_suggestion()) is not None and sug[0].startswith("kurs"):
            g.command("ja")
        assert s.depth > 60
    assert any(r.type == "nav.suggest.shoal_turn" for r in reports)
    assert g.boat.sys.hull == 1.0 and not any(r.type.startswith("bottom.") for r in reports)


@pytest.mark.parametrize("bank", [40.0, 80.0])
def test_a_captain_who_turned_away_in_speed_is_not_stopped(bank):
    """Vakten är för den som tiger: på kursen navigatören själv föreslog ligger vi inte stilla under jagaren."""
    g, reports = _bank_ahead(True, bank)
    g.command("turbin, fart 12")
    turned = False
    for _ in range(900):
        g.knowledge.hunt_t = g.now
        g.tick()
        if (sug := g.active_suggestion()) is not None and sug[0].startswith("kurs"):
            g.command("ja")
            turned = True
    types = {r.type for r in reports}
    assert turned and "nav.settle.shoal_stop" not in types and g.boat.state.speed > 8
    assert g.boat.sys.hull == 1.0 and not any(t.startswith("bottom.") for t in types)


def test_backing_away_from_the_shoal_keeps_us_under_the_layer_too():
    g, _ = _bank_ahead(True)
    g.command("back 2")
    assert g.boat.state.ordered_depth == 103


def test_the_shoal_ahead_still_takes_us_up_when_they_do_not_have_us():
    g, reports = _bank_ahead(False, 60.0)
    g.command("fart 4")
    assert g.boat.state.ordered_depth == 30
    for _ in range(1200):
        g.tick()
    assert g.boat.sys.hull == 1.0 and not any(r.type.startswith("bottom.") for r in reports)


@pytest.mark.parametrize("bank", [0.0, 40.0, 80.0])
def test_a_silent_captain_is_stopped_before_the_shoal_and_not_taken_up(bank):
    g, reports = _bank_ahead(True, bank)
    s = g.boat.state
    g.command("fart 4")
    for _ in range(1200):
        g.knowledge.hunt_t = g.now
        g.tick()
        assert s.depth > 60
    said = next(r for r in reports if r.type == "nav.settle.shoal_stop")
    assert said.alarm and "Vi stoppar" in said.text and "Стопорим" in said.speech
    assert s.speed < 0.1 and g.boat.sys.hull == 1.0 and not any(r.type.startswith("bottom.") for r in reports)


# --- 3: botten under jakt ------------------------------------------------------------------
def test_the_navigator_suggests_the_bottom_only_before_they_have_us():
    g, _ = _game(120.0, "kuba", own_depth=60.0)
    nav, k = g.station(NavigationStation), g.knowledge
    g.bus.publish(ContactDetected(g.now, "S-9", 90.0, "ytfartyg"))
    k.hunt_t = -10 ** 9
    assert not k.hunted(g.now) and nav._settle_proposal().order == "botten"
    k.hunt_t = g.now
    assert k.hunted(g.now) and nav._settle_proposal() is None


def test_a_standing_bottom_suggestion_is_withdrawn_when_the_hunt_begins():
    g, reports = _game(120.0, "kuba", own_depth=60.0)
    nav = g.station(NavigationStation)
    g.knowledge.hunt_t = -10 ** 9
    nav.suggest("settle", "nav.suggest.settle", {"depth": 120, "kind": "sand"}, order="botten")
    for _ in range(20):
        g.tick()
    assert g.active_suggestion()[0] == "botten"
    g.knowledge.hunt_t = g.now
    g.tick()
    assert g.active_suggestion() is None and any(r.type == "order.suggestion_dropped" for r in reports)


def test_a_held_bottom_suggestion_is_not_released_during_the_hunt():
    g, reports = _game(120.0, "kuba", own_depth=60.0)
    g.held = Report(g.now, "", "nav.suggest.settle", {"depth": 120, "kind": "sand", "order": "botten", "made_t": g.now},
                    kind="suggest")
    g.knowledge.hunt_t = g.now
    assert g._release_held() is None and g.held is None


def test_the_bottom_by_a_wreck_still_goes_during_the_hunt():
    g, _ = _game(120.0, "kuba", own_depth=60.0)
    nav = g.station(NavigationStation)
    g.knowledge.hunt_t = g.now
    assert nav.vetoes("botten")
    g.knowledge.bathymetry = Seabed(120.0, wrecks=(Wreck(nav.est_x, nav.est_y, 10.0, "vrak"),))
    assert not nav.vetoes("botten") and nav._wreck_proposal().order == "botten"
