"""Maskinrummet som rum (R3, `sim/stations/engine_room.py`), och skadorna i rummet där de sitter."""
import random
import re

import pytest

from sim import rooms
from sim.damage import BEARING_WARN_S, DEEP_WARN_S, LEAK_KINDS, Leak
from sim.game import Game
from sim.scenario import build_scenario
from sim.stations.damage_control import DamageControlStation
from sim.stations.engine_room import LEAK_WORD, REPAIR_WORD
from sim.stations.officer import OfficerStation
from sim.stations.torpedo_room import TorpedoRoom  # noqa: F401  (rummens mallar)
from sim.ownship import COMPONENTS


def _game(room="gå 5", key="kuba"):
    g = Game(build_scenario(key, random.Random(1)), seed=1)
    g.command(room)
    return g, g.boat


def _view(g):
    g.invalidate_views()
    v = g.rooms()
    return {x.key: x.text for x in v.lines}, {c.name: c for c in v.cues}, {s.key for s in v.senses}


@pytest.mark.parametrize("kn,step,cue", [(0.0, "idle", "turbin_lag"), (5.0, "low", "turbin_lag"),
                                         (12.0, "half", "turbin_halv"), (26.0, "full", "turbin_full")])
def test_the_speed_is_heard_in_the_turbine(kn, step, cue):
    g, own = _game()
    own.sys.propulsion, own.state.speed = "turbine", kn
    lines, cues, senses = _view(g)
    assert [k for k in lines if k.startswith("eng.turbine.")] == [f"eng.turbine.{step}"]
    assert cue in cues and "reaktorpumpar" in cues
    assert "turbine" not in senses                  # maskineriet står i raderna, inte också som ett sinne


def test_silence_is_heard_too():
    g, own = _game()
    own.sys.propulsion, own.state.speed = "electric", 3.0
    g.station(OfficerStation).hushed = True
    lines, cues, _ = _view(g)
    assert "Smygmotorn susar" in lines["eng.electric"] and "smygmotor" in cues and "turbin_lag" not in cues
    assert "eng.hush" in lines
    assert "eng.pumps" in lines                     # reaktorns pumpar går alltid när den är i drift


@pytest.mark.parametrize("reactor", ["scram", "off", "starting"])
def test_without_steam_the_room_cools(reactor):
    g, own = _game()
    own.sys.reactor = reactor
    lines, cues, _ = _view(g)
    assert "eng.no_steam" in lines and "eng.pumps" not in lines and "reaktorpumpar" not in cues
    assert not any(k.startswith("eng.turbine") for k in lines)
    assert "sjunker" in lines["eng.heat"]


def test_wear_shows_before_it_breaks():
    g, own = _game()
    assert not {"eng.bearings", "eng.packing", "eng.steam", "eng.cavitation"} & set(_view(g)[0])
    own.sys.dmg.bearing_heat_s, own.sys.dmg.deep_s = BEARING_WARN_S, DEEP_WARN_S
    own.sys.steam_leak = True
    own.state.speed, own.state.depth = 25.0, 60.0
    lines, cues, _ = _view(g)
    assert {"eng.bearings", "eng.packing", "eng.steam", "eng.cavitation"} <= set(lines) and "anga" in cues


@pytest.mark.parametrize("compartment,room", [(1, "gå 1"), (2, "gå 2"), (4, "gå 4"), (9, "gå 5")])
def test_a_leak_is_seen_in_its_own_room(compartment, room):
    g, own = _game(room)
    own.sys.dmg.leaks.append(leak := Leak(compartment, "svetsfog"))
    lines, cues, _ = _view(g)
    assert "svetsfog" in lines["dmg.leak"] and cues["lacka"].level > 0
    leak.progress = 0.7
    assert "hålla" in _view(g)[0]["dmg.leak"]
    leak.held = True
    lines, _, _ = _view(g)
    assert "dmg.held" in lines and "dmg.leak" not in lines
    g.command("gå 5" if room != "gå 5" else "gå 1")
    lines, cues, _ = _view(g)
    assert "dmg.held" not in lines and "lacka" not in cues


def test_the_pump_and_the_water():
    g, own = _game()
    own.sys.dmg.water[6] = 5.0
    own.sys.flooding = 5.0
    lines, cues, _ = _view(g)
    assert "dmg.water" in lines and "tungt" in lines["dmg.pumps"] and "lanspump" in cues
    own.sys.dmg.bilge_on = False
    lines, cues, _ = _view(g)
    assert "står" in lines["dmg.pumps"] and "lanspump" not in cues


def test_why_the_pump_stands_and_whether_the_water_rises():
    g, own = _game()
    dc = g.station(DamageControlStation)
    own.sys.dmg.water[6] = own.sys.flooding = 5.0
    own.sys.dmg.bilge_on = False
    assert _view(g)[0]["dmg.pumps"] == "Länspumpen står för tystnadens skull."
    dc.bilge_mode = "hold"
    assert _view(g)[0]["dmg.pumps"] == "Länspumpen står på er order."
    own.sys.dmg.leaks.append(Leak(compartment=6, kind="rör"))
    own.sys.leak_rate = 0.3
    assert _view(g)[0]["dmg.pumps"] == "Länspumpen står på er order. Vattnet stiger."


def test_the_repair_is_loud_here_and_faint_elsewhere():
    g, own = _game()
    own.sys.dmg.repair = "propulsion"
    lines, cues, senses = _view(g)
    assert "Slagen" in lines["dmg.repair"] and cues["reparation"].level == 1.0 and "repair" not in senses
    own.sys.dmg.repair_quiet = True
    lines, cues, _ = _view(g)
    assert "för hand" in lines["dmg.repair"] and "reparation_tyst" in cues
    g.command("gå 1")
    assert "repair" not in _view(g)[2]              # tyst arbete hörs inte genom skotten
    own.sys.dmg.repair_quiet = False
    lines, cues, senses = _view(g)
    assert "repair" in senses and "dmg.repair" not in lines and cues["reparation"].level < 0.5


def test_fire_and_smoke_in_the_room():
    g, own = _game()
    own.sys.fire, own.sys.fire_room, own.sys.smoke = True, 6, 0.8
    assert {"dmg.fire", "dmg.smoke"} <= set(_view(g)[0])
    g.command("gå 1")
    assert "dmg.fire" not in _view(g)[0]


def test_the_words_cover_the_kinds_and_have_no_numbers():
    assert set(LEAK_WORD) == set(LEAK_KINDS)
    assert set(REPAIR_WORD) == set(COMPONENTS)
    for key, f in rooms.TEXT.items():
        if key.startswith(("eng.", "dmg.")):
            for on in (True, False):
                d = {"moving": on, "reactor": "scram" if on else "off", "hot": on, "kind": "rör", "progress": 0.2 if on else 0.9,
                     "evacuated": on, "on": False, "why": "hush" if on else "hold", "rising": on, "component": "planes", "quiet": on}
                assert not re.search(r"\d", f(d)), key
