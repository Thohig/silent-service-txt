"""Barometern (D1): trycket faller före grövre sjö, vakthavande säger det, och förslaget kommer bara när det behövs."""
import random

import pytest

from sim.events import ReportDelivered
from sim.game import Game
from sim.ownship import PERISCOPE_DEPTH
from sim.scenario import build_scenario
from sim.scenario.varld import world_patrol_room
from sim.stations.barometer import FALL_MM, FIX_AGE_S, ROUGH_MM
from sim.stations.navigation import NavigationStation
from sim.stations.officer import OfficerStation
from sim.stations.radio import RadioStation
from sim.weather import PRESSURE_AHEAD_S, STEP_EVERY_S, Weather, steady_mm


class _Sea:
    def __init__(self, sea):
        self.sea_state = sea


def _weather(seed, lo=3, hi=5):
    return Weather(lo, hi, trend=((0, 4),), rng=random.Random(seed))


def test_the_look_ahead_is_what_happens_and_leaves_the_weather_alone():
    for seed in range(6):
        w, sea = _weather(seed), _Sea(4)
        for t in range(3600):
            w.step(sea, t)
        state, next_t = w.rng.getstate(), w.next_t
        ahead = w.ahead(sea.sea_state, 3600)
        assert (w.rng.getstate(), w.next_t) == (state, next_t)
        got = [(3600, sea.sea_state)]
        for t in range(3600, 3600 + PRESSURE_AHEAD_S):
            w.step(sea, t)
            if sea.sea_state != got[-1][1]:
                got.append((t, sea.sea_state))
        assert ahead == got


