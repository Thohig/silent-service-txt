"""Två kaptener som valt att segla ihop (BK2, `sim/paret.py`): gränssnittet, valet, väntan, frågan efteråt och kanterna."""
import json

import pytest
from test_samarbete import _on, _pair_sea, _run
from test_uppdrag import W, _sea

from sim import medbatar, samarbete
from sim.campaign import FriendlyBoat
from sim.events import ReportDelivered
from sim.epok import CRISIS, PEACE, WAR
from sim.forsta import FIRST
from sim.game import Game
from sim.geo import distance
from sim.ownship import boat_name
from sim.paret import (ASKED, AWAY, BROKEN_UP, FILL_S, LEAVING, LOST, NO, NOT_IN, OVER, REPORT_KEPT_S, SAME, SENT_OFF, STAFFED, TAKEN, TASKED, WAITING,
                       CompanyWord)
from sim.samarbete import ANSWER_S, AWAY_S, CONVOY, DECOY, DIVERT, GUARD, SPOT, CoopAsk
from sim.stations.harbor_officer import HarborOfficer
from sim.stations.passage import ORDERS_S, SHOWN_S, PassageStation
from sim.stations.radio import RadioStation
from sim.uppdrag import FOLLOW, POST

HAVEN = ("karibien", "clyde", "nord3", "norska")


def _company(new=(), **kw):
    """Två båtar inne, klara och utan uppdrag, som just parats ihop."""
    sea, games, th = _pair_sea(**kw)
    ids = [g.boat.id for g in games[:2]]
    assert th.sail_together(sea.world, *ids, new=tuple(ids[i] for i in new)) is None
    return sea, games, th, th.companies[0]


def _texts(g):
    return [t.text for t in g.knowledge.telegrams]


def _post_done(w, g):
    w.mission.setdefault("posts_done", []).append({"boat": g.boat.id, "t": w.time, "task": POST, "sent": True})


def _tasked(new=(0,), **kw):
    """Paret har fått vakten, och ordern har nått båda."""
    sea, games, th, c = _company(new=new, **kw)
    _run(games[:2], 25)
    assert c.state == TASKED and all(th.assignment(g.boat).told_t is not None for g in games[:2])
    return sea, games, th, c


def _asked(**kw):
    """Vakten är löst, och frågan om att fortsätta har nått båda."""
    sea, games, th, c = _tasked(**kw)
    for g in games[:2]:
        _post_done(sea.world, g)
    _run(games[:2], 25)
    assert c.state == ASKED
    return sea, games, th, c


# ------------------------------------------------------------------ gränssnittet
def test_only_two_captains_in_the_same_sea_can_sail_together():
    sea, games, th = _pair_sea()
    w, (g, o, away) = sea.world, games
    a, b = g.boat.id, o.boat.id
    assert th.together(w, a) is None and not th.part_ways(w, a)
    assert th.sail_together(w, a, a) == SAME
    assert th.sail_together(w, a, away.boat.id) == th.sail_together(w, a, "ingen") == NOT_IN     # vilar, och finns inte
    medbatar.mark(w, b)
    assert th.sail_together(w, a, b) == STAFFED
    w.mission["staff_boats"].clear()
    th.assignment(o.boat).recall_queued = True
    assert th.sail_together(w, a, b) == LEAVING
    th.assignment(o.boat).recall_queued = False
    assert not th.companies and not th.assignment(g.boat).queue
    assert th.sail_together(w, a, b) is None
    sea.wake(2, fresh=True)
    assert th.sail_together(w, a, away.boat.id) == TAKEN


def test_the_state_says_names_and_never_places_or_ids():
    sea, games, th, c = _tasked()
    s = th.together(sea.world, games[0].boat.id)
    assert (s["med"], s["skede"], s["uppdrag"], s["uppdragen"], s["losta"], s["slut"]) == (boat_name(games[1].boat.id), TASKED, GUARD, 1, 0, None)
    assert not any(g.boat.id in json.dumps(s) for g in games)
    assert th.part_ways(sea.world, games[1].boat.id)
    s = th.together(sea.world, games[0].boat.id)
    assert (s["skede"], s["skal"], s["uppdrag"]) == (OVER, BROKEN_UP, None)


