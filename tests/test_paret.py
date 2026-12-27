"""Två kaptener som valt att segla ihop (BK2, `sim/paret.py`): gränssnittet, valet, väntan, frågan efteråt och kanterna."""
import json
import random

import pytest
from test_samarbete import _done_first, _on, _pair_sea, _run
from test_uppdrag import W, _sea

from sim import medbatar, samarbete
from sim import overfart
from sim.area import AREAS
from sim.campaign import HULL_RECALL, PATROL, AreaReply, CrisisNews, FriendlyBoat
from sim.events import ReportDelivered
from sim.epok import CRISIS, PEACE, WAR
from sim.forsta import FIRST
from sim.game import Game
from sim.geo import distance
from sim.ownship import boat_name
from sim.paret import (ASKED, AWAY, BROKEN_UP, LEAVING, LOST, NO, NOT_HERE, NOT_IN, OVER, REPORT_KEPT_S, SAME, SENT_OFF, SILENT, STAFFED, TAKEN, TASKED,
                       WAIT_AGAIN_S, WAIT_S, WAITING, CompanyWord, sail_together)
from sim.samarbete import ANSWER_S, AWAY_S, CONVOY, DECOY, DIVERT, GUARD, REPORT_WAIT_S, SPOT, CoopAsk
from sim.stations.first_mission import FirstMissionOfficer
from sim.stations.harbor_officer import HarborOfficer
from sim.stations.passage import ORDERS_S, SHOWN_S, PassageStation
from sim.stations.radio import RadioStation
from sim.scenario.varld import renewed_boat, world_patrol_room
from sim.theatre import Task
from sim.svaret import FollowWord
from sim.uppdrag import ATTACK_LEFT_S, FOLLOW, POST, TaskReply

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
    assert th._company_kinds(c) == [GUARD]                              # vakten är det första för alla
    assert c.novice
    c.novice = False
    for kind, first in ((CONVOY, DIVERT), (DIVERT, GUARD), (GUARD, CONVOY)):
        th.pairs.append(samarbete.Pair(len(th.pairs) + 1, kind, list(c.boats), 0, state="slut"))
        c.missions.append(len(th.pairs))
        if kind != CONVOY:
            assert th._company_kinds(c)[0] == first
    c.novice = True
    assert CONVOY not in th._company_kinds(c)                           # konvojen är bara för två vana
    th.at_war = False
    assert set(th._company_kinds(c)) == {DIVERT, GUARD}


def _second(**kw):
    """Vakten har de redan haft: nästa uppdrag väljs nu."""
    sea, games, th, c = _company(**kw)
    th.pairs.append(samarbete.Pair(1, GUARD, list(c.boats), 0, state="slut"))
    c.missions.append(1)
    return sea, games, th, c


def test_the_convoy_in_war_and_the_diversion_in_peace():
    for phase, kinds in ((WAR, {"anfall", SPOT}), (PEACE, {DECOY})):
        for s in range(1, 9):
            sea, games, th, c = _second(phase=phase, seed=s)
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


@pytest.mark.parametrize("when", [0, 30, 63])           # före frågan, medan den står, och när ordern är på väg
def test_silence_never_gives_the_first_mission_to_two_who_sail_together(when):
    """FT3: den som inte svarar får det lugna uppdraget av staben, men aldrig den som blivit ett par under minuten."""
    sea, games, th = _sea("karibien", boats=3, awake=1, seed=3)
    g, o = games[:2]
    a = th.assignment(g.boat)
    if a.task is not None:
        th._withdraw(a)
    a.entry, a.stands, a.queue, a.n = False, False, [], 1
    g.station(PassageStation).orders_t = None
    sea.wake(1, fresh=True)
    o.station(HarborOfficer).welcome(["första uppdraget"])
    said, xo = [], o.station(FirstMissionOfficer)
    o.bus.subscribe(ReportDelivered, lambda e: said.append(e.report.type))
    if when:
        for _ in range(300):
            _run([g, o], 1)
            if "first.offer" in said:
                break
        assert "first.offer" in said
        _run([g, o], when)
        assert xo.wanted == (when > 60)
    assert th.sail_together(sea.world, g.boat.id, o.boat.id, new=(o.boat.id,)) is None
    _run([g, o], 200)
    assert th.companies[0].state == TASKED and any("SPÄRREN" in t for t in _texts(o))
    assert not xo.wanted and not th.assignment(o.boat).first and not {"first.start", "first.refused"} & set(said)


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
    monkeypatch.setattr(type(th), "_company_kinds", lambda self, c: [DIVERT, GUARD])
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


