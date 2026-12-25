"""Norska havets uppdrag (9.6, `sim/norska.py`, `sim/stations/tail.py`, `sim/stations/duel.py`): Svansen, duellen mot den
amerikanska ubåten och övningsduellen mellan två kaptener."""
import json

import pytest
from test_karibiens_uppdrag import _judge, _reports, _tell
from test_uppdrag import _sea

from sim import phrases
from sim.dispatch import ReportedContact, SentReport
from sim.duellen import DUEL, EXERCISE, NUCLEAR, QUARRY_NM, TAIL, is_quarry
from sim.epok import CRISIS, PEACE, WAR
from sim.events import TasksOrdered
from sim.game import Game
from sim.geo import distance
from sim.knowledge import ContactTrack
from sim.norska import DUEL_MAX_S, EXERCISE_MAX_S, RIVAL_AWAY_S, TAIL_ATTACK_MIN, TAIL_EVERY_S, TAIL_MAX_S
from sim.ownship import boat_name
from sim.reports import Quality
from sim.stations.officer import OfficerStation
from sim.stations.radio import RadioStation
from sim.stations.sonar_room import SonarRoom
from sim.stations.tail import FREE_S
from sim.theatre import PREP_S, STEP_S
from sim.tma import BearingObs, Solution
from sim.uppdrag import TaskReply

PHASES = [PEACE, CRISIS, WAR]
OURS = "ubåt, atomdriven, sovjetisk (Projekt 627)"


def _two(phase=PEACE, seed=1):
    """Två båtar inne i Norska havet, utan uppdrag."""
    sea, games, th = _sea("norska", seed=seed, boats=2, phase=phase, awake=2)
    for g in games:
        a = th.assignment(g.boat)
        a.task, a.told_t, a.entry, a.stands, a.queue, a.given = None, None, False, False, [], []
    th.tasks.clear()
    th.setup_t.clear()
    return sea, games, th


def _tail(phase=PEACE, seed=1):
    for s in range(seed, seed + 8):
        sea, games, th = _two(phase, s)
        if (t := th._tail_task(sea.world, games[0].boat)) is not None:
            return sea, games, th, t
    raise AssertionError("ingen svans på åtta frön")


def _duel(phase=PEACE, seed=1):
    for s in range(seed, seed + 8):
        sea, games, th = _two(phase, s)
        if (t := th._duel_task(sea.world, games[0].boat)) is not None:
            return sea, games, th, t
    raise AssertionError("ingen duell på åtta frön")


def _apart(sea, games, th, nm=10.0):
    """Den andra båten så långt österut eller västerut att en övning går."""
    a, b = games[0].boat.state, games[1].boat.state
    for x in range(6, 56, 4):
        for y in range(6, 56, 4):
            if all(th._deep(sea.world, x + d, y, 200) for d in range(-12, 13, 3)) and \
                    all(th._inside(x + d, y, -1.0) for d in (-nm / 2, nm / 2)):
                a.x, a.y, b.x, b.y = x - nm / 2, float(y), x + nm / 2, float(y)
                return


def _exercise(phase=PEACE):
    for s in range(1, 9):
        sea, games, th = _two(phase, s)
        w = sea.world
        _apart(sea, games, th)
        t = th._exercise_task(w, games[0].boat, th.assignment(games[0].boat))
        if t is not None:
            other = th.assignment(games[1].boat).task
            _tell(th, w, games[0], t)
            _tell(th, w, games[1], other)
            return sea, games, th
    raise AssertionError("ingen övning på åtta frön")


def _send(th, w, g, classification, x, y, ship=None, contact="S-9"):
    """En rapport som kommit fram, med det radion antecknar bredvid."""
    c = ReportedContact(contact, classification, x, y, 90.0, 5.0, Quality.OSAKER, w.time)
    r = SentReport(w.time, "contact", (g.boat.state.x, g.boat.state.y, 0.3), (c,))
    w.mission.setdefault("reports", []).append(r)
    w.mission.setdefault("report_truth", []).append(
        {"t": w.time, "boat": g.boat.id, "pos": list(r.position), "contacts": [{"id": ship, "designation": contact}] if ship else []})
    g.station(RadioStation).sent.append(r)
    return r


def _result(th, g):
    a = th.assignment(g.boat)
    return a.done[-1]["result"] if a.done else None


