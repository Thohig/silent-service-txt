"""Stabens uppdrag i världen (9.2, `sim/uppdrag.py`): fördelningen, den som kommer in, begäran och takten."""
import dataclasses
import math
import random
from types import SimpleNamespace

import pytest

from sim import en
from sim.area import AREAS
from sim.campaign import OWN_KNOWN_NM
from sim.epok import CRISIS, CRISIS_W, END_W, PEACE, WAR, WAR_W
from sim.events import ReportDelivered, TelegramReceived
from sim.game import Game
from sim.geo import distance
from sim.scenario import varldsupplagg as vu
from sim.scenario.varld import world_patrol_room
from sim.sea import Sea
from sim.stations.passage import ORDERS_S
from sim.stations.radio import RadioStation
from sim.uppdrag import (EMPTY_S, FOLLOW, OWN_KINDS, PACE_REACH_S, POST, POST_S, SETUP_EVERY_S, TRADER_NM, TaskReply,
                         _ahead, _along)

HAVEN = ("karibien", "clyde", "nord3", "norska")
W = {PEACE: 0, CRISIS: CRISIS_W + 21 * 3600, WAR: WAR_W + 3600}


def _sea(key="karibien", seed=1, boats=3, phase=PEACE, awake=1):
    """Havet som på servern, med de första båtarna inne och resten i vila."""
    state = {"w": W[phase], "lage": phase, "steg": [], "slut_w": END_W, "nyheter": [], "namn": [], "slut_nara": False} \
        if phase != PEACE else None
    scs = world_patrol_room(random.Random(seed), AREAS[key], boats=boats, epoch=True, state=state)
    sea = Sea(scs[0].world)
    games = [Game(sc, seed=seed, sea=sea) for sc in scs]
    for n in range(boats):
        sea.rest(n)
    for n in range(awake):
        sea.wake(n, fresh=True)
        th = scs[0].theatre
        assert th.assignment(games[n].boat).entry
        th._entry_task(sea.world, games[n].boat, th.assignment(games[n].boat))     # som när ordern ges (`ORDERS_S`)
    return sea, games, scs[0].theatre


def _telegrams(g):
    out = []
    g.bus.subscribe(TelegramReceived, lambda e: out.append(e.text))
    return out


def _run(games, sea, s):
    for _ in range(s):
        for n, g in enumerate(games):
            if n not in sea.resting:
                g.tick()


# ------------------------------------------------------------------ den som kommer in
@pytest.mark.parametrize("phase", [PEACE, CRISIS, WAR])
@pytest.mark.parametrize("key", HAVEN)
def test_the_one_who_enters_gets_an_order_at_once(key, phase):
    sea, games, th = _sea(key, phase=phase)
    g, a = games[0], th.assignment(games[0].boat)
    assert a.task is not None and a.task.kind != "anfall"
    got = _telegrams(g)
    _run(games, sea, ORDERS_S - 5)
    assert a.told_t is None and not got         # han läser den hemliga ordern först
    _run(games, sea, 10)
    assert a.told_t is not None and any("UPPGIFT 1." in t for t in got)
    assert g.knowledge.order_tasks & {"rapport", "foto", "inspelning"}
    if phase != WAR:
        assert not any("FÅR ANGRIPAS" in t for t in got)


def test_no_order_in_a_sea_without_an_epoch():
    scs = world_patrol_room(random.Random(1), AREAS["karibien"], boats=2)
    sea = Sea(scs[0].world)
    [Game(sc, seed=1, sea=sea) for sc in scs]
    sea.rest(1)
    sea.wake(1, fresh=True)
    a = scs[0].theatre.assignment(scs[1].own if hasattr(scs[1], "own") else sea.games[1].boat)
    assert a.task is None and not a.entry and not a.stands


@pytest.mark.parametrize("key", ["karibien", "norska"])
def test_entry_and_tasks_apart_from_the_others(key):
    """Den som går in ligger långt från de andras uppdrag, och två båtar får aldrig samma mål."""
    for seed in (1, 2):
        sea, games, th = _sea(key, seed=seed, boats=4, awake=4)
        w = sea.world
        tasks = [th.assignment(g.boat).task for g in games]
        assert all(t is not None for t in tasks) and len({t.n for t in tasks}) == 4
        targets = [v.id for t in tasks for v in t.targets]
        assert len(targets) == len(set(targets))
        posts = [t.at for t in tasks if t.at is not None]
        assert all(distance(*p, *q) >= th._apart() - 0.01 for i, p in enumerate(posts) for q in posts[:i])
        last = games[3].boat
        for p in th.busy_places(w, last):
            assert distance(last.state.x, last.state.y, p.state.x, p.state.y) >= 5.0


