"""Småfelen SM2 (utläggning 12): sambandet efter vilan, kursen på botten, radions råd efter en djuporder, kabeln på väg upp och
övningsduellens startplats."""
import math
import random

import pytest

from sim.events import ReportDelivered
from sim.game import Game
from sim.scenario import build_room, build_scenario
from sim.scenario.common import _compass
from sim.scenario.duell_ovning import NAMES
from sim.stations.radio import RadioStation
from sim.stations.radio.common import LEAVE_DEPTH, VLF_SLOW_KN
from tests.test_vilouppdrag import _two

HOUR = 3600


def _log(g):
    out = []
    g.bus.subscribe(ReportDelivered, lambda e: out.append(e.report))
    return out


def _run(g, n):
    for _ in range(n):
        g.tick()


# ------------------------------------------------------------------ sambandet efter vilan
def _both(games, n):
    for _ in range(n):
        for g in games:
            g.tick()


def _rested(before_s, after_s, key="karibien"):
    """Båten vilar från `before_s` före en tid med lägesrapport till `after_s` efter att den stängt."""
    sea, games, _ = _two(key)
    g, w = games[0], sea.world
    radio = g.station(RadioStation)
    for x in games[:2]:                         # långt från allt, stilla nog för kabeln men för djupt
        x.boat.state.depth = x.boat.state.ordered_depth = 100.0
    radio.windows, radio.report_windows = [w.time + before_s, w.time + 4 * HOUR], (w.time + before_s, w.time + 4 * HOUR)
    w0 = radio.windows[0]
    _both(games[:2], 5)
    sea.rest(0)
    w.time = w0 + radio.window_len + after_s
    log = _log(g)
    sea.wake(0)
    return g, games, radio, log


@pytest.mark.parametrize("key", ["karibien", "clyde", "nord3", "norska"])
def test_no_old_radio_times_after_the_rest(key):
    """"Sambandstillfälle kl 20:08" sagt 22:33, och staben saknade lägesrapporten från tiden då båten vilade."""
    g, games, radio, log = _rested(before_s=2 * HOUR, after_s=HOUR, key=key)
    _both(games[:2], 60)
    old = [r.type for r in log if r.type.startswith(("radio.prewarn", "radio.window_open", "radio.missed", "radio.wait", "radio.closing"))]
    assert old == [] and radio.window_pending() is None
    assert not [q for q in radio.hq.queue if "LÄGESRAPPORT" in q] and radio.hq.missed_reports == 0


def test_the_next_radio_time_after_the_rest_is_as_usual():
    g, games, radio, log = _rested(before_s=2 * HOUR, after_s=60)
    nxt = radio.windows[1] = g.now + 60
    radio.report_windows = (radio.windows[0], nxt)
    _both(games[:2], 30)
    assert [r.type for r in log if r.type.startswith("radio.prewarn")] == ["radio.prewarn"]
    assert radio._report_due(1)


def test_a_radio_time_open_when_we_wake_can_still_be_used_but_is_not_held_against_us():
    g, games, radio, log = _rested(before_s=2 * HOUR, after_s=60)
    radio.windows[1] = g.now - radio.window_len + 20
    radio.report_windows = (radio.windows[0], radio.windows[1])
    _both(games[:2], 10)
    assert radio.window_pending() == 1 and any(r.type == "radio.window_open" for r in log + g.queue.queued())
    _both(games[:2], 20)
    assert radio.hq.missed_reports == 0


def test_a_radio_time_after_the_rest_is_missed_as_usual():
    g, games, radio, log = _rested(before_s=2 * HOUR, after_s=60)
    radio.window_len = 20
    radio.windows[1] = g.now + 5
    radio.report_windows = (radio.windows[0], radio.windows[1])
    _both(games[:2], 40)
    assert radio.hq.missed_reports == 1