def test_the_one_who_is_done_first_is_told_and_waits_forty_minutes_at_most():
    sea, games, th, c = _tasked()
    g, o = games[:2]
    _post_done(sea.world, g)
    _run([g, o], 25)
    a = th.assignment(g.boat)
    assert a.task is None and c.state == TASKED and any("ER DEL AV DET GEMENSAMMA" in t and "HAR SIN DEL KVAR" in t for t in _texts(g))
    assert th._company_pick(sea.world, g.boat, a, c) is None
    c.part_t[g.boat.id] -= WAIT_S
    _run([g, o], 25)
    assert c.state == ASKED and th.assignment(o.boat).task is None
    assert any("UPPDRAGET ÄR LÖST. VILL NI" in t and "UTAN SVAR FORTSÄTTER NI" in t for t in _texts(g))
    assert any("UPPGIFT 2 GÄLLER INTE LÄNGRE" in t and "UTAN SVAR FORTSÄTTER NI" in t for t in _texts(o))
    assert o.knowledge.order_tasks == {"patrull"}
    g.command("staben ja")
    o.command("staben ja")
    _run([g, o], 25)
    assert c.state == TASKED and len(c.missions) == 2 and c.strikes == []


@pytest.mark.parametrize("new_task", [False, True])
def test_the_one_whose_part_was_cut_is_told_also_when_the_other_says_no_first(new_task, monkeypatch):
    """Beskedet stod bara i frågan, och den försvann med kamratens nej: uppgiften stod kvar ombord."""
    sea, games, th, c = _tasked()
    g, o = games[:2]
    _post_done(sea.world, g)
    _run([g, o], 25)
    hears = PassageStation._urgent
    monkeypatch.setattr(PassageStation, "_urgent", lambda self: None if self.own is o.boat else hears(self))
    c.part_t[g.boat.id] -= WAIT_S
    _run([g, o], 25)
    if not new_task:
        monkeypatch.setattr(type(th), "_pick", lambda self, *a, **k: None)
    g.command("staben nej")
    n = len(_texts(o))
    _run([g, o], 25)
    assert (c.state, c.why) == (OVER, NO) and _texts(o)[n:] == []
    monkeypatch.setattr(PassageStation, "_urgent", hears)
    _run([g, o], 25)
    told = [t for t in _texts(o)[n:] if "UPPGIFT 2 GÄLLER INTE LÄNGRE" in t]
    assert len(told) == 1 and "OPERERAR INTE LÄNGRE TILLSAMMANS" in told[0] and c.untold == {}
    assert new_task or o.knowledge.order_tasks == {"patrull"}
    assert (th.assignment(o.boat).told_t is not None) == new_task


@pytest.mark.parametrize("ends", [False, True])
def test_the_radio_reminds_once_while_they_hunt_us_when_silence_parts_us(ends, monkeypatch):
    """Inget råd ges under jakten, så tystnaden var besättningens och inte kaptenens."""
    sea, games, th, c = _tasked()
    g, o = games[:2]
    _post_done(sea.world, g)
    _run([g, o], 25)
    if ends:
        c.strikes = [o.boat.id]
    c.part_t[g.boat.id] -= WAIT_S
    monkeypatch.setattr(type(o.knowledge), "hunted", lambda self, *a, **k: self is o.knowledge)
    said = []
    o.bus.subscribe(ReportDelivered, lambda e: said.append(e.report))
    _run([g, o], ANSWER_S - 30)
    assert c.state == ASKED and (c.idle == [o.boat.id]) == ends
    told = [r for r in said if r.type == "radio.company.waits"]
    assert len(told) == ends and not any(r.type == "radio.suggest.company" for r in said)
    if ends:
        assert boat_name(g.boat.id) in told[0].text and "Utan svar skiljs vi åt" in told[0].text
        g.command("staben ja")
        o.command("staben ja")
        _run([g, o], 60)
        assert c.state in (TASKED, WAITING) and not c.why


def test_a_passive_mate_never_holds_the_other():
    """Varken posten eller ett svar två gånger i rad: paret är slut, och den andra har ett eget uppdrag. Andra gången väntar han en kvart."""
    sea, games, th, c = _tasked()
    g, o = games[:2]
    for wait in (WAIT_S, WAIT_AGAIN_S):
        assert c.state == TASKED and not c.why
        _run([g, o], 25)
        _post_done(sea.world, g)
        _run([g, o], 25)
        assert th._company_wait_s(c, g.boat.id) == wait
        c.part_t[g.boat.id] -= wait
        _run([g, o], 25)
        assert c.state == ASKED
        g.command("staben ja")
        _run([g, o], ANSWER_S + 40)
    assert any("UTAN SVAR OPERERAR NI INTE LÄNGRE TILLSAMMANS" in t for t in _texts(o))
    assert (c.state, c.why) == (OVER, SILENT)
    assert th.assignment(g.boat).told_t is not None and any("INTE LÄNGRE TILLSAMMANS" in t for t in _texts(g))