def test_the_first_task_waits_for_the_tour_and_nothing_is_laid_out_before_it():
    from sim.stations.harbor_officer import HarborOfficer
    from sim.stations.passage import SHOWN_S
    scs = world_patrol_room(random.Random(1), AREAS["norska"], boats=2, epoch=True)
    sea = Sea(scs[0].world)
    g, _ = [Game(sc, seed=1, sea=sea) for sc in scs]
    th = scs[0].theatre
    sea.rest(0)
    sea.rest(1)
    sea.wake(0, fresh=True)
    n, a = len(th.tasks), th.assignment(g.boat)
    g.station(HarborOfficer).showing = lambda: True
    _run([g], sea, 300)
    assert a.task is None and a.entry and len(th.tasks) == n
    _run([g], sea, ORDERS_S + SHOWN_S - 290)
    assert a.told_t is not None and not a.entry


def _enter(key, seed, left):
    """En båt går in i krig, `left` sekunder före ett sambandstillfälle."""
    state = {"w": W[WAR], "lage": WAR, "steg": [], "slut_w": END_W, "nyheter": [], "namn": [], "slut_nara": False}
    scs = world_patrol_room(random.Random(seed), AREAS[key], boats=2, epoch=True, state=state)
    sea = Sea(scs[0].world)
    games = [Game(sc, seed=seed, sea=sea) for sc in scs]
    sea.rest(1)
    th = scs[0].theatre
    slot = next(w for w in th.windows if w > left + 60)
    for g in games:                             # ingen har varit i havet än: klockan ställs fram
        g.world.time = slot - left
    sea.rest(0)
    sea.wake(0, fresh=True)
    return sea, games[0], th, th.assignment(games[0].boat), slot


@pytest.mark.parametrize("key,seed,left", [("karibien", 1, 202), ("karibien", 2, 202), ("norska", 1, 202),
                                           ("karibien", 1, 30), ("norska", 2, ORDERS_S + 5)])
def test_the_first_order_just_before_a_window_is_no_attack(key, seed, left):
    """Också när sambandstillfället öppnar medan kaptenen läser: en uppgift, en gång."""
    sea, g, th, a, _ = _enter(key, seed, left)
    got = _telegrams(g)
    _run([g], sea, ORDERS_S + 20)
    assert a.told_t is not None and a.n == 1 and a.task.kind != "anfall" and sum("UPPGIFT 1." in t for t in got) == 1


@pytest.mark.parametrize("key,seed", [("karibien", 3), ("norska", 1)])
def test_nothing_is_laid_out_during_a_tour_across_a_window(key, seed):
    from sim.stations.harbor_officer import HarborOfficer
    sea, g, th, a, slot = _enter(key, seed, 400)
    tour = [True]
    g.station(HarborOfficer).showing = lambda: tour[0]
    while sea.world.time < slot + 60:
        _run([g], sea, 10)
        assert a.entry and a.task is None and not any(t.boat == g.boat.id for t in th.tasks)
    tour[0] = False
    _run([g], sea, 20)
    assert a.told_t is not None and not a.entry and a.task.kind != "anfall"


# ------------------------------------------------------------------ fördelningen
def test_the_convoy_is_taken_when_another_boat_follows_its_escort():
    sea, games, th = _sea("karibien", seed=2, boats=2, phase=WAR, awake=2)
    w, (b0, b1) = sea.world, [g.boat for g in games]
    a0, a1 = th.assignment(b0), th.assignment(b1)
    for a in (a0, a1):
        a.task, a.told_t, a.queue = None, None, []
    t = vu.lay_out(th, w, b1, "konvoj")
    t.boat = None                               # en av kalenderns rörelser
    escort = next(v for v in t.vessels if v.kind == "destroyer")
    a1.known = (b1.state.x, b1.state.y, 0.0, w.time)
    a1.given = [x.n for x in th.tasks if x is not t]
    assert th._choose(w, b1, a1) is t
    a0.task = th._own(w, b0, FOLLOW, [escort], w.time + 3600)
    a0.told_t = w.time
    assert th._taken(w, t, b1) and th._choose(w, b1, a1) is None
    assert not th._taken(w, t, b0)


def test_never_the_same_target_for_two_boats():
    sea, games, th = _sea(boats=2, awake=2)
    w, (b0, b1) = sea.world, [g.boat for g in games]
    a0, a1 = th.assignment(b0), th.assignment(b1)
    for t in th.tasks:
        t.setup = ""
    t = next(t for k in ("styrkan", "ankarplatsen") if (t := vu.lay_out(th, w, b0, k)) is not None)
    b1.state.x, b1.state.y = b0.state.x + 1.0, b0.state.y
    for a, b in ((a0, b0), (a1, b1)):
        a.known, a.task, a.told_t, a.queue = (b.state.x, b.state.y, 0.0, w.time), None, None, []
    t.boat = None                               # en av kalenderns rörelser
    a1.given = [x.n for x in th.tasks if x is not t]
    assert th._choose(w, b1, a1) is t
    a0.task, a0.told_t = t, w.time
    assert th._choose(w, b1, a1) is None and th._taken(w, t, b1) and not th._taken(w, t, b0)
    a1.told_of = []
    assert any(i.n == t.n for i in th._intel(w, b1, a1))
    msg = th._intel_message(w, b1, a1, next(i for i in [*th._intel(w, b1, dataclasses.replace(a1, told_of=[]))] if i.n == t.n))
    assert msg.text.endswith("EN ANNAN BÅT HAR UPPGIFTEN.")
    b0.sunk = True                              # den första är borta: rörelsen är ledig igen
    assert not th._taken(w, t, b1)