@pytest.mark.parametrize("phase", [PEACE, CRISIS, WAR])
def test_both_get_the_word_with_the_name_and_the_order_at_once_without_a_question(phase):
    sea, games, th, c = _tasked(phase=phase)
    at = []
    for g, o in ((games[0], games[1]), (games[1], games[0])):
        texts, mate = _texts(g), boat_name(o.boat.id)
        assert any(f"NI OCH {mate} OPERERAR TILLSAMMANS" in t and "SJÖMIL" in t for t in texts)
        assert any("BEVAKAR DEN ANDRA DELEN AV SPÄRREN" in t and mate in t for t in texts)
        assert not any("STABEN JA" in t or "GÅR INTE NU" in t or o.boat.id in t for t in texts)
        assert mate in g.knowledge.friendly_boats
        at.append(th.assignment(g.boat).task.at)
    assert distance(*at[0], *at[1]) >= 5.0
    # posten ligger längre bort än radion räknar som framme: uppdraget är inte gjort med det som redan hörs
    assert all(distance(*p, g.boat.state.x, g.boat.state.y) > 3.5 for p, g in zip(at, games))


# ------------------------------------------------------------------ valet
def test_the_first_with_a_new_captain_is_the_guard_and_then_the_longest_ago():
    sea, games, th, c = _company(new=(1,), phase=WAR)
    assert th._company_kinds(c) == [GUARD]
    c.new = []
    assert th._company_kinds(c) == [CONVOY, DIVERT, GUARD]
    for kind, first in ((CONVOY, DIVERT), (DIVERT, GUARD), (GUARD, CONVOY)):
        th.pairs.append(samarbete.Pair(len(th.pairs) + 1, kind, list(c.boats), 0, state="slut"))
        c.missions.append(len(th.pairs))
        assert th._company_kinds(c)[0] == first
    th.at_war = False
    assert set(th._company_kinds(c)) == {DIVERT, GUARD}


def test_the_convoy_in_war_and_the_diversion_in_peace():
    for phase, kinds in ((WAR, {"anfall", SPOT}), (PEACE, {DECOY})):
        for s in range(1, 9):
            sea, games, th, c = _company(phase=phase, seed=s)
            _run(games[:2], 25)
            if c.state == TASKED and th._mission(c).kind == (CONVOY if phase == WAR else DIVERT):
                break
        else:
            raise AssertionError(phase)
        got = [th.assignment(g.boat).task.kind for g in games[:2]]
        assert kinds <= set(got) and "anfall" not in got or phase == WAR
        assert c.led == th._mission(c).boats[0]


# ------------------------------------------------------------------ den nya kamraten
def _guest(offers=("rundtur", "manöverprov"), **kw):
    """Värden är inne och ledig; kamraten går in nu, som ny, och paras ihop."""
    sea, games, th = _sea("karibien", boats=3, awake=1, **kw)
    g, o = games[:2]
    a = th.assignment(g.boat)
    if a.task is not None:
        th._withdraw(a)
    a.entry, a.stands, a.queue, a.n = False, False, [], 1
    g.station(PassageStation).orders_t = None
    sea.wake(1, fresh=True)
    if offers:
        o.station(HarborOfficer).welcome(list(offers))
    assert th.sail_together(sea.world, g.boat.id, o.boat.id, new=(o.boat.id,)) is None
    return sea, games, th, th.companies[0]


def test_the_host_waits_without_another_order_while_the_new_one_is_shown_around():
    sea, games, th, c = _guest()
    g, o = games[:2]
    _run([g, o], ORDERS_S + 20)
    assert c.state == WAITING and th.assignment(g.boat).task is None
    assert any("GÖR SIG KLAR, SENAST KL" in t and "NÄR NI BÅDA ÄR KLARA" in t for t in _texts(g))
    assert any("OPERERAR TILLSAMMANS" in t for t in _texts(o))
    o.station(HarborOfficer).welcome([])            # rundturen är över
    o.station(HarborOfficer).offers, o.station(HarborOfficer).offered = (), None
    _run([g, o], 60)
    assert c.state == TASKED and all(th.assignment(x.boat).told_t is not None for x in (g, o))