def test_reports_about_the_radio_queued_before_the_rest_are_dropped():
    sea, games, _ = _two()
    g, w = games[0], sea.world
    radio = g.station(RadioStation)
    radio.windows, radio.report_windows = [w.time + HOUR], ()
    _both(games[:2], 2)
    radio.say("radio.window_open", extra_delay=5)
    radio.say("radio.message", {"text": "KVAR", "telegram": 1, "telegram_kind": "telegram", "via": "mast"}, extra_delay=5)
    sea.rest(0)
    w.time += 3 * HOUR
    log = _log(g)
    sea.wake(0)
    _both(games[:2], 20)
    types = [r.type for r in log]
    assert "radio.window_open" not in types and "radio.message" in types


@pytest.mark.parametrize("word", ["radio.nothing", "radio.missed"])
def test_words_about_a_radio_time_that_closed_just_before_the_rest_are_dropped(word):
    """"Sambandstillfälle: inga nya meddelanden till oss" sagt tre timmar senare."""
    sea, games, _ = _two()
    g, w = games[0], sea.world
    radio = g.station(RadioStation)
    _both(games[:2], 2)
    radio.windows, radio.report_windows = [w.time - radio.window_len - 1, w.time + 5 * HOUR], ()
    for book in (radio._handled, radio._closed, radio._prewarned, radio._opened):
        book.add(0)
    radio.say(word, {"next": None} if word == "radio.missed" else None, extra_delay=5)
    sea.rest(0)
    w.time += 3 * HOUR
    log = _log(g)
    sea.wake(0)
    _both(games[:2], 20)
    assert word not in [r.type for r in log]


def test_words_about_a_radio_time_still_open_after_a_short_rest_are_said():
    sea, games, _ = _two()
    g, w = games[0], sea.world
    radio = g.station(RadioStation)
    radio.windows, radio.report_windows = [w.time + 60], ()
    for x in games[:2]:
        x.boat.state.depth = x.boat.state.ordered_depth = 100.0
    _both(games[:2], 61)
    g.queue.drop(lambda r: True)
    radio.say("radio.window_open", extra_delay=5)
    sea.rest(0)
    w.time += 300
    log = _log(g)
    sea.wake(0)
    _both(games[:2], 20)
    assert "radio.window_open" in [r.type for r in log]


# ------------------------------------------------------------------ kursen på botten
def _lying(seed=1):
    g = Game(build_scenario("kuba", random.Random(seed)), seed=seed, warm_up=False)
    st, sys = g.boat.state, g.boat.sys
    st.halt()
    sys.on_bottom = sys.bottom_contact = True
    return g


def _ack(g, order, type):
    g.queue.drop(lambda r: True)
    g.command(order)
    from sim import phrases
    r = next(r for r in g.queue.queued() if r.type == type)
    return r, phrases.PHRASES[type](r.data)


def test_a_course_on_the_bottom_says_that_we_lie_there():
    """Navigatören kvitterade kursen som om vi gick dit, och båten låg kvar på botten."""
    from sim.knowledge import Waypoint
    g = _lying()
    r, text = _ack(g, "kurs 194", "nav.course.ack")
    assert r.data.get("bottom") and "ligger på botten" in text
    x, y = g.own_position_estimate()
    g.knowledge.waypoints["fartyget 3"] = Waypoint("fartyget 3", x + 4.0, y, 0.2, g.now, "staben")
    r, text = _ack(g, "kurs mot fartyget 3", "nav.steer")
    assert r.data.get("bottom") and "ligger på botten" in text
    from sim.en import fras_navigation
    assert "on the bottom" in fras_navigation.PHRASES["nav.steer"](r.data)


@pytest.mark.parametrize("order", ["kurs 194, fart 5", "kurs 194, djup 60", "kurs 194, sakta back", "fart 5, kurs 194"])
def test_no_word_about_the_bottom_when_the_same_line_lifts_us(order):
    r, text = _ack(_lying(), order, "nav.course.ack")
    assert "bottom" not in r.data and "botten" not in text


@pytest.mark.parametrize("order", ["kurs 194, fart 40", "kurs 194, djup 900"])
def test_a_refused_order_on_the_same_line_does_not_lift_us(order):
    g = _lying()
    r, text = _ack(g, order, "nav.course.ack")
    assert g.boat.sys.on_bottom and r.data.get("bottom") and "ligger på botten" in text