def test_reach_is_an_hour():
    sea, games, th = _sea()
    w, b = sea.world, games[0].boat
    a = th.assignment(b)
    for t in th.tasks:
        if t.kind not in OWN_KINDS and t.kind != "ssbn":
            tau = th._reach(w, t, a.known[:2], w.time)
            assert tau is None or tau <= PACE_REACH_S


def test_no_attack_before_the_war():
    for phase in (PEACE, CRISIS):
        sea, games, th = _sea(phase=phase)
        w, b = sea.world, games[0].boat
        a = th.assignment(b)
        for _ in range(6):
            a.task = None
            th.setup_t.clear()
            t = th._pick(w, b, a)
            assert t is None or t.kind != "anfall"
        assert th._pick(w, b, a, "anfall") is None


def test_one_setup_every_three_hours():
    sea, games, th = _sea("norska")
    w, b = sea.world, games[0].boat
    a = th.assignment(b)
    th.setup_t.clear()
    for t in th.tasks:
        t.result = t.result or "borta"
    assert th._setup_task(w, b, ("spaning",)) is not None
    th.tasks[-1].result = "borta"
    assert th._setup_task(w, b, ("spaning",)) is None
    w.time += SETUP_EVERY_S
    assert a is th.assignment(b) and th._setup_task(w, b, ("spaning",)) is not None


def test_a_setup_for_two_needs_two(monkeypatch):
    monkeypatch.setitem(vu.SETUPS, "styrkan", dataclasses.replace(vu.SETUPS["styrkan"], captains=2))
    sea, games, th = _sea(boats=2)
    assert vu.refusal(th, sea.world, games[0].boat, "styrkan") in ("kaptener", "pågår")
    th.tasks.clear()
    assert vu.refusal(th, sea.world, games[0].boat, "styrkan") == "kaptener"
    sea.wake(1, fresh=True)
    th.tasks.clear()
    assert vu.refusal(th, sea.world, games[0].boat, "styrkan") is None


# ------------------------------------------------------------------ följandet och bevakningen
def _own(th, w, b, kind):
    a = th.assignment(b)
    if a.task is not None:
        a.task, a.told_t, a.queue = None, None, []
    t = th._follow_task(w, b, a) if kind == FOLLOW else th._post_task(w, b, a)
    if t is not None:
        th._give(a, t)
    return a, t


def test_post_is_done_when_the_crew_says_so():
    for how in ("hour", "report", "away"):
        sea, games, th = _sea("clyde")
        w, b = sea.world, games[0].boat
        a, t = _own(th, w, b, POST)
        assert t is not None and not t.vessels and th.pending(w, b)
        th.deliver(w, b)
        # ett besked om en tidigare post, eller från en annan båt, räknas inte
        done = w.mission.setdefault("posts_done", [])
        done += [{"boat": b.id, "t": w.time - 60, "task": POST, "sent": True}, {"boat": "annan", "t": w.time + 60, "task": POST, "sent": True}]
        if how != "away":
            done.append({"boat": b.id, "t": w.time + 60, "task": POST, "sent": how == "report"})
        b.state.x, b.state.y = t.at[0], t.at[1]             # var båten är på riktigt spelar ingen roll
        steps = 0
        while a.task is t and steps < 5000:
            th._judge_for(w, b, a)
            w.time += 10
            steps += 1
        assert a.done[-1]["result"] == {"hour": "genomförd", "report": "rapporterad", "away": "missad"}[how] == t.result


def test_the_staff_and_the_crew_agree_on_the_post():
    """Fyra sjömil från posten: staben (5 nm från det sanna läget) räknade timmen dit, radion (3,5 nm efter besticket) inte."""
    sea, games, th = _sea("clyde")
    w, g, b = sea.world, games[0], games[0].boat
    a, t = _own(th, w, b, POST)
    radio = g.station(RadioStation)
    for m in th.deliver(w, b):
        radio.relayed(m)
    nav = radio._nav()
    for off, over in ((4.0, False), (0.0, True)):
        t0 = w.time
        while w.time - t0 < POST_S + 60:
            b.state.x, b.state.y = t.at[0] + 4.0, t.at[1]
            nav.est_x, nav.est_y = t.at[0] + off, t.at[1]
            w.time += 1
            radio._post_watch()
            if w.time % 10 == 0 and a.task is t:
                th._judge_for(w, b, a)
            crew_done = g.knowledge.order_tasks == frozenset({"patrull"})
            assert w.time % 10 or crew_done == (a.task is not t)
        assert (a.task is not t) == over
    assert a.done[-1]["result"] == "genomförd"


