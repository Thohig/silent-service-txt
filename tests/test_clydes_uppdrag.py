"""Clydes uppdrag (9.4, `sim/uppdrag.py`, `sim/stations/navigation/staff_tasks.py`): inspelningen av Polarisbåten med väntläget
vid dess väg, och fixen på fyrarna."""
import json
import random

import pytest
from test_karibiens_uppdrag import _judge, _reports, _tell
from test_uppdrag import _run, _sea

from sim.clyde import POLARIS_ROUTE, TransitAI
from sim.dispatch import compose, report_text
from sim.entities import Vessel
from sim.epok import CRISIS, PEACE, WAR
from sim.events import RecordingMade, ReportDelivered
from sim.game import Game
from sim.geo import distance
from sim.scenario import build_scenario
from sim.scenario.clyde import polaris_boat
from sim.scenario.varldsupplagg import dark
from sim.seabed import light_visible
from sim.ship import ShipState
from sim.stations.navigation import NavigationStation, staff_tasks
from sim.stations.navigation.staff_tasks import RECORD_LATE_S, RECORD_MIN_DEPTH_M, RECORD_SIDE_NM
from sim.stations.navigation.tasks import Wait
from sim.stations.radio import RadioStation
from sim.uppdrag import LIGHTS, LIGHTS_NEAR_NM, LIGHTS_NEED, RECORD, RECORD_AFTER_S, RECORD_KN, RECORD_LAY_S, RECORD_NEAR_NM

NOON_S = 16 * 3600          # havet öppnar kl 20: då är det mitt på dagen

WAR_NIGHT_S = 12 * 3600     # kriget öppnar på morgonen


def _two(phase=PEACE, seed=1):
    """Två båtar inne i Clyde, utan uppdrag."""
    sea, games, th = _sea("clyde", seed=seed, boats=2, phase=phase, awake=2)
    for g in games:
        a = th.assignment(g.boat)
        a.task, a.told_t, a.entry, a.stands, a.queue, a.given = None, None, False, False, [], []
    w = sea.world
    w.contacts[:] = [v for v in w.contacts if v.kind != "ssbn"]
    w.ais[:] = [ai for ai in w.ais if ai.vessel.kind != "ssbn"]
    if phase == WAR:
        w.time += WAR_NIGHT_S
        cal = th.calendar           # det som skulle ha hänt under dagen
        cal.events = cal.events[:cal.next_i] + [e for e in cal.events[cal.next_i:] if e.t > w.time + 6 * 3600]
    th.tasks.clear()
    th.setup_t.clear()
    th.record_t = -10**9
    return sea, games, th


def _record(sea, g, th):
    t = th._record_task(sea.world, g.boat, th.assignment(g.boat), now=True)
    assert t is not None and t.kind == RECORD
    return t


def _passes(t):
    return t.t_done - RECORD_AFTER_S


# ------------------------------------------------------------------ Polarisbåtens väg
def test_the_boat_that_left_earlier_is_where_it_would_have_been():
    for seconds in (600, 3000, 5400, 9000):
        early, late = polaris_boat(0, "A"), polaris_boat(20000, "B")
        way = early.way(0)
        late.under_way(20000, seconds)
        x, y, t, _ = max((p for p in way if p[2] <= seconds), key=lambda p: p[2])
        s = late.vessel.state
        assert distance(s.x, s.y, x, y) < 1e-6
        left = [p for p in late.way(20000)]
        assert left[-1][2] - 20000 == pytest.approx(way[-1][2] - t, abs=120)
        assert late.route == list(POLARIS_ROUTE)[late.passed:]


