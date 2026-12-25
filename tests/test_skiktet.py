"""Språngskiktet över dygnet (UT4): sanningen i `sim/skiktet.py`, mätningen och rådet i `stations/layer.py`."""
import json
import random

import pytest

from sim import skiktet
from sim.advice import Level
from sim.area import AREAS
from sim.events import ReportDelivered
from sim.game import Game
from sim.scenario import build_scenario, default_scenario
from sim.scenario.varld import world_patrol_room
from sim.sea import Sea
from sim.stations.sonar_room import SonarRoom

SEAS = ("karibien", "norska", "clyde", "bjorno", "giuk")


def _set(g, layer):
    from sim.environment import Thermocline
    g.world.env.profile = Thermocline(layer_depth=float(layer))


def _game(depth, seed=3, seconds=5):
    """En båt som ligger stilla på `depth` i ett hav med skiktet på 60."""
    g = Game(default_scenario(random.Random(seed)), seed=seed)
    g.world.contacts.clear()
    g.world.ais.clear()
    g.world.spawners.clear()
    g.boat.state.depth = depth
    g.boat.state.order_depth(depth)
    reports = []
    g.bus.subscribe(ReportDelivered, lambda e: reports.append(e.report))
    _run(g, seconds)
    return g, reports


def _run(g, seconds):
    for _ in range(seconds):
        g.tick()


def _of(reports, type_):
    return [r for r in reports if r.type == type_]


@pytest.mark.parametrize("key", SEAS)
def test_the_layer_rises_in_the_afternoon_and_sinks_at_night(key):
    day = [skiktet.depth_at(key, h * 3600) for h in range(24)]
    assert min(day) == day[16] < 60 < day[4] == max(day)
    assert all(abs(a - b) <= 3 for a, b in zip(day, day[1:]))          # långsamt: högst tre meter på en timme
    assert day[4] - day[16] == 2 * skiktet.SWING_M[key]


def test_the_seas_differ_and_the_ice_has_no_layer():
    assert len({skiktet.SWING_M[k] for k in ("karibien", "norska", "clyde")}) == 3
    assert "nord3" not in skiktet.SWING_M


def _sea(key):
    return world_patrol_room(random.Random(1), AREAS[key], boats=2, epoch=True)


@pytest.mark.parametrize("key", ["karibien", "bjorno"])
def test_the_worlds_seas_follow_the_clock(key):
    w = _sea(key)[0].world
    assert w.env.layer_depth == skiktet.depth_at(key, w.env.clock(0))
    w.time = (4 * 3600 - w.env.clock_start) % 86400
    skiktet.step(w, key)
    assert w.env.layer_depth == 60 + skiktet.SWING_M[key]


def test_the_ice_and_the_scenarios_are_untouched():
    w = _sea("nord3")[0].world
    skiktet.step(w, "nord3")
    assert w.env.layer_depth is None
    s = build_scenario("karibien", random.Random(1))        # utan epok: scenariot har sitt fasta skikt
    for t in (0, 20000, 40000):
        s.world.time = t
        skiktet.step(s.world, "karibien")
        assert s.world.env.layer_depth == 60.0


def test_the_crew_only_knows_what_it_has_measured():
    g, reports = _game(120)
    sonar = g.station(SonarRoom)
    _set(g, 70)                                             # långt ovanför oss: ingen märker det
    _run(g, 30)
    assert sonar.layer_depth() == 60.0
    assert next(i for i in g.profile().items if getattr(i, "style", "") == "layer").depth == 60.0
    g.boat.state.depth = 71.0                               # på väg upp genom det: termografen känner det
    _run(g, 1)
    assert sonar.layer_depth() == 70.0


def test_the_side_is_always_right():
    """Varmare vatten än mätningen lovat: skiktet ligger åtminstone djupare än båten."""
    g, _ = _game(40)
    sonar = g.station(SonarRoom)
    _set(g, 80)
    g.boat.state.depth = 66.0
    _run(g, 1)
    assert 66 < sonar.layer_depth() < 80