def test_a_post_done_before_the_crews_word_was_kept_is_not_missed():
    """En sparfil från utläggning 11: besättningen har sagt att posten är klar, staben räknade själv och var inte framme. Efter
    uppdateringen väntar staben på besättningens ord, som måste läggas till ur det som redan sagts."""
    import json
    from sim.dispatch import ReportedContact, SentReport
    from sim.reports import Quality
    from sim.state import load, save
    from sim.uppdrag import POST_MAX_S
    for finished in ("genomförd", "rapporterad", ""):
        sea, games, th = _sea("clyde")
        w, g, b = sea.world, games[0], games[0].boat
        _run(games, sea, 20)
        a, t = _own(th, w, b, POST)
        radio = g.station(RadioStation)
        for m in th.deliver(w, b):
            radio.relayed(m)
        _run(games, sea, 20)
        nav = radio._nav()
        if finished == "rapporterad":
            c = ReportedContact("S-1", "handelsfartyg", *t.at, 90.0, 10.0, Quality.GOD, g.now)
            radio.sent.append(SentReport(g.now, "full", (*t.at, 0.2), (c,)))
        if finished:
            radio._post_s = POST_S - 10
            nav.est_x, nav.est_y = t.at
            for _ in range(20):
                radio._post_watch()
                w.time += 1
                if g.knowledge.order_tasks == frozenset({"patrull"}):
                    break
            assert g.knowledge.order_tasks == frozenset({"patrull"})
        assert a.task is t
        w.mission.pop("posts_done", None)               # så skrev utläggning 11
        old = json.loads(json.dumps(save({"games": games, "sea": sea})))
        for o in old["objects"]:
            if o["c"] == "sim.stations.radio.station:RadioStation":
                o["s"].pop("_posts_noted", None)
        back = load(old)
        sea, g = back["sea"], back["games"][0]
        th, w = g.scenario.theatre, sea.world
        a = th.assignment(g.boat)
        assert a.task is not None and a.task.kind == POST
        _run(back["games"], sea, 30)
        if finished:
            assert a.done[-1]["result"] == finished
            assert [r["sent"] for r in w.mission["posts_done"] if r["task"] == POST] == [finished == "rapporterad"]
        else:
            assert a.task is not None and not w.mission.get("posts_done") and a.told_t + POST_MAX_S > w.time


def test_follow_is_done_by_a_report_on_that_ship():
    sea, games, th = _sea("clyde")
    w, b = sea.world, games[0].boat
    dd = next(v for v in w.enemy_ships if v.kind in ("destroyer", "patrol"))
    th.assignment(b).known = (dd.state.x + 5.0, dd.state.y, 0.0, w.time)
    for t in th.tasks:
        t.boat = None
    th.tasks[:] = [t for t in th.tasks if t.kind != FOLLOW]
    a, t = _own(th, w, b, FOLLOW)
    assert t is not None and t.targets[0].kind in ("destroyer", "patrol")
    text = th.pending(w, b)[-1].text
    assert "FÖLJ DEN" in text and "ANFALL FÅR INTE SKE" in text and t.targets[0].id not in text
    th.deliver(w, b)
    truth = w.mission.setdefault("report_truth", [])
    truth.append({"t": w.time, "boat": b.id, "contacts": [{"id": "ett annat"}]})
    th._judge_for(w, b, a)
    assert a.task is t
    truth.append({"t": w.time, "boat": b.id, "contacts": [{"id": t.targets[0].id}]})
    th._judge_for(w, b, a)
    assert a.task is None and a.done[-1]["result"] == "rapporterad"
    assert th._follow_task(w, b, a) is None or th.tasks[-1].targets != t.targets     # inte samma igen


def test_the_crew_knows_when_the_post_is_done():
    sea, games, th = _sea("clyde")
    g, b = games[0], games[0].boat
    a, t = _own(th, sea.world, b, POST)
    radio = g.station(RadioStation)
    for m in th.deliver(sea.world, b):
        radio.relayed(m)
    assert POST in g.knowledge.order_tasks
    said = []
    g.bus.subscribe(ReportDelivered, lambda e: said.append(e.report))
    _run(games, sea, 20)
    radio._post_s = POST_S - 10
    nav = radio._nav()
    nav.est_x, nav.est_y = t.at
    b.state.x, b.state.y = t.at
    _run(games, sea, 30)
    assert g.knowledge.order_tasks == frozenset({"patrull"})
    assert any(r.type == "radio.post_done" for r in said)