# ------------------------------------------------------------------ inspelningen, staben
@pytest.mark.parametrize("phase", [PEACE, CRISIS, WAR])
def test_the_recording_is_given_so_that_the_boat_has_time(phase):
    for seed in range(1, 7):
        sea, games, th = _two(phase, seed)
        w, g = sea.world, games[0]
        t = _record(sea, g, th)
        ship, o = t.targets[0], g.boat.state
        travel = distance(o.x, o.y, *t.at) / RECORD_KN * 3600
        assert travel + 20 * 60 <= _passes(t) - w.time <= 3.5 * 3600
        assert dark(w, w.time, _passes(t))
        assert all(distance(ship.state.x, ship.state.y, x.boat.state.x, x.boat.state.y) >= RECORD_NEAR_NM - 0.3 for x in games)
        ai = next(ai for ai in w.ais if ai.vessel is ship)
        assert min(distance(x, y, *t.at) for x, y, at, _ in ai.way(w.time) if abs(at - _passes(t)) <= 120) < 0.4
        _, m = _tell(th, w, g, t)
        assert "POLARIS" in m.text and "VÄNTLÄGE" in m.text and ("FÅR ANGRIPAS" in m.text) == (phase == WAR)
        assert ("ANFALL FÅR INTE SKE" in m.text) == (phase != WAR)
        assert g.knowledge.order_tasks == frozenset({"inspelning"})


def test_no_recording_by_day_and_not_in_other_seas():
    sea, games, th = _two()
    sea.world.time += NOON_S
    assert th._record_task(sea.world, games[0].boat, th.assignment(games[0].boat), now=True) is None
    assert th._lights_task(sea.world, games[0].boat, th.assignment(games[0].boat)) is None
    sea, games, th = _sea("norska", boats=2)
    a = th.assignment(games[0].boat)
    assert th._record_task(sea.world, games[0].boat, a, now=True) is None and th._lights_task(sea.world, games[0].boat, a) is None


def test_two_boats_never_get_the_same_polaris_boat():
    sea, games, th = _two()
    w = sea.world
    t = _record(sea, games[0], th)
    _tell(th, w, games[0], t)
    a = th.assignment(games[1].boat)
    assert th._record_task(w, games[1].boat, a, now=True) is None
    other = th._pick(w, games[1].boat, a, attack=False)
    assert other is not None and other.kind != RECORD
    assert w.time - th.record_t < RECORD_LAY_S


def test_the_target_is_no_intelligence_for_the_boat_that_has_it():
    sea, games, th = _two()
    w = sea.world
    t = _record(sea, games[0], th)
    _tell(th, w, games[0], t)
    n = next(x.n for x in th.tasks if x.kind == "ssbn")
    mine = th._intel(w, games[0].boat, th.assignment(games[0].boat))
    theirs = th._intel(w, games[1].boat, th.assignment(games[1].boat))
    assert n not in [i.n for i in mine] and n in [i.n for i in theirs]


def test_only_the_own_tape_since_the_order_solves_it_and_the_surface_does_not_end_it():
    sea, games, th = _two()
    w, g = sea.world, games[0]
    t = _record(sea, g, th)
    a, _ = _tell(th, w, g, t)
    g.boat.state.depth = g.boat.state.ordered_depth = 0.0
    _judge(th, w, g)
    assert a.task is t
    tapes = w.mission.setdefault("recordings", [])
    tapes.append({"id": t.targets[0].id, "boat": games[1].boat.id, "t": w.time})
    tapes.append({"id": t.targets[0].id, "boat": g.boat.id, "t": a.told_t - 1})
    _judge(th, w, g)
    assert a.task is t
    tapes.append({"id": "INP1", "boat": g.boat.id, "t": w.time})        # vilken Polarisbåt det än är
    _judge(th, w, g)
    assert a.task is None and a.done[-1]["result"] == "inspelad"


