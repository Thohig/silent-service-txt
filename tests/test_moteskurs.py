"""`kurs mot <plats>` mot ett mål som går (`sim/moteskurs.py`, `navigation/steering.py`): navigatören räknar mötet."""
import json
import math
import random

import pytest

from sim import en, phrases
from sim.botkapten.kapten import Botkapten
from sim.events import PositionReported, ReportDelivered
from sim.game import Game
from sim.geo import angle_diff
from sim.moteskurs import AWAY, MEET, NEAR, passing_on, rendezvous
from sim.scenario import build_scenario
from sim.stations.navigation import NavigationStation


@pytest.fixture
def g():
    game = Game(build_scenario("kuba", random.Random(3)), seed=3)
    game.reports = []
    game.bus.subscribe(ReportDelivered, lambda e: game.reports.append(e.report))
    game.command("djup 60, fart 5, kurs 0")
    _run(game, 200)
    game.reports.clear()
    return game


def _run(g, seconds):
    for _ in range(seconds):
        g.tick()


def _nav(g):
    return g.station(NavigationStation)


def _target(g, dx, dy, motion, name="Styrkan", t=None):
    nav = _nav(g)
    g.bus.publish(PositionReported(g.now, name, nav.est_x + dx, nav.est_y + dy, 0.1, g.now if t is None else t, "test", motion=motion))


def _said(g, typ):
    return [r for r in g.reports if r.type == typ]


def _steer(g, order="kurs mot styrkan"):
    g.command(order)
    _run(g, 20)
    return _said(g, "nav.steer")[-1]


# ------------------------------------------------------------------ räkningen
@pytest.mark.parametrize("seed", range(40))
def test_no_other_course_comes_closer(seed):
    """Kursen är den bästa: ingen annan hel grad ger ett möte, eller en närmare passage, om den svarar att vi inte hinner."""
    r = random.Random(seed)
    b, nm, motion, kn = math.radians(r.uniform(0, 360)), r.uniform(3, 25), (r.uniform(0, 360), r.uniform(2, 20)), r.choice([4.0, 5.0, 8.0, 12.0])
    dx, dy = nm * math.sin(b), nm * math.cos(b)
    way = rendezvous(dx, dy, motion, kn)
    best = min(passing_on(dx, dy, motion, c, kn)[0] for c in range(360))
    if way.kind == MEET:
        assert way.nearest < 0.5 and way.hours > 0
    elif way.kind == NEAR:
        assert 0.5 < way.nearest <= best + 0.05 and way.hours > 0
    else:
        assert abs(angle_diff(way.course, math.degrees(b))) <= 0.5
        assert best > nm - 0.15 or kn >= motion[1] or passing_on(dx, dy, motion, min(
            range(360), key=lambda c: passing_on(dx, dy, motion, c, kn)[0]), kn)[1] > 11.5


def test_the_three_cases():
    assert rendezvous(10.0, 0.0, (180.0, 8.0), 10.0).kind == MEET           # tvärs förbi, och vi är fortare
    late = rendezvous(10.0, 0.0, (180.0, 15.0), 5.0)
    assert late.kind == NEAR and 90 < late.course < 180 and 5 < late.nearest < 10
    gone = rendezvous(0.0, 10.0, (0.0, 15.0), 5.0)
    assert gone.kind == AWAY and gone.course == 0


# ------------------------------------------------------------------ svaret
def test_we_meet_it_and_the_boat_gets_there(g):
    _target(g, 8.0, 0.0, (180.0, 4.0))
    r = _steer(g)
    assert r.data["way"] == MEET and 90 < r.data["course"] < 180 and abs(r.data["bearing"] - 90) < 2
    assert "möts vi om" in r.text and g.boat.state.ordered_course == r.data["course"] and "ligger stilla" not in r.text
    nav, wp = _nav(g), g.knowledge.waypoints["Styrkan"]
    assert nav.goal_left()[2] == pytest.approx(r.data["minutes"] * 60, abs=240)
    nearest = 99.0
    for _ in range(round(r.data["minutes"] * 60) + 300):
        g.tick()
        x, y = wp.at(g.now)
        nearest = min(nearest, math.hypot(x - nav.est_x, y - nav.est_y))
    assert nearest < 0.6
    assert not _said(g, "nav.steer.speed")


def test_we_do_not_make_it_and_he_says_how_close(g):
    _target(g, 10.0, 0.0, (180.0, 15.0))
    r = _steer(g)
    assert r.data["way"] == NEAR and "som närmast" in r.text and 90 < r.data["course"] < 180


def test_it_draws_away_and_he_says_so(g):
    _target(g, 0.0, 10.0, (0.0, 15.0))
    r = _steer(g)
    assert r.data["way"] == AWAY and r.data["course"] in (359, 0, 1) and "går ifrån oss" in r.text


def test_stopped_he_says_the_speed_he_assumed(g):
    g.command("stopp")
    _run(g, 200)
    _target(g, 8.0, 0.0, (180.0, 4.0))
    r = _steer(g)
    assert r.data["still"] and r.data["speed"] == 5.0 and "Vi ligger stilla. I 5 knop" in r.text


@pytest.mark.parametrize("order", ["kurs mot styrkan, turbin, fart 8", "turbin, fart 8, kurs mot styrkan", "kurs mot styrkan och turbin och fart 8"])
def test_the_speed_on_the_same_line_counts(g, order):
    g.command("stopp")
    _run(g, 200)
    _target(g, 8.0, 0.0, (180.0, 7.0))
    r = _steer(g, order)
    assert r.data["speed"] == 8.0 and "still" not in r.data and not _said(g, "nav.steer.speed")