def test_a_report_on_the_way_does_not_end_the_watch(monkeypatch):
    """Bara en rapport från posten gör bevakningen, ombord som hos staben."""
    from sim.dispatch import ReportedContact, SentReport
    from sim.reports import Quality
    sea, games, th = _sea("clyde")
    g, b, w = games[0], games[0].boat, sea.world
    a, t = _own(th, w, b, POST)
    radio, nav = g.station(RadioStation), g.station(RadioStation)._nav()
    for m in th.deliver(w, b):
        radio.relayed(m)
    _run(games, sea, 20)

    def report(x, y):
        c = ReportedContact("S-1", "handelsfartyg", x, y, 90.0, 10.0, Quality.GOD, g.now)
        radio.sent.append(SentReport(g.now, "full", (x, y, 0.2), (c,)))
        radio._task_reported_t = g.now
        w.mission.setdefault("report_truth", []).append(
            {"t": g.now, "boat": b.id, "pos": [x, y, 0.2], "contacts": [{"id": "H1"}]})
    report(t.at[0] + 7.0, t.at[1])
    nav.est_x, nav.est_y = t.at
    b.state.x, b.state.y = t.at
    _run(games, sea, 30)
    assert POST in g.knowledge.order_tasks and a.task is t and not radio._post_reported()
    track = SimpleNamespace(held=True, benign=False, friendly=False, classification="handelsfartyg", first_t=0,
                            designation="S-1", solution=SimpleNamespace(quality=Quality.GOD))
    with monkeypatch.context() as m:            # radion vill ha en ny rapport, från posten
        m.setattr(g.knowledge, "tracks", {"x": track})
        assert radio._task_target() == ("S-1", Quality.GOD)
    report(*t.at)
    _run(games, sea, 30)
    assert g.knowledge.order_tasks == frozenset({"patrull"}) and a.done[-1]["result"] == "rapporterad"


def test_a_new_post_starts_from_zero():
    """En bevakning som byts mot en annan (`begär uppdrag bevakning`) ärver inte tiden på den förra posten."""
    sea, games, th = _sea("clyde")
    g, b = games[0], games[0].boat
    radio = g.station(RadioStation)
    for _ in range(2):
        a, t = _own(th, sea.world, b, POST)
        a.task.result = None
        for m in th.deliver(sea.world, b):
            radio.relayed(m)
        _run(games, sea, 20)
        assert radio._post_s <= 20
        radio._post_s = POST_S - 10


# ------------------------------------------------------------------ begäran
def _surface(g):
    g.boat.state.depth = g.boat.state.ordered_depth = 12.0


def _ask(sea, games, order, s=150):
    g = games[0]
    got = _telegrams(g)
    _surface(g)
    g.command(order)
    _run(games, sea, s)
    return got


def test_a_lone_captain_asks_and_gets():
    sea, games, th = _sea("clyde")
    a, old = _own(th, sea.world, games[0].boat, POST)
    th.deliver(sea.world, games[0].boat)
    got = _ask(sea, games, "begär uppdrag bevakning")
    assert old.result == "utbytt" and a.done[-1]["result"] == "utbytt"
    assert a.task is not None and a.task.kind == POST and a.told_t is not None and any(f"UPPGIFT {a.n}." in t for t in got)


def test_staff_shares_out_when_there_are_two():
    sea, games, th = _sea("clyde", boats=2, awake=2)
    before = th.assignment(games[0].boat).task
    got = _ask(sea, games, "begär uppdrag")
    assert any("STABEN FÖRDELAR UPPDRAGEN" in t for t in got) and th.assignment(games[0].boat).task is before


def test_no_attack_on_request_in_peace():
    sea, games, th = _sea("clyde")
    assert any("AVSLÅS. ANFALL FÅR INTE SKE." in t for t in _ask(sea, games, "begär uppdrag anfall"))


def test_the_answer_waits_if_the_antenna_goes_under():
    sea, games, th = _sea("clyde")
    g = games[0]
    _run(games, sea, ORDERS_S + 5)              # den första uppgiften kommer på långvåg, och tar med det som väntar
    got = _telegrams(g)
    _surface(g)
    g.command("begär uppdrag anfall")
    _run(games, sea, 40)
    g.boat.state.depth = g.boat.state.ordered_depth = 80.0
    _run(games, sea, 120)
    assert not any("AVSLÅS" in t for t in got)
    assert any(isinstance(i, TaskReply) for i in th.assignment(g.boat).queue)


def test_unknown_words_and_scenarios_refuse():
    from sim.stations.radio.common import RequestArea, RequestTask
    from sim.stations.radio.station import _task_word
    assert _task_word(None) == "" and _task_word("Spaning") == "spaning" and _task_word("kaffe") is None
    sea, games, th = _sea("clyde")
    reg = games[0].registry if hasattr(games[0], "registry") else games[0].commands
    assert isinstance(reg.parse("begär uppdrag"), RequestTask) and isinstance(reg.parse("begär norska havet"), RequestArea)


# ------------------------------------------------------------------ takten
@pytest.mark.parametrize("key", ["karibien", "clyde", "norska"])
def test_a_trader_comes_when_nothing_happens(key):
    sent = 0
    for seed in (1, 2, 3):
        sea, games, th = _sea(key, seed=seed)
        w, b = sea.world, games[0].boat
        a = th.assignment(b)
        a.task = None
        w.mission["contact_t"] = {}
        w.time = w.time // 60 * 60
        th._pace(w)
        n = len(w.contacts)
        w.time += EMPTY_S
        w.mission["contact_t"][b.id] = w.time - 30      # hör någon: inget kommer
        th._pace(w)
        assert len(w.contacts) == n
        w.time += EMPTY_S
        th._pace(w)
        if len(w.contacts) > n:
            sent += 1
            v = w.contacts[-1]
            r = distance(v.state.x, v.state.y, b.state.x, b.state.y)
            assert v.kind == "merchant" and v.side == "neutral" and r >= TRADER_NM[0] - 0.01
            assert th._deep(w, v.state.x, v.state.y, 10.0)
            th._pace(w)
            assert len(w.contacts) == n + 1             # ett i taget
    assert sent >= 2


