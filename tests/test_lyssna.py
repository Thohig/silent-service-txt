"""Radion vill upp och lyssna utanför sambandstiderna (UT10 punkt 2, `stations/radio/listen.py`): skälen, faran som går före, att det
inte tjatas, och att besättningen inte vet mer än den hört."""
import pytest

from sim.epok import CRISIS, PEACE, WAR
from sim.events import Boarded, ReportDelivered
from sim.stations.radio import RadioStation
from sim.stations.radio.listen import CALM_S, HEARD_S
from test_epoken import _sea, _step
from sim.epok import CRISIS_W


def _boat(phase=CRISIS, key="norska", depth=150.0):
    """En båt på djupet, krisen läst, mitt emellan två sambandstider: (hav, spel, radion, råden)."""
    sea, games, th = _sea(key, boats=2, seed=8)
    g, r = games[0], games[0].station(RadioStation)
    out = []
    g.bus.subscribe(ReportDelivered, lambda e: out.append(e.report))
    g.bus.publish(Boarded(0))
    sea.rest(1)                                 # den andra båten vilar
    if phase == CRISIS:
        _step(sea.world, th, CRISIS_W)
        sea.world.time = 0
    g.knowledge.fleet.phase = phase
    st = g.boat.state
    st.depth = st.ordered_depth = depth
    st.speed = st.ordered_speed = 4.0
    return sea, g, r, out


def _run(g, seconds):
    for _ in range(seconds):
        g.tick()


def _asked(out):
    return [r for r in out if r.type == "radio.suggest.listen"]


def _pass_window(g, r, out):
    """Kör förbi den första sambandstiden på djupet, tills radion bett om att få lyssna eller några minuter gått."""
    g.world.time = r.windows[0] + r.window_len - 5
    for _ in range(400):
        g.tick()
        if _asked(out):
            break


def test_a_missed_window_in_the_crisis_is_a_reason_to_go_up_and_listen():
    sea, g, r, out = _boat()
    _pass_window(g, r, out)
    (s,) = _asked(out)
    assert s.data["order"] == "antenndjup" and g.clock_str(r.windows[0])[:5] in s.text and "krisen" in s.text
    g.command("ja")
    _run(g, 900)
    assert g.boat.state.depth < 31 and len(_asked(out)) == 1
    (done,) = [x for x in out if x.type == "radio.listened"]
    assert "inget nytt" in done.text and done.data["depth"] == 150


def test_not_in_peace_and_not_once_the_war_is_known():
    for phase in (PEACE, WAR):
        sea, g, r, out = _boat(phase)
        if phase == WAR:
            g.knowledge.nuclear_orders.append((0, None, True, "telegram"))
        _pass_window(g, r, out)
        assert not _asked(out) and r._listen_why is None


def test_sharp_fire_is_a_reason_also_in_peace_but_not_until_it_is_over():
    sea, g, r, out = _boat(PEACE)
    g.world.time = 1000
    g.knowledge.torpedo_t = g.knowledge.hunt_t = g.now
    _run(g, CALM_S - 20)
    assert not _asked(out)
    _run(g, 2400)
    (s,) = _asked(out)
    assert "skjutit skarpt" in s.text and "krig" in s.text


@pytest.mark.parametrize("no", ["nej", None])
def test_it_is_said_once_for_each_reason(no):
    sea, g, r, out = _boat()
    _pass_window(g, r, out)
    if no:
        g.command(no)
    _run(g, 2400)
    assert len(_asked(out)) == 1


def test_the_antenna_up_for_a_while_answers_the_question():
    sea, g, r, out = _boat(depth=28.0)
    r._need_to_listen("missed", 0)
    g.world.time = 1000
    _run(g, HEARD_S + 20)
    assert r._listen_why is None and not _asked(out)


def test_the_war_that_came_while_we_were_deep_is_heard_after_the_advice():
    sea, g, r, out = _boat()
    _pass_window(g, r, out)
    th, w = sea.world.spawners[0], sea.world
    w.epoch._begin(w, th, WAR, [], "luftvarnet")
    assert not g.knowledge.at_war()[0] and "krig med" not in _asked(out)[0].text.lower()
    g.command("ja")
    _run(g, 600)
    assert g.knowledge.at_war()[0] and not [x for x in out if x.type == "radio.listened"]


def test_the_words_are_the_same_whether_the_war_has_come_or_not():
    texts = []
    for war in (False, True):
        sea, g, r, out = _boat()
        if war:
            sea.world.epoch._begin(sea.world, sea.world.spawners[0], WAR, [], "luftvarnet")
        _pass_window(g, r, out)
        texts.append([(x.t if hasattr(x, "t") else 0, x.text) for x in _asked(out)])
    assert texts[0] == texts[1] and texts[0]


def test_it_never_happens_in_a_pass_or_in_a_scenario():
    sea, g, r, out = _boat()
    r.theatre.adef = type("A", (), {"key": "giuk"})()
    r._need_to_listen("missed", 0)
    assert not r._listen_calm()
    r.__dict__.pop("_listen_why")
    g.world.epoch = None
    g.world.time = 1000
    r._listen_watch()
    assert r._listen_why is None