@pytest.mark.slow
def test_the_mission_comes_at_the_latest_after_twenty_five_minutes(monkeypatch):
    monkeypatch.setattr(HarborOfficer, "showing", lambda self: True)
    sea, games, th, c = _guest()
    _run(games[:2], SHOWN_S - 30)
    assert c.state == WAITING and th.assignment(games[0].boat).task is None
    _run(games[:2], 60)
    assert c.state == TASKED and all(th.assignment(x.boat).told_t is not None for x in games[:2])


def test_the_new_one_logs_out_in_the_tour_and_the_host_gets_something_to_do():
    sea, games, th, c = _guest()
    _run(games[:2], ORDERS_S + 20)
    sea.rest(1)
    _run(games[:1], 30)
    a = th.assignment(games[0].boat)
    assert c.state == WAITING and a.told_t is not None and a.task.kind not in ("anfall", "inspelning")
    _run(games[:1], AWAY_S)
    assert (c.state, c.why) == (OVER, AWAY) and any("INTE LÄNGRE TILLSAMMANS" in t for t in _texts(games[0]))


def test_the_first_mission_he_asked_for_goes_first():
    sea, games, th, c = _guest(offers=())
    g, o = games[:2]
    a, b = th.assignment(g.boat), th.assignment(o.boat)
    b.entry = False
    th._give(b, th._own(sea.world, o.boat, FIRST, [], 10**6, (0.0, 0.0)))
    b.told_t, b.queue = sea.world.time, []
    _run([g, o], 30)
    assert c.state == WAITING and b.task.kind == FIRST and a.task is not None      # och värden väntar inte sysslolös


# ------------------------------------------------------------------ det som redan pågår
def _busy(sea, th, g, kind, **more):
    a = th.assignment(g.boat)
    s = g.boat.state
    t = th._own(sea.world, g.boat, kind, more.pop("targets", []), 10**6, (s.x + 5, s.y))
    th._give(a, t)
    a.told_t, a.queue = sea.world.time, [i for i in a.queue if i is not t]
    return t


def test_a_quiet_task_is_exchanged_and_the_captain_is_told():
    sea, games, th = _pair_sea()
    t = _busy(sea, th, games[0], POST)
    ids = [g.boat.id for g in games[:2]]
    th.sail_together(sea.world, *ids, new=(ids[1],))
    _run(games[:2], 25)
    a = th.assignment(games[0].boat)
    assert th.companies[0].state == TASKED and a.task is not t and a.done[-1]["result"] == "utbytt"
    assert any("UPPGIFT 2 INSTÄLLD" in x and "ETT GEMENSAMT UPPDRAG" in x for x in _texts(games[0]))
    assert games[0].knowledge.order_tasks == {"rapport", POST}


def test_an_attack_is_finished_first():
    sea, games, th = _pair_sea(phase=WAR)
    w = sea.world
    v = next(v for v in w.enemy_ships if v.kind == "destroyer")
    t = _busy(sea, th, games[0], "anfall", targets=[v])
    v.state.x, v.state.y = games[0].boat.state.x + 9, games[0].boat.state.y
    ids = [g.boat.id for g in games[:2]]
    th.sail_together(w, *ids)
    _run(games[:2], 25)
    assert th.companies[0].state == WAITING and th.assignment(games[0].boat).task is t
    assert any("UPPGIFT 2 GÄLLER FÖRST" in x for x in _texts(games[0])) and any("HAR EN EGEN UPPGIFT FÖRST" in x for x in _texts(games[1]))
    b = th.assignment(games[1].boat)
    assert b.told_t is not None and b.task.kind != "anfall"
    th._resolve_for(w, th.assignment(games[0].boat), "missad")
    _run(games[:2], 25)
    assert th.companies[0].state == TASKED


def test_following_a_reported_target_holds_the_pair_for_an_hour_at_most():
    """Uppgiften löper i tre timmar, och så länge fick en inbjuden kamrat vänta."""
    sea, games, th = _pair_sea()
    w, a = sea.world, th.assignment(games[0].boat)
    t = _busy(sea, th, games[0], FOLLOW)
    t.origin = (1, w.time, "S-1", 0.0, 0.0, 0.0, 0.0)
    assert not th._company_ready(w, games[0].boat.id)
    a.told_t -= REPORT_KEPT_S
    assert th._company_ready(w, games[0].boat.id)


