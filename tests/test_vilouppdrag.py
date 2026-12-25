"""Uppdraget när båten har vilat (L8, `sim/vilan.py`): fristen står still, eller så är målet borta och staben ger ett nytt."""
import json

import pytest

from sim.epok import CRISIS, PEACE, WAR
from sim.events import ReportDelivered
from sim.isuppdrag import ICE, ICE_GRACE_S
from sim.scenario.varldsupplagg import SETUPS, lay_out
from sim.sea import Sea
from sim.stations.passage import AGAIN_S
from sim.stations.radio import RadioStation
from sim.stations.starpom import FirstOfficer
from sim.theatre import STEP_S
from sim.uppdrag import (
    FOLLOW,
    FREIGHT,
    FREIGHT_GONE_S,
    FREIGHT_MAX_S,
    LIGHTS,
    POST,
    POST_MAX_S,
    RECORD,
    RECORD_AFTER_S,
)
from sim.vilan import BROKEN, PAUSED
from tests.test_clydes_uppdrag import _record as clyde_record
from tests.test_clydes_uppdrag import _two as clyde
from tests.test_uppdrag import _run, _sea, _telegrams

HOUR = 3600


def _two(key="karibien", seed=1, phase=PEACE):
    """Båten med uppdraget, och en kapten till som håller havet i gång."""
    sea, games, th = _sea(key, seed=seed, boats=3, phase=phase, awake=2)
    for g in games[:2]:
        a = th.assignment(g.boat)
        a.task, a.told_t, a.entry, a.stands, a.queue, a.given = None, None, False, False, [], []
    th.tasks.clear()
    return sea, games, th


def _give(sea, g, th, t):
    """Ordern är given och mottagen."""
    assert t is not None
    a = th.assignment(g.boat)
    th._give(a, t)
    for m in th.deliver(sea.world, g.boat):
        g.station(RadioStation).relayed(m)
    assert a.told_t == sea.world.time
    return a