def test_sonar_says_when_the_layer_sank_past_us_and_recommends_a_depth_below_it():
    g, reports = _game(64)
    for layer in range(61, 69):
        _set(g, layer)
        _run(g, 20)
    r = _of(reports, "sonar.suggest.layer_moved")
    assert len(r) == 1
    assert r[0].data["above"] and "sjunkit" in r[0].text and "ovanför" in r[0].text
    depth = r[0].data["depth"]
    assert r[0].data["order"] == f"djup {depth}" and depth >= 68 + 10
    g.command("ja")
    _run(g, 200)
    assert g.boat.state.depth > g.world.env.layer_depth
    assert len(_of(reports, "sonar.suggest.layer_moved")) == 1


def test_sonar_says_when_the_layer_rose_past_us():
    g, reports = _game(56)
    for layer in range(59, 51, -1):
        _set(g, layer)
        _run(g, 20)
    r = _of(reports, "sonar.suggest.layer_moved")
    assert len(r) == 1 and not r[0].data["above"] and "stigit" in r[0].text
    assert r[0].data["depth"] < 52


def test_with_a_threat_we_stay_hidden(monkeypatch):
    g, reports = _game(56)
    monkeypatch.setattr(type(g.knowledge), "threat_held", lambda self: True)
    for layer in range(59, 51, -1):
        _set(g, layer)
        _run(g, 20)
    assert not _of(reports, "sonar.suggest.layer_moved") and not _of(reports, "sonar.layer.moved")


def test_when_the_boat_moves_it_is_not_the_layer():
    g, reports = _game(40)
    g.command("djup 100")
    _run(g, 300)
    g.command("djup 40")
    _run(g, 300)
    assert not _of(reports, "sonar.suggest.layer_moved") and not _of(reports, "sonar.layer.moved")


def test_a_boat_rocking_in_a_still_layer_says_nothing():
    """Djup 60 med skiktet på 60 (konvoj-kort): båten gungar någon meter, och skiktet har inte rört sig."""
    g, reports = _game(60)
    for depth in (58.0, 62.0, 58.0, 62.0):
        g.boat.state.depth = depth
        _run(g, 3)
    assert not _of(reports, "sonar.suggest.layer_moved") and not _of(reports, "sonar.layer.moved")


def test_the_advice_waits_for_a_higher_one(monkeypatch):
    """Rådens ordning: under en fara väntar rådet, och kommer när den är över."""
    g, reports = _game(64)
    sonar, given = g.station(SonarRoom), []

    def suggest(key, type_, data=None, **kw):
        if key != "layer_moved":
            return False
        given.append(kw["level"])
        sonar.waits = "jakt" if len(given) < 3 else None
        return len(given) >= 3
    monkeypatch.setattr(sonar, "suggest", suggest)
    _set(g, 68)
    _run(g, 200)
    assert given == [Level.LEARN] * 3


def test_an_old_save_reads_and_the_sea_starts_to_swing():
    """En sparfil från före UT4 har inget av fälten och skiktet på 60."""
    scs = _sea("karibien")
    sea = Sea(scs[0].world)
    g = [Game(sc, seed=1, sea=sea) for sc in scs][0]
    for n in range(len(scs)):
        sea.rest(n)
    sea.wake(0, fresh=True)
    g.world.env.profile = type(g.world.env.profile)()
    state = json.loads(json.dumps(g.to_state()))
    assert "_layer_m" not in json.dumps(state)
    x = Game.from_state(state)
    assert x.world.env.layer_depth == 60.0
    x.world.time = (4 * 3600 - x.world.env.clock_start) % 86400 // 10 * 10 - 1
    _run(x, 12)
    assert x.world.env.layer_depth == 60 + skiktet.SWING_M["karibien"]
    y = Game.from_state(json.loads(json.dumps(x.to_state())))
    assert y.station(SonarRoom).layer_depth() == x.station(SonarRoom).layer_depth()


def test_the_words_in_english():
    from sim.en import fras_sonar
    f = next(v for v in vars(fras_sonar).values() if isinstance(v, dict) and "sonar.suggest.layer_moved" in v)
    assert "sunk to 68 meters" in f["sonar.suggest.layer_moved"]({"layer": 68, "above": True, "depth": 90})
    assert "risen to 52 meters" in f["sonar.layer.moved"]({"layer": 52, "above": False})
