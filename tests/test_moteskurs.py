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
from sim.moteskurs import AREA, AWAY, LATE, MEET, MEET_MAX_H, NEAR, TIME, passing_on, rendezvous, within
from sim.overfart import TASK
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
    elif way.kind == LATE:
        assert way.hours > MEET_MAX_H and way.nearest <= nm - 0.1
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


def test_faster_but_only_just_is_late_and_not_away():
    late = rendezvous(14.0, 0.0, (90.0, 4.0), 5.0)
    assert late.kind == LATE and late.course == 90 and late.hours == pytest.approx(14.0)
    assert rendezvous(14.0, 0.0, (90.0, 4.0), 6.0).kind == MEET


@pytest.mark.parametrize("seed", range(20))
def test_the_course_within_a_limit_is_the_best_one(seed):
    """Tar tiden slut före mötet: ingen annan kurs är närmare målet någon gång innan dess."""
    r = random.Random(seed)
    b, nm, motion, end = math.radians(r.uniform(0, 360)), r.uniform(5, 15), (r.uniform(0, 360), r.uniform(2, 12)), r.uniform(0.2, 1.0)
    dx, dy = nm * math.sin(b), nm * math.cos(b)
    way = within(dx, dy, motion, 6.0, lambda course: (end, TIME))
    a, best = math.radians(motion[0]), nm
    for c in range(0, 360, 3):
        for t in (end * i / 20 for i in range(21)):
            best = min(best, math.hypot(dx + (motion[1] * math.sin(a) - 6.0 * math.sin(math.radians(c))) * t,
                                        dy + (motion[1] * math.cos(a) - 6.0 * math.cos(math.radians(c))) * t))
    assert way.nearest <= best + 0.11 and way.hours <= end


# ------------------------------------------------------------------ svaret
def test_we_meet_it_and_the_boat_gets_there(g):
    _target(g, 8.0, 0.0, (0.0, 4.0))
    r = _steer(g)
    assert r.data["way"] == MEET and 0 < r.data["course"] < 90 and abs(r.data["bearing"] - 90) < 2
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
    _target(g, 6.0, 0.0, (0.0, 15.0))
    r = _steer(g)
    assert r.data["way"] == NEAR and "som närmast" in r.text and 0 < r.data["course"] < 90


def test_it_draws_away_and_he_says_so(g):
    _target(g, 0.0, 10.0, (0.0, 15.0))
    r = _steer(g)
    assert r.data["way"] == AWAY and r.data["course"] in (359, 0, 1) and "går ifrån oss" in r.text


def test_stopped_he_says_the_speed_he_assumed(g):
    g.command("stopp")
    _run(g, 200)
    _target(g, 8.0, 0.0, (0.0, 4.0))
    r = _steer(g)
    assert r.data["still"] and r.data["speed"] == 5.0 and "Vi ligger stilla. I 5 knop" in r.text


@pytest.mark.parametrize("order", ["kurs mot styrkan, turbin, fart 8", "turbin, fart 8, kurs mot styrkan", "kurs mot styrkan och turbin och fart 8"])
def test_the_speed_on_the_same_line_counts(g, order):
    g.command("stopp")
    _run(g, 200)
    _target(g, 8.0, 0.0, (0.0, 7.0))
    r = _steer(g, order)
    assert r.data["speed"] == 8.0 and "still" not in r.data and not _said(g, "nav.steer.speed")


def test_a_speed_we_cannot_make_does_not_count(g):
    _target(g, 8.0, 0.0, (0.0, 4.0))
    assert _steer(g, "smygmotor, kurs mot styrkan, fart 8").data["speed"] == 5.0        # smygmotorn: farten nekas


@pytest.mark.parametrize("line, health, speed", [
    ("stäng reaktorn, fart 12", 1.0, 5.0),              # reaktorn av: smygmotorn, och farten nekas
    ("stäng reaktorn, turbin, fart 12", 1.0, 5.0),      # turbinen nekas utan reaktorn
    ("fart 12, stäng reaktorn", 1.0, 5.0),              # farten går, och sjunker sedan till smygmotorns
    ("smygmotor, fart 4", 0.5, 2.5),                    # skadad framdrivning: smygmotorn orkar inte 4
    ("back 20", 1.0, 5.0),                              # en back vi inte orkar nekas också
    ("turbin, fart 12", 1.0, 12.0)])