# ------------------------------------------------------------------ svansen
@pytest.mark.parametrize("phase", PHASES)
def test_the_tail_never_attacks_in_peace_and_not_before_the_order_is_read(phase):
    sea, games, th, t = _tail(phase)
    w, g = sea.world, games[0]
    ai, = th._tail_ais(w, t)
    assert ai.shadow_until is None and not ai.provoked
    assert distance(g.boat.state.x, g.boat.state.y, t.targets[0].state.x, t.targets[0].state.y) < 3.0
    a, m = _tell(th, w, g, t)
    assert ("FÅR ANGRIPAS" in m.text) == (phase == WAR) and m.flags["tasks"] == (TAIL,)
    th._tail_told(w, t)
    if phase == WAR:
        assert TAIL_ATTACK_MIN[0] * 60 <= ai.shadow_until - w.time <= TAIL_ATTACK_MIN[1] * 60
    else:
        assert ai.shadow_until is None
    _judge(th, w, g)
    assert a.task is t and not ai.provoked


def test_the_tail_starts_counting_when_the_radio_takes_the_order():
    sea, games, th, t = _tail(WAR)
    w, g = sea.world, games[0]
    a = th.assignment(g.boat)
    th._give(a, t)
    w.time += 5400                              # ett tillfälle för sent
    th.deliver(w, g.boat)
    assert a.told_t == w.time and th._tail_ais(w, t)[0].shadow_until >= w.time + TAIL_ATTACK_MIN[0] * 60
    assert t.t_done >= w.time + TAIL_MAX_S


def test_when_the_war_comes_the_tail_waits_as_long_as_after_an_order():
    sea, games, th, t = _tail()
    w, g = sea.world, games[0]
    _tell(th, w, g, t)
    th._tail_told(w, t)
    w.time += 3600
    th.at_war = True
    _judge(th, w, g)
    ai, = th._tail_ais(w, t)
    assert not ai.provoked and ai.shadow_until >= w.time + TAIL_ATTACK_MIN[0] * 60


def test_the_crew_decides_when_we_are_free_and_the_staff_agrees():
    """Samma villkor ombord och hos staben: staben räknar inte själv, och den andra båten löser inget."""
    sea, games, th, t = _tail()
    w, g = sea.world, games[0]
    a, _ = _tell(th, w, g, t)
    w.mission.setdefault("shaken", []).append({"boat": games[1].boat.id, "t": w.time})
    w.mission["shaken"].append({"boat": g.boat.id, "t": a.told_t - 1})
    _judge(th, w, g)
    assert a.task is t
    out, off = _reports(g), g.station(OfficerStation)
    k = g.knowledge
    g.boat.sys.propulsion = "electric"
    g.boat.state.speed = g.boat.state.ordered_speed = 3.0
    t0 = w.time
    off._tail_watch()
    assert not any(r["t"] > t0 for r in w.mission["shaken"])
    g.boat.state.course = (g.boat.state.course + 100) % 360
    w.time += FREE_S - 60
    off._tail_watch()
    assert TAIL in k.order_tasks                 # inte än
    for ob in k.tracks.values():
        ob.observations.clear()
    w.time += 7200
    k.hunt_t = -10**9
    off._tail_watch()
    assert k.order_tasks == {"patrull"} and w.mission["shaken"][-1]["boat"] == g.boat.id
    _judge(th, w, g)
    assert _result(th, g) == "undkom" and out is not None