def _deep(g, depth=120.0):
    g.boat.state.depth = g.boat.state.ordered_depth = depth
    return g


def _blow_is_answered(g):
    """Den första gången frågar maskin (`confirm_once`), den andra verkställs ordern."""
    g.command("nödblåsning")
    assert not g.boat.sys.blowing


@pytest.mark.parametrize("order", ["kurs 194, nödblåsning", "nödblåsning, kurs 194"])
def test_no_word_about_the_bottom_when_the_blow_on_the_same_line_takes_us_up(order):
    """"Vi blir kvar tills vi får fart eller ett nytt djup", och på samma rad gick vi rakt upp till ytan."""
    g = _deep(_lying())
    _blow_is_answered(g)
    r, text = _ack(g, order, "nav.course.ack")
    assert g.boat.sys.blowing and "bottom" not in r.data and "botten" not in text
    g = _deep(_lying())
    g.boat.sys.flooding = 5.0                           # vatten ombord: maskin frågar inte
    r, _ = _ack(g, order, "nav.course.ack")
    assert g.boat.sys.blowing and "bottom" not in r.data


@pytest.mark.parametrize("order", ["kurs 194, nödblåsning", "nödblåsning, kurs 194"])
def test_a_blow_that_does_not_happen_leaves_us_on_the_bottom(order):
    g = _deep(_lying())                                 # maskin frågar först
    r, _ = _ack(g, order, "nav.course.ack")
    assert not g.boat.sys.blowing and r.data.get("bottom")
    g = _deep(_lying())
    _blow_is_answered(g)
    g.boat.sys.hp_air = 0.0                             # luften är slut
    r, _ = _ack(g, order, "nav.course.ack")
    assert not g.boat.sys.blowing and r.data.get("bottom")


def test_the_question_about_the_blow_is_asked_once_as_before():
    """Navigatörens fråga om nödblåsningen går får inte räknas som kaptenens första."""
    g = _deep(_lying())
    g.command("kurs 194, nödblåsning")
    assert not g.boat.sys.blowing
    g.command("nödblåsning")
    assert g.boat.sys.blowing


@pytest.mark.parametrize("order", ["kurs 194, smygmotor, fart 12", "kurs 194, stäng reaktorn, fart 12", "kurs 194, smygmotor, back 9"])
def test_a_speed_refused_after_the_engine_changed_on_the_same_line_does_not_lift_us(order):
    """Farten prövades mot turbinen vi gick på, och nekades sedan på smygmotorn: beskedet om botten uteblev."""
    g = _lying()
    g.boat.sys.propulsion = "turbine"
    r, text = _ack(g, order, "nav.course.ack")
    assert g.boat.sys.propulsion == "electric" and g.boat.sys.on_bottom
    assert r.data.get("bottom") and "ligger på botten" in text


@pytest.mark.parametrize("engine, order", [("electric", "kurs 194, turbin, fart 12"), ("turbine", "kurs 194, smygmotor, fart 4"),
                                           ("turbine", "kurs 194, fart 12, smygmotor")])
def test_a_speed_the_engine_on_the_same_line_can_give_lifts_us(engine, order):
    g = _lying()
    g.boat.sys.propulsion = engine
    r, _ = _ack(g, order, "nav.course.ack")
    assert not g.boat.sys.on_bottom and "bottom" not in r.data


def test_stopped_on_the_same_line_we_still_lie_there():
    assert _ack(_lying(), "kurs 194, fart 0", "nav.course.ack")[0].data.get("bottom")


def test_a_course_in_the_water_is_acknowledged_as_before():
    g = Game(build_scenario("kuba", random.Random(1)), seed=1, warm_up=False)
    r, text = _ack(g, "kurs 194", "nav.course.ack")
    assert "bottom" not in r.data and "botten" not in text