@pytest.mark.slow
def test_an_inbound_polaris_boat_on_tape_solves_it_for_the_staff_too():
    """Granskningen av 9.4: radion sa "Uppgiften är löst" om en ingående Polarisbåt, och hos staben blev uppdraget missat."""
    sea, games, th = _two()
    w, g = sea.world, games[0]
    a, _ = _tell(th, w, g, _record(sea, g, th))
    o = g.boat.state
    o.depth = o.ordered_depth = 50.0
    o.speed = o.ordered_speed = 3.0
    o.course = o.ordered_course = 90.0          # fören mot dess väg
    g.command("smygmotor")
    v = Vessel("INP1", "ssbn", ShipState(x=o.x + 1.0, y=o.y - 1.2, course=0.0, speed=10.0, turn_rate=1.5, accel=0.05, max_speed=16),
               side="enemy")
    w.contacts.append(v)
    w.ais.append(TransitAI(v, ((o.x + 1.0, o.y + 15.0),), w.time))
    said = _reports(g)
    for _ in range(30):
        _run(games, sea, 60)
        if g.knowledge.order_tasks == frozenset({"patrull"}):
            break
    assert w.mission["recordings"][-1]["id"] == "INP1"
    assert any(r.type == "radio.task_done" for r in said)
    assert a.task is None and a.done[-1]["result"] == "inspelad"


def test_missed_an_hour_after_it_passed_or_when_it_is_sunk():
    for sunk in (False, True):
        sea, games, th = _two()
        w, g = sea.world, games[0]
        t = _record(sea, g, th)
        a, _ = _tell(th, w, g, t)
        if sunk:
            t.targets[0].sunk = True
        else:
            w.time = _passes(t) + RECORD_AFTER_S - 20
            th._moves_on(w)
            _judge(th, w, g)
            assert a.task is t
            w.time = t.t_done
            th._moves_on(w)
        _judge(th, w, g)
        assert a.task is None and a.done[-1]["result"] == "missad"


def test_an_order_that_would_come_too_late_is_withdrawn():
    sea, games, th = _two()
    w, boat = sea.world, games[0].boat
    t = _record(sea, games[0], th)
    here = (boat.state.x, boat.state.y)
    assert not th._too_late(w, t, here, w.time) and th._too_late(w, t, here, _passes(t))
    a = th.assignment(boat)
    th._give(a, t)
    w.time = a.next_at = _passes(t) - 300
    th._staff(w)
    assert t.result == "inställd" and a.task is not t


# ------------------------------------------------------------------ väntläget
def test_the_navigator_proposes_a_waiting_place_beside_its_way():
    for seed in (1, 4, 7):
        sea, games, th = _two(seed=seed)
        w, g = sea.world, games[0]
        nav = g.station(NavigationStation)
        t = _record(sea, g, th)
        ai = next(ai for ai in w.ais if ai.vessel is t.targets[0])
        way = ai.way(w.time)
        _tell(th, w, g, t)
        x, y, _ = nav._record_wait_point()
        assert float(g.knowledge.bathymetry.depth_at(x, y)) >= RECORD_MIN_DEPTH_M and nav.path_clear(x, y)
        assert 0.1 <= min(distance(x, y, px, py) for px, py, *_ in way) <= RECORD_SIDE_NM + 0.7
        said = _reports(g)
        _run(games, sea, 20)
        r = next(r for r in said if r.type == "nav.suggest.record_wait")
        assert r.data["order"].endswith("väntläget") and "Polaris" in r.text and r.speech
        assert not any(r.type == "nav.suggest.task" for r in said)
        g.command("smygmotor, djup 50, väntläget")
        _run(games, sea, 20)
        assert isinstance(nav.steer, Wait) and nav.expects_target()
        assert 3.0 <= g.boat.state.ordered_speed <= 7.0


def test_no_position_report_while_the_order_is_to_record():
    sea, games, th = _two()
    g = games[0]
    radio = g.station(RadioStation)
    i = next(i for i, w0 in enumerate(radio.windows) if w0 in radio.report_windows)
    assert radio._report_due(i)
    _tell(th, sea.world, g, _record(sea, g, th))
    assert not radio._report_due(i)


def test_the_tape_ends_the_order_and_the_waiting():
    sea, games, th = _two()
    g = games[0]
    nav = g.station(NavigationStation)
    _tell(th, sea.world, g, _record(sea, g, th))
    g.command("väntläget")
    _run(games, sea, 70)
    assert isinstance(nav.steer, Wait)
    said = _reports(g)
    g.bus.publish(RecordingMade(g.now, "S-1"))
    _run(games, sea, 90)
    assert g.knowledge.order_tasks == frozenset({"patrull"}) and nav.steer is None
    assert any(r.type == "radio.task_done" and "Polaris" in r.text for r in said)