def test_a_destroyer_on_its_way_while_the_tail_keeps_us_above_the_layer_is_said_once(monkeypatch):
    """UT10 punkt 4: sonar föreslår inte skiktet under uppdraget, och ingen sa varför. En gång per jagare, med priset, och inget förslag."""
    sea, games, th, t = _tail(WAR)
    w, g = sea.world, games[0]
    _tell(th, w, g, t)
    off, sonar, said = g.station(OfficerStation), g.station(SonarRoom), []
    monkeypatch.setattr(off, "say", lambda type_, data=None, **kw: said.append((type_, data)))
    monkeypatch.setattr(off, "suggest", lambda key, type_, data=None, **kw: said.append((type_, data)) or True)
    monkeypatch.setattr(sonar, "layer_depth", lambda: 80.0)
    monkeypatch.setattr(sonar, "_below_layer", lambda layer: 120.0)
    k, st = g.knowledge, g.boat.state
    st.depth = st.ordered_depth = 50.0
    x, y = g.own_position_estimate()

    def ship(name, label="jagare", nm=4.0, course=180.0):
        tr = ContactTrack(designation=name, first_t=g.now, classification=label, class_quality=Quality.SAKER)
        tr.solution = Solution(t=g.now, t_ref=g.now, state=(x, y + nm, 0.0, -20.0 if course == 180.0 else 20.0), x=x, y=y + nm, course=course,
                               speed=20.0, range_nm=nm, bearing=0.0, range_sigma=0.3, course_sigma=5.0, speed_sigma=1.0, quality=Quality.GOD,
                               n_obs=50, span_s=600, own_maneuvered=True, rms_residual=0.5)
        k.tracks[name] = tr

    def words():
        off._tail_watch()
        out = [d for type_, d in said if type_ == "off.tail_destroyer"]
        said.clear()
        return out

    ship("S-7", course=0.0)
    assert not words()                          # på väg bort
    ship("S-7")
    (d,) = words()
    assert d["designation"] == "S-7" and d["depth"] == 120 and d["now"] == 50 and abs(d["range"] - 4.0) < 0.3 and d["sol"] == Quality.GOD
    assert not words()
    ship("S-8", "handelsfartyg")
    assert not words()
    ship("S-9")
    st.ordered_depth = st.depth = 120.0         # vi är redan under
    assert not words()
    st.ordered_depth = st.depth = 50.0
    k.hunt_t = g.now                            # de har oss: jaktens råd
    assert not words()
    k.hunt_t = -10**9
    assert [d["designation"] for d in words()] == ["S-9"]
    k.tracks.pop("S-9")
    g.world.time += 1200                        # S-9 är borta så länge att nästa är en annan
    ship("S-10", nm=30.0)                       # långt bort enligt plottet, men pingarna är starka
    monkeypatch.setattr(sonar, "pingers_within", lambda nm, s: ["S-10"])
    assert [d["range"] for d in words()] == [None] and not words()
    k.tracks.pop("S-10")
    g.world.time += 1200
    ship("S-11")
    w.epoch, epoch = None, w.epoch
    assert not words()                          # i scenarierna är det som förut
    w.epoch = epoch


def test_the_same_destroyer_under_a_new_name_is_not_said_again_and_the_words_fit_how_we_go(monkeypatch):
    """Granskningen av UT10 punkt 4: plottet tappade S-7 och fann den som S-15, och samma jagare sades en gång till. På 28 meter, eller på turbin, hör ubåten
    akterut oss inte sämst."""
    sea, games, th, t = _tail(WAR)
    g = games[0]
    _tell(th, sea.world, g, t)
    off, sonar, k, st, said = g.station(OfficerStation), g.station(SonarRoom), g.knowledge, g.boat.state, []
    monkeypatch.setattr(off, "say", lambda type_, data=None, **kw: said.append((type_, data)))
    monkeypatch.setattr(off, "suggest", lambda *a, **kw: True)
    monkeypatch.setattr(sonar, "layer_depth", lambda: 80.0)
    monkeypatch.setattr(sonar, "_below_layer", lambda layer: 120.0)
    monkeypatch.setattr(off, "_destroyers_coming", lambda: {n: (4.0, int(Quality.GOD)) for n, tr in k.tracks.items() if tr.held and n != "S-1"})

    def ship(name, bearing):
        tr = ContactTrack(designation=name, first_t=g.now, classification="jagare", class_quality=Quality.SAKER)
        tr.observations.append(BearingObs(g.now, bearing, 1.0, 0.0, 0.0, 0.0))
        tr.held = True
        k.tracks[name] = tr

    def names(after=0):
        g.world.time += after
        said.clear()
        off._tail_watch()
        return [d["designation"] for type_, d in said if type_ == "off.tail_destroyer"]

    def words(depth, speed, propulsion):
        k.tracks.clear()
        off._tail_told = None
        st.depth = st.ordered_depth = depth
        st.speed = st.ordered_speed = speed
        g.boat.sys.propulsion = propulsion
        ship("S-3", 10.0)
        assert names() == ["S-3"]
        d = next(d for type_, d in said if type_ == "off.tail_destroyer")
        return phrases.PHRASES["off.tail_destroyer"](d)

    st.depth = st.ordered_depth = 50.0
    ship("S-7", 10.0)
    assert names() == ["S-7"]
    k.tracks["S-7"].held = False
    ship("S-15", 25.0)
    assert not names(120) and not names(10)
    ship("S-16", 30.0)                          # S-15 hålls än: det här är en till
    assert names(10) == ["S-16"]
    for tr in k.tracks.values():
        tr.held = False
    ship("S-17", 200.0)                         # åt ett helt annat håll
    assert names(60) == ["S-17"]
    k.tracks["S-17"].held = False
    ship("S-18", 200.0)                         # och långt senare
    assert names(1200) == ["S-18"]
    assert "hör ubåten akterut oss sämst" in words(50.0, 3.0, "electric")
    for case in ((28.0, 3.0, "electric"), (50.0, 14.0, "turbine")):
        text = words(*case)
        assert "sämst" not in text and "över språngskiktet" in text and "Djup 120" in text