def test_the_part_that_ran_out_and_no_answer_ends_it_at_once():
    sea, games, th, c = _tasked()
    g, o = games[:2]
    _post_done(sea.world, g)
    th._resolve_for(sea.world, th.assignment(o.boat), "missad")
    _run([g, o], 25)
    assert c.state == ASKED and c.idle == [o.boat.id]
    g.command("staben ja")
    _run([g, o], ANSWER_S + 40)
    assert (c.state, c.why) == (OVER, SILENT)


def test_a_silent_mate_who_did_his_part_goes_on():
    sea, games, th, c = _asked()
    games[0].command("staben ja")
    _run(games[:2], ANSWER_S + 40)
    assert c.state in (TASKED, WAITING) and not c.why


def test_the_main_role_is_not_cut_short_and_the_one_who_waits_gets_a_task_of_his_own():
    sea, games, th, c = _tasked()
    g, o = games[:2]
    p = th._mission(c)
    p.kind, p.boats = DIVERT, [o.boat.id, g.boat.id]
    _post_done(sea.world, g)
    _run([g, o], 25)
    t = th.assignment(o.boat).task
    c.part_t[g.boat.id] -= WAIT_S
    _run([g, o], 25)
    a = th.assignment(g.boat)
    assert c.state == TASKED and th.assignment(o.boat).task is t and a.told_t is not None and a.task.kind not in ("anfall", "inspelning")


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
        th._transfer(b, "clyde", "clyde")
        _run([stay, gone], 25)
        assert not c.why                            # ordern ligger i kön: han har inte hört den
        th.deliver(w, gone.boat)
    else:
        th.moved_out(gone.boat, "norska")
    live = [stay] if how == "loggar ut" else [stay, gone]
    if how == "förloras":                              # staben vet inte mer än om han loggat ut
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


@pytest.mark.parametrize("state", [WAITING, TASKED, ASKED])
def test_the_mate_never_learns_of_the_damage_before_the_boat_has_heard_its_recall(state):
    """Hemkallelsen läggs i kön samma sekund som skrovet skadas, ur sanningen: kamraten fick veta det inom en halv minut."""
    sea, games, th, c = STATES[state]()
    stay, hurt = games[:2]
    if state == TASKED:
        _post_done(sea.world, hurt)
        _run(games[:2], 25)
    n = len(_texts(stay))
    hurt.boat.sys.hull = HULL_RECALL - 0.01
    _run(games[:2], 300)
    b = th.assignment(hurt.boat)
    assert b.recall_queued and not b.recalled and not c.why
    assert not any("INTE LÄNGRE" in t for t in _texts(stay)[n:])
    th.deliver(sea.world, hurt.boat)
    _run(games[:2], 30)
    assert (c.state, c.why) == (OVER, SENT_OFF) and sum("INTE LÄNGRE" in t for t in _texts(stay)[n:]) == 1


def test_lost_after_the_others_part_is_done_there_is_no_question_about_going_on():
    """Staben svarade genast att uppdraget var löst och frågade om han ville fortsätta med den sänkta båten."""
    sea, games, th, c = _tasked()
    stay, gone = games[:2]
    _post_done(sea.world, stay)
    _run(games[:2], 25)
    n = len(_texts(stay))
    gone.boat.sunk = True
    sea.world.end("lost", boat=gone.boat.id)
    _run(games[:2], AWAY_S - 60)
    assert c.state == TASKED and _texts(stay)[n:] == []
    _run(games[:2], 120)
    assert (c.state, c.why) == (OVER, LOST) and not any("VILL NI FORTSÄTTA" in t for t in _texts(stay))
    assert th.assignment(stay.boat).told_t is not None


def test_parted_in_the_middle_he_is_told_once_that_he_has_it_alone():
    sea, games, th, c = _tasked()
    stay, gone = games[:2]
    _post_done(sea.world, gone)
    _run(games[:2], 25)
    n = len(_texts(stay))
    b = th.assignment(gone.boat)
    b.recall_queued = True
    th._recalled(sea.world, gone.boat, b)
    _run(games[:2], 30)
    sea.rest(1)
    _run([stay], AWAY_S + 60)
    told = [t for t in _texts(stay)[n:] if "INTE LÄNGRE" in t]
    assert len(told) == 1 and "OPERERAR INTE LÄNGRE TILLSAMMANS. UPPGIFT 2 GÄLLER, NI HAR DEN ENSAM." in told[0]


