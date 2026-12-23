"""Besättningen föreslår aldrig ett djup som botten inte tillåter: radions "lämna platsen", starpoms råd efter
kärnvapenrådet, vakthavandes "vänta på mörkret" och trimmarens råd i sjögång. Varje råd på grunt vatten, på djupt
vatten, och när vi redan är på väg djupare (radion på grunt och djupt vatten: `tests/test_tre_fel.py`)."""
import random
import re

import pytest

from sim.events import ReportDelivered
from sim.game import Game
from sim.scenario import build_scenario
from sim.scenario.varld import build_world
from sim.seabed import Seabed
from sim.stations.council import GATHER_S
from sim.stations.daylight import LightWatch
from sim.stations.navigation.common import SHOAL_MARGIN_M
from sim.stations.radio.station import RadioStation
from sim.stations.torpedo_room import TorpedoRoom

DEEP = 900.0


def _game(bottom: float, depth: float = 17.0, key: str = "karibien", ordered: float | None = None) -> tuple[Game, list]:
    """Båten ensam över en flat botten på `bottom` m, på `depth` och med `ordered` meter beordrat."""
    g = Game(build_scenario(key, random.Random(1)), seed=1)
    w = g.world
    w.spawners.clear()
    w.contacts = [v for v in w.contacts if v.side != "neutral"]
    w.env.seabed = g.knowledge.bathymetry = Seabed(bottom)
    w.env.current_kn = 0.0
    s = g.boat.state
    s.depth, s.ordered_depth = depth, depth if ordered is None else ordered
    s.speed = s.ordered_speed = 2.0
    reports: list = []
    g.bus.subscribe(ReportDelivered, lambda e: reports.append(e.report))
    return g, reports


def _run(g: Game, s: int) -> None:
    for _ in range(s):
        g.tick()


def _got(reports: list, type: str) -> list:
    got = [r for r in reports if r.type == type]
    for r in got:
        assert r.speech and not re.search("[A-Za-zÅÄÖåäö]", r.speech), r.speech
    return got


def _safe(r, bottom: float) -> None:
    """Djupet i ordern håller navigatörens marginal."""
    m = re.search(r"djup (\d+)", r.data["order"])
    if m:
        assert int(m[1]) <= bottom - SHOAL_MARGIN_M, r.data["order"]


# --- radion ------------------------------------------------------------------------------
def _report(g: Game) -> None:
    g.command("sänd kort rapport")
    _run(g, 90)
    assert g.station(RadioStation).sent


@pytest.mark.parametrize("bottom, order", [(42.0, "fart 6"), (60.0, "djup 30, fart 7"), (DEEP, "djup 100, fart 8")])
def test_the_radio_leaves_as_deep_as_the_water_allows(bottom, order):
    g, reports = _game(bottom)
    g.boat.sys.propulsion = "turbine"
    _report(g)
    r, = _got(reports, "radio.suggest.leave")
    _safe(r, bottom)
    assert r.data["order"] == order


@pytest.mark.parametrize("bottom, deeper", [(DEEP, 120), (60.0, 60)])
def test_the_radio_still_asks_for_speed_when_the_captain_has_ordered_deeper(bottom, deeper):
    g, reports = _game(bottom)
    g.boat.sys.propulsion = "turbine"
    g.command("sänd kort rapport")
    _run(g, 20)
    g.command(f"djup {deeper}")
    _run(g, 90)
    assert g.station(RadioStation).sent
    r, = _got(reports, "radio.suggest.leave")
    assert r.data["order"] == "fart 8" and "Djupet är redan beordrat" in r.text and "Глубина уже задана" in r.speech
    g.command("ja")
    _run(g, 2)
    assert g.boat.state.ordered_speed == 8.0 and g.boat.state.ordered_depth >= deeper


def test_the_radio_keeps_quiet_when_the_captain_has_ordered_deeper_and_faster():
    g, reports = _game(DEEP)
    g.boat.sys.propulsion = "turbine"
    radio = g.station(RadioStation)
    g.boat.state.ordered_depth, g.boat.state.ordered_speed = 150.0, 8.0
    radio._leave_advice()
    _run(g, 30)
    assert not _got(reports, "radio.suggest.leave")
    g.boat.state.ordered_depth = 60.0               # på väg till 60: hundra är djupare
    radio._leave_advice()
    _run(g, 30)
    assert _got(reports, "radio.suggest.leave")[0].data["depth"] == 100


def test_the_radio_does_not_ask_for_a_speed_we_already_make():
    g, reports = _game(42.0)
    g.boat.sys.propulsion = "turbine"
    g.boat.state.speed = g.boat.state.ordered_speed = 6.0
    g.station(RadioStation)._leave_advice()
    _run(g, 30)
    assert not _got(reports, "radio.suggest.leave")