def test_a_real_task_is_enough_and_the_way_home_is_quiet():
    sea, games, th = _sea()
    w, b = sea.world, games[0].boat
    a = th.assignment(b)
    w.mission["contact_t"] = {}
    w.time = 60
    a.told_t = 0
    a.task = dataclasses.replace(a.task, kind="spaning")
    th._pace(w)
    n = len(w.contacts)
    w.time += 3 * EMPTY_S
    th._pace(w)
    assert len(w.contacts) == n
    a.task, a.recalled = None, True
    w.time += 3 * EMPTY_S
    th._pace(w)
    assert len(w.contacts) == n


def test_lines():
    pts = _along(((0.0, 0.0), (0.0, 3.0), (3.0, 3.0)))
    assert len(pts) == 6 and pts[4] == pytest.approx((1.0, 3.0))
    assert _ahead(((0.0, 0.0), (0.0, 3.0), (3.0, 3.0)), 2.0) == ((0.0, 3.0),)
    assert _ahead(((0.0, 0.0), (0.0, 3.0), (3.0, 3.0)), 4.0) == ()


def test_saved_and_continued():
    """Uppdragen sparas med havet, och samma sak händer sedan."""
    import json
    sea, games, th = _sea("clyde")
    _run(games, sea, 300)
    copy = Game.from_state(json.loads(json.dumps(games[0].to_state())))
    out = []
    for g in (games[0], copy):
        got = []
        g.bus.subscribe(ReportDelivered, lambda e, got=got: got.append((e.t, e.report.type, e.report.text)))
        for _ in range(1500):
            g.tick()
        out.append((got, repr(g.scenario.theatre.assignment(g.boat).task)))
    assert out[0] == out[1]


# ------------------------------------------------------------------ anfallen i krig (UT6)
def _pick_in_turn(sea, games, th, n, step_s=SETUP_EVERY_S):
    """Stabens `n` nästa val åt den första båten, vart och ett avgjort före nästa. Slagen, med den första ordern först."""
    w, b = sea.world, games[0].boat
    a = th.assignment(b)
    kinds = [a.task.kind]
    for _ in range(n):
        for t in th.tasks:                  # det förra är över
            t.result = t.result or "borta"
        a.task = None
        w.time += step_s
        t = th._pick(w, b, a)
        assert t is not None
        th._give(a, t)
        kinds.append(t.kind)
    return kinds


@pytest.mark.slow
@pytest.mark.parametrize("key", ["karibien", "norska"])
def test_attacks_come_in_turn_in_war(key):
    """Ungefär vart fjärde uppdrag är ett anfall, aldrig det första och aldrig två i rad."""
    attacks = given = 0
    for seed in (1, 2, 3, 4):
        kinds = _pick_in_turn(*_sea(key, seed=seed, phase=WAR), 8)
        assert kinds[0] != "anfall" and not any(p == q == "anfall" for p, q in zip(kinds, kinds[1:])), kinds
        assert "anfall" in kinds[:4], kinds
        attacks, given = attacks + kinds.count("anfall"), given + len(kinds)
    assert 0.18 <= attacks / given <= 0.35, (attacks, given)


@pytest.mark.parametrize("key", ["clyde", "nord3"])
def test_no_convoy_where_there_is_none(key):
    sea, games, th = _sea(key, phase=WAR)
    a = th.assignment(games[0].boat)
    a.given = [t.n for t in th.tasks][:1] * 3
    assert th._attack_task(sea.world, games[0].boat, a) is None
    assert "anfall" not in _pick_in_turn(sea, games, th, 3)


def test_no_attack_in_turn_without_torpedoes_or_for_a_staff_boat(monkeypatch):
    sea, games, th = _sea(phase=WAR)
    w, b = sea.world, games[0].boat
    a = th.assignment(b)
    th.setup_t.clear()
    with monkeypatch.context() as m:
        m.setattr(type(th), "_spent", lambda self, boat: True)
        assert th._attack_task(w, b, a) is None
    w.mission["staff_boats"] = [b.id]
    assert th._attack_task(w, b, a) is None
    w.mission["staff_boats"] = []
    assert th._attack_task(w, b, a).kind == "anfall"


def _judged(th, a):
    """Det förra är över, och inget ligger i kön."""
    for t in th.tasks:
        t.result = t.result or "borta"
    a.task, a.queue, a.entry = None, [], False
    th.setup_t.clear()


def _attack_in_queue():
    """En konvoj är vald åt båten, och ordern väntar på sambandstillfället."""
    sea, games, th = _sea(phase=WAR)
    w, b = sea.world, games[0].boat
    a = th.assignment(b)
    _judged(th, a)
    t = th._attack_task(w, b, a)
    th._give(a, t)
    a.slot = th._window_after(w.time)
    return w, b, th, a, t