def _rest(sea, games, s, n=0):
    """Kaptenen är borta och båten vilar i `s` sekunder medan den andra spelar."""
    sea.rest(n)
    w = sea.world
    for _ in range(s // STEP_S):            # bara staben: havet i övrigt spelar ingen roll för fristen
        w.time += STEP_S
        for sp in w.spawners:
            if hasattr(sp, "woken"):
                sp.step(w)


def _handback(g):
    out = []
    g.bus.subscribe(ReportDelivered, lambda e: out.append(e.report))
    g.station(FirstOfficer).in_command = True
    g.command("jag har befälet")
    return out


def _word(g):
    return g.station(FirstOfficer).task_word


def _post(sea, g, th):
    return th._post_task(sea.world, g.boat, th.assignment(g.boat))


# ------------------------------------------------------------------ fristen står still
def test_the_paused_kinds_are_the_staffs():
    assert set(PAUSED) == {"foto", "spaning", ICE, POST, LIGHTS}


def test_the_deadline_of_a_post_stands_still_while_the_boat_rests():
    sea, games, th = _two()
    g, w = games[0], sea.world
    a = _give(sea, g, th, _post(sea, g, th))
    t, due, done = a.task, th._due(a), a.task.t_done
    w.time += HOUR // STEP_S * STEP_S
    _rest(sea, games, 5 * HOUR)
    assert a.task is t and t.result is None and a.rested_s == 5 * HOUR
    assert th._due(a) == due + 5 * HOUR and t.t_done == done + 5 * HOUR
    sea.wake(0)
    assert a.task is t and _word(g)["due"] == g.clock_str(due + 5 * HOUR)[:5]
    assert g.knowledge.order_until == due + 5 * HOUR         # också ombord: annars sade vakthavande att tiden var ute (UT5)
    w.time = due + 5 * HOUR - STEP_S            # hela den tid som var kvar finns kvar …
    th._judge_for(w, g.boat, a)
    assert a.task is t
    w.time += STEP_S                            # … och sedan är den slut
    th._judge_for(w, g.boat, a)
    assert a.task is None and a.done[-1]["result"] == "missad"


def test_two_rests_add_up_and_time_under_starpom_counts():
    sea, games, th = _two()
    g, w = games[0], sea.world
    a = _give(sea, g, th, _post(sea, g, th))
    told, t = a.told_t, a.task
    _rest(sea, games, HOUR)
    sea.wake(0)
    w.time += HOUR                              # starpom för båten: den tiden går
    _rest(sea, games, 2 * HOUR)
    sea.wake(0)
    assert a.task is t and a.told_t == told and a.rested_s == 3 * HOUR and th._due(a) == told + POST_MAX_S + 3 * HOUR


def test_never_past_the_end_of_the_sea():
    sea, games, th = _two()
    g, w = games[0], sea.world
    a = _give(sea, g, th, _post(sea, g, th))
    w.sea_end = th._due(a) + HOUR
    _rest(sea, games, 3 * HOUR)
    assert a.rested_s == HOUR and th._due(a) == w.sea_end


def test_a_server_restart_in_the_middle_of_the_rest_changes_nothing():
    sea, games, th = _two()
    a = _give(sea, games[0], th, _post(sea, games[0], th))
    due, n = th._due(a), a.task.n
    _rest(sea, games, HOUR)
    sea = Sea.from_state(json.loads(json.dumps(sea.to_state())))
    games = sea.games
    th = games[0].scenario.theatre
    _rest(sea, games, HOUR)
    sea.wake(0)
    a = th.assignment(games[0].boat)
    assert a.task.n == n and a.rested_s == 2 * HOUR and th._due(a) == due + 2 * HOUR


def test_a_file_from_before_the_field_reads():
    sea, games, th = _two()
    _give(sea, games[0], th, _post(sea, games[0], th))
    state = json.loads(json.dumps(sea.to_state()))
    for o in state["objects"]:
        if o["c"] == "sim.campaign:Assignment":
            del o["s"]["rested_s"]
        if o["c"] == "sim.stations.starpom:FirstOfficer":
            o["s"].pop("task_word", None)
    new = Sea.from_state(state)
    a = new.games[0].scenario.theatre.assignment(new.games[0].boat)
    assert a.rested_s == 0 and a.task is not None
    _rest(new, new.games, HOUR)
    new.wake(0)
    assert a.task is not None and a.rested_s == HOUR


def test_the_photo_waits_and_the_ships_lie_there():
    sea, games, th = _two()
    g, w = games[0], sea.world
    key = next(k for k, s in SETUPS.items() if s.kind == "foto")
    t = lay_out(th, w, g.boat, key)
    if t is None:
        pytest.skip("ingen ankarplats rymdes")
    a = _give(sea, g, th, t)
    left = th._due(a) - w.time
    _rest(sea, games, 9 * HOUR)
    sea.wake(0)
    assert a.task is t and t.result is None and th._due(a) - w.time == left > 0
    assert all(v in w.contacts for v in t.targets if not v.sunk)
    # fotot före vilan räknas: `told_t` är orörd
    w.mission.setdefault("photos", []).append((a.told_t + 1, 3, g.boat.id))
    th._judge_for(w, g.boat, a)
    assert a.done[-1]["result"] == "fotograferad" and a.done[-1]["given"] == th._clock(w.time - 9 * HOUR)


def test_under_the_ice_the_crew_and_the_staff_have_the_same_new_deadline():
    for seed in range(1, 5):
        sea, games, th = _two("nord3", seed=seed)
        g, w = games[0], sea.world
        a = _give(sea, g, th, th._ice_task(w, g.boat, th.assignment(g.boat)))
        t, last, n0 = a.task, a.task.t_done - ICE_GRACE_S, len(w.mission.get("war_tasks", []))
        _rest(sea, games, 3 * HOUR)
        sea.wake(0)
        k = g.knowledge
        if a.task is t:
            assert k.waypoints[k.task_place].t == last + 3 * HOUR == t.t_done - ICE_GRACE_S and ICE in k.order_tasks
            assert _word(g)["due"] == g.clock_str(last + 3 * HOUR)[:5]
        else:                                   # isen har drivit: ett nytt uppdrag
            assert _word(g)["gone"] == "ice" and w.mission["war_tasks"][n0]["result"] == BROKEN and k.order_tasks == {"patrull"}


# ------------------------------------------------------------------ målet som rör sig
def _freight(seed=1):
    sea, games, th = _two(seed=seed)
    g, w = games[0], sea.world
    while (t := th._freight_task(w, g.boat, th.assignment(g.boat))) is None:
        w.time += 600
        assert w.time < 48 * HOUR
    return sea, games, th, _give(sea, g, th, t)


def test_the_freighter_that_went_by_is_told_and_a_new_order_comes_at_once():
    sea, games, th, a = _freight()
    g, w, n = games[0], sea.world, a.n
    due = th._due(a)
    _rest(sea, games, 4 * HOUR)
    assert a.rested_s == 0 and a.task is not None and th._due(a) == due      # ingen paus
    got = _telegrams(g)
    sea.wake(0)
    assert a.task is None and a.done[-1]["result"] == BROKEN and g.knowledge.order_tasks == {"patrull"}
    said = _handback(g)
    _run(games, sea, AGAIN_S - 5)
    text = next(r.text for r in said if r.type == "xo.handback")
    assert f"Uppgift {n} gäller inte längre, målet är borta. En ny order från staben är på väg." in text
    assert not any("UPPGIFT" in t for t in got)
    _run(games, sea, 10)
    assert a.task is not None and a.told_t is not None and any(f"UPPGIFT {n + 1}." in t for t in got)
    assert not any(x["result"] == "missad" for x in w.mission["war_tasks"])


def test_a_short_rest_keeps_the_freighter():
    sea, games, th, a = _freight()
    t = a.task
    _rest(sea, games, 60)
    sea.wake(0)
    assert a.task is t and "gone" not in _word(games[0])


@pytest.mark.parametrize("shot", [False, True])
def test_the_freighters_deadline_is_the_one_the_staff_judges_by(shot):
    """Utan foto är det över efter två timmar, med foto efter tre: det starpom säger är det som gäller."""
    sea, games, th, a = _freight()
    g, w, t = games[0], sea.world, a.task
    if shot:
        w.mission["ship_photos"] = [{"t": w.time, "q": 2, "boat": g.boat.id, "id": t.targets[0].id}]
    end = a.told_t + (FREIGHT_MAX_S if shot else FREIGHT_GONE_S)
    _rest(sea, games, 60)
    sea.wake(0)
    assert _word(g)["due"] == g.clock_str(end)[:5]
    for w.time in (end - STEP_S, end):
        assert a.task is t
        th._judge_for(w, g.boat, a)
    assert a.task is None and a.done[-1]["result"] == "missad"


@pytest.mark.parametrize("shot", [False, True])
def test_the_freighter_is_never_missed_right_after_the_wake(shot):
    """Två minuter före tvåtimmarsgränsen, och fartyget ligger kvar i närheten."""
    sea, games, th, a = _freight()
    g, w, t = games[0], sea.world, a.task
    if shot:
        w.mission["ship_photos"] = [{"t": w.time, "q": 2, "boat": g.boat.id, "id": t.targets[0].id}]
    _rest(sea, games, FREIGHT_GONE_S - 120)
    s = t.targets[0].state
    s.x, s.y, s.speed = g.boat.state.x + 3.0, g.boat.state.y, 0.0
    sea.wake(0)
    if shot:                                    # bara rapporten är kvar, och en timme till den
        assert a.task is t and "due" in _word(g)
    else:
        assert a.task is None and a.done[-1]["result"] == BROKEN and _word(g)["gone"] == "target" and _word(g)["new"]


@pytest.mark.parametrize("kind, phase", [("foto", PEACE), ("spaning", PEACE), ("anfall", WAR)])
def test_a_target_another_boat_sank_is_told_and_a_new_order_comes(kind, phase):
    for seed in range(1, 6):
        sea, games, th = _two(seed=seed, phase=phase)
        g, w = games[0], sea.world
        t = next((t for k, s in SETUPS.items() if s.kind == kind and (t := lay_out(th, w, g.boat, k)) is not None), None)
        if t is not None:
            break
    a = _give(sea, g, th, t)
    n = a.n
    sea.rest(0)
    for v in t.targets:
        v.sunk = True
        w.mission.setdefault("sunk_by", {})[v.id] = games[1].boat.id
    w.mission["last_sink_t"] = w.time
    _run(games, sea, 60)
    sea.wake(0)
    word = _word(g)
    assert word["gone"] == "target" and word["new"] and a.entry
    assert a.done[-1]["result"] == "borta" == w.mission["war_tasks"][-1]["result"]     # "målet sänkt av en annan båt"
    assert g.knowledge.order_tasks == {"patrull"}
    said = _handback(g)
    _run(games, sea, AGAIN_S + 5)
    text = next(r.text for r in said if r.type == "xo.handback")
    assert f"Uppgift {n} gäller inte längre, målet är borta. En ny order från staben är på väg." in text
    assert a.task is not None and a.task is not t


# ------------------------------------------------------------------ de som spelar går före
def test_resting_boats_do_not_hold_their_places():
    """Fyra vilar i Barents i tolv timmar: den som går in får ändå en order (förut fick 5 av 12 frön ingen)."""
    for seed in range(1, 7):
        sea, games, th = _sea("nord3", seed=seed, boats=8, awake=5)
        w, new = sea.world, games[7].boat
        for g in games[:5]:
            th.assignment(g.boat).entry = False
            for m in th.deliver(w, g.boat):
                g.station(RadioStation).relayed(m)
        held = [th.assignment(g.boat).task for g in games[:4]]
        for n in range(1, 4):
            sea.rest(n)
        _rest(sea, games, 12 * HOUR)
        assert any(t is not None and t.result is None for t in held)        # fristerna står still …
        assert len(th.busy_places(w, new)) <= 1                             # … men bara den som spelar håller sin plats
        sea.wake(7, fresh=True)
        a = th.assignment(new)
        th._entry_task(w, new, a)
        assert a.task is not None, seed


def test_no_new_task_for_the_one_who_is_recalled():
    sea, games, th, a = _freight()
    a.recall_queued = True
    _rest(sea, games, 4 * HOUR)
    sea.wake(0)
    assert _word(games[0])["new"] is False and not a.entry and a.task is None


def test_the_shadower_that_lost_us_is_no_victory():
    for seed in range(1, 6):
        sea, games, th = _two("norska", seed=seed, phase=CRISIS)
        g, w = games[0], sea.world
        t = th._tail_task(w, g.boat)
        if t is not None:
            break
    a = _give(sea, g, th, t)
    t.targets[0].state.x += 8.0
    _rest(sea, games, HOUR)
    sea.wake(0)
    assert a.task is None and a.done[-1]["result"] == BROKEN and not w.mission.get("tails")


@pytest.mark.parametrize("seed", range(1, 5))
def test_the_recording_follows_the_polaris_boat(seed):
    """Passagen flyttas inte: har den gått förbi är målet borta, annars väntas den som förut."""
    for rest in (600, 9 * HOUR):
        sea, games, th = clyde(seed=seed)
        g, w = games[0], sea.world
        a = _give(sea, g, th, clyde_record(sea, g, th))
        t, until, place = a.task, a.task.t_done, g.knowledge.task_place
        _rest(sea, games, rest)
        g.boat.state.x, g.boat.state.y = t.at       # i väntläget
        sea.wake(0)
        if rest == 600:
            assert a.task is t and t.t_done == until and g.knowledge.waypoints[place].t == until - RECORD_AFTER_S
        else:
            assert a.task is None and a.done[-1]["result"] == BROKEN and _word(g)["gone"] == "target"


def test_the_lights_need_the_dark():
    for seed in range(1, 6):
        sea, games, th = _two("clyde", seed=seed)
        g, w = games[0], sea.world
        t = None
        while t is None and w.time < 24 * HOUR:
            t = th._lights_task(w, g.boat, th.assignment(g.boat))
            w.time += 0 if t is not None else 1800
        if t is None:
            continue
        a = _give(sea, g, th, t)
        _rest(sea, games, 14 * HOUR)            # till dagen efter
        sea.wake(0)
        if th._night(w, w.time + 1800):
            continue
        assert a.task is None and _word(g)["gone"] == "time"
        return
    raise AssertionError("ingen fyruppgift")


def test_a_boat_without_a_task_and_a_scenario_say_nothing():
    sea, games, th = _two()
    _rest(sea, games, HOUR)
    sea.wake(0)
    assert _word(games[0]) is None
    text = " ".join(r.text for r in _handback(games[0]))
    assert "Uppgift" not in text


@pytest.mark.parametrize("word, sv, en", [
    ({"n": 2, "kind": POST, "due": "14:20", "place": True}, "Den nya fristen är klockan 14:20.", "The new deadline is 14:20."),
    ({"n": 2, "kind": FOLLOW, "due": "14:20", "place": False}, "Uppgift 2 gäller fortfarande, till klockan 14:20.", "Task 2 still stands, until 14:20."),
    ({"n": 2, "kind": RECORD, "due": "14:20", "place": False}, "Polarisbåten väntas som staben sade.", "expected as the staff said."),
    ({"n": 2, "kind": FREIGHT, "gone": "target", "new": True}, "En ny order från staben är på väg.", "A new order from the staff is on its way."),
    ({"n": 2, "kind": LIGHTS, "gone": "time", "new": False}, "gäller inte längre, tiden har gått ut.", "the time has run out."),
    ({"n": 2, "kind": ICE, "gone": "ice", "new": False}, "isen har slutit sig vid platsen.", "the ice has closed at the position."),
])
def test_the_words_in_both_languages(word, sv, en):
    from sim.en import fras_befal
    from sim.stations import starpom
    assert sv in " ".join(starpom._task({"task": word})) and en in " ".join(fras_befal._task({"task": word}))