def test_the_radio_names_no_layer_where_there_is_none():
    g = Game(build_world("barents-varld", random.Random(1)), seed=1)
    reports: list = []
    g.bus.subscribe(ReportDelivered, lambda e: reports.append(e.report))
    assert g.world.env.layer_depth is None
    g.boat.state.depth = g.boat.state.ordered_depth = 17.0
    g.station(RadioStation)._leave_advice()
    _run(g, 40)                 # efter navigatörens råd om kölarna under isen, som går före (`sim/advice.py`)
    r, = _got(reports, "radio.suggest.leave")
    assert r.data["depth"] == 100 and "skiktet" not in r.text and "слой" not in r.speech
    assert "глубина 100 метров" in r.speech


# --- starpom efter kärnvapenrådet ----------------------------------------------------------
@pytest.mark.parametrize("bottom, ordered, order", [
    (42.0, 17.0, None), (75.0, 17.0, "djup 40"), (DEEP, 17.0, "djup 150"),
    (DEEP, 180.0, None), (DEEP, 150.0, None), (110.0, 80.0, None), (DEEP, 60.0, "djup 150")])
def test_starpom_goes_down_only_as_deep_as_the_water_allows(bottom, ordered, order):
    g, reports = _game(bottom, key="kuba", ordered=ordered)
    g.station(TorpedoRoom).tubes[0].load = "T-5"
    g.command("kärnvapenråd")
    _run(g, GATHER_S + 50)
    assert _got(reports, "council.starpom")
    got = _got(reports, "council.suggest")
    assert [r.data["order"] for r in got] == ([order] if order else [])
    for r in got:
        _safe(r, bottom)
        assert ("gå djupt" if order == "djup 150" else "gå ned") in r.text and order in r.text


# --- vakthavande: vänta på mörkret -----------------------------------------------------------
@pytest.mark.parametrize("bottom, ordered, order", [
    (42.0, 0.0, None), (60.0, 0.0, "djup 30"), (DEEP, 0.0, "djup 40"), (DEEP, 60.0, None), (DEEP, 40.0, None)])
def test_the_officer_waits_for_the_dark_above_the_bottom(bottom, ordered, order):
    g, reports = _game(bottom, depth=0.0, ordered=ordered)
    g.knowledge.threat_held = lambda: True
    watch, almanac = g.station(LightWatch), g.knowledge.almanac
    watch._minutes_until = lambda *a: 40
    lt = next(lt for lt in (almanac.light(t) for t in range(0, 86400, 600)) if lt.sun_elev > 1)
    watch._soon(almanac, lt, 0)
    _run(g, 20)
    got = _got(reports, "light.suggest.wait_dark")
    assert [r.data["order"] for r in got] == ([order] if order else [])
    for r in got:
        _safe(r, bottom)
        assert f"till {r.data['depth']} meter" in r.text and order == f"djup {r.data['depth']}"


# --- trimmaren i sjögång ---------------------------------------------------------------------
@pytest.mark.parametrize("bottom, ordered, order", [
    (42.0, 17.0, "fart 6"), (DEEP, 17.0, "djup 25"), (DEEP, 25.0, None), (51.0, 20.0, None), (DEEP, 20.0, "djup 25")])
def test_the_trimmer_goes_down_only_where_there_is_water(bottom, ordered, order):
    g, reports = _game(bottom, ordered=ordered)
    g.boat.sys.propulsion = "turbine"
    g.boat.heave_amp_m = 30.0                       # så grov sjö att ingen fart räcker
    trim = next(s for s in g.stations if type(s).__name__ == "TrimStation")
    trim._heave_advice()
    g.world.env.sea_state = 0
    _run(g, 20)
    got = _got(reports, "trim.heave")
    assert [r.data["order"] for r in got] == ([order] if order else [])
    for r in got:
        _safe(r, bottom)


def test_the_trimmer_asks_for_speed_when_we_are_as_deep_as_the_water_allows():
    g, reports = _game(51.0, depth=20.0)            # botten tillåter 20 meter, och där är vi
    g.boat.sys.propulsion = "turbine"
    g.boat.heave_amp_m = 30.0
    trim = next(s for s in g.stations if type(s).__name__ == "TrimStation")
    trim._heave_advice()
    _run(g, 20)
    assert _got(reports, "trim.heave")[0].data["order"] == "fart 6"


@pytest.mark.parametrize("bottom, sea, order, words", [
    (42.0, 7, "fart 6", "det hjälper rodren något"),        # ingen fart räcker, och djupare går det inte
    (DEEP, 6, "djup 25", "där suger det mindre"),           # bara 7 knop hade räckt, och då kaviterar vi
    (DEEP, 5, "fart 6", "då tar rodren")])                  # farten räcker
def test_the_trimmer_never_asks_for_a_speed_that_cavitates(bottom, sea, order, words):
    g, reports = _game(bottom)
    g.boat.sys.propulsion = "turbine"
    g.world.weather = None
    g.world.env.sea_state = sea
    _run(g, 40)
    r = _got(reports, "trim.heave")[0]
    assert r.data["order"] == order and words in r.text
    assert ("Vi kommer inte djupare" in r.text) == (bottom == 42.0)
    g.command(order)
    _run(g, 400)
    assert not [r for r in reports if r.type.startswith(("wear.cav", "eng.cav", "eng.suggest.cav"))]