def _next_choice(w, th, a):
    """Stabens nästa val, efter att tillfället som ordern väntade på har gått förbi."""
    w.time = a.slot + 60
    a.next_at = w.time
    th._staff(w)


def test_an_unheard_attack_is_withdrawn_when_the_staff_has_lost_the_boat(monkeypatch):
    """Konvojen kan redan vara förbi: hellre ett annat uppdrag än en omöjlig order, och inget nytt anfall förrän båten hört något."""
    w, b, th, a, t = _attack_in_queue()
    with monkeypatch.context() as m:
        m.setattr(type(th), "_reach", lambda self, *_: 0)       # staben tror att den nås
        a.known = (b.state.x, b.state.y, 20.0, w.time)
        _next_choice(w, th, a)
    assert a.task is not t and t not in a.queue and t.n not in a.given
    assert a.task is None or a.task.kind != "anfall"
    _judged(th, a)
    assert th._attack_turn(a)[0]                # fortfarande på tur
    assert (n := th._pick(w, b, a)) is None or n.kind != "anfall"
    th.deliver(w, b)
    _judged(th, a)
    assert th._pick(w, b, a).kind == "anfall"


def test_an_unheard_attack_stands_while_the_staff_knows_where_the_boat_is(monkeypatch):
    w, b, th, a, t = _attack_in_queue()
    monkeypatch.setattr(type(th), "_reach", lambda self, *_: 0)
    a.known = (b.state.x, b.state.y, 0.0, a.slot)
    _next_choice(w, th, a)
    assert a.task is t and t in a.queue


def _calendar_convoy(seed=1):
    """En konvoj inom räckhåll som inte är utlagd åt någon: som en av kalenderns."""
    sea, games, th = _sea(seed=seed, phase=WAR)
    w, b = sea.world, games[0].boat
    a = th.assignment(b)
    _judged(th, a)
    t = vu.lay_out(th, w, b, "konvoj")
    t.setup, t.boat = "", None
    a.known = (b.state.x, b.state.y, 0.0, w.time)
    return w, b, th, a, t


def test_no_convoy_out_of_the_calendar_when_the_staff_does_not_know_where_the_boat_is():
    """Den var ofta redan förbi: då läggs en ut runt båten, som när kalendern är tom."""
    w, b, th, a, t = _calendar_convoy()
    assert th._attack_task(w, b, a) is t
    a.known = (b.state.x, b.state.y, OWN_KNOWN_NM + 0.5, w.time)
    assert th._choose(w, b, a, ("anfall",)) is None
    n = th._attack_task(w, b, a)
    assert n is not t and n.setup == "konvoj" and n.boat == b.id


def test_the_other_missions_are_chosen_as_before_when_the_boat_is_lost():
    w, b, th, a, t = _calendar_convoy()
    t.kind = "spaning"
    a.known = (b.state.x, b.state.y, OWN_KNOWN_NM + 0.5, w.time)
    assert th._choose(w, b, a) is t


def test_an_attack_heard_hours_late_is_tried_again():
    """Ordern låg i kön medan konvojen gick förbi: båten får en annan, inte en som stryks genast."""
    w, b, th, a, t = _attack_in_queue()
    w.time += 2 * 3600
    a.known = (b.state.x, b.state.y, 0.0, w.time - 2 * 3600)
    n, queue = a.n, list(a.queue)
    m, = th.pending(w, b)                                   # något väntar, men inte vad
    assert m.text == f"FRÅN HUVUDSTABEN. UPPGIFT {n}." and not en.saknas(m.text)
    assert a.task is t and a.queue == queue                  # det stympade och det missade ändrar inget
    assert (out := th.deliver(w, b))
    assert a.task is not t and t.n not in a.given and a.n in (n - 1, n)
    assert a.task is None or a.told_t == w.time
    assert all(not en.saknas(m.text) for m in out)


@pytest.mark.slow
@pytest.mark.parametrize("seed, depth, said", [(2, 45.0, "radio.garbled"), (1, 150.0, "radio.missed")])
def test_an_old_order_is_garbled_and_missed_like_any_other(seed, depth, said):
    """Den gamla ordern är det enda i kön: på dålig långvåg kom det nya uppdraget helt, och ett missat tillfälle sades inte."""
    sea, games, th = _sea(seed=seed, phase=WAR)
    w, g = sea.world, games[0]
    _run(games, sea, 1300)
    a, s, r = th.assignment(g.boat), g.boat.state, g.station(RadioStation)
    _judged(th, a)
    a.told_t, a.n = None, 1
    t = th._attack_task(w, g.boat, a)
    th._give(a, t)
    t.t_spawn -= 3600
    a.known, a.next_at = (s.x, s.y, 0.3, w.time - 3 * 3600), 10**9
    got = []
    g.bus.subscribe(ReportDelivered, lambda e: got.append(e.report.type))
    end = next(x for x in r.windows if x > w.time + 60) + r.window_len + 30
    while w.time < end and said not in got:
        s.depth = s.ordered_depth = depth
        s.speed = s.ordered_speed = 4.0
        _run(games, sea, 1)
    assert said in got and a.told_t is None