def test_a_photo_already_taken_is_reported_first():
    sea, games, th = _pair_sea()
    w = sea.world
    _busy(sea, th, games[0], "frakt")
    assert th._company_ready(w, games[0].boat.id)
    w.mission.setdefault("ship_photos", []).append({"id": "X", "boat": games[0].boat.id, "t": w.time})
    assert not th._company_ready(w, games[0].boat.id)


def test_nothing_to_lay_out_gives_both_ordinary_tasks_and_a_new_try_at_the_next_slot(monkeypatch):
    sea, games, th = _pair_sea()
    real = th._guard_places
    monkeypatch.setattr(type(th), "_guard_places", lambda self, *a, **k: None)
    n = len(th.tasks)
    ids = [g.boat.id for g in games[:2]]
    before = dict(th.setup_t)
    th.sail_together(sea.world, *ids, new=(ids[0],))
    _run(games[:2], 25)
    c = th.companies[0]
    assert c.state == WAITING and c.try_t > sea.world.time and not th.pairs and before == {k: v for k, v in th.setup_t.items() if k not in ids}
    for g in games[:2]:
        a = th.assignment(g.boat)
        assert any("DET FINNS INGET GEMENSAMT UPPDRAG" in t for t in _texts(g))
        assert a.told_t is not None and a.task.n > n and a.task.kind not in ("anfall", "jagad", "duell", "övningsduell")
    monkeypatch.setattr(type(th), "_guard_places", lambda self, *a, **k: real(*a, **k))
    c.try_t = sea.world.time
    _run(games[:2], 25)
    assert c.state == TASKED


def test_a_failed_try_leaves_everything_as_it_was(monkeypatch):
    """Det som lagts ut åt dem tas bort, och de lugna uppdragen gäller."""
    sea, games, th = _pair_sea()
    w = sea.world
    ids = [g.boat.id for g in games[:2]]
    old = [_busy(sea, th, g, POST) for g in games[:2]]
    monkeypatch.setattr(type(th), "_guard_places", lambda self, *a, **k: None)
    monkeypatch.setattr(type(th), "_decoy_place", lambda self, *a, **k: None)
    tasks, contacts, setups, times = list(th.tasks), len(w.contacts), list(w.mission.get("setups", [])), dict(th.setup_t)
    th.sail_together(w, *ids)
    c = th.companies[0]
    c.owed = []
    assert not th._company_try(w, c)
    assert [th.assignment(g.boat).task for g in games[:2]] == old
    assert (th.tasks, len(w.contacts), w.mission.get("setups", []), th.setup_t) == (tasks, contacts, setups, times)


# ------------------------------------------------------------------ frågan efteråt
def test_the_question_and_yes_from_both_gives_the_next_one_at_once():
    sea, games, th, c = _asked()
    for g, o in ((games[0], games[1]), (games[1], games[0])):
        assert any("DET GEMENSAMMA UPPDRAGET ÄR LÖST. VILL NI FORTSÄTTA TILLSAMMANS MED " + boat_name(o.boat.id) in t for t in _texts(g))
        assert any("fortsätta tillsammans med" in i.text for i in g.station(RadioStation)._coop_items())
        g.command("staben ja")
    _run(games[:2], 25)
    assert c.state in (TASKED, WAITING) and c.said == {} or all(c.said.values())
    assert c.state == TASKED and len(c.missions) == 2 and c.new == [] and th.together(sea.world, games[0].boat.id)["losta"] == 1


def test_a_no_parts_them_and_both_get_a_task_of_their_own():
    sea, games, th, c = _asked()
    games[1].command("staben nej")
    _run(games[:2], 25)
    assert (c.state, c.why) == (OVER, NO)
    for g in games[:2]:
        assert "INTE LÄNGRE TILLSAMMANS" in " ".join(_texts(g)) and g.station(RadioStation)._coop is None
        assert th._company(g.boat.id) is None and th.assignment(g.boat).told_t is not None
    assert not any("NEJ." in t and boat_name(games[1].boat.id) in t for t in _texts(games[0]))      # inte vem som sade nej