@pytest.mark.parametrize("lost", ["efter jakten", "under jakten"])
def test_the_same_destroyer_is_remembered_through_a_long_hunt(monkeypatch, lost):
    """Granskningen av utläggning 13: medan de hade oss glömdes när plottet senast höll S-7, och efter en jakt på mer än en kvart sades samma jagare igen."""
    sea, games, th, t = _tail(WAR)
    g = games[0]
    _tell(th, sea.world, g, t)
    off, sonar, k, st, said = g.station(OfficerStation), g.station(SonarRoom), g.knowledge, g.boat.state, []
    monkeypatch.setattr(off, "say", lambda type_, data=None, **kw: said.append((type_, data)))
    monkeypatch.setattr(off, "suggest", lambda *a, **kw: True)
    monkeypatch.setattr(sonar, "layer_depth", lambda: 80.0)
    monkeypatch.setattr(sonar, "_below_layer", lambda layer: 120.0)
    monkeypatch.setattr(off, "_destroyers_coming", lambda: {n: (4.0, int(Quality.GOD)) for n, tr in k.tracks.items() if tr.held and n != "S-1"})
    st.depth = st.ordered_depth = 50.0

    def ship(name, bearing):
        tr = ContactTrack(designation=name, first_t=g.now, classification="jagare", class_quality=Quality.SAKER)
        tr.observations.append(BearingObs(g.now, bearing, 1.0, 0.0, 0.0, 0.0))
        tr.held = True
        k.tracks[name] = tr

    def names(after, hunted=False):
        g.world.time += after
        k.hunt_t = g.now if hunted else -10**9
        said.clear()
        off._tail_watch()
        return [d["designation"] for type_, d in said if type_ == "off.tail_destroyer"]

    ship("S-7", 10.0)
    assert names(0) == ["S-7"]
    for _ in range(3):
        assert not names(60, hunted=True)
    if lost == "under jakten":
        k.tracks["S-7"].held = False
        ship("S-15", 12.0)
    for _ in range(20):
        assert not names(60, hunted=True)
    if lost == "efter jakten":
        k.tracks["S-7"].held = False
        ship("S-15", 12.0)
    assert not names(1)
    ship("S-16", 200.0)
    assert names(1) == ["S-16"]


def test_the_surface_does_not_end_the_tail_but_time_does():
    sea, games, th, t = _tail()
    w, g = sea.world, games[0]
    a, _ = _tell(th, w, g, t)
    g.boat.state.depth = 0.0
    _judge(th, w, g)
    assert a.task is t
    w.time = a.told_t + TAIL_MAX_S
    _judge(th, w, g)
    assert _result(th, g) == "missad"


@pytest.mark.parametrize("make", [_tail, _duel])
def test_when_it_is_over_the_submarine_goes_home_without_shooting(make):
    sea, games, th, t = make(WAR)
    w, g = sea.world, games[0]
    _tell(th, w, g, t)
    ai, = th._tail_ais(w, t)
    ai.provoked, ai.roe = True, "attack"
    setup = next(s for s in th.tasks if s.setup)
    th._moves_on(w)
    assert ai.roe == "attack" and setup.result is None      # inte medan uppdraget pågår
    th._resolve_for(w, th.assignment(g.boat), "missad")
    th._moves_on(w)
    assert ai.leaving(w.time) and ai.roe == "observe" and not ai.provoked and ai.shadow_until is None
    assert setup.result == "borta"


def test_no_position_report_while_we_shake_off_the_tail():
    sea, games, th, t = _tail()
    g, radio = games[0], games[0].station(RadioStation)
    g.bus.publish(TasksOrdered(g.now, (TAIL,), "staben"))
    assert not any(radio._report_due(i) for i in range(len(radio.windows)) if not radio.report_required)