def test_pressure_falls_hours_before_the_sea_rises_and_never_jumps():
    """De flesta omslagen: en kort topp mellan två lugna stunder märks knappt på medelvärdet framåt."""
    leads, onsets = [], 0
    for seed in range(12):
        w, sea = _weather(seed), _Sea(4)
        mm, seas = [], []
        for t in range(0, 24 * 3600):
            if t % 600 == 0:
                mm.append(w.pressure_mm(sea.sea_state, t))
                seas.append(sea.sea_state)
            w.step(sea, t)
        assert max(abs(b - a) for a, b in zip(mm, mm[1:])) <= 4.5 * 2 * 600 / PRESSURE_AHEAD_S + 1e-6
        for i in range(24, len(seas)):
            if seas[i] == 5 and all(s <= 4 for s in seas[i - 24:i]):       # ett omslag efter fyra timmar i högst 4
                onsets += 1
                fell = next((j for j in range(i - 24, i + 1) if max(mm[i - 24:j + 1]) - mm[j] >= FALL_MM), None)
                if fell is not None:
                    leads.append((i - fell) / 6)
    assert onsets >= 5 and len(leads) >= 0.75 * onsets and sorted(leads)[len(leads) // 2] >= 1.5


def test_a_fixed_sea_has_a_steady_barometer():
    w = Weather(3, 5)
    assert w.pressure_mm(4, 0) == w.pressure_mm(4, 9000)


# ---------------------------------------------------------------- vakthavande
class _Falling(Weather):
    """Trycket som testet sätter det."""
    def pressure_mm(self, sea, t):
        return 754.0 if t < 1200 else 754.0 - 3.0 * min(1.0, (t - 1200) / 3600)


def _world_game(depth, seed=3):
    g = Game(world_patrol_room(random.Random(seed), boats=1)[0], seed=seed)
    w = g.world
    w.spawners.clear()
    w.ais.clear()
    w.contacts.clear()
    w.env.weather, w.env.showers, w.env.sea_state = _Falling(3, 5), None, 4
    s = g.boat.state
    s.depth = s.ordered_depth = float(depth)
    s.speed = s.ordered_speed = 4.0
    out = []
    g.bus.subscribe(ReportDelivered, lambda e: out.append(e.report))
    return g, out


def _run(g, seconds):
    for _ in range(seconds):
        g.tick()


def _types(out):
    return [r.type for r in out if r.type in ("off.barometer", "off.suggest.before_weather")]


def _reported(g):
    """Lägesrapporten är sänd: staben väntar ingen vid nästa sambandstid."""
    g.station(RadioStation)._reported_t = g.now + 3600


def _fixed(g):
    nav = g.station(NavigationStation)
    nav.last_fix_t, nav.fix_sigma = g.now, 0.1


def test_the_officer_says_it_once_and_suggests_the_report_at_periscope_depth():
    g, out = _world_game(PERISCOPE_DEPTH - 1)
    _run(g, 2 * 3600)
    said = [r for r in out if r.type == "off.barometer"]
    assert len(said) == 1 and "Barometern faller" in said[0].text and "periskopdjupet blir svårt" in said[0].text
    assert "Барометр" in said[0].speech and said[0].rank == 1
    sug = [r for r in out if r.type == "off.suggest.before_weather"]
    assert sug and all(r.data["order"] == "sänd kort rapport" for r in sug) and len(sug) == 1


def test_nothing_to_send_and_a_fresh_fix_gives_no_suggestion():
    g, out = _world_game(PERISCOPE_DEPTH - 1)
    for _ in range(2 * 60):
        _reported(g)
        _fixed(g)
        _run(g, 60)
    assert _types(out) == ["off.barometer"]


def test_an_old_fix_is_suggested_when_the_report_is_sent():
    g, out = _world_game(PERISCOPE_DEPTH - 1)
    off, nav = g.station(OfficerStation), g.station(NavigationStation)
    _run(g, 60)
    _reported(g)
    nav.fix_sigma, nav.last_fix_t = 3.0, g.now - FIX_AGE_S
    assert off._fix_is_old()
    off._before_weather()
    _run(g, 15)
    assert [r.data["order"] for r in out if r.type == "off.suggest.before_weather"] == ["fix"]


def test_deep_down_the_barometer_says_nothing_but_the_long_wave_does():
    g, out = _world_game(100)
    _run(g, 2 * 3600)
    assert "off.barometer" not in _types(out)
    g, out = _world_game(45)
    radio = g.station(RadioStation)
    for _ in range(2 * 60):
        radio.cable = True
        g.station(OfficerStation)._barometer_watch()
        _run(g, 60)
    said = next(r for r in out if r.type == "off.barometer")
    assert "långvåg" in said.text
    assert next(r for r in out if r.type == "off.suggest.before_weather").data["order"] == "periskopdjup"


def test_no_warning_when_the_sea_rose_while_we_were_deep():
    """Läst före och efter omslaget: trycket har fallit, men sjön är redan grov."""
    for sea, said in ((4, True), (5, False)):
        g, out = _world_game(PERISCOPE_DEPTH - 1)
        off = g.station(OfficerStation)
        _run(g, 60)
        off._baro_next = 3 * 3600                       # djupt: ingen avläsning
        g.world.time += 2 * 3600
        off._baro_next, g.world.env.sea_state = 0, sea
        off._read_barometer()
        _run(g, 15)
        assert ("off.barometer" in _types(out)) == said


def test_no_suggestion_while_they_have_us():
    g, out = _world_game(PERISCOPE_DEPTH - 1)
    for _ in range(2 * 60):
        g.knowledge.hunt_t = g.now
        _run(g, 60)
    assert "off.suggest.before_weather" not in _types(out)


def test_the_scenarios_have_no_barometer():
    g = Game(build_scenario("konvoj", random.Random(1)), seed=1)
    g.world.env.weather = _Falling(4, 6)
    off = g.station(OfficerStation)
    for _ in range(5):
        off._barometer_watch()
    assert off._baro == () and not off.on_world_patrol


@pytest.mark.slow
def test_warnings_in_a_real_day_come_before_rough_sea():
    """Vakthavandes regel mot vädrets modell, också med glesa avläsningar (var 90:e minut): efter en varning stiger sjön
    från den han ser, till 5 eller mer, inom fyra timmar."""
    warned = {1: 0, 9: 0}
    for seed in range(20):
        w, sea = _weather(seed, 3, 6), _Sea(4)
        seas, mm = [], []
        for t in range(0, 30 * 3600):
            if t % 600 == 0:
                mm.append(w.pressure_mm(sea.sea_state, t))
                seas.append(sea.sea_state)
            w.step(sea, t)
        for every in warned:
            for i in range(27, 24 * 6, every):
                if mm[i] <= ROUGH_MM and max(mm[i - 27:i:every]) - mm[i] >= FALL_MM \
                        and mm[i] <= steady_mm(seas[i]) - FALL_MM:
                    warned[every] += 1
                    assert max(seas[i + 1:i + 25]) >= max(5, seas[i] + 1)
    assert warned[1] > 20 and warned[9] > 5 and STEP_EVERY_S[0] >= 600