def test_silence_is_no_answer_and_they_go_on():
    sea, games, th, c = _asked()
    _run(games[:2], ANSWER_S + 40)
    assert c.state in (TASKED, WAITING) and c.over_t is None and all(g.station(RadioStation)._coop is None for g in games[:2])


def test_no_to_the_radio_operator_is_a_no():
    sea, games, th, c = _asked()
    for _ in range(60):
        _run(games[:2], 1)
        if (s := games[0].active_suggestion()) and s[0] == "staben ja om uppdraget":
            games[0].command("nej")
            break
    else:
        raise AssertionError("inget förslag")
    _run(games[:2], 20)
    assert (c.state, c.why) == (OVER, NO)


def test_the_one_who_is_done_first_is_told_and_gets_something_after_half_an_hour():
    sea, games, th, c = _tasked()
    g, o = games[:2]
    _post_done(sea.world, g)
    _run([g, o], 25)
    a = th.assignment(g.boat)
    assert a.task is None and c.state == TASKED and any("ER DEL AV DET GEMENSAMMA" in t and "HAR SIN DEL KVAR" in t for t in _texts(g))
    assert th._company_pick(sea.world, g.boat, a, c) is None
    c.part_t[g.boat.id] -= FILL_S
    assert (t := th._company_pick(sea.world, g.boat, a, c)) is not None and t.kind != "anfall"


# ------------------------------------------------------------------ den ena går bort
STATES = {WAITING: lambda **kw: _waiting(**kw), TASKED: _tasked, ASKED: _asked}


def _waiting(**kw):
    """Paret väntar: den ena har något som görs klart först."""
    sea, games, th = _pair_sea(**kw)
    t = _busy(sea, th, games[1], FIRST)
    ids = [g.boat.id for g in games[:2]]
    th.sail_together(sea.world, *ids)
    _run(games[:2], 15)
    assert th.companies[0].state == WAITING and th.assignment(games[1].boat).task is t
    return sea, games, th, th.companies[0]


@pytest.mark.parametrize("state", [WAITING, TASKED, ASKED])
@pytest.mark.parametrize("how", ["loggar ut", "förloras", "hemkallas", "annat hav", "omplaceras"])
def test_when_one_leaves_the_other_goes_on_alone(state, how):
    sea, games, th, c = STATES[state]()
    w, (stay, gone) = sea.world, games[:2]
    a, b = th.assignment(stay.boat), th.assignment(gone.boat)
    n = len(_texts(stay))
    if how == "loggar ut":
        sea.rest(1)
    elif how == "förloras":
        gone.boat.sunk = True
        w.end("lost", boat=gone.boat.id)
    elif how == "hemkallas":
        b.recall_queued = True
        th._recalled(w, gone.boat, b)
    elif how == "annat hav":
        th._transfer(b, "norska", "norska")
        if b.task is not None:
            th._resolve_for(w, b, "inställd")
    else:
        th.moved_out(gone.boat, "norska")
    live = [stay] if how == "loggar ut" else [stay, gone]
    if how == "förloras" and state != TASKED:           # staben vet inte mer än om han loggat ut
        _run(live, 60)
        assert not c.why and not any("INTE LÄNGRE" in t for t in _texts(stay)[n:])
    _run(live, AWAY_S + 30 if how in ("loggar ut", "förloras") else 30)
    assert (c.state, c.why) == (OVER, {"loggar ut": AWAY, "förloras": LOST}.get(how, SENT_OFF))
    new = _texts(stay)[n:]
    told = [t for t in new if "INTE LÄNGRE" in t]
    assert len(told) == 1 and boat_name(gone.boat.id) in told[0] and gone.boat.id not in told[0]
    assert a.task is not None and a.told_t is not None                 # sitt uppdrag kvar, eller ett nytt
    _run(live, 30)
    assert c.state == OVER and th.together(w, stay.boat.id)["skede"] == OVER


def test_back_within_a_quarter_they_are_still_together():
    sea, games, th, c = _tasked()
    sea.rest(1)
    _run(games[:1], AWAY_S - 60)
    sea.wake(1)
    _run(games[:2], 120)
    assert c.state == TASKED and not c.why


