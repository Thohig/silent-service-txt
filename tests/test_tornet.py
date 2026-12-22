"""Kommandotornet och luckan som rum (R5, `sim/stations/tower.py`)."""
import random
import re

import pytest

from sim import rooms
from sim.game import Game
from sim.scenario import build_scenario
from sim.stations import BridgeWatch
from sim.stations import tower
from sim.weather import Showers


def _game(depth, key="kuba"):
    g = Game(build_scenario(key, random.Random(1)), seed=1)
    g.command("gå tornet")
    g.boat.state.depth = depth
    return g, g.station(BridgeWatch)


def _view(g):
    g.invalidate_views()
    v = g.rooms()
    return {x.key: x.text for x in v.lines if x.key != "torn"}, {c.name: c for c in v.cues}


def test_deep_down_it_is_dark_and_damp():
    g, _ = _game(60.0)
    lines, cues = _view(g)
    assert set(lines) == {"tower.dark", "tower.damp"} and set(cues) >= {"kondens"} and "sjo" not in cues
    assert "iskallt" not in lines["tower.damp"]
    g.boat.state.depth = 200.0
    assert "iskallt" in _view(g)[0]["tower.damp"]


def test_at_periscope_depth_the_sea_and_the_light():
    g, _ = _game(15.0)
    lines, cues = _view(g)
    assert "tower.shut" in lines and "tower.scope" not in lines and "sjo" in cues and "vind" not in cues
    g.boat.sys.periscope_until = g.now + 30
    phase = g.world.env.light(g.now).phase
    assert _view(g)[0]["tower.scope"].startswith(tower.SCOPE[phase])


@pytest.mark.parametrize("bridge,key", [("shut", "tower.shut"), ("manning", "tower.manning"),
                                        ("manned", "tower.open"), ("clearing", "tower.clearing")])
def test_the_hatch_on_the_surface(bridge, key):
    g, _ = _game(0.0)
    g.boat.sys.bridge = bridge
    lines, cues = _view(g)
    assert key in lines and ("vind" in cues) == (bridge == "manned")


@pytest.mark.parametrize("sky,word", [("rain", "Regnet"), ("fog", "Dimman"), (None, "salt")])
def test_the_weather_comes_down_the_hatch(sky, word):
    g, _ = _game(0.0)
    g.boat.sys.bridge = "manned"
    g.world.env.showers = Showers(kind=sky) if sky else None
    assert word in _view(g)[0]["tower.air"]
    g.world.env.sea_state = 6
    assert "tower.spray" in _view(g)[0]
    g.world.env.sea_state = 2
    assert "tower.spray" not in _view(g)[0]


def test_the_water_runs_off_when_we_break_the_surface():
    g, st = _game(60.0)
    g.tick()
    g.boat.state.depth = g.boat.state.ordered_depth = 0.0
    g.tick()
    lines, cues = _view(g)
    assert "tower.runoff" in lines and cues["avrinning"].t == st.surfaced_t
    for _ in range(tower.RUNOFF_S + 2):
        g.tick()
    assert "tower.runoff" not in _view(g)[0]


def test_the_sea_draws_the_tower_up():
    g, st = _game(12.0)
    g.boat.sys.broach_until = g.now + 10
    st.update()
    lines, cues = _view(g)
    assert "tower.broach" in lines and cues["avrinning"].t == g.now


def test_the_tower_says_nothing_about_what_is_out_there():
    for key, f in rooms.TEXT.items():
        if key.startswith("tower."):
            for phase in tower.LIGHT:
                for w in ("rain", "fog", None):
                    t = f({"phase": phase, "weather": w, "sea": True, "cold": True})
                    assert not re.search(r"\d|fartyg|jagare|bäring", t), key