def test_the_speed_is_tried_on_the_engine_the_line_leaves_us_with(g, line, health, speed):
    """Mötet räknades i 12 knop när raden stängde reaktorn, och farten nekades sedan."""
    g.boat.sys.propulsion = "turbine"
    g.boat.sys.health["propulsion"] = health
    _target(g, 6, 0, (0.0, 6.0))
    r = _steer(g, "kurs mot styrkan, " + line)
    assert r.data["speed"] == speed and "still" not in r.data
    assert g.boat.state.ordered_speed == speed          # det navigatören räknade i är det vi går i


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
    _target(g, 8.0, 0.0, (0.0, 4.5))
    first = _steer(g)
    g.command("turbin, fart 10")
    _run(g, 30)
    again = _said(g, "nav.steer.speed")
    assert len(again) == 1 and again[0].data["speed"] == 10 and "Ny kurs" in again[0].text
    assert again[0].data["course"] - first.data["course"] > 10 and g.boat.state.ordered_course == again[0].data["course"]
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
        _target(g, 8.0, 0.0, (0.0, 4.5))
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


@pytest.mark.parametrize("since", [-120, 600, 3600])
def test_never_when_we_are_there_or_the_meeting_has_been(g, since):
    """Framme beordrar kaptenen låg fart för att lyssna: navigatören lade om kursen upp till 109 grader efter ett mål som gick."""
    g.command("turbin, fart 8")
    _run(g, 200)
    _target(g, 4.0, 0.0, (0.0, 6.0))
    r = _steer(g)
    _run(g, round(r.data["minutes"] * 60) + since)
    g.command("fart 4")
    _run(g, 30)
    assert not _said(g, "nav.steer.speed") and g.boat.state.ordered_course == r.data["course"] and _nav(g)._meet is None


def test_no_meeting_at_the_new_speed_holds_the_course_and_he_says_so(g):
    g.command("turbin, fart 10")
    _run(g, 200)
    _target(g, 3.0, 0.0, (45.0, 8.0))
    c = _steer(g).data["course"]
    _run(g, 300)
    g.command("fart 3")
    _run(g, 30)
    r = _said(g, "nav.steer.speed")[-1]
    assert r.data["way"] == AWAY and r.data["held"] and "Vi håller kurs" in r.text and g.boat.state.ordered_course == c
    g.command("fart 10")                        # upp igen: då finns mötet
    _run(g, 30)
    assert _said(g, "nav.steer.speed")[-1].data["way"] == MEET


def test_a_stop_on_the_way_does_not_forget_the_meeting(g):
    g.command("turbin, fart 8")
    _run(g, 200)
    _target(g, 8.0, 0.0, (0.0, 4.0))
    c = _steer(g).data["course"]
    g.command("stopp")
    _run(g, 1500)
    g.command("fart 8")
    _run(g, 30)
    assert g.boat.state.ordered_course < c - 3 and _said(g, "nav.steer.speed")


# ------------------------------------------------------------------ områdets kant, patrullens slut, sökbenet
def test_the_edge_of_the_area_comes_first(g):
    """Han lovade ett möte trettio sjömil utanför området och bad oss sedan vända vid kanten."""
    nav = _nav(g)
    _target(g, nav.area_nm - 2 - nav.est_x, 6.0, (90.0, 4.0))
    r = _steer(g)
    assert r.data["way"] == NEAR and r.data["edge"] == AREA and "hinner vi inte fram inom kvadrat 7, men kommer som närmast" in r.text
    _run(g, round(r.data["minutes"] * 60) - 120)
    assert not _said(g, "nav.suggest.area") and nav.area_nm - 1 < nav.est_x < nav.area_nm
    x, y = g.knowledge.waypoints["Styrkan"].at(g.now)
    assert math.hypot(x - nav.est_x, y - nav.est_y) == pytest.approx(r.data["nearest"], abs=0.5)


def test_the_end_of_the_patrol_comes_first(g):
    g.world.patrol_end = g.now + 1800
    _target(g, 8.0, 0.0, (0.0, 4.0))
    r = _steer(g)
    assert r.data["edge"] == TIME and r.data["minutes"] <= 30 and "innan patrullen är slut" in r.text


def test_no_edge_when_the_order_is_to_leave(g):
    _target(g, 8.0, 6.0, (90.0, 4.0))
    nav = _nav(g)
    assert nav.way_to("Styrkan").edge == AREA
    g.knowledge.order_tasks = frozenset({TASK})             # på väg till nästa hav: kanten är dit vi ska
    assert nav.crossing() and nav.way_to("Styrkan").edge != AREA