def test_a_recall_not_yet_heard_does_not_break_a_mission_in_progress():
    sea, games, th, c = _tasked()
    th.assignment(games[1].boat).recall_queued = True
    _run(games[:2], 30)
    assert c.state == TASKED
    _post_done(sea.world, games[1])
    _run(games[:2], 30)
    assert (c.state, c.why) == (OVER, SENT_OFF)


def test_the_world_ends_without_a_word_about_the_pair():
    sea, games, th, c = _asked()
    n = [len(_texts(g)) for g in games[:2]]
    th.world_ending = True
    _run(games[:2], 25)
    assert c.state == OVER and not any("INTE LÄNGRE TILLSAMMANS" in t for g, k in zip(games, n) for t in _texts(g)[k:])


def test_in_the_cabin_the_question_waits_with_starpom_and_the_pair_goes_on():
    sea, games, th, c = _asked()
    games[0].command("gå till hytten")
    _run(games[:2], ANSWER_S + 40)
    assert c.state in (TASKED, WAITING) and not c.why


def test_the_other_reads_first_that_they_sail_together_and_then_that_it_is_over():
    """Bryts paret innan den nya läst ordern får han aldrig höra om det, men var den andra båten är."""
    sea, games, th, c = _guest(offers=())
    b = th.assignment(games[1].boat)
    assert CompanyWord(c.n, "nu") in b.queue and games[0].boat.id in b.boats_told
    th.part_ways(sea.world, games[0].boat.id)
    assert not any(isinstance(i, CompanyWord) for i in b.queue)
    _run(games[:2], 15)
    assert FriendlyBoat(games[0].boat.id) in b.queue


def test_the_one_who_is_done_gets_a_task_when_the_other_logs_out_with_his_part_left():
    """Uppdraget stod kvar som pågående, och han fick ingen order så länge kamraten vilade."""
    sea, games, th, c = _tasked()
    a = th.assignment(games[0].boat)
    _post_done(sea.world, games[0])
    _run(games[:2], 25)
    assert a.task is None
    sea.rest(1)
    _run(games[:1], AWAY_S + 30)
    assert (c.state, c.why) == (OVER, AWAY) and th.pairs[0].state == "slut" and a.told_t is not None


def test_an_older_joint_mission_whose_other_boat_is_away_does_not_hold_the_pair():
    sea, live, th, p = _on(GUARD)
    w = sea.world
    _post_done(w, live[0])
    _run(live, 25)
    sea.wake(2, fresh=True)
    third = sea.games[2]
    z = th.assignment(third.boat)
    z.entry, z.n, z.stands, z.queue = False, 1, False, []
    third.station(PassageStation).orders_t = None
    assert th.sail_together(w, live[0].boat.id, third.boat.id) is None
    sea.rest(1)
    _run([live[0], third], AWAY_S + 30)
    assert p.state == "slut" and th.companies[0].state == TASKED


@pytest.mark.parametrize("how", ["hemkallad", "nej medan han vilade"])
def test_the_radio_never_says_they_go_on_when_they_do_not(how):
    sea, games, th, c = _asked()
    g, o = games[:2]
    heard = []
    o.bus.subscribe(ReportDelivered, lambda e: heard.append(e.report.type))
    if how == "hemkallad":
        a = th.assignment(o.boat)
        a.recall_queued, a.hurry = True, True
        a.queue.append("recall")
        _run([g, o], 30)
        assert o.station(RadioStation)._coop is None
        _run([g, o], ANSWER_S)
        assert "radio.company.late" not in heard and heard.count("radio.suggest.company") <= 1
    else:
        sea.rest(1)
        g.command("staben nej")
        _run([g], ANSWER_S)
        said = []
        o.bus.subscribe(ReportDelivered, lambda e: said.append(e.report.text))
        sea.wake(1)
        _run([g, o], 60)
        assert not any("Vi fortsätter tillsammans" in t for t in said)