# ------------------------------------------------------------------ duellen mot den amerikanska ubåten
def test_what_is_the_submarine_we_look_for():
    here = (0.0, 0.0)
    assert is_quarry(DUEL, NUCLEAR, 1, 1, here)
    assert not is_quarry(DUEL, NUCLEAR, QUARRY_NM + 1, 0, here)
    assert not is_quarry(DUEL, "trolig ubåt", 1, 1, here) and not is_quarry(DUEL, OURS, 1, 1, here)
    assert is_quarry(EXERCISE, OURS, 1, 1, here) and is_quarry(EXERCISE, "trolig ubåt", 1, 1, here)
    assert not is_quarry(EXERCISE, OURS, QUARRY_NM + 1, 0, here) and not is_quarry(EXERCISE, NUCLEAR, 1, 1, here)


@pytest.mark.parametrize("phase", PHASES)
def test_the_report_of_the_submarine_solves_the_duel(phase):
    sea, games, th, t = _duel(phase)
    w, g = sea.world, games[0]
    ai = next(ai for ai in w.ais if ai.vessel is t.targets[0])
    a, m = _tell(th, w, g, t)
    assert ("FÅR ANGRIPAS" in m.text) == (phase == WAR) and "ANFALL FÅR INTE SKE" in m.text or phase == WAR
    if phase != WAR:
        assert not getattr(ai, "provoked", False)
    w.time += STEP_S
    _send(th, w, g, "trolig ubåt", *t.at)
    _judge(th, w, g)
    assert a.task is t and any("GODTAS INTE" in m.text for m in a.queue if isinstance(m, TaskReply))
    a.queue.clear()
    _judge(th, w, g)
    assert not a.queue                          # samma rapport läses en gång
    w.time += STEP_S
    _send(th, w, g, NUCLEAR, t.at[0] + QUARRY_NM + 1, t.at[1])
    _judge(th, w, g)
    assert a.task is t
    w.time += STEP_S
    _send(th, w, g, NUCLEAR, *t.at)
    g.boat.state.depth = 0.0                    # i ytläge avslutar inte
    _judge(th, w, g)
    assert _result(th, g) == "rapporterad"
    text = [th._text(w, g.boat, a, m) for m in a.queue if isinstance(m, TaskReply)]
    assert text[-1].flags == {"tasks": ("patrull",)}


@pytest.mark.parametrize("phase", PHASES)
def test_the_submarine_in_the_duel_does_not_shoot_first(phase):
    sea, games, th, t = _duel(phase)
    w, g = sea.world, games[0]
    ai, = th._tail_ais(w, t)
    _tell(th, w, g, t)
    ai.trail_t = w.time
    w.time += 2 * 3600
    _judge(th, w, g)
    th.subs.step(w, False)
    assert ai.roe == "observe" and not ai.provoked
    ai.roe = "evade"                            # den hörde oss skjuta
    th.subs.step(w, False)
    assert ai.roe == "attack"


@pytest.mark.parametrize("make", [_tail, _duel, None])
def test_the_crew_ends_the_task_when_the_time_in_the_order_is_out(make):
    """Staben avslutar på samma klockslag, men dess telegram når oss först vid ett sambandstillfälle."""
    sea, games, th = make()[:3] if make else _exercise()
    w, g = sea.world, games[0]
    a = th.assignment(g.boat)
    if a.task is None:
        _tell(th, w, g, next(t for t in th.tasks if t.kind in (TAIL, DUEL)))
    k, off, out = g.knowledge, g.station(OfficerStation), []
    off.say = lambda type_, data, **kw: out.append(type_)
    tasks, until = k.order_tasks, k.order_until
    w.time = until - 1
    off._task_time_watch()
    assert k.order_tasks == tasks and not out and a.task is not None
    w.time = until
    off._task_time_watch()
    assert k.order_tasks == {"patrull"} and k.order_until is None and out == ["off.task_time_out"]
    th._judge_for(w, g.boat, a)
    assert _result(th, g) in ("missad", "oavgjord")


def test_another_boats_report_does_not_solve_our_duel_and_time_ends_it():
    sea, games, th, t = _duel()
    w, g = sea.world, games[0]
    a, _ = _tell(th, w, g, t)
    w.time += STEP_S
    _send(th, w, games[1], NUCLEAR, *t.at)
    _judge(th, w, g)
    assert a.task is t
    w.time = a.told_t + DUEL_MAX_S
    _judge(th, w, g)
    assert _result(th, g) == "missad"