# ------------------------------------------------------------------ radions råd efter en djuporder
def _leaving():
    g = Game(build_scenario("karibien", random.Random(1)), seed=1)
    st = g.boat.state
    st.depth = st.ordered_depth = 15.0
    st.speed = st.ordered_speed = 3.0
    g.boat.sys.propulsion = "electric"
    radio = g.station(RadioStation)
    g.queue.drop(lambda r: True)
    log = _log(g)
    return g, radio, log


def _leaves(log):
    return [r.data["order"] for r in log if r.type == "radio.suggest.leave"]


def test_a_deeper_order_replaces_the_depth_in_the_advice_to_leave(monkeypatch):
    """Ja på "djup 100, fart 4" tog båten upp igen, fast kaptenen beordrat 150 meter innan rådet sades."""
    monkeypatch.setattr(RadioStation, "dive_depth", lambda self, want, **kw: want)
    g, radio, log = _leaving()
    radio._leave_advice()
    assert [r.data["depth"] for r in g.queue.queued() if r.type == "radio.suggest.leave"] == [LEAVE_DEPTH]
    g.command(f"djup {LEAVE_DEPTH + 50}")
    _run(g, 40)
    assert _leaves(log) == ["fart 4"]


def test_the_advice_to_leave_stands_after_a_shallower_order(monkeypatch):
    monkeypatch.setattr(RadioStation, "dive_depth", lambda self, want, **kw: want)
    g, radio, log = _leaving()
    radio._leave_advice()
    g.command("djup 40")
    _run(g, 40)
    assert _leaves(log) == [f"djup {LEAVE_DEPTH}, fart 4"]


def test_a_whole_order_leaves_nothing_to_advise(monkeypatch):
    monkeypatch.setattr(RadioStation, "dive_depth", lambda self, want, **kw: want)
    g, radio, log = _leaving()
    radio._leave_advice()
    g.command(f"djup {LEAVE_DEPTH + 50}, fart 4")
    _run(g, 40)
    assert _leaves(log) == []


# ------------------------------------------------------------------ kabeln när vi bara passerar
def _passing(depth, ordered, speed):
    g = Game(build_scenario("karibien", random.Random(1)), seed=1)
    st, radio = g.boat.state, g.station(RadioStation)
    st.depth, st.ordered_depth = float(depth), float(ordered)
    st.speed = st.ordered_speed = float(speed)
    radio.windows = [g.now]
    g.queue.drop(lambda r: True)
    radio._receive(0)
    return [r.type for r in g.queue.queued()], [r.data.get("order") for r in g.queue.queued()], radio


@pytest.mark.parametrize("ordered", [14, 28, 120])
def test_no_speed_for_the_cable_when_we_only_pass_its_depth(ordered):
    """Karibien frö 5 på väg hem: fart 3 för kabeln på 43 m, på väg till antenndjup där masten tar emot."""
    types, _, radio = _passing(43, ordered, 7)
    assert types == [] and not radio.cable


def test_the_cable_still_wants_low_speed_when_we_stay_at_its_depth():
    assert _passing(43, 40, 7)[1][-1] == f"fart {VLF_SLOW_KN}"


def test_the_cable_receives_on_the_way_up_in_low_speed():
    types, _, radio = _passing(43, 14, 3)
    assert types == ["radio.cable.out"] and radio._vlf == 1


# ------------------------------------------------------------------ övningsduellens startplats
def test_the_other_boats_place_agrees_with_the_order():
    """Stabens plats hamnade 0,3 sjömil från oss medan ordern sa fyra sjömil åt ett annat håll."""
    for seed in range(150):
        scs = build_room("duell-ovning", random.Random(seed))
        for k, sc in enumerate(scs):
            me = sc.world.boats[k].state
            other = sc.world.boats[1 - k].state
            name, x, y = sc.known_positions[0][:3]
            true = math.hypot(other.x - me.x, other.y - me.y)
            said = math.hypot(x - me.x, y - me.y)
            assert name.startswith(NAMES[1 - k])
            assert abs(said - round(true)) <= 1.0, seed
            way = _compass(math.degrees(math.atan2(x - me.x, y - me.y)))
            assert f"SJÖMIL {way}\n" in sc.secret_order, seed