def test_a_first_mission_that_cannot_be_laid_out_gives_the_joint_one(monkeypatch):
    """Förut kom en vanlig order, som ställdes in ett ögonblick senare."""
    sea, games, th, c = _guest()
    g, o = games[:2]
    _run([g, o], ORDERS_S + 20)
    monkeypatch.setattr(type(th), "_first_task", lambda self, w, b: None)
    _, msgs = th.first_orders(sea.world, o.boat, (o.boat.state.x, o.boat.state.y, 0.3))
    for m in msgs:
        o.station(RadioStation).relayed(m)
    _run([g, o], 30)
    assert c.state == TASKED and not any("INSTÄLLD" in t for t in _texts(o))
    assert any("SPÄRREN" in t for t in _texts(o))


def test_the_staff_does_not_ask_the_same_two_right_after_they_parted():
    sea, games, th, c = _waiting()
    assert not th._coop_lately(sea.world, games[2].boat.id)
    th.part_ways(sea.world, games[0].boat.id)
    _run(games[:2], 20)
    assert all(th._coop_lately(sea.world, g.boat.id) for g in games[:2])


@pytest.mark.parametrize("state", [WAITING, TASKED, ASKED])
def test_war_breaks_out_in_the_middle(state):
    """Paret går vidare, konvojen blir möjlig, och ingen av dem står utan order."""
    sea, games, th, c = STATES[state]()
    w = sea.world
    w.epoch.led = True
    assert th.world_state(w, {"rev": 2, "nummer": 1, "w": W[WAR], "lage": WAR, "steg": [], "nyheter": [], "slut_w": 10**7, "slut_nara": False})
    assert th.at_war
    _run(games[:2], 60)
    assert c.state == state and not c.why
    if state == WAITING:
        th._resolve_for(w, th.assignment(games[1].boat), "missad")
    elif state == TASKED:
        for g in games[:2]:
            if th._pair_of(g.boat.id) is not None:
                _post_done(w, g)
        _run(games[:2], 30)
    if c.state == ASKED:
        for g in games[:2]:
            g.command("staben ja")
    _run(games[:2], 30)
    assert c.state in (TASKED, WAITING) and all(th.assignment(g.boat).told_t is not None for g in games[:2])
    c.new = []
    assert CONVOY in th._company_kinds(c)


# ------------------------------------------------------------------ de andra
def test_a_third_captain_is_not_asked_with_one_of_them_and_loses_nothing():
    sea, games, th = _pair_sea()
    w = sea.world
    sea.wake(2, fresh=True)
    third = games[2]
    z = th.assignment(third.boat)
    z.entry, z.n, z.stands, z.queue, z.known = False, 1, False, [], (games[0].boat.state.x + 5, games[0].boat.state.y, 0.3, w.time)
    t = _busy(sea, th, third, POST)
    ids = [g.boat.id for g in games[:2]]
    th.sail_together(w, *ids, new=(ids[0],))
    _run(games, 25)
    assert z.task is t and th.companies[0].state == TASKED
    p = th._mission(th.companies[0])
    assert third.boat.id not in p.boats
    # och en ledig tredje får ingen fråga med någon av dem, inte heller medan de väntar på nästa
    z.task = z.told_t = None
    for x in games[:2]:
        assert not th._may_coop(w, x.boat, th.assignment(x.boat), False)
        assert not th._may_exercise(w, x.boat, th.assignment(x.boat))
    assert not th._coop_offer(w, third.boat, z)


def test_the_staffs_question_with_another_falls_and_the_other_gets_his_own():
    sea, games, th = _pair_sea()
    w = sea.world
    sea.wake(2, fresh=True)
    g, o, third = games
    for x in (g, third):
        a = th.assignment(x.boat)
        a.entry, a.n, a.stands, a.queue, a.next_at = False, 1, False, [], 10**9
        x.station(PassageStation).orders_t = None
    p = samarbete.Pair(1, GUARD, [g.boat.id, third.boat.id], w.time)
    th.pairs.append(p)
    for x in (g, third):
        th.assignment(x.boat).queue.append(CoopAsk(1))
        for m in th.deliver(w, x.boat):
            x.station(RadioStation).relayed(m)
    assert g.station(RadioStation)._coop is not None
    assert th.sail_together(w, g.boat.id, o.boat.id, new=(o.boat.id,)) is None
    _run(games, 25)
    assert p.state == "slut" and th.companies[0].state == TASKED and g.station(RadioStation)._coop is None
    assert th.assignment(third.boat).told_t is not None and th.assignment(third.boat).task.n not in th._mission(th.companies[0]).tasks.values()