@pytest.mark.parametrize("sunk", [False, True])
def test_the_place_is_given_to_a_new_boat_before_the_first_word_is_read(sunk):
    """Havet föll (StopIteration): ordet till den som är kvar gällde en båt som inte finns."""
    sea, games, th, c = _company()
    w = sea.world
    gone = games[1].boat
    if sunk:
        gone.sunk = True
    w.end("lost" if sunk else "aborted", boat=gone.id)
    sea.rest(1)
    boat, sc = renewed_boat(games[1].scenario, random.Random(5), 1, gone)
    sea.renew(1, boat, lambda: Game(sc, seed=3, sea=sea), idle=True)
    assert all(b.id != gone.id for b in w.all_boats)
    _run(games[:1], AWAY_S + 60)
    th.deliver(w, games[0].boat)
    assert c.state == OVER


@pytest.mark.parametrize("dt", range(0, 21))
def test_the_place_is_given_to_a_new_boat_right_after_the_post_was_held(dt):
    """Havet föll (StopIteration) om platsen förnyades i sekunderna efter att posten hållits, innan staben antecknat den."""
    sea, games, th, c = _tasked()
    gone = games[1].boat
    _post_done(sea.world, games[1])
    _run(games[:2], dt)
    sea.world.end("aborted", boat=gone.id)
    sea.rest(1)
    boat, sc = renewed_boat(games[1].scenario, random.Random(5), 1, gone)
    sea.renew(1, boat, lambda: Game(sc, seed=3, sea=sea), idle=True)
    _run(games[:1], 60)
    assert c.state == OVER and th.assignment(games[0].boat).told_t is not None


# ------------------------------------------------------------------ passen och hamnen
def test_not_in_a_pass_or_in_the_harbor():
    for key in overfart.PASS_AREAS:
        scs = world_patrol_room(random.Random(1), AREAS[key], boats=2, epoch=True)
        w = scs[0].world
        assert scs[0].theatre.sail_together(w, *[b.id for b in w.all_boats][:2]) == NOT_HERE
    scs = world_patrol_room(random.Random(1), AREAS["kola"], boats=2)
    assert sail_together(scs[0].theatre, scs[0].world, "OWN", "OWN2") == NOT_HERE


# ------------------------------------------------------------------ posterna och anfallen
def test_the_next_post_is_another_one_counted_from_the_one_he_held():
    for s in range(1, 5):
        sea, games, th, c = _tasked(seed=s)
        old = {g.boat.id: th.assignment(g.boat).task.at for g in games[:2]}
        for g in games[:2]:
            th.assignment(g.boat).known = (*th.assignment(g.boat).known[:3], sea.world.time - 7200)     # stabens bild är gammal
            g.boat.state.x, g.boat.state.y = old[g.boat.id]
            _post_done(sea.world, g)
        _run(games[:2], 25)
        for g in games[:2]:
            assert th.assignment(g.boat).known[:2] == old[g.boat.id]
            g.command("staben ja")
        c.new, th._company_kinds = [], lambda c: [GUARD]
        _run(games[:2], 25)
        assert c.state == TASKED and len(c.missions) == 2
        for g in games[:2]:
            assert distance(*th.assignment(g.boat).task.at, *old[g.boat.id]) >= 4.5
            assert any("OM ER." in t or "OM ER " in t for t in _texts(g)[-2:])


def test_the_next_post_is_another_one_also_for_the_one_whose_part_was_cut():
    """Stabens läge är timmar gammalt, och posten hamnade 1–2 sjömil från den båten låg vid."""
    for s in range(1, 9):
        sea, games, th, c = _tasked(seed=s)
        g, o = games[:2]
        a = th.assignment(o.boat)
        old = a.task.at
        a.known = (*a.known[:3], sea.world.time - 7200)
        o.boat.state.x, o.boat.state.y = old
        _post_done(sea.world, g)
        _run([g, o], 25)
        c.part_t[g.boat.id] -= WAIT_S
        _run([g, o], 25)
        assert c.state == ASKED and c.posts[o.boat.id] == old and a.known[3] < sea.world.time - 3600     # staben vet inte om han kom fram
        c.new, c.strikes, th._company_kinds = [], [], lambda c: [GUARD]
        for x in (g, o):
            x.command("staben ja")
        _run([g, o], 25)
        assert c.state == TASKED and distance(*a.task.at, *old) >= 4.5