def test_a_speed_we_cannot_make_does_not_count(g):
    _target(g, 8.0, 0.0, (180.0, 4.0))
    assert _steer(g, "smygmotor, kurs mot styrkan, fart 8").data["speed"] == 5.0        # smygmotorn: farten nekas


def test_a_fixed_place_is_as_before(g):
    _target(g, 6.0, 6.0, None, "Posten")
    r = _steer(g, "kurs mot posten")
    assert set(r.data) == {"name", "course", "range", "sigma"} and r.data["course"] == 45
    assert r.text.startswith("Kurs 045 mot Posten, 8,") and _nav(g)._meet is None
    g.command("turbin, fart 8")
    _run(g, 30)
    assert not _said(g, "nav.steer.speed") and g.boat.state.ordered_course == 45


def test_a_position_that_holds_later_is_a_place(g):
    """Polarisbåten passerar platsen om en timme (9.4): till dess är den en plats."""
    _target(g, 6.0, 6.0, (180.0, 10.0), t=g.now + 3600)
    assert "way" not in _steer(g).data


# ------------------------------------------------------------------ en ny fart
def test_a_new_speed_moves_the_course_and_he_says_it_once(g):
    _target(g, 8.0, 0.0, (180.0, 4.5))
    first = _steer(g)
    g.command("turbin, fart 10")
    _run(g, 30)
    again = _said(g, "nav.steer.speed")
    assert len(again) == 1 and again[0].data["speed"] == 10 and "Ny kurs" in again[0].text
    assert first.data["course"] - again[0].data["course"] > 10 and g.boat.state.ordered_course == again[0].data["course"]
    assert _nav(g).heading_for == ("Styrkan", again[0].data["course"])
    g.command("fart 10")
    _run(g, 30)
    assert len(_said(g, "nav.steer.speed")) == 1


def test_a_speed_that_hardly_moves_it_is_not_worth_a_word(g):
    _target(g, 0.0, 8.0, (180.0, 6.0))              # rakt mot oss
    c = _steer(g).data["course"]
    g.command("fart 4")
    _run(g, 30)
    assert not _said(g, "nav.steer.speed") and g.boat.state.ordered_course == c


def test_never_after_another_course_or_under_a_hunt_or_with_another_task(g):
    nav = _nav(g)
    for what in ("course", "line", "hunt", "torpedo", "steer"):
        _target(g, 8.0, 0.0, (180.0, 4.5))
        _steer(g, "turbin, fart 5, kurs mot styrkan")
        g.reports.clear()
        order = "fart 10"
        if what == "course":
            g.command(f"kurs {g.boat.state.ordered_course:03.0f}")          # också samma: nu är den kaptenens
        elif what == "line":
            order = "fart 10, kurs 200"
        elif what == "hunt":
            g.knowledge.hunt_t = g.now
        elif what == "torpedo":
            g.knowledge.torpedo_t = g.now
        else:
            nav.steer = object()
        held = g.boat.state.ordered_course
        g.command(order)
        nav._meet_again()
        assert not _said(g, "nav.steer.speed") and g.boat.state.ordered_course == (200 if what == "line" else held), what
        nav.steer = None
        g.knowledge.hunt_t = g.knowledge.torpedo_t = -10**9
        nav._meet_again()
        assert g.boat.state.ordered_course == (200 if what == "line" else held), what


# ------------------------------------------------------------------ sparat, språken, medbåten
def test_saved_and_loaded(g):
    _target(g, 8.0, 0.0, (180.0, 4.5))
    _steer(g)
    old = json.loads(json.dumps(g.to_state()))
    a = Game.from_state(old)
    a.reports = []
    a.bus.subscribe(ReportDelivered, lambda e: a.reports.append(e.report))
    a.command("turbin, fart 10")
    _run(a, 30)
    assert _said(a, "nav.steer.speed")


def test_an_older_save_has_no_meeting(g):
    _target(g, 8.0, 0.0, (180.0, 4.5))
    _steer(g)
    nav = _nav(g)
    del nav._meet, nav._meet_due
    a = Game.from_state(json.loads(json.dumps(g.to_state())))
    c = a.boat.state.ordered_course
    a.command("turbin, fart 10")
    _run(a, 30)
    assert _nav(a)._meet is None and a.boat.state.ordered_course == c


@pytest.mark.parametrize("way", [{"way": MEET, "minutes": 1.2, "nearest": 0.1}, {"way": NEAR, "minutes": 95.0, "nearest": 4.1}, {"way": AWAY}])
def test_the_words_in_three_languages(way):
    d = {"name": "konvoj 1", "course": 132, "bearing": 95.0, "range": 14.2, "sigma": 2.1, "speed": 8.0, "kn": 8.0, "still": True, **way}
    for typ in ("nav.steer", "nav.steer.speed", "nav.suggest.task"):
        data = {**d, "speed": None} if typ == "nav.suggest.task" else d
        sv, eng, ru = phrases.PHRASES[typ](data), en.fraser()[typ](data), phrases.RU_PHRASES[typ](data)
        assert "132" in sv or typ == "nav.suggest.task"
        assert "knop" in sv and "knots" in eng and "knop" not in eng and not any("a" <= c <= "z" for c in ru.lower())


def test_the_medbat_leaves_the_course_to_the_navigator():
    assert not hasattr(Botkapten, "moteskurs")