def test_two_boats_never_get_the_same_submarine():
    sea, games, th, t = _duel()
    th._give(th.assignment(games[0].boat), t)
    other = th._duel_task(sea.world, games[1].boat)
    assert other is None or other.targets[0] is not t.targets[0]


def test_the_crew_searches_the_box_and_goes_on_after_a_no_from_the_staff():
    sea, games, th, t = _duel()
    w, g = sea.world, games[0]
    _tell(th, w, g, t)
    off, asked = g.station(OfficerStation), []
    off.suggest = lambda key, type_, data, **kw: asked.append((type_, kw["order"]))
    g.knowledge.hunt_t = -10**9
    g.knowledge.tracks.clear()
    radio = g.station(RadioStation)
    radio._report_pending = lambda: False
    g.own_position_estimate = lambda: (t.at[0] + 1.5, t.at[1])
    off._duel_watch()
    assert asked and asked[-1][0] == "off.suggest.duel_search" and "smygmotor" in asked[-1][1] or g.boat.sys.propulsion != "turbine"
    w.time += STEP_S
    _send(th, w, g, NUCLEAR, *t.at)
    asked.clear()
    off._duel_watch()
    assert not asked                            # vi väntar på svaret
    w.time += 11 * 60
    off._duel_watch()
    assert asked


# ------------------------------------------------------------------ övningsduellen
@pytest.mark.parametrize("phase", [PEACE, CRISIS])
def test_both_captains_get_the_exercise_at_once(phase):
    sea, games, th = _exercise(phase)
    w = sea.world
    tasks = [th.assignment(g.boat).task for g in games]
    assert [t.kind for t in tasks] == [EXERCISE] * 2 and tasks[0].at == tasks[1].at
    for g, o, t in zip(games, reversed(games), tasks):
        assert t.rival == o.boat.id and g.knowledge.order_tasks == {"rapport", EXERCISE}
        m = th._text(w, g.boat, th.assignment(g.boat), t)
        assert boat_name(o.boat.id) in m.text and "INGA SKARPA VAPEN" in m.text and "ÖVNINGSTORPED" in m.text


def test_no_exercise_in_war():
    sea, games, th = _two(WAR)
    _apart(sea, games, th)
    assert th._exercise_task(sea.world, games[0].boat, th.assignment(games[0].boat)) is None


def test_no_exercise_with_a_captain_whom_the_staff_has_asked_about_a_mission_together():
    """Tre båtar: A och B har stabens fråga (`Pair`) när C får sitt uppdrag. Fick A övningen blev det inget av löftet till B."""
    from sim.samarbete import GUARD, Pair
    sea, games, th = _sea("norska", seed=1, boats=3, phase=PEACE, awake=3)
    for g in games:
        a = th.assignment(g.boat)
        a.task, a.told_t, a.entry, a.stands, a.queue, a.given = None, None, False, False, [], []
    th.tasks.clear()
    a, b, c = (g.boat for g in games)
    _apart(sea, [games[2], games[0]], th)
    b.state.x, b.state.y = a.state.x, a.state.y             # A och B ligger lika bra till för C
    p = Pair(1, GUARD, [a.id, b.id], sea.world.time)
    th.pairs.append(p)
    assert th._exercise_task(sea.world, c, th.assignment(c)) is None and not th.tasks
    p.state = "slut"                                        # frågan är borta: då går det
    assert th._exercise_task(sea.world, c, th.assignment(c)).rival in (a.id, b.id)


@pytest.mark.parametrize("n", [0, 1])
def test_the_first_report_of_the_other_boat_wins(n):
    sea, games, th = _exercise()
    w, g, o = sea.world, games[n], games[1 - n]
    at = th.assignment(g.boat).task.at
    w.time += STEP_S
    _send(th, w, g, OURS, *at, ship="SSN9")               # en annan ubåt, som låter likadant
    _judge(th, w, g)
    a = th.assignment(g.boat)
    assert a.task is not None and any("GODTAS INTE" in m.text for m in a.queue if isinstance(m, TaskReply))
    w.time += STEP_S
    _send(th, w, g, OURS, *at, ship=o.boat.id)
    _judge(th, w, g)
    assert (_result(th, g), _result(th, o)) == ("vunnen", "förlorad")
    for x in games:
        assert any(isinstance(m, TaskReply) and m.tasks == ("patrull",) for m in th.assignment(x.boat).queue)