@pytest.mark.parametrize("who", [0, 1])
@pytest.mark.parametrize("why", ["hörde inte", "ska snart hem"])
def test_no_convoy_when_either_of_them_is_barred_from_attacks(who, why, monkeypatch):
    sea, games, th, c = _second(phase=WAR)
    w, boats = sea.world, [g.boat for g in games[:2]]
    monkeypatch.setattr(type(th), "_company_kinds", lambda self, c: [CONVOY])
    real = type(th)._recall_at
    if why == "hörde inte":
        th.assignment(boats[who]).unheard = True
    else:
        monkeypatch.setattr(type(th), "_recall_at", lambda self, world, b: w.time + ATTACK_LEFT_S - 60 if b is boats[who] else real(self, world, b))
    a, o = (th.assignment(b) for b in boats)
    assert not th._coop_possible(w, CONVOY, boats[0], a, boats[1], o)
    assert not th._company_try(w, c)
    th.assignment(boats[who]).unheard = False
    monkeypatch.setattr(type(th), "_recall_at", real)


def test_the_main_role_must_get_there_at_a_moderate_speed(monkeypatch):
    sea, games, th, c = _second(phase=WAR)
    w, g = sea.world, games[0]
    v = next(v for v in w.enemy_ships if v.kind == "destroyer")
    a = th.assignment(g.boat)
    t = Task(99, "spaning", "styrka", 0, [v], [v], [], [])
    monkeypatch.setattr(type(th), "_inside", lambda self, *a: True)
    x, y = a.known[:2]
    v.state.speed, v.state.x, v.state.y, v.state.course = 7.0, x + 4.5, y, 90.0         # på väg bort: hinns i 8 knop, inte i 6
    assert th._reach(w, t, (x, y), w.time) is not None and not th._company_reaches(w, t, g.boat, a)
    v.state.x, v.state.course = x + 12.0, 270.0                                         # rakt mot
    assert th._company_reaches(w, t, g.boat, a)
    monkeypatch.setattr(type(th), "_company_reaches", lambda self, *a: False)
    monkeypatch.setattr(type(th), "_company_kinds", lambda self, c: [CONVOY, DIVERT])
    n = len(th.tasks)
    assert not th._company_try(w, c) and len(th.tasks) == n


def _convoy():
    """Paret har fått konvojen: anfallaren och spanaren."""
    for s in range(1, 13):
        sea, games, th, c = _second(phase=WAR, seed=s)
        _run(games[:2], 25)
        if c.state == TASKED and th._mission(c).kind == CONVOY:
            return sea, games, th, c, *(next(g for g in games if g.boat.id == b) for b in th._mission(c).boats)
    raise AssertionError("ingen konvoj")


def _reported(w, g):
    """Båten har sänt en rapport nu."""
    w.mission.setdefault("report_truth", []).append({"boat": g.boat.id, "t": w.time, "contacts": []})


def _sunk(w, th, lead, all_of_them=True):
    """Anfallaren sänker konvojen, eller ett av fartygen, och hans del är löst."""
    a = th.assignment(lead.boat)
    for v in a.task.targets if all_of_them else a.task.targets[:1]:
        v.sunk = True
        w.mission.setdefault("sunk_by", {})[v.id] = lead.boat.id
    w.mission["last_sink_t"] = w.time
    if not all_of_them:
        th._resolve_for(w, a, "sänkt")


@pytest.mark.parametrize("how", ["ett fartyg", "alla", "missat", "spanaren klar"])
def test_the_scout_hears_nothing_of_the_attack_before_the_attacker_has_reported(how):
    """Staben berättade utfallet inom en halv minut, ur sanningen."""
    sea, games, th, c, lead, scout = _convoy()
    w = sea.world
    if how == "spanaren klar":
        th._resolve_for(w, th.assignment(scout.boat), "rapporterad")
        _run(games[:2], 15)
    if how == "missat":
        th._resolve_for(w, th.assignment(lead.boat), "missad")
    else:
        _sunk(w, th, lead, how != "ett fartyg")
    n = len(_texts(scout))
    _run(games[:2], 300)
    assert c.state == TASKED and not any("KONVOJ" in t or "LÖST" in t or "AVSLUTAT" in t for t in _texts(scout)[n:])
    assert th.together(w, scout.boat.id)["losta"] == 0
    _reported(w, lead)
    _run(games[:2], 25)
    new = " ".join(_texts(scout)[n:])
    assert c.state == ASKED and ("UPPDRAGET ÄR LÖST" in new) == (how != "missat")
    assert how == "spanaren klar" or f"KONVOJEN {'LYCKADES INTE' if how == 'missat' else 'ÄR GENOMFÖRT'}" in new
    assert th.together(w, scout.boat.id)["losta"] == (how != "missat")
    assert scout.boat.id not in c.idle