def test_the_navigator_says_when_it_must_have_passed():
    sea, games, th = _two()
    g = games[0]
    t = _record(sea, g, th)
    _tell(th, sea.world, g, t)
    nav, said = g.station(NavigationStation), _reports(g)
    wp = g.knowledge.waypoints[g.knowledge.task_place]
    assert wp.t == _passes(t)
    wp.t = g.now - RECORD_LATE_S
    nav._record_watch()
    assert g.knowledge.order_tasks == frozenset({"patrull"})
    _run(games, sea, 15)
    assert sum(r.type == "nav.record.gone" for r in said) == 1


def test_the_scenarios_recording_has_no_waiting_place():
    g = Game(build_scenario("clyde", random.Random(1)), seed=1)
    nav = g.station(NavigationStation)
    assert "inspelning" in g.knowledge.order_tasks
    assert nav._record_place() is None and nav._wait_point() is None and not nav.expects_target()


# ------------------------------------------------------------------ fyrarna
def test_at_least_two_lights_are_seen_from_the_place():
    for seed in range(1, 7):
        sea, games, th = _two(seed=seed)
        w, g = sea.world, games[0]
        t = th._lights_task(w, g.boat, th.assignment(g.boat))
        assert t is not None and t.kind == LIGHTS and dark(w, w.time, t.t_done)
        assert sum(light_visible(w.env.seabed, li, *t.at) for li in th.adef.lights) >= 2
        assert distance(*t.at, games[1].boat.state.x, games[1].boat.state.y) >= th.adef.apart_nm
        _, m = _tell(th, w, g, t)
        assert "FYRAR" in m.text and g.knowledge.order_tasks == frozenset({"rapport", "fyrar"})


def test_the_report_with_two_lights_solves_it():
    sea, games, th = _two()
    w, g = sea.world, games[0]
    a, _ = _tell(th, w, g, th._lights_task(w, g.boat, th.assignment(g.boat)))
    t = a.task

    def sent(at, lights):
        w.mission.setdefault("report_truth", []).append(
            {"t": w.time, "boat": g.boat.id, "pos": [*at, 0.1], "contacts": [], **({"lights": lights} if lights else {})})
        _judge(th, w, g)
    sent(t.at, [])
    sent(t.at, ["Pladda"])
    sent((t.at[0], t.at[1] - 8.0), ["Pladda", "Holy Isle"])
    assert a.task is t
    sent(t.at, ["Pladda", "Holy Isle"])
    assert a.task is None and a.done[-1]["result"] == "rapporterad"


def test_the_crew_takes_the_fix_and_the_report_names_the_lights():
    sea, games, th = _two()
    w, g = sea.world, games[0]
    a, _ = _tell(th, w, g, th._lights_task(w, g.boat, th.assignment(g.boat)))
    nav, radio, k = g.station(NavigationStation), g.station(RadioStation), g.knowledge
    s = g.boat.state
    s.x, s.y = nav.est_x, nav.est_y = a.task.at
    s.depth = s.ordered_depth = 17.0
    s.speed = s.ordered_speed = 3.0
    said = _reports(g)
    _run(games, sea, 90)
    assert any(r.type == "nav.suggest.lights" and r.data["order"] == "fix" for r in said)
    assert radio._task_target() is None
    g.command("fix")
    _run(games, sea, 150)
    assert len(nav.light_fix[1]) >= 2 and nav.lights_done()
    assert any(r.type == "radio.suggest.lights" for r in said)
    r = radio.draft("short")
    assert r.lights == nav.light_fix[1] and r.lights[0].upper() in report_text(r) and "INGET ATT RAPPORTERA" not in report_text(r)
    g.command("sänd kort rapport")
    _run(games, sea, 90)
    assert a.done and a.done[-1]["result"] == "rapporterad" and k.order_tasks == frozenset({"patrull"})