def test_nobody_found_the_other_in_time():
    sea, games, th = _exercise()
    sea.world.time += EXERCISE_MAX_S
    _judge(th, sea.world, games[0])
    assert [_result(th, g) for g in games] == ["oavgjord"] * 2


def test_the_exercise_is_called_off_when_the_other_captain_leaves():
    sea, games, th = _exercise()
    w, g = sea.world, games[0]
    sea.rest(1)
    _judge(th, w, g)
    a = th.assignment(g.boat)
    assert a.task is not None                   # han kan komma tillbaka
    for _ in range(RIVAL_AWAY_S // STEP_S + 1):
        if a.task is not None:
            _judge(th, w, g)
    assert _result(th, g) == "inställd"


def test_the_war_calls_off_the_exercise():
    sea, games, th = _exercise()
    th.at_war = True
    _judge(th, sea.world, games[0])
    assert [_result(th, g) for g in games] == ["inställd"] * 2


# ------------------------------------------------------------------ allmänt
@pytest.mark.parametrize("phase", PHASES)
def test_no_submarine_is_laid_out_for_the_one_who_just_came_in(phase):
    for seed in range(1, 9):
        _, games, th = _sea("norska", seed=seed, boats=2, phase=phase, awake=1)
        assert th.assignment(games[0].boat).task.kind not in (TAIL, DUEL, EXERCISE)


def _before_the_window(th, w, a, t):
    """Ordern `t` ligger i kön, utlagd `PREP_S` före nästa sambandstillfälle. Ger tillfället."""
    slot = next(x for x in th.windows if x > w.time + 2 * PREP_S)
    w.time = slot - PREP_S
    th._give(a, t)
    return slot


@pytest.mark.parametrize("make", [_tail, _duel])
def test_an_order_is_not_withdrawn_before_the_boat_could_hear_it(make):
    sea, games, th, t = make(WAR)
    w, a = sea.world, th.assignment(games[0].boat)
    x, y, _, _ = a.known or (games[0].boat.state.x, games[0].boat.state.y, 0, 0)
    a.known = (x + 40.0 if x < 32 else x - 40.0, y, 0.2, w.time)      # staben tror att båten är långt borta
    slot = _before_the_window(th, w, a, t)
    assert th._reach(w, t, a.known[:2], slot) is None
    while w.time <= slot:
        th._staff(w)
        assert a.task is t and t in a.queue
        w.time += STEP_S
    w.time = a.next_at = next(x for x in th.windows if x > slot) - PREP_S      # tillfället gick förbi ohört
    th._staff(w)
    if t.kind == TAIL:                          # skuggaren ligger vid båten, var den än är
        assert a.task is t
    else:
        assert t.result == "inställd" and a.task is not t


def test_an_order_never_heard_does_not_count_against_the_next_one():
    for make, again in ((_tail, "_tail_task"), (_duel, "_duel_task")):
        sea, games, th, t = make()
        w, boat = sea.world, games[0].boat
        a = th.assignment(boat)
        th._give(a, t)
        th._withdraw(a)
        th._norska_home(w)
        t.targets[0].state.x += 25.0            # ubåten har gått hem
        for _ in range(30):                     # platsen dras på nytt varje gång
            w.time += STEP_S
            if (new := getattr(th, again)(w, boat)) is not None:
                break
        assert new is not None
        th._give(a, new)
        a.told_t = w.time
        th._resolve_for(w, a, "missad")         # men en order som gällt räknas
        w.time += TAIL_EVERY_S - 60
        assert make is _duel or getattr(th, again)(w, boat) is None


@pytest.mark.parametrize("make", [_tail, _duel])
@pytest.mark.parametrize("how", ["sänkt", "omplacerad"])
def test_the_submarine_goes_home_when_its_boat_is_gone(make, how):
    sea, games, th, t = make(WAR)
    w, g = sea.world, games[0]
    ai, = th._tail_ais(w, t)
    _tell(th, w, g, t)
    ai.provoked, ai.roe = True, "attack"
    if how == "sänkt":
        g.boat.sunk = True
    else:
        th.moved_out(g.boat, "clyde")
    th._moves_on(w)
    assert t.result == "inställd" and ai.until <= w.time and ai.roe == "observe" and not ai.provoked and ai.datum is None
    th.subs.step(w, False)
    assert ai.roe == "observe"


def test_the_crew_repeats_an_advice_less_and_less_when_the_captain_goes_his_own_way():
    sea, games, th, t = _tail()
    w, g = sea.world, games[0]
    _tell(th, w, g, t)
    g.boat.sys.propulsion = "turbine"
    off, said = g.station(OfficerStation), []
    off.say = lambda type_, data, **kw: said.append(w.time)
    g.knowledge.hunt_t = -10**9
    for _ in range(3 * 360):
        w.time += STEP_S
        n = len(said)
        off._suggest_sneak(turbine=True)
        if len(said) > n:
            g.last_command_t = w.time + 1       # ett nej eller en egen order: båda nollställde spärren förut
    assert 3 <= len(said) <= 6
    gaps = [b - a for a, b in zip(said, said[1:])]
    assert gaps == sorted(gaps) and gaps[0] >= 600
    off._heeded("tail_sneak")                   # vi gjorde som den sa, och sedan inte: vanlig takt igen
    w.time += 5 * 60
    off._suggest_sneak(turbine=True)
    assert said[-1] == w.time


def test_the_report_about_the_submarine_is_acknowledged_as_a_report():
    for kind, sv, ru in (("rapport", "Rapport sänd", "Донесение передано"), ("begäran", "Begäran sänd", "Запрос передан")):
        d = {"contacts": 1, "reply": kind}
        assert phrases.PHRASES["radio.sent"](d).startswith(sv) and phrases.RU_PHRASES["radio.sent"](d).startswith(ru)


def test_other_seas_have_none_of_them():
    sea, games, th = _sea("clyde", boats=2, awake=2)
    w, g = sea.world, games[0]
    a = th.assignment(g.boat)
    assert th._tail_task(w, g.boat) is None and th._duel_task(w, g.boat) is None and th._exercise_task(w, g.boat, a) is None


def test_saved_in_the_middle_of_the_exercise_it_goes_on_the_same():
    sea, games, th = _exercise()
    state = json.loads(json.dumps(games[0].to_state()))
    again = Game.from_state(state)
    th2 = again.world.theatre if hasattr(again.world, "theatre") else again.station(RadioStation).theatre
    a, b = th.assignment(games[0].boat), th2.assignment(again.boat)
    assert (a.task.kind, a.task.rival, a.task.at) == (b.task.kind, b.task.rival, tuple(b.task.at))
    assert again.knowledge.order_tasks == {"rapport", EXERCISE}


CASES = [
    ("off.suggest.duel_go", {"exercise": True, "range": 9.5, "course": 81, "speed": 8}),
    ("off.suggest.duel_go", {"exercise": False, "range": 4.0, "course": 81, "speed": None}),
    ("off.suggest.duel_search", {"exercise": False, "first": True, "course": 5, "speed": 4, "depth": 120}),
    ("off.suggest.duel_search", {"exercise": True, "first": False, "course": 5, "speed": None, "depth": None}),
    ("off.suggest.duel_chase", {"exercise": True, "designation": "S-5", "solution": True, "course": 193}),
    ("off.suggest.duel_chase", {"exercise": False, "designation": "S-5", "solution": False, "course": 193}),
    *(("off.task_time_out", {"task": t}) for t in (TAIL, DUEL, EXERCISE)),
    ("off.tail_free", {"minutes": 21, "heard": True}), ("off.tail_free", {"minutes": 21, "heard": False}),
    ("off.tail_destroyer", {"designation": "S-7", "range": 4.2, "sol": 1, "within": 5, "sneak": True, "now": 50, "depth": 120}),
    ("off.tail_destroyer", {"designation": "S-7", "range": None, "sol": None, "within": 5, "sneak": False, "now": 28, "depth": 120}),
]


@pytest.mark.parametrize("type_,data", CASES)
def test_the_phrases_in_both_languages(type_, data):
    sv, ru = phrases.PHRASES[type_](data), phrases.RU_PHRASES[type_](data)
    assert sv.startswith("Kapten, vakthavande.") and "None" not in sv and "  " not in sv
    assert "None" not in ru and not any(c.isascii() and c.isalpha() for c in ru)


@pytest.mark.slow
def test_the_crew_shakes_off_the_tail():
    """Säger kaptenen ja till vakthavande blir vi fria, i fred: tre frön."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kalibrering"))
    from norska_uppdrag import run
    assert [run((TAIL, PEACE, "ja", s, False))[1] for s in (1, 2, 3)].count("undkom") >= 2