def test_without_a_report_the_scout_is_let_go_without_a_word_about_the_outcome():
    sea, games, th, c, lead, scout = _convoy()
    w = sea.world
    _sunk(w, th, lead)
    n = len(_texts(scout))
    _run(games[:2], REPORT_WAIT_S - 60)
    assert c.state == TASKED and th.assignment(scout.boat).task is not None
    _run(games[:2], 90)
    new = " ".join(_texts(scout)[n:])
    assert c.state == ASKED and "ER RAPPORT BEHÖVS INTE LÄNGRE" in new and "UPPDRAGET ÄR AVSLUTAT" in new
    assert "ANFALLET" not in new and "LÖST" not in new and th.together(w, scout.boat.id)["losta"] == 0
    _reported(w, lead)
    assert th.together(w, scout.boat.id)["losta"] == 1


def test_parted_while_the_staff_waits_for_the_report_both_get_a_task():
    sea, games, th, c, lead, scout = _convoy()
    w = sea.world
    th._resolve_for(w, th.assignment(scout.boat), "rapporterad")
    _sunk(w, th, lead)
    _run(games[:2], 30)
    assert c.state == TASKED and th.pairs[-1].state == "pågår"
    th.part_ways(w, lead.boat.id)
    _run(games[:2], 25)
    assert th.pairs[-1].state == "slut" and all(th.assignment(g.boat).told_t is not None for g in games[:2])
    assert not any("LÖST" in t for t in _texts(scout))


@pytest.mark.parametrize("result, words", [("missad", "LYCKADES INTE"), ("sänkt", "ÄR GENOMFÖRT")])
def test_the_scout_stops_looking_when_the_attack_is_over(result, words):
    sea, games, th, c, lead, scout = _convoy()
    a = th.assignment(lead.boat)
    a.done.append({"n": a.n, "task": a.task.n, "kind": "anfall", "result": result})
    a.task = a.told_t = None
    _run(games[:2], 15)
    _reported(sea.world, lead)
    _run(games[:2], 25)
    assert c.state == ASKED and th.assignment(scout.boat).task is None
    assert any(f"ANFALLET PÅ KONVOJEN {words}. ER RAPPORT BEHÖVS INTE LÄNGRE" in t for t in _texts(scout))
    assert scout.boat.id not in c.idle


def test_the_radio_does_not_promise_the_next_order_at_a_time_the_staff_does_not_keep():
    sea, games, th, c = _tasked()
    r = games[0].station(RadioStation)
    assert r._next_order_clock() is None
    th.part_ways(sea.world, games[0].boat.id)
    assert r._next_order_clock() == r._next_window_clock()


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


def test_a_first_mission_asked_for_before_they_met_gives_the_joint_one():
    """Han sade ja till starpom, och sedan blev de ett par (BK3): den gemensamma ordern i stället, och ingen vanlig som ställs in."""
    sea, games, th, c = _guest(offers=())
    g, o = games[:2]
    o.station(FirstMissionOfficer).wanted = True
    said = []
    o.bus.subscribe(ReportDelivered, lambda e: said.append(e.report.text))
    _run([g, o], ORDERS_S + 60)
    assert any("vi seglar ihop med en annan båt" in t for t in said) and not o.station(FirstMissionOfficer).wanted
    assert c.state == TASKED and not any("INSTÄLLD" in t for t in _texts(o))
    assert any("SPÄRREN" in t for t in _texts(o))


def test_the_staff_does_not_ask_the_same_two_right_after_they_parted():
    sea, games, th, c = _waiting()
    assert not th._coop_lately(sea.world, games[2].boat.id)
    th.part_ways(sea.world, games[0].boat.id)
    _run(games[:2], 20)
    assert all(th._coop_lately(sea.world, g.boat.id) for g in games[:2])


@pytest.mark.parametrize("state", [WAITING, TASKED, ASKED])
def test_war_breaks_out_in_the_middle(state, monkeypatch):
    """Paret går vidare, konvojen blir möjlig, och ingen av dem står utan order."""
    sea, games, th, c = STATES[state]()
    w = sea.world
    _hears(games, True, monkeypatch)
    _war(sea, th)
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
    c.new, c.novice = [], False
    if not c.missions:
        c.missions = [1]
    assert CONVOY in th._company_kinds(c)


def _hears(games, up, monkeypatch):
    """Antennen uppe, eller alla djupt."""
    monkeypatch.setattr(RadioStation, "hears_staff", lambda self: up)


def _war(sea, th):
    sea.world.epoch.led = True
    assert th.world_state(sea.world, {"rev": 2, "nummer": 1, "w": W[WAR], "lage": WAR, "steg": [], "nyheter": [], "slut_w": 10**7, "slut_nara": False})
    assert th.at_war