def test_a_joint_mission_they_already_have_is_theirs():
    sea, live, th, p = _on(GUARD)
    ids = [g.boat.id for g in live]
    assert th.sail_together(sea.world, *ids) is None
    c = th.companies[0]
    assert c.state == TASKED and c.missions == [p.n]
    _run(live, 25)
    assert p.state == "pågår" and any("OPERERAR TILLSAMMANS" in t for t in _texts(live[1]))


def test_with_a_staff_boat_in_the_sea_the_two_are_still_the_pair():
    sea, games, th = _pair_sea()
    w = sea.world
    medbatar.mark(w, games[2].boat.id)
    sea.wake(2, fresh=True)
    s = th.assignment(games[2].boat)
    s.entry = False
    ids = [g.boat.id for g in games[:2]]
    th.sail_together(w, *ids, new=(ids[0],))
    _run(games, 25)
    assert th.companies[0].state == TASKED and set(th._mission(th.companies[0]).boats) == set(ids)


# ------------------------------------------------------------------ sparandet
@pytest.mark.parametrize("state", [WAITING, TASKED, ASKED])
def test_saved_in_every_state_it_goes_on_the_same(state):
    sea, games, th, c = STATES[state]()
    again = Game.from_state(json.loads(json.dumps(games[0].to_state())))
    th2 = again.station(RadioStation).theatre
    assert th2.companies == th.companies and th2.pairs == th.pairs
    if state == ASKED:
        for g in (*games[:2], *again.sea.games[:2]):
            g.command("staben ja")
    elif state == WAITING:
        for t, w in ((th, sea.world), (th2, again.world)):
            t._resolve_for(w, t.assignments[c.boats[1]], "missad")
    _run(games[:2], 60)
    _run(again.sea.games[:2], 60)
    assert th2.companies == th.companies and th2.pairs == th.pairs
    assert [_texts(g) for g in games[:2]] == [_texts(g) for g in again.sea.games[:2]]
    assert state == TASKED or c.state == TASKED


def test_an_older_save_without_pairs_is_read():
    sea, games, th = _pair_sea()
    state = json.loads(json.dumps(games[0].to_state()))
    gone = 0
    for o in state["objects"]:
        for v in o.values():
            if isinstance(v, dict) and "companies" in v:
                del v["companies"], v["_company_read"]
                gone += 1
    assert gone == 1
    again = Game.from_state(state)
    th2 = again.station(RadioStation).theatre
    assert th2.companies == [] and th2._company_read == 0
    _run(again.sea.games[:2], 30)


# ------------------------------------------------------------------ slutrapporten
def test_the_final_report_says_whom_we_sailed_with():
    sea, games, th, c = _asked()
    c.since -= 2 * 3600
    line = th.company_lines(sea.world, games[0].boat.id)
    assert line == [f"Vi seglade tillsammans med {boat_name(games[1].boat.id)} i två timmar och löste ett gemensamt uppdrag."]
    sea.world.end("epoch_over")
    _run(games[:2], 2)
    end = games[0].ending
    assert line[0] in end["story"] and line[0] in end["facit"]["ledde"]
    assert th.company_lines(sea.world, games[2].boat.id) == []


# ------------------------------------------------------------------ alla haven
@pytest.mark.slow
@pytest.mark.parametrize("phase", [PEACE, WAR])
@pytest.mark.parametrize("key", HAVEN)
def test_the_pair_gets_a_mission_in_every_sea(key, phase):
    got = []
    for s in (1, 2, 3):
        sea, games, th = _sea(key, boats=2, seed=s, phase=phase, awake=2)          # på sina platser, som när de just gått in
        for g in games:
            a = th.assignment(g.boat)
            a.entry, a.stands = False, False
            g.station(PassageStation).orders_t = None
        ids = [g.boat.id for g in games]
        assert th.sail_together(sea.world, *ids, new=(ids[1],)) is None
        _run(games, 1900)
        got.append(all(any("BEVAKAR" in t for t in _texts(g)) for g in games))
    assert sum(got) >= 2, got