def _search(g):
    return [p for p in _nav(g).idle_proposals() if p.type == "nav.suggest.search"]


def test_no_search_leg_off_the_meeting_he_promised(g):
    """Efter en halvtimmes tystnad föreslog han ett sökben 90 grader från kursen till mötet en timme bort."""
    nav = _nav(g)
    nav._quiet_contact_picture = lambda: True
    _target(g, 8.0, 0.0, (0.0, 4.0))
    r = _steer(g)
    _run(g, 1900)
    assert r.data["minutes"] > 40 and not _search(g)
    _run(g, round(r.data["minutes"] * 60) - 1900 + 60)
    assert _search(g)                           # mötet har varit och ingen hörs


def test_a_search_leg_when_there_is_no_meeting(g):
    nav = _nav(g)
    nav._quiet_contact_picture = lambda: True
    _target(g, 0.0, 10.0, (0.0, 15.0))
    assert _steer(g).data["way"] == AWAY
    _run(g, 1900)
    assert _search(g)


# ------------------------------------------------------------------ sparat, språken, medbåten
def test_saved_and_loaded(g):
    _target(g, 8.0, 0.0, (0.0, 4.5))
    _steer(g)
    old = json.loads(json.dumps(g.to_state()))
    a = Game.from_state(old)
    a.reports = []
    a.bus.subscribe(ReportDelivered, lambda e: a.reports.append(e.report))
    a.command("turbin, fart 10")
    _run(a, 30)
    assert _said(a, "nav.steer.speed")


def test_an_older_save_has_no_meeting(g):
    _target(g, 8.0, 0.0, (0.0, 4.5))
    _steer(g)
    nav = _nav(g)
    del nav._meet, nav._meet_due
    a = Game.from_state(json.loads(json.dumps(g.to_state())))
    c = a.boat.state.ordered_course
    a.command("turbin, fart 10")
    _run(a, 30)
    assert _nav(a)._meet is None and a.boat.state.ordered_course == c


@pytest.mark.parametrize("way", [{"way": MEET, "minutes": 1.2, "nearest": 0.1}, {"way": NEAR, "minutes": 95.0, "nearest": 4.1},
                                 {"way": NEAR, "minutes": 95.0, "nearest": 4.1, "edge": AREA}, {"way": AWAY, "edge": TIME}, {"way": AWAY},
                                 {"way": LATE}, {"way": AWAY, "held": True}, {"way": MEET, "minutes": 0.3, "nearest": 0.1}])
def test_the_words_in_three_languages(way):
    d = {"name": "konvoj 1", "course": 132, "bearing": 95.0, "range": 14.2, "sigma": 2.1, "speed": 8.0, "kn": 8.0, "still": True, "area": "kvadrat 7", **way}
    for typ in ("nav.steer", "nav.steer.speed", "nav.suggest.task"):
        data = {**d, "speed": None} if typ == "nav.suggest.task" else d
        sv, eng, ru = phrases.PHRASES[typ](data), en.fraser()[typ](data), phrases.RU_PHRASES[typ](data)
        assert "132" in sv or typ == "nav.suggest.task"
        assert "knop" in sv and "knots" in eng and "knop" not in eng and not any("a" <= c <= "z" for c in ru.lower())
        assert "через 0" not in ru and "kvadrat" not in eng


def test_what_the_navigator_says_about_a_target_that_draws_away():
    """"som går i bäring 068" lät som konvojens kurs, och rådet om kursen sade inte vad den är till för när vi ändå inte hinner fram."""
    d = {"name": "konvoj 1", "course": 68, "bearing": 68.0, "range": 14.2, "sigma": 2.1, "speed": 3.0, "way": AWAY}
    assert "som nu ligger i bäring 068" in phrases.PHRASES["nav.steer"](d)
    for slow in ({}, {"slow": 4}):
        t = {**d, "kn": 3.0, "speed": None, **slow}
        assert phrases.PHRASES["nav.suggest.task"](t).endswith(", så kommer vi inte längre ifrån än vi måste.")
        assert en.fraser()["nav.suggest.task"](t).endswith(", so that we fall no farther behind than we must.")
    assert phrases.PHRASES["nav.suggest.task"]({**d, "kn": 8.0, "speed": None, "way": MEET, "minutes": 30.0}).endswith("kurs mot konvoj 1.")


def test_the_medbat_leaves_the_course_to_the_navigator():
    assert not hasattr(Botkapten, "moteskurs")