@pytest.mark.parametrize("deep", ["den ena", "båda"])
def test_nothing_is_laid_out_before_both_have_heard_of_the_war(deep, monkeypatch):
    sea, games, th, c = _asked()
    w, (g, o) = sea.world, games[:2]
    low = [o] if deep == "den ena" else [g, o]
    monkeypatch.setattr(RadioStation, "hears_staff", lambda self: self.own not in [x.boat for x in low])
    _war(sea, th)
    for x in (g, o):
        x.command("staben ja")
    n = len(_texts(o))
    _run([g, o], 120)
    assert c.state == WAITING and len(c.missions) == 1 and th.assignment(o.boat).task is None and _texts(o)[n:] == []
    assert deep == "båda" or th.assignment(g.boat).task.kind != "anfall"       # den som hört om kriget får något lugnt så länge
    low.clear()
    _run([g, o], 60)
    assert c.state == TASKED and all(th.assignment(x.boat).told_t is not None for x in (g, o))
    new = _texts(o)[n:]
    assert "KRIG" in new[0].upper() and not any("UPPGIFT" in t for t in new[:1])


def test_the_war_is_read_before_the_order():
    sea, games, th, c = _company()
    a = th.assignment(games[0].boat)
    a.queue = [CrisisNews(WAR), *a.queue]
    t = th._own(sea.world, games[0].boat, POST, [], 10**6, (0.0, 0.0))
    th._give(a, t)
    th._order_first(a)
    assert isinstance(a.queue[0], CrisisNews) and isinstance(a.queue[1], CompanyWord) and a.queue[2] is t


@pytest.mark.parametrize("item", [AreaReply("FRÅN HUVUDSTABEN. NYTT OMRÅDE AVSLÅS. TIDIGARE ORDER GÄLLER."), TaskReply("FRÅN HUVUDSTABEN. NYTT UPPDRAG AVSLÅS. "
                                  "UPPGIFT 1 GÄLLER."), FollowWord("FRÅN HUVUDSTABEN. ER RAPPORT NR 1 ÄR LÄST.")])
def test_every_answer_to_the_boat_itself_is_read_before_the_new_order(item):
    """"Tidigare order gäller" efter den nya ordern gick att missförstå."""
    sea, games, th, c = _company()
    a = th.assignment(games[0].boat)
    t = th._own(sea.world, games[0].boat, POST, [], 10**6, (0.0, 0.0))
    th._give(a, t)
    a.queue = [FriendlyBoat("B1"), *a.queue, item]
    th._order_first(a)
    assert a.queue.index(item) < a.queue.index(t) < a.queue.index(FriendlyBoat("B1"))


@pytest.mark.parametrize("what", ["första", "duellen", "övningen", "patrullen"])
def test_the_joint_order_is_read_after_the_answer_on_the_last_mission(what):
    """BK3: svaret på det förra uppdraget säger "fortsätt patrullera". Lästes det sist glömde besättningen den gemensamma posten."""
    sea, games, th, c = _waiting()
    w, o = sea.world, games[1]
    b = th.assignment(o.boat)
    if what == "övningen":
        th._exercise_over(w, b, "oavgjord", "INGEN FANN DEN ANDRA I TID. ÖVNINGEN SLUTADE OAVGJORD.")
    else:
        th._resolve_for(w, b, "rapporterad")
        if what == "första":
            th._first_reply(b, "RAPPORTEN OM FARTYGET MOTTAGEN: LÄGET OCH KURSEN RÄCKER. UPPGIFT 1 LÖST.")
        else:
            b.queue.append(TaskReply("FRÅN HUVUDSTABEN. UPPGIFT 1 ÄR LÖST.", ("patrull",)) if what == "duellen" else PATROL)
    n = len(_texts(o))
    _run(games[:2], 30)
    new = _texts(o)[n:]
    assert c.state == TASKED and ("LÖST" in new[0] or "OAVGJORD" in new[0] or "INGEN NY UPPGIFT" in new[0]) and "BEVAKAR DEN ANDRA DELEN AV SPÄRREN" in new[1], new
    assert POST in o.knowledge.order_tasks


@pytest.mark.parametrize("state", [WAITING, TASKED, ASKED])
def test_the_first_mission_is_not_offered_to_a_pair(state):
    """BK3: tog en av dem det dröjde den gemensamma ordern i upp till två timmar."""
    sea, games, th, c = STATES[state]()
    assert [th.no_first(sea.world, g.boat) for g in games[:2]] == ["pair" if state == TASKED else "company"] * 2
    th.part_ways(sea.world, games[0].boat.id)
    assert state == TASKED or th.no_first(sea.world, games[0].boat) is None