def test_a_fix_far_from_the_place_solves_it_neither_aboard_nor_for_the_staff():
    """Granskningen av 9.4: fyrarna syns redan där ordern kommer. Radion sa "Uppgiften är löst", och staben godtog inte rapporten."""
    assert staff_tasks.LIGHTS_NEAR_NM == LIGHTS_NEAR_NM and staff_tasks.LIGHTS_NEED == LIGHTS_NEED
    far = 0
    for seed in range(1, 5):
        sea, games, th = _two(seed=seed)
        w, g = sea.world, games[0]
        a, _ = _tell(th, w, g, th._lights_task(w, g.boat, th.assignment(g.boat)))
        nav, radio, k, s = g.station(NavigationStation), g.station(RadioStation), g.knowledge, g.boat.state
        s.depth = s.ordered_depth = 17.0
        s.speed = s.ordered_speed = 3.0
        if distance(s.x, s.y, *a.task.at) < LIGHTS_NEAR_NM + 0.4 or len(nav.visible_lights()) < LIGHTS_NEED:
            continue
        far += 1
        said = _reports(g)
        g.command("fix")
        _run(games, sea, 150)
        assert len(nav.light_fix[1]) >= LIGHTS_NEED and not nav.lights_done()
        assert not any(r.type == "radio.suggest.lights" for r in said)
        g.command("sänd kort rapport")
        _run(games, sea, 90)
        assert radio.sent and not radio._lights_sent() and "fyrar" in k.order_tasks and a.task is not None
        s.x, s.y = nav.est_x, nav.est_y = a.task.at
        g.command("fix")
        _run(games, sea, 150)
        assert nav.lights_done()
        g.command("sänd kort rapport")
        g.command("ja")                         # andra sändningen härifrån: radion frågar först (RA5)
        _run(games, sea, 90)
        assert k.order_tasks == frozenset({"patrull"}) and a.done[-1]["result"] == "rapporterad"
        assert sum(r.type == "radio.task_done" for r in said) == 1
    assert far


def test_the_lights_are_only_in_the_report_when_the_staff_asked():
    sea, games, _ = _two()
    g = games[0]
    g.station(NavigationStation).light_fix = (g.now, ("Pladda", "Holy Isle"), (1.0, 2.0, 0.1))
    assert g.station(RadioStation).draft("short").lights == ()
    r = compose(g.knowledge, g.now, (1.0, 2.0, 0.1), "short")
    assert "FYRAR" not in report_text(r) and r.groups == 4


# ------------------------------------------------------------------ sparat, och hela vägen
@pytest.mark.slow
def test_saved_in_the_middle_it_goes_on_the_same():
    sea, games, th = _two()
    g = games[0]
    _tell(th, sea.world, g, _record(sea, g, th))
    g.command("smygmotor, djup 50, väntläget")
    _run(games, sea, 600)
    copy = Game.from_state(json.loads(json.dumps(g.to_state())))
    a, b = _reports(g), _reports(copy)
    _run(games, sea, 1200)
    _run(copy.sea.games, copy.sea, 1200)
    assert [r.text for r in a] == [r.text for r in b]
    assert (g.boat.state.x, g.boat.state.y) == (copy.boat.state.x, copy.boat.state.y)


@pytest.mark.slow
@pytest.mark.parametrize("seed", range(1, 5))
def test_the_crew_that_waits_gets_its_tape(seed):
    """Handprovet 2026-12-20: i hela Clyde hördes Polarisbåten aldrig i 6 av 8. Besättningens förslag räcker
    (`kalibrering/clydes_uppdrag.py`)."""
    sea, games, th = _two(seed=seed)
    sea.rest(1)
    g = games[0]
    t = _record(sea, g, th)
    a, _ = _tell(th, sea.world, g, t)
    due = []
    g.bus.subscribe(ReportDelivered, lambda e: due.append(g.now + 20) if e.report.kind == "suggest" and e.report.data.get("order") else None)
    while g.now < t.t_done and a.task is t:
        g.tick()
        if due and g.now >= due[0]:
            due.pop(0)
            if g.active_suggestion():
                g.command("ja")
    assert a.done[-1]["result"] == "inspelad"