def test_nothing_waits_for_the_boat_that_is_called_home():
    w, b, th, a, t = _attack_in_queue()
    w.time += 2 * 3600
    a.known = (b.state.x, b.state.y, 0.0, w.time - 2 * 3600)
    a.recall_queued = True
    assert th.pending(w, b) == [] and th.deliver(w, b) == []


def test_an_attack_the_boat_has_drawn_away_from_is_tried_again():
    """Staben vet var båten är (den har rapporterat), och når den inte längre konvojen."""
    w, b, th, a, t = _calendar_convoy()
    th._give(a, t)
    x, y, course, _ = th._plan(t)
    c = math.radians(course)
    for v in t.vessels:                                     # 15 nm förbi båten, på väg bort
        v.state.x += b.state.x - x + 15 * math.sin(c)
        v.state.y += b.state.y - y + 15 * math.cos(c)
    th.deliver(w, b)
    assert a.task is not t and t.n not in a.given


def test_an_attack_heard_in_time_stands():
    """Konvojen är just utlagd runt båten: den gäller också när staben inte vet var båten är."""
    w, b, th, a, t = _attack_in_queue()
    a.known = (b.state.x + 12.0, b.state.y, 20.0, w.time)
    w.time += 20 * 60
    th.deliver(w, b)
    assert a.task is t and a.told_t == w.time


def test_a_convoy_chosen_just_before_the_window_stands_through_it():
    """Osäkerheten växer medan båten går upp till antennen: den ordern är inte gammal."""
    w, b, th, a, t = _calendar_convoy()
    x, y, course, _ = th._plan(t)
    for v in t.vessels:                                     # den kommer emot båten på 10 nm
        v.state.x += b.state.x - 10 * math.sin(math.radians(course)) - x
        v.state.y += b.state.y - 10 * math.cos(math.radians(course)) - y
    a.known = (b.state.x, b.state.y, OWN_KNOWN_NM - 0.1, w.time)
    assert th._choose(w, b, a, ("anfall",)) is t
    th._give(a, t)
    w.time += 20 * 60
    th.deliver(w, b)
    assert a.task is t and a.told_t == w.time


@pytest.mark.parametrize("left_h, attack", [(0.5, False), (1.9, False), (3.0, True)])
def test_no_attack_just_before_the_recall(left_h, attack):
    sea, games, th = _sea(phase=WAR)
    w, b = sea.world, games[0].boat
    a = th.assignment(b)
    _judged(th, a)
    w.time = th._recall_at(w, b) - int(left_h * 3600)
    t = th._pick(w, b, a)
    assert (t is not None and t.kind == "anfall") == attack


def test_the_crew_says_when_the_post_is_missed():
    """Staben räknade posten som missad efter fyra timmar, och ombord gällde den tills nästa telegram: navigatören fortsatte dit (UT5)."""
    from sim.stations.officer import OfficerStation
    from sim.uppdrag import POST_MAX_S
    sea, games, th = _sea("clyde")
    w, g, b = sea.world, games[0], games[0].boat
    a, t = _own(th, w, b, POST)
    for m in th.deliver(w, b):
        g.station(RadioStation).relayed(m)
    k, off, out = g.knowledge, g.station(OfficerStation), []
    off.say = lambda type_, data, **kw: out.append((type_, data["task"]))
    assert k.order_until == a.told_t + POST_MAX_S
    for w.time in (k.order_until - 1, k.order_until):
        assert POST in k.order_tasks and not out
        th._judge_for(w, b, a)
        assert (a.task is t) == (w.time < a.told_t + POST_MAX_S if a.told_t is not None else False)
        off._task_time_watch()
    assert k.order_tasks == {"patrull"} and out == [("off.task_time_out", POST)] and a.done[-1]["result"] == "missad"


def test_the_words_for_a_missed_post():
    from sim import phrases
    from sim.en import fraser
    d = {"task": POST}
    assert "hann inte bevaka posten" in phrases.PHRASES["off.task_time_out"](d)
    assert "watch at the post" in fraser()["off.task_time_out"](d)


def test_a_post_from_a_report_says_the_time_the_staff_uses():
    """Posten på väg för en rapporterad ubåt: klockslaget i ordern är det staben avgör på, och det ombord."""
    sea, games, th = _sea("clyde")
    w, g, b = sea.world, games[0], games[0].boat
    a, t = _own(th, w, b, POST)
    t.origin, t.t_done = (b.id, 1, "UBÅT", *t.at, 90.0, 5.0, 1.0, w.time), w.time + 3 * 3600
    m = th._sent_message(w, b, a, t)
    assert m.flags["task_until"] == t.t_done and th._clock(t.t_done) in m.text
    a.told_t = w.time
    assert th._due(a) == t.t_done