def test_the_time_to_answer_runs_from_when_he_heard_the_question(monkeypatch):
    sea, games, th, c = _tasked()
    g, o = games[:2]
    hears = PassageStation._urgent
    monkeypatch.setattr(PassageStation, "_urgent", lambda self: None if self.own is o.boat else hears(self))
    for x in (g, o):
        _post_done(sea.world, x)
    _run([g, o], 25)
    g.command("staben ja")
    _run([g, o], ANSWER_S + 60)
    assert c.state == ASKED and o.boat.id not in c.heard
    monkeypatch.setattr(PassageStation, "_urgent", hears)
    _run([g, o], ANSWER_S - 60)
    assert c.state == ASKED and o.boat.id in c.heard
    o.command("staben nej")
    _run([g, o], 25)
    assert (c.state, c.why) == (OVER, NO)


def test_the_state_does_not_tell_of_the_war_before_the_boat_has_heard_its_order():
    sea, games, th, c = _tasked()
    a = th.assignment(games[0].boat)
    assert th.together(sea.world, games[0].boat.id)["uppdrag"] == GUARD
    a.told_t = None
    assert th.together(sea.world, games[0].boat.id)["uppdrag"] is None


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


@pytest.mark.parametrize("seed", [1, 4])
def test_one_who_waits_for_a_slow_mate_is_free_for_a_third_after_forty_minutes(seed):
    """Klar med stabens par och ihop med en tredje: det gamla uppdraget höll honom tills den förra kamraten var klar, i vakten upp till fyra timmar."""
    sea, live, th, p = _on(GUARD, first=seed)
    w, (g, slow) = sea.world, live
    sea.wake(2, fresh=True)
    third = sea.games[2]
    z = th.assignment(third.boat)
    z.entry, z.n, z.stands, z.queue = False, 1, False, []
    third.station(PassageStation).orders_t = None
    assert th.sail_together(w, g.boat.id, third.boat.id) is None
    _post_done(w, g)                            # klar först när de redan seglar ihop: han får ändå veta varför han väntar
    games = [g, slow, third]
    _run(games, 25)
    assert sum("ER DEL AV DET GEMENSAMMA" in t for t in _texts(g)) == 1
    c, left = th.companies[0], th.assignment(slow.boat).task
    p.part_t[g.boat.id] = w.time - WAIT_S + 60
    _run(games, 30)
    assert c.state == WAITING and p.let_go == []
    _run(games, 60)
    assert p.let_go == [g.boat.id] and c.state == TASKED and set(th._mission(c).boats) == {g.boat.id, third.boat.id}
    assert p.state == "pågår" and left is not None and th.assignment(slow.boat).task is left and th.assignment(g.boat).told_t is not None


@pytest.mark.parametrize("seed", [1, 4])
@pytest.mark.parametrize("kind", [GUARD, CONVOY])
def test_two_who_sail_together_while_one_already_waits_go_on_with_the_same_wait(kind, seed):
    """Han fick samma telegram två gånger, och de 40 minuterna började om (i konvojen kom ordern först vid ett sambandstillfälle)."""
    sea, th, p, g, o = _done_first(seed, kind)
    _run([g, o], 25)
    p.part_t[g.boat.id] = at = sea.world.time - WAIT_S + 90
    assert th.sail_together(sea.world, o.boat.id, g.boat.id) is None
    c, a = th.companies[0], th.assignment(g.boat)
    a.next_at = 10**9
    _run([g, o], 40)
    assert c.state == TASKED and c.part_t == {g.boat.id: at} and a.task is None
    assert sum("ER DEL AV DET GEMENSAMMA" in t for t in _texts(g)) == 1
    _run([g, o], 90)
    if kind == GUARD:
        assert c.state == ASKED and th.assignment(o.boat).task is None
    else:
        assert c.state == TASKED and a.told_t is not None and a.task.kind != "anfall" and th.assignment(o.boat).task is not None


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


def test_a_pair_that_ended_at_once_is_not_in_the_final_report():
    sea, games, th, c = _company(new=(0,))
    th.part_ways(sea.world, games[0].boat.id)
    _run(games[:2], 20)
    assert not any(th.company_lines(sea.world, g.boat.id) for g in games[:2])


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


@pytest.mark.parametrize("who", [0, 1])
def test_the_bar_on_attacks_also_holds_for_the_staffs_own_pairs(who):
    """Medvetet också för stabens egna par: utan ett par i `companies` ges konvojen inte heller när den ena är spärrad."""
    sea, games, th = _pair_sea(phase=WAR)
    boats = [g.boat for g in games[:2]]
    a, o = (th.assignment(b) for b in boats)
    assert not th.companies and th._coop_possible(sea.world, CONVOY, boats[0], a, boats[1], o)
    (a, o)[who].unheard = True
    assert not th._coop_possible(sea.world, CONVOY, boats[0], a, boats[1], o)
