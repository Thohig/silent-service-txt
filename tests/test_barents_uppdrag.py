"""Barents uppdrag (9.5, `sim/isuppdrag.py`, `sim/stations/navigation/ice_task.py`): under isen till platsen, upp genom en råk,
och rapporten därifrån."""
import json
import random

import pytest
from test_karibiens_uppdrag import _judge, _reports, _tell
from test_uppdrag import _run, _sea

from sim.advice import Followed, Level
from sim.dispatch import ICE_REPORT_NM, ICE_REPORT_SIGMA_NM, at_ice_place, compose, report_text
from sim.epok import CRISIS, PEACE, WAR
from sim.events import PositionReported, ReportDelivered, TasksOrdered
from sim.game import Game
from sim.geo import distance
from sim.icemap import IceSoundingObs, Opening
from sim.isuppdrag import ICE_SEEN_NM, ICE_TOLD_NM, ICE, ICE_AHEAD_S, ICE_GRACE_S, ICE_MAX_S, ICE_NM, ICE_SIGMA_NM, ICE_THIN_M, ICE_WIDE_NM
from sim.knowledge import ContactTrack, Waypoint
from sim.phrases import render
from sim.reports import Quality, Report
from sim.scenario import build_scenario
from sim.stations.navigation import NavigationStation
from sim.stations.navigation.tasks import Lead
from sim.stations.radio import RadioStation
from sim.tma import Solution


def _two(phase=PEACE, seed=1):
    """Två båtar inne i Nord-3, utan uppdrag."""
    sea, games, th = _sea("nord3", seed=seed, boats=2, phase=phase, awake=2)
    for g in games:
        a = th.assignment(g.boat)
        a.task, a.told_t, a.entry, a.stands, a.queue, a.given = None, None, False, False, [], []
    th.tasks.clear()
    return sea, games, th


def _ice(sea, g, th):
    t = th._ice_task(sea.world, g.boat, th.assignment(g.boat))
    assert t is not None and t.kind == ICE
    return t


def _move(g, x, y):
    """Båten och besticket dit, utan fel."""
    nav = g.station(NavigationStation)
    g.boat.state.x, g.boat.state.y, nav.est_x, nav.est_y = x, y, x, y
    nav.last_fix_t, nav.fix_sigma = g.now, 0.1
    return nav


def _surface(g, w, x, y):
    """Uppe i ytläge vid (x, y), i öppet vatten."""
    nav = _move(g, x, y)
    s = g.boat.state
    s.depth = s.ordered_depth = 0.0
    s.speed = s.ordered_speed = 0.0
    w.env.ice.thickness_at = lambda x, y: 0.0
    assert g.boat.surfaced
    return nav


def _send(g, sea, games):
    radio = g.station(RadioStation)
    n = len(radio.sent)
    g.command("sänd kort rapport")
    for _ in range(90):
        _run(games, sea, 1)
        if len(radio.sent) > n:
            return radio.sent[-1]
    raise AssertionError("rapporten gick aldrig")


# ------------------------------------------------------------------ ordern
@pytest.mark.parametrize("phase", [PEACE, CRISIS, WAR])
def test_the_place_has_a_lead_that_takes_the_boat_and_is_apart_from_the_other(phase):
    sea, games, th = _two(phase)
    w, g, other = sea.world, games[0], games[1].boat.state
    t = _ice(sea, g, th)
    o = g.boat.state
    assert ICE_NM[0] <= distance(o.x, o.y, *t.at) <= ICE_NM[1] + 0.6 and not t.targets
    assert distance(other.x, other.y, *t.at) >= th.adef.apart_nm and th._inside(*t.at, -ICE_REPORT_NM)
    vx, vy = w.env.ice.drift_velocity()
    x, y = t.at[0] - vx * ICE_AHEAD_S, t.at[1] - vy * ICE_AHEAD_S
    for dx, dy in ((0, 0), (ICE_WIDE_NM, 0), (-ICE_WIDE_NM, 0), (0, ICE_WIDE_NM), (0, -ICE_WIDE_NM)):
        assert w.env.ice.thickness_at(x + dx, y + dy) <= ICE_THIN_M
    assert t.t_done == w.time + ICE_MAX_S + ICE_GRACE_S


@pytest.mark.parametrize("phase", [PEACE, CRISIS, WAR])
def test_the_order_says_where_and_when_and_no_attack_in_peace(phase):
    sea, games, th = _two(phase)
    g = games[0]
    t = _ice(sea, g, th)
    _, m = _tell(th, sea.world, g, t)
    k = g.knowledge
    assert "RÅKAR" in m.text and "GENOM ISEN" in m.text and k.order_tasks == frozenset({"rapport", ICE})
    assert ("ANGRIPAS" in m.text) == (phase == WAR) and ("ANFALL FÅR INTE SKE" in m.text) == (phase != WAR)
    wp = k.waypoints[k.task_place]
    assert distance(wp.x, wp.y, *t.at) < 0.05 and wp.sigma(g.now + 3600) == ICE_SIGMA_NM     # platsen driver inte
    assert g.clock_str(wp.t)[:5].replace(":", ".") in m.text.replace(":", ".")


def test_two_boats_get_places_apart():
    sea, games, th = _two()
    ts = []
    for g in games:
        ts.append(_ice(sea, g, th))
        th._give(th.assignment(g.boat), ts[-1])
    assert distance(*ts[0].at, *ts[1].at) >= th.adef.apart_nm


@pytest.mark.parametrize("key", ["karibien", "clyde", "norska"])
def test_only_under_the_ice(key):
    sea, games, th = _sea(key, boats=2)
    assert th._ice_task(sea.world, games[0].boat, th.assignment(games[0].boat)) is None


@pytest.mark.parametrize("phase", [PEACE, CRISIS, WAR])
def test_the_one_who_enters_can_get_it_and_then_something_else(phase):
    sea, games, th = _sea("nord3", boats=2, phase=phase)
    w, g = sea.world, games[0]
    a = th.assignment(g.boat)
    assert a.task.kind == ICE
    th._resolve_for(w, a, "rapporterad")
    a.entry = False
    nxt = th._pick(w, g.boat, a)
    assert nxt is not None and nxt.kind != ICE


def test_an_order_that_would_come_too_late_is_withdrawn():
    sea, games, th = _two()
    w, g = sea.world, games[0]
    t = _ice(sea, g, th)
    o = g.boat.state
    assert not th._too_late(w, t, (o.x, o.y), w.time + 3600)
    assert th._too_late(w, t, (o.x, o.y), t.t_done - 3600)


# ------------------------------------------------------------------ avgörandet
def test_only_a_report_from_a_lead_at_the_place_solves_it():
    sea, games, th = _two()
    w, g = sea.world, games[0]
    t = _ice(sea, g, th)
    a, _ = _tell(th, w, g, t)
    r = {"boat": g.boat.id, "contacts": [], "ice": "öppet vatten"}

    def sent(**kw):
        w.mission.setdefault("report_truth", []).append({"t": w.time, "ice_t": w.time, "pos": [*t.at, 0.2], **r, **kw})
        _judge(th, w, g)
        return a.task is None
    x, y = t.at
    assert not sent(ice="")                                         # inte uppe genom isen
    assert not sent(pos=[x + ICE_REPORT_NM + 0.3, y, 0.2])          # inte där
    assert not sent(pos=[x + ICE_REPORT_NM + ICE_REPORT_SIGMA_NM + 0.1, y, 3.0])     # osäkerheten ursäktar bara så mycket
    assert not sent(boat=games[1].boat.id)                          # en annan båt
    assert not sent(t=a.told_t - 60)                                # före ordern
    assert sent() and a.done[-1]["result"] == "rapporterad"


def test_to_lie_surfaced_does_not_end_it_and_the_time_does():
    sea, games, th = _two()
    w, g = sea.world, games[0]
    t = _ice(sea, g, th)
    a, _ = _tell(th, w, g, t)
    _surface(g, w, *t.at)
    for _ in range(5):
        _judge(th, w, g)
        th._moves_on(w)
    assert a.task is t and w.outcome is None
    w.time = t.t_done
    th._moves_on(w)
    _judge(th, w, g)
    assert a.done[-1]["result"] == "missad"


@pytest.mark.parametrize("late", [False, True])
def test_the_crew_and_the_staff_count_the_same_at_the_deadline(late):
    """Mätningen (frö 115): rapporten började sändas i tid men var framme efter klockslaget. Radion sa att uppgiften var löst,
    staben att den var missad."""
    sea, games, th = _two()
    w, g = sea.world, games[0]
    t = _ice(sea, g, th)
    a, _ = _tell(th, w, g, t)
    nav, radio = _surface(g, w, *t.at), g.station(RadioStation)
    _run(games, sea, 2)
    wp = nav.lead_place()
    k = g.knowledge
    r = compose(k, wp.t + (1 if late else -1), (*t.at, 0.2), "short", ice="öppet vatten")
    radio.sent.append(r)
    w.time = wp.t + 25
    w.mission.setdefault("report_truth", []).append(radio._truth_of(r) | {"boat": g.boat.id})
    th._moves_on(w)
    _judge(th, w, g)
    assert radio._ice_sent() == (not late) and (a.task is None) == (not late)


# ------------------------------------------------------------------ ombord
def test_the_navigator_takes_us_there_and_searches_from_the_middle():
    sea, games, th = _two()
    w, g = sea.world, games[0]
    t = _ice(sea, g, th)
    seen = _reports(g)
    _tell(th, w, g, t)
    _run(games, sea, 30)
    assert any(r.type == "nav.suggest.lead" and "sök råk" in r.text for r in seen)
    g.command("ja")
    _run(games, sea, 5)
    nav = g.station(NavigationStation)
    assert isinstance(nav.steer, Lead) and nav.goal == "lead"
    _move(g, t.at[0] - 0.4, t.at[1])
    g.boat.state.depth = g.boat.state.ordered_depth = 80.0
    near, start = 9.0, None
    for _ in range(1200):
        _run(games, sea, 1)
        near = min(near, nav._lead_range())
        if start is None and nav.steer is not None and nav.steer.circle is not None:
            start = near
    assert start is not None and start <= 0.06          # rakt genom platsen, där råken är troligast (frö 107 gick runt den)


def test_search_without_an_order_says_so():
    sea, games, th = _two()
    g = games[0]
    seen = _reports(g)
    g.command("sök råk")
    _run(games, sea, 10)
    assert any(r.type == "nav.lead.none" for r in seen) and g.station(NavigationStation).steer is None


def test_no_new_opening_while_we_stand_under_a_good_one():
    """Mätningen (frö 127): "gå till öppning 11" kom sekunden efter "ytläge", och ett ja tog oss därifrån."""
    sea, games, th = _two()
    w, g = sea.world, games[0]
    t = _ice(sea, g, th)
    _tell(th, w, g, t)
    nav = _move(g, *t.at)
    s = g.boat.state
    s.depth = s.ordered_depth = 60.0
    s.speed = s.ordered_speed = 4.0
    nav.steer = Lead()
    w.env.ice.thickness_at = lambda x, y: 0.4       # nyis överallt: skrovet ryms
    seen = _reports(g)
    for _ in range(900):
        _run(games, sea, 1)
        if any(r.type == "nav.suggest.lead_stop" for r in seen) and nav.vak is None and s.ordered_speed:
            g.command("vak")
        if any(r.type == "nav.suggest.up" for r in seen):
            break
    up = [r for r in seen if r.type == "nav.suggest.up"]
    assert up and nav.steer is None
    n = len(seen)
    _run(games, sea, 60)
    assert not any(r.type in ("nav.vak.next", "nav.suggest.lead") for r in seen[n:])


def test_nobody_turns_us_away_while_we_lie_in_the_lead():
    """Mätningen (12 h, frö 4): plottets "kurs 144" trängde undan "ytläge", och båten gick ur råken."""
    sea, games, th = _two()
    w, g = sea.world, games[0]
    t = _ice(sea, g, th)
    nav = _move(g, *t.at)
    s = g.boat.state
    s.depth = s.ordered_depth = 60.0
    s.speed = s.ordered_speed = 0.0
    w.env.ice.thickness_at = lambda x, y: 0.0
    assert not nav.vetoes("kurs 144")                   # ingen order om isen: som förut
    _tell(th, w, g, t)
    _run(games, sea, 30)
    assert nav.vetoes("kurs 144") and not nav.vetoes("ytläge") and not nav.vetoes("djup 100, fart 4")
    g.knowledge.hunt_t = g.now
    if g.knowledge.hunted(g.now):
        assert not nav.vetoes("kurs 144")               # undan går före uppdraget


def test_no_stop_under_a_lead_too_short_for_the_hull_while_we_search():
    sea, games, th = _two()
    w, g = sea.world, games[0]
    t = _ice(sea, g, th)
    _tell(th, w, g, t)
    nav = _move(g, *t.at)
    s = g.boat.state
    s.depth = s.ordered_depth = 60.0
    s.speed = s.ordered_speed = 4.0
    nav.steer = Lead()
    x0, y0 = t.at
    w.env.ice.thickness_at = lambda x, y: 0.0 if distance(x, y, x0, y0) < 0.03 else 3.0       # drygt hundra meter
    seen = _reports(g)
    for _ in range(300):
        _run(games, sea, 1)
        if nav.opening_now() is not None:
            assert nav.vetoes("vak")
    assert not any(r.data.get("order") == "vak" for r in seen)


def test_the_search_goes_on_by_itself_after_a_lead_that_did_not_hold():
    sea, games, th = _two()
    w, g = sea.world, games[0]
    t = _ice(sea, g, th)
    _tell(th, w, g, t)
    _run(games, sea, 30)
    g.command("nej")
    nav = _move(g, *t.at)
    s = g.boat.state
    s.depth = s.ordered_depth = 60.0
    s.speed = s.ordered_speed = 0.0
    w.env.ice.thickness_at = lambda x, y: 3.0
    nav.steer = Lead(still_t=g.now)
    seen = _reports(g)
    _run(games, sea, 90)
    assert s.ordered_speed > 0 and [r.type for r in seen].count("nav.lead.resume") == 1
    g.command("fart 0")                                 # kaptenen stoppar själv: då letar ingen vidare
    _run(games, sea, 90)
    assert nav.steer is None and s.ordered_speed == 0


def test_after_ten_minutes_at_the_masts_the_navigator_wants_on():
    """Mätningen (12 h, frö 7): en fix på vägen, och sedan låg båten kvar på periskopdjup tills isen drev in efter 45 minuter."""
    sea, games, th = _two()
    w, g = sea.world, games[0]
    t = _ice(sea, g, th)
    _tell(th, w, g, t)
    _run(games, sea, 30)
    g.command("nej")
    nav = g.station(NavigationStation)
    s = g.boat.state
    s.depth = s.ordered_depth = 17.0
    s.speed = s.ordered_speed = 0.0
    w.env.ice.thickness_at = lambda x, y: 0.0
    nav.steer = Lead()
    nav._lead_masts_t = g.now
    nav._radio_waiting = lambda: False
    seen = _reports(g)
    _run(games, sea, 540)
    assert not any(r.type == "nav.suggest.lead" for r in seen)
    for _ in range(300):
        _run(games, sea, 1)
        if g.active_suggestion() is not None and "sök råk" not in g.active_suggestion()[0]:
            g.command("nej")
    assert any(r.type == "nav.suggest.lead" and "djup 60, sök råk" in r.text for r in seen)


# ------------------------------------------------------------------ granskningen
def _under(phase=PEACE, thick=0.0, depth=60.0):
    """Stilla under en råk vid platsen, med ordern given och det första förslaget besvarat med nej."""
    sea, games, th = _two(phase)
    w, g = sea.world, games[0]
    t = _ice(sea, g, th)
    _tell(th, w, g, t)
    _run(games, sea, 30)
    g.command("nej")
    nav = _move(g, *t.at)
    s = g.boat.state
    s.depth = s.ordered_depth = depth
    s.speed = s.ordered_speed = 0.0
    w.env.ice.thickness_at = lambda x, y: thick
    return sea, games, g, nav, s


def test_one_bad_sounding_is_no_alarm_but_thick_ice_is():
    """Frö 70: isen var 0,78 m och gick att bryta, men lodningens fel gav arton larm och uppdraget missades."""
    sea, games, g, nav, s = _under(thick=0.8)
    assert [nav._lead_closing(x, True) for x in (0.8, 1.1, 0.9, 1.2, 1.1, 0.8)] == [False] * 6
    assert [nav._lead_closing(x, True) for x in (0.8, 1.1, 1.1, 1.1, 1.1)] == [False, False, False, True, False]
    assert [nav._lead_closing(x, True) for x in (0.0, 2.5, 2.5)] == [False, True, False]


@pytest.mark.parametrize("depth", [60.0, 17.0])
def test_a_no_to_the_surface_is_not_an_order_to_leave_the_lead(depth):
    """Frö 1–3: efter nej, eller periskopdjup, föreslog navigatören att leta en råk fast vi låg i en, eller ingenting alls."""
    sea, games, g, nav, s = _under(depth=depth)
    seen = _reports(g)
    for _ in range(1300):
        _run(games, sea, 1)
        if g.active_suggestion() is not None:
            g.command("nej")
    ups = [r for r in seen if r.type == "nav.suggest.up"]
    assert 1 <= len(ups) <= 3 and all("ytläge" in r.text for r in ups)
    assert not any(r.type in ("nav.suggest.lead", "nav.lead.resume") for r in seen)


def test_the_search_ends_when_they_have_us():
    """Frö 1: maskins väg undan blev en cirkel runt platsen, för spiralen styrde vidare."""
    sea, games, g, nav, s = _under(thick=3.0)
    nav.steer = Lead()
    s.speed = s.ordered_speed = 5.0
    _run(games, sea, 10)
    assert isinstance(nav.steer, Lead)
    g.knowledge.hunted = lambda now: True
    _run(games, sea, 10)
    assert nav.steer is None


def test_no_report_is_proposed_while_the_mast_is_under_the_ice():
    sea, games, g, nav, s = _under(thick=3.0, depth=17.0)
    nav.ice_up = (g.now, "öppet vatten")            # uppe nyss, nu under isen igen
    seen = _reports(g)
    _run(games, sea, 60)
    assert nav.ice_word() and not any(r.type == "radio.suggest.ice" for r in seen)


def test_a_no_stands_for_a_while_before_the_search_goes_on():
    sea, games, g, nav, s = _under(thick=3.0)
    nav.steer = Lead()
    nav._lead_step(nav.steer)
    nav.steer.still_t = g.now - 30
    g.command("nej")
    _run(games, sea, 120)
    assert s.ordered_speed == 0


# ------------------------------------------------------------------ den andra granskningen
def _far(thick=3.0, depth=80.0, off=-3.0):
    """Ordern given och förslaget besvarat med nej, båten stilla under tjock is `off` sjömil från platsen."""
    sea, games, g, nav, s = _under(thick=thick, depth=depth)
    wp = nav.lead_place()
    _move(g, wp.x + off, wp.y)
    return sea, games, g, nav, s


def test_a_no_while_stopped_is_not_asked_again_every_other_minute():
    """33 förslag på en timme när kaptenen stoppat och svarade nej."""
    sea, games, g, nav, s = _far()
    seen = _reports(g)
    g.command("fart 0")
    for _ in range(3600):
        _run(games, sea, 1)
        if g.active_suggestion() is not None:
            g.command("nej")
    assert 1 <= sum(r.type == "nav.suggest.lead" for r in seen) <= 7


@pytest.mark.parametrize("depth", [60.0, 17.0, 0.0])
def test_an_order_that_finds_us_in_a_good_lead_proposes_the_surface_or_the_report(depth):
    sea, games, g, nav, s = _under(depth=depth)
    _run(games, sea, 11)                                # isekolodet har lodat skrovet
    g.command("nej")
    seen = _reports(g)
    nav._suggested.clear()
    nav._lead_advice(new=True)
    _run(games, sea, 40)
    kinds = [r.type for r in seen]
    assert "nav.suggest.lead" not in kinds
    assert ("radio.suggest.ice" if depth == 0 else "nav.suggest.up") in kinds


def test_search_at_periscope_depth_says_we_must_go_down_and_steers_when_we_do():
    sea, games, g, nav, s = _far(thick=0.0, depth=17.0)
    course, seen = s.ordered_course, _reports(g)
    g.command("sök råk")
    _run(games, sea, 30)
    ack = next(r for r in seen if r.type == "nav.lead.ack")
    assert "ned under isen först" in ack.text and s.ordered_course == course and s.ordered_speed == 0
    assert any(r.type == "nav.suggest.lead_dive" for r in seen)
    g.command("djup 60")
    _run(games, sea, 10)
    assert s.ordered_speed == 0                         # först under kölarna
    _until_speed(games, sea, s)
    _run(games, sea, 10)
    assert s.depth >= 58 and s.ordered_speed > 0 and abs(s.ordered_course - 90) < 3     # platsen ligger rakt öster ut
    assert not any(r.type == "nav.lead.resume" for r in seen)


def test_a_slow_way_at_shallow_depth_is_said_and_a_deeper_one_proposed():
    sea, games, g, nav, s = _far(thick=0.0, depth=30.0)
    seen = _reports(g)
    g.command("sök råk")
    _run(games, sea, 30)
    assert "30 meter" in next(r for r in seen if r.type == "nav.lead.ack").text and s.ordered_speed == 3
    assert any(r.type == "nav.suggest.lead_dive" and "djup 60" in r.text for r in seen)
    g.command("ja")
    _run(games, sea, 240)
    assert s.ordered_depth == 60 and s.ordered_speed > 3


def _hit(g):
    """En isköl stoppar båten, som `ice.ice_contact` gör."""
    g.boat.state.halt()
    g.boat.sys.hull_stop = (g.now, False, "ice")


def _opening(g, nav, away=0.6):
    """En öppning längre fram, och navigatören på väg dit (`vak`)."""
    track = [IceSoundingObs(g.now, nav.est_x + away + i * 0.02, nav.est_y, 0.0, 0.0) for i in range(6)]
    nav.vak = Opening(7, track[0], track[-1], active=False, track=track)
    nav._vak_hits = 0
    nav._steer_for(nav.vak)


def _until_speed(games, sea, s, n=500):
    for _ in range(n):
        _run(games, sea, 1)
        if s.ordered_speed:
            return


@pytest.mark.parametrize("vak", [False, True])
@pytest.mark.parametrize("depth", [17.0, 30.0, 50.0])
def test_after_a_collision_the_navigator_proposes_and_never_dives_himself(depth, vak):
    """Samma förslag i alla lägen, som larm; vid ja går båten ned, och det som pågick går vidare under kölarna."""
    sea, games, g, nav, s = _far(depth=depth)
    if vak:
        _opening(g, nav)
    else:
        nav.steer = Lead(start_t=g.now)
    _run(games, sea, 3)
    seen = _reports(g)
    _hit(g)
    _run(games, sea, 40)
    r = [r for r in seen if r.type == "nav.suggest.ice_stop"]
    assert len(r) == 1 and "Isen stoppade oss" in r[0].text and "Sedan går vi vidare" in r[0].text and r[0].alarm
    assert s.ordered_depth == depth and s.ordered_speed == 0 and g.active_suggestion()[0] == "djup 60"
    g.command("ja")
    _until_speed(games, sea, s)
    assert s.depth >= 58.5 and s.ordered_speed > 0
    assert nav.vak is not None if vak else isinstance(nav.steer, Lead)
    _run(games, sea, 20)
    kinds = [r.type for r in seen]
    assert kinds.count("nav.ice.on") == 1 and not {"nav.suggest.unstick", "nav.lead.resume"} & set(kinds)


@pytest.mark.parametrize("depth, order", [(30.0, "djup 60"), (100.0, "back 2")])
def test_a_stop_against_the_ice_always_gets_advice_that_helps(depth, order):
    """Under kölarna hjälper inte djup 60: där backar vi. Grundare gav back nya stötar."""
    sea, games, g, nav, s = _far(depth=depth)
    g.command("nej")
    seen = _reports(g)
    _hit(g)
    _run(games, sea, 40)
    orders = [r.data.get("order") for r in seen if r.type in ("nav.suggest.ice_stop", "nav.suggest.unstick")]
    assert orders == [order]
    if depth < 60:
        g.command("ja")
        _run(games, sea, 120)                           # nere: inget råd om back för den gamla stöten
        assert s.depth >= 59 and not any(r.type == "nav.suggest.unstick" for r in seen)


def test_an_unanswered_collision_is_proposed_again():
    sea, games, g, nav, s = _far(depth=30.0)
    nav.steer = Lead(start_t=g.now)
    seen = _reports(g)
    _hit(g)
    _run(games, sea, 600)
    assert sum(r.type == "nav.suggest.ice_stop" for r in seen) >= 2 and s.ordered_depth == 30


@pytest.mark.parametrize("answer", ["nej", "djup 30", "djup 17", "ytläge"])
def test_the_captains_word_after_a_collision_stands(answer):
    """Han dök till 60 m mot kaptenens djup 30, och efter djup 17 låg båten still en halvtimme utan ett ord."""
    sea, games, g, nav, s = _far(depth=25.0)
    _opening(g, nav)
    _run(games, sea, 3)
    seen = _reports(g)
    _hit(g)
    _run(games, sea, 40)
    g.command(answer)
    wanted = s.ordered_depth
    _run(games, sea, 300)
    assert nav.vak is None and any(r.type == "nav.ice.dropped" and "släpper öppningen" in r.text for r in seen)
    assert s.ordered_depth == wanted or wanted == 0 and s.ordered_depth < 30      # ytläge: isen tar emot
    assert sum(r.type == "nav.suggest.ice_stop" for r in seen) == 1


def test_the_search_is_proposed_again_ten_minutes_after_a_no():
    sea, games, g, nav, s = _far(depth=30.0)
    nav.steer = Lead(start_t=g.now)
    _run(games, sea, 3)
    _hit(g)
    _run(games, sea, 40)
    g.command("nej")
    seen = _reports(g)
    _run(games, sea, 500)
    assert nav.steer is None and not any(r.type == "nav.suggest.lead" for r in seen) and s.ordered_depth == 30
    assert not any(r.kind == "suggest" and "djup 60" in r.data.get("order", "") for r in seen)
    for _ in range(300):
        _run(games, sea, 1)
        if g.active_suggestion() is not None and "sök råk" not in g.active_suggestion()[0]:
            g.command("nej")
    assert any(r.type == "nav.suggest.lead" and "djup 60" in r.data["order"] for r in seen)


def test_blowing_the_tanks_after_a_collision_is_never_undone():
    """Djup 60 beordrades varje sekund också medan nödblåsningen tog båten upp: den dök igen med tom högtrycksluft."""
    sea, games, g, nav, s = _far(depth=50.0)
    sea.world.env.ice.draft_at = lambda x, y: 0.0
    sea.world.env.ice.is_open = lambda x, y: True
    nav.steer = Lead(start_t=g.now)
    _run(games, sea, 3)
    _hit(g)
    _run(games, sea, 40)
    g.command("djup 60")
    _run(games, sea, 3)
    assert g.boat.emergency_blow()
    for _ in range(400):
        _run(games, sea, 1)
        assert s.ordered_depth in (0, 60) and (s.ordered_depth == 0 or g.boat.sys.blowing or s.depth > 40)
    assert g.boat.surfaced and s.ordered_depth == 0 and nav.steer is None


def test_a_collision_while_they_hunt_us_lets_go_of_the_opening_and_says_so():
    sea, games, g, nav, s = _far(depth=30.0)
    _opening(g, nav)
    _run(games, sea, 3)
    seen = _reports(g)
    g.knowledge.hunted = lambda now, *a: True
    _hit(g)
    _run(games, sea, 30)
    kinds = [r.type for r in seen]
    assert nav.vak is None and "nav.ice.dropped" in kinds and any(r.kind == "suggest" for r in seen) and s.ordered_depth == 30


def test_a_second_collision_on_the_way_to_the_opening_lets_go_of_it():
    sea, games, g, nav, s = _far(depth=30.0)
    _opening(g, nav)
    _run(games, sea, 3)
    seen = _reports(g)
    _hit(g)
    _run(games, sea, 40)
    assert nav.vak is not None
    g.command("ja")
    _run(games, sea, 5)
    _hit(g)                                             # på väg ned
    _run(games, sea, 20)
    assert nav.vak is None and s.ordered_depth == 60 and sum(r.type == "nav.ice.dropped" for r in seen) == 1


def test_a_deeper_order_survives_the_ice_above():
    """Isen uppifrån skrev över djup 60 med fem meter under isen, och båten gick kvar där utan styrning."""
    from sim.ice import ice_contact
    sea, games, g, nav, s = _far(depth=20.0)
    ice = sea.world.env.ice
    ice.draft_at, ice.is_open = (lambda x, y: 15.0), (lambda x, y: False)
    s.ordered_depth, s.speed = 60.0, 3.0
    ice_contact(sea.world, g.boat, (s.x - 0.001, s.y, 20.0))
    assert s.ordered_depth == 60.0
    s.ordered_depth, s.depth, g.boat.sys.ice_contact = 17.0, 20.0, False
    ice_contact(sea.world, g.boat, (s.x - 0.001, s.y, 20.0))
    assert s.ordered_depth == s.depth + 5


def test_a_shallow_order_on_the_way_slows_the_boat_down():
    sea, games, g, nav, s = _far(depth=60.0)
    g.command("sök råk")
    _run(games, sea, 30)
    assert s.ordered_speed == 6
    seen = _reports(g)
    g.command("djup 30")
    _run(games, sea, 60)
    assert s.ordered_speed == 3 and any(r.type == "nav.depth.ack" and "3 knop" in r.text for r in seen)
    g.command("djup 60")
    _run(games, sea, 200)
    assert s.ordered_speed == 6


def test_the_course_to_a_post_from_the_ice_goes_down_first():
    """"kurs mot posten, turbin, fart 8" ur råken i ytläge gav en stöt i isen varje gång."""
    from sim.stations.navigation.common import SAFE_ICE_DEPTH
    sea, games, g, nav, s = _under(depth=0.0)
    k = g.knowledge
    k.order_tasks = frozenset({"rapport", "bevakning"})
    wp = nav.lead_place() or k.waypoints[k.task_place]
    wp.x, wp.y = nav.est_x + 15.0, nav.est_y
    seen = _reports(g)
    _run(games, sea, 11)
    g.lately = ()                       # råden medan läget ställdes upp är inte nyss givna
    nav._suggest_task_course(k.task_place, cooldown=0)
    _run(games, sea, 20)
    orders = [r.data.get("order") for r in seen if r.type.startswith("nav.suggest.task")]
    assert orders == [f"djup {SAFE_ICE_DEPTH}"]
    s.depth = s.ordered_depth = 60.0
    _run(games, sea, 90)
    assert any(r.type == "nav.suggest.task" and r.data["order"].startswith("kurs mot") for r in seen)


def test_under_the_keels_the_radio_proposes_the_speed_away():
    """Bara djupet föreslogs, och båten blev liggande."""
    sea, games, g, nav, s = _under(depth=0.0)
    _run(games, sea, 11)
    g.knowledge.order_tasks = frozenset({"rapport"})
    g.station(RadioStation)._leave_advice()
    _run(games, sea, 20)
    assert g.active_suggestion()[0] == "djup 100"
    seen = _reports(g)
    g.command("ja")
    _run(games, sea, 420)                               # utan fart går det sakta ned
    assert any(r.type == "radio.suggest.leave" and r.data["order"].startswith("fart") for r in seen)
    g.command("ja")
    _run(games, sea, 5)
    assert s.ordered_speed > 0


@pytest.mark.parametrize("away", [3.0, 15.0])
def test_a_course_from_a_standstill_under_the_ice_always_has_a_speed(away):
    sea, games, g, nav, s = _under(depth=60.0, thick=3.0)
    k = g.knowledge
    k.order_tasks = frozenset({"rapport", "bevakning"})
    wp = k.waypoints[k.task_place]
    wp.x, wp.y = nav.est_x + away, nav.est_y
    _run(games, sea, 11)
    g.lately = ()                       # råden medan läget ställdes upp är inte nyss givna
    seen = _reports(g)
    nav._suggest_task_course(k.task_place, cooldown=0)
    _run(games, sea, 20)
    r = next(r for r in seen if r.type == "nav.suggest.task")
    assert "fart" in r.data["order"] and "knop" in r.text


@pytest.mark.parametrize("own, depth", [(False, 60.0), (False, 40.0), (True, 60.0)])
def test_a_boat_lying_still_under_the_ice_is_offered_a_speed(own, depth):
    """Upp till 45 minuter stilla fast kaptenen sa ja till allt. Har han själv beordrat fart 0 gäller det."""
    sea, games, g, nav, s = _under(depth=depth, thick=3.0)
    g.knowledge.order_tasks = frozenset({"rapport"})
    g.knowledge.task_place = None
    if own:
        g.command("fart 0")
    nav._suggested["resume"] = g.now                    # sagt nyss: nästa gång om en kvart
    seen = _reports(g)
    _run(games, sea, 200)
    still = [r for r in seen if r.type == "nav.suggest.still"]
    if own:
        assert not still
        return
    assert still[0].data["order"] == ("fart 5" if depth == 60 else "fart 3")
    if g.active_suggestion() is not None and g.active_suggestion()[0] == still[0].data["order"]:
        g.command("nej")
        _run(games, sea, 600)
        assert sum(r.type == "nav.suggest.still" for r in seen) == 1     # ett nej får stå


def test_a_boat_lying_still_under_the_ice_after_a_solved_task_is_offered_the_speed_alone():
    """nord3 fred ja 2 och råken krig ja 9 (provköraren 2026-12-28): uppgiften löst, platsen kvar på kortet. Rådet "kurs mot råkplatsen 1, fart 5"
    fick navigatörens eget veto (vägen hör till sin order) i varje tick, och båten låg still på 60 m i över en timme utan råd."""
    sea, games, g, nav, s = _under(depth=60.0, thick=3.0)
    k = g.knowledge
    wp = k.waypoints[k.task_place]
    wp.x, wp.y = nav.est_x + 4.0, nav.est_y
    assert nav._task_order[0] == k.task_place
    g.bus.publish(TasksOrdered(g.now, ("patrull",), "rapporten"))       # radion: uppgiften är löst
    assert k.task_place in k.waypoints and nav._task_over(k.task_place)
    nav._suggested["resume"] = g.now
    g.lately = ()
    seen = _reports(g)
    _run(games, sea, 130)
    still = [r for r in seen if r.type == "nav.suggest.still"]
    assert still and still[0].data["order"] == "fart 5" and "name" not in still[0].data
    assert not any(r.kind == "suggest" and "kurs mot" in (r.data.get("order") or "") for r in seen)
    g.command("ja")
    _run(games, sea, 5)
    assert s.ordered_speed == 5


def test_a_way_to_an_opening_from_the_surface_is_not_broken_by_the_search():
    """`sök råk` i ytläge och sedan `vak`: sökandet trodde att det väntade på djupet, och gick ur öppningen i 6 knop."""
    sea, games, g, nav, s = _far(depth=17.0, thick=0.0)
    g.command("sök råk")
    _run(games, sea, 5)
    assert nav.steer.dive == "order"
    g.command("vak")
    _run(games, sea, 5)
    assert not isinstance(nav.steer, Lead) or nav.steer.dive == ""
    s.depth = s.ordered_depth = 60.0
    _run(games, sea, 30)
    assert s.ordered_speed == 0


def test_after_the_report_from_the_ice_the_radio_proposes_the_depth_before_the_speed():
    sea, games, g, nav, s = _under(depth=0.0)
    _run(games, sea, 11)
    g.knowledge.order_tasks = frozenset({"rapport"})
    seen = _reports(g)
    g.station(RadioStation)._leave_advice()
    _run(games, sea, 20)
    r = next(r for r in seen if r.type == "radio.suggest.leave")
    assert r.data["order"].startswith("djup") and "fart" not in r.data["order"] and "kölar" in r.text


def _up_after_the_report(minutes):
    """Uppe i råken med rapporten nyss sänd, och `minutes` kvar till nästa sambandstid."""
    sea, games, g, nav, s = _under(depth=0.0)
    _run(games, sea, 11)
    g.knowledge.order_tasks = frozenset({"rapport"})
    radio = g.station(RadioStation)
    i = next(i for i, w in enumerate(radio.windows) if w > g.now)
    radio.windows[i] = g.now + round(60 * minutes)
    return sea, games, g, nav, s, radio, i, _reports(g)


def test_with_the_radio_time_close_the_radio_proposes_to_stay_in_the_lead_and_then_the_depth():
    """"Djup 100", och fem minuter senare "stoppa här" i samma råk för sambandstiden."""
    sea, games, g, nav, s, radio, i, seen = _up_after_the_report(9)
    radio._leave_advice()
    _run(games, sea, 20)
    r, = [r for r in seen if r.type == "radio.stay"]
    assert "om 9 minuter" in r.text and g.clock_str(radio.windows[i])[:5] in r.text and "order" not in r.data
    assert radio.stays() and not any(r.type == "radio.suggest.leave" for r in seen)
    _run(games, sea, 9 * 60 + 150)
    assert i in radio._handled and not radio.stays()
    kinds = [r.type for r in seen]
    assert "radio.missed" not in kinds and "radio.opening_now" not in kinds and kinds.count("radio.stay") == 1
    assert next(r for r in seen if r.type == "radio.suggest.leave").data["order"].startswith("djup")


def test_with_the_radio_time_far_off_the_radio_proposes_the_depth():
    sea, games, g, nav, s, radio, i, seen = _up_after_the_report(16)
    radio._leave_advice()
    _run(games, sea, 20)
    assert not radio.stays() and any(r.type == "radio.suggest.leave" for r in seen) and not any(r.type == "radio.stay" for r in seen)


def _warship(g, nav, cls):
    """Plottet har fartyget på 2,5 sjömil med god lösning."""
    tr = g.knowledge.tracks.setdefault("S-7", ContactTrack("S-7", g.now, cls))
    tr.classification, tr.class_quality, tr.held = cls, Quality.GOD, True
    x, y = nav.est_x + 2.5, nav.est_y
    tr.solution = Solution(t=g.now, t_ref=g.now, state=(x, y, 0, -10), x=x, y=y, course=270.0, speed=10.0, range_nm=2.5, bearing=90.0, range_sigma=0.3,
                           course_sigma=5.0, speed_sigma=1.0, quality=Quality.GOD, n_obs=20, span_s=900, own_maneuvered=True, rms_residual=0.5)
    g.invalidate_views()


WARSHIPS = ["jagare, ångturbiner, två axlar", "ubåt, atomdriven"]
DANGERS = ["air", "hunted", "torpedo", *WARSHIPS]


def _danger(g, nav, danger):
    k = g.knowledge
    if danger in WARSHIPS:
        _warship(g, nav, danger)
    else:
        setattr(k, {"air": "air_close_now", "hunted": "hunted", "torpedo": "torpedo_alarm"}[danger], lambda *a, **kw: True)
        g.invalidate_views()


@pytest.mark.parametrize("danger", DANGERS)
def test_a_danger_goes_before_the_radio_time_in_the_lead(danger):
    sea, games, g, nav, s, radio, i, seen = _up_after_the_report(9)
    _danger(g, nav, danger)
    radio._leave_advice()
    assert not radio.stays() and "leave" in radio._suggested
    _run(games, sea, 4)
    assert not any(r.type == "radio.stay" for r in seen)


@pytest.mark.parametrize("danger", DANGERS)
def test_a_danger_during_the_wait_in_the_lead_ends_it(danger):
    """Jagaren på 2,5 sjömil: radion låg kvar i råken, och ingen föreslog att gå ned."""
    sea, games, g, nav, s, radio, i, seen = _up_after_the_report(14)
    radio._leave_advice()
    _run(games, sea, 30)
    assert radio.stays()
    for _ in range(60):
        _danger(g, nav, danger)
        _run(games, sea, 1)
        assert not radio.stays()
    if danger in WARSHIPS:
        assert [r.data["order"] for r in seen if r.type == "radio.suggest.leave"] == ["djup 100"]


def test_the_depth_is_proposed_after_the_wait_when_an_aircraft_passed_and_the_captain_said_no():
    """Väntan tog tyst slut när flyget kom: "går ned sedan" sades aldrig, och båten låg kvar uppe en halvtimme."""
    sea, games, g, nav, s, radio, i, seen = _up_after_the_report(9)
    radio._leave_advice()
    _run(games, sea, 30)
    _danger(g, nav, "air")
    for n in range(1500):
        if n == 90:
            del g.knowledge.air_close_now
        _run(games, sea, 1)
        if g.active_suggestion() is not None and g.active_suggestion()[0] == "djup 60":
            g.command("nej")
    assert s.ordered_depth == 0 and i in radio._handled
    assert any(r.type == "radio.suggest.leave" and r.data["order"] == "djup 100" for r in seen)
    assert sum(r.type == "radio.stay" for r in seen) == 1


def test_a_long_hunt_does_not_swallow_the_depth_after_the_wait():
    sea, games, g, nav, s, radio, i, seen = _up_after_the_report(9)
    radio._leave_advice()
    _run(games, sea, 30)
    _danger(g, nav, "hunted")
    _run(games, sea, 1500)
    assert not radio.stays() and not any(r.type == "radio.suggest.leave" for r in seen)       # rådet ned är vakthavandes
    del g.knowledge.hunted
    s.depth = s.ordered_depth = 0.0
    g.suggestion = None
    _run(games, sea, 300)
    assert any(r.type == "radio.suggest.leave" for r in seen)


def test_a_broken_radio_in_the_lead_ends_the_wait_with_the_depth():
    sea, games, g, nav, s, radio, i, seen = _up_after_the_report(9)
    radio._leave_advice()
    _run(games, sea, 30)
    g.boat.sys.health["radio"] = 0.1
    _run(games, sea, 60)
    assert not radio.stays() and any(r.type == "radio.suggest.leave" for r in seen)


def test_the_wait_in_the_lead_ends_when_we_go_down():
    sea, games, g, nav, s, radio, i, seen = _up_after_the_report(9)
    radio._leave_advice()
    assert radio.stays() and any(c.why == "stay" for c in radio.concerns())
    g.command("djup 60")
    _run(games, sea, 60)
    assert not radio.stays() and not any(c.why == "stay" for c in radio.concerns())
    assert not any(r.type == "radio.suggest.leave" for r in seen)


def test_the_wait_in_the_lead_is_no_reason_to_break_advice_or_to_ask_again_after_a_no():
    """"Sambandstiden är öppen. Vi avbryter vägen mot uppgiften", en kvart innan den var det."""
    sea, games, g, nav, s, radio, i, seen = _up_after_the_report(14)
    g.knowledge.order_tasks_t = 0
    g.declined = (("radio.suggest.intercept", "avlyssna", g.now - 5),)
    g.followed = (Followed("course", 90.0, g.now - 60, Level.MISSION, "nav.suggest.task"),)
    assert g.declined_wait("radio.suggest.intercept", "avlyssna", Level.LEARN)
    assert g.advice_wait("kurs 200", Level.MISSION).rule == "steady"
    _run(games, sea, 3)
    radio._leave_advice()
    g.invalidate_views()
    assert radio.stays() and g.declined_wait("radio.suggest.intercept", "avlyssna", Level.LEARN)
    assert g.advice_wait("kurs 200", Level.MISSION).rule == "steady"
    assert g.advice_wait("kurs 200", Level.LEARN).why == "stay"         # men den spärrar det som kan vänta


@pytest.mark.parametrize("answer", ["ja", "nej"])
def test_the_wait_in_the_lead_is_told_not_proposed_and_says_how_to_go_down(answer):
    """"Föreslår att vi ligger kvar": ja gav "det finns inget förslag", och nej ändrade inget."""
    sea, games, g, nav, s, radio, i, seen = _up_after_the_report(9)
    radio._leave_advice()
    _run(games, sea, 20)
    r, = [r for r in seen if r.type == "radio.stay"]
    english = Report(r.t_due, "", r.type, dict(r.data), role=r.role)
    render(english, g.clock_str, lang="en")
    assert "Föreslår" not in r.text and "Vill ni ned nu: djup 100." in r.text and "Предлагаю" not in r.speech
    assert "ecommend" not in english.text and "depth 100" in english.text and g.active_suggestion() is None
    g.command(answer)
    _run(games, sea, 20)
    assert radio.stays() and s.ordered_depth == 0
    g.command("djup 100")
    _run(games, sea, 3)
    assert not radio.stays() and s.ordered_depth == 100


def test_the_wait_in_the_lead_is_told_once_and_is_the_forewarning():
    """Förvarningen om långvåg och flytkabeln kom en sekund efter beskedet, och beskedet igen efter varje sändning."""
    sea, games, g, nav, s, radio, i, seen = _up_after_the_report(14)
    radio._leave_advice()
    _run(games, sea, 60)
    _send(g, sea, games)
    _run(games, sea, 400)
    kinds = [r.type for r in seen]
    assert radio.stays() and kinds.count("radio.stay") == 1 and not any(k.startswith("radio.prewarn") for k in kinds)


def test_the_staffs_answer_never_starts_a_silent_wait():
    sea, games, g, nav, s, radio, i, seen = _up_after_the_report(9)
    radio._reply_t = g.now + 1
    radio._ice_soon = lambda: True
    _run(games, sea, 20)
    assert radio._reply_t is None and not radio.stays() and not any(r.type == "radio.stay" for r in seen)


def test_a_wait_in_the_lead_survives_saving():
    sea, games, g, nav, s, radio, i, seen = _up_after_the_report(9)
    ice = sea.world.env.ice
    del ice.thickness_at
    ice.thickness[:], ice.draft[:] = 0, 0
    radio._leave_advice()
    _run(games, sea, 60)
    c = Game.from_state(json.loads(json.dumps(g.to_state())))
    again = _reports(c)
    seen.clear()
    assert c.station(RadioStation).stays()
    _run(games, sea, 700)
    _run(c.sea.games, c.sea, 700)
    assert [r.text for r in seen] == [r.text for r in again] and any(r.type == "radio.suggest.leave" for r in again)


def test_the_first_officer_in_command_waits_in_the_lead_and_goes_down_after():
    sea, games, g, nav, s, radio, i, seen = _up_after_the_report(9)
    g.command("starpom har befälet")
    radio._leave_advice()
    _run(games, sea, 9 * 60)
    assert radio.stays() and s.ordered_depth == 0
    _run(games, sea, 400)
    assert i in radio._handled and s.ordered_depth >= 60


def test_the_way_to_the_next_post_waits_for_the_radio_time_in_the_lead():
    sea, games, g, nav, s, radio, i, seen = _up_after_the_report(5)
    radio._leave_advice()
    g.knowledge.order_tasks, g.knowledge.task_place = frozenset({"bevakning"}), "posten 2"
    g.bus.publish(PositionReported(g.now, "posten 2", nav.est_x + 6.0, nav.est_y, 0.3, g.now, task=True))
    _run(games, sea, 60)
    assert not any(r.type == "nav.suggest.task_dive" for r in seen)
    _run(games, sea, 5 * 60 + 60)
    assert i in radio._handled and any(r.type == "nav.suggest.task_dive" for r in seen)


def test_one_collision_under_the_opening_is_not_taken_up_again_by_the_search():
    sea, games, g, nav, s = _far(depth=30.0)
    nav.steer = Lead(start_t=g.now)
    _opening(g, nav)
    _run(games, sea, 3)
    _hit(g)
    _run(games, sea, 40)
    g.command("ja")
    _until_speed(games, sea, s)
    _run(games, sea, 15)
    seen = _reports(g)
    s.speed = s.ordered_speed = 0.0
    nav.vak = None                                      # framme under öppningen
    _run(games, sea, 30)
    assert not any(r.type in ("nav.suggest.ice_stop", "nav.ice.on") for r in seen) and s.ordered_speed == 0


def test_the_same_edge_aboard_as_for_the_staff():
    """Vid kanten räknades platsen utan besticksosäkerheten när vi stoppade, med den för rapporten."""
    sea, games, g, nav, s = _under()
    x, y = nav.lead_place().x, nav.lead_place().y
    for off in (ICE_REPORT_NM - 0.05, ICE_REPORT_NM + 0.3, ICE_REPORT_NM + ICE_REPORT_SIGMA_NM + 0.1):
        for sigma in (0.1, 0.5, 2.0):
            _move(g, x + off, y)
            nav.fix_sigma = sigma
            assert bool(nav.lead_here()) == at_ice_place((nav.est_x, nav.est_y, nav.uncertainty()), (x, y))


def test_a_place_we_cannot_reach_in_time_is_said_once_and_not_proposed():
    sea, games, g, nav, s = _far(off=-5.0)
    nav.lead_place().t = g.now + 30 * 60                # 3,5 sjömil i 6 knop och tio minuter: 45
    nav._suggested.clear()
    seen = _reports(g)
    _run(games, sea, 1300)
    kinds = [r.type for r in seen]
    assert kinds.count("nav.lead.short") == 1 and "nav.suggest.lead" not in kinds
    d = next(r for r in seen if r.type == "nav.lead.short").data
    assert d["need"] > d["left"] and d["faster"] > 6 and "knop räcker tiden" in next(r.text for r in seen if r.type == "nav.lead.short")


def test_the_speed_the_captain_keeps_is_the_one_that_counts():
    sea, games, g, nav, s = _far(off=-5.0)
    nav.lead_place().t = g.now + 30 * 60
    s.speed, s.ordered_speed = 5.0, 14.0                # den beordrade farten, också medan vi ökar
    assert not nav._lead_too_far(nav._lead_range())
    g.command("sök råk")
    _run(games, sea, 60)
    assert s.ordered_speed == 14.0 and isinstance(nav.steer, Lead)      # sökandet tar inte ned farten som krävs


def test_the_fix_goes_before_the_way_when_the_order_comes_at_periscope_depth():
    sea, games, g, nav, s = _far(thick=0.0, depth=17.0)
    nav._suggested.clear()
    nav.fix_sigma = 1.5
    seen = _reports(g)
    nav._lead_advice(new=True)
    for _ in range(100):
        _run(games, sea, 1)
        if g.active_suggestion() is not None:
            break
    assert g.active_suggestion()[0] == "fix" and not any(r.type == "nav.suggest.lead" for r in seen)
    g.command("ja")
    t = g.now
    while not any(r.type == "nav.suggest.lead" for r in seen) and g.now - t < 600:
        _run(games, sea, 1)
    assert g.now - t < 300 and nav.uncertainty() < 0.8     # strax efter fixen, inte tio minuter senare


def test_the_fix_we_went_up_for_goes_before_the_way_to_the_next_post():
    """Ned igen till nästa post 15 s efter förslaget om fixen, och stopp i nästa råk för samma fix: fyra gånger på 45 minuter."""
    sea, games, th = _two()
    g = games[0]
    nav = _surface(g, sea.world, 10.0, 10.0)
    s = g.boat.state
    s.depth = s.ordered_depth = 17.0
    nav.fix_sigma = 1.5
    seen = _reports(g)
    for _ in range(100):
        _run(games, sea, 1)
        if g.active_suggestion() is not None and g.active_suggestion()[0] == "fix":
            break
    g.knowledge.order_tasks, g.knowledge.task_place = frozenset({"bevakning"}), "posten 2"
    g.bus.publish(PositionReported(g.now, "posten 2", 16.0, 10.0, 0.3, g.now, task=True))
    _run(games, sea, 20)
    assert g.active_suggestion()[0] == "fix" and not any(r.type == "nav.suggest.task_dive" for r in seen)
    g.command("ja")
    _run(games, sea, 400)
    kinds = [r.type for r in seen]
    assert kinds.index("nav.fix.done") < kinds.index("nav.suggest.task_dive")       # fixen, och sedan ned och dit


def test_a_no_to_the_fix_lets_the_way_to_the_post_come():
    sea, games, th = _two()
    g = games[0]
    nav = _surface(g, sea.world, 10.0, 10.0)
    s = g.boat.state
    s.depth = s.ordered_depth = 17.0
    nav.fix_sigma = 1.5
    for _ in range(100):
        _run(games, sea, 1)
        if g.active_suggestion() is not None and g.active_suggestion()[0] == "fix":
            break
    assert nav.ice_fix_first()
    _run(games, sea, 2)
    g.command("nej")
    assert not nav.ice_fix_first()


@pytest.mark.parametrize("off", [1.3, 9.3])
def test_a_place_that_is_out_of_reach_when_the_telegram_comes_is_chosen_again(off):
    """Stabens bild av båten var timmar gammal: ordern nådde den 1,3 eller 9,3 sjömil från platsen."""
    sea, games, th = _two()
    w, g = sea.world, games[0]
    a = th.assignment(g.boat)
    t = _ice(sea, g, th)
    o = g.boat.state
    old = t.at = (o.x + (off if o.x + off < th.area - 1 else -off), o.y)
    th._give(a, t)
    out = th.deliver(w, g.boat)
    assert t.at != old and ICE_TOLD_NM[0] <= distance(o.x, o.y, *t.at) <= ICE_TOLD_NM[1]
    assert any(m.waypoint is not None and m.waypoint[1:3] == t.at for m in out)      # telegrammet har den nya platsen
    assert distance(games[1].boat.state.x, games[1].boat.state.y, *t.at) >= th.adef.apart_nm


def test_the_garbled_telegram_and_the_whole_one_have_the_same_place():
    sea, games, th = _two()
    w, g = sea.world, games[0]
    t = _ice(sea, g, th)
    o = g.boat.state
    t.at = (o.x + (9.3 if o.x + 9.3 < th.area - 1 else -9.3), o.y)
    th._give(th.assignment(g.boat), t)
    first = [m.waypoint[1:3] for m in th.pending(w, g.boat) if m.waypoint]
    o.x += 3.5 if t.at[0] < o.x else -3.5                # också om båten hunnit gå under tiden
    assert first and t.at in first and [m.waypoint[1:3] for m in th.deliver(w, g.boat) if m.waypoint] == first


def test_without_any_place_the_order_becomes_another():
    """Den gamla platsen 0,2 sjömil bort behölls tyst, och uppdraget löstes på en minut."""
    sea, games, th = _two()
    w, g = sea.world, games[0]
    a, t = th.assignment(g.boat), _ice(sea, g, th)
    t.at = (g.boat.state.x + 0.2, g.boat.state.y)
    th._give(a, t)
    th._ice_spot = lambda *args: None
    out = th.deliver(w, g.boat)
    assert t.result == "inställd" and a.task is not t and out
    assert a.task is None or a.task.kind != ICE and a.told_t == w.time


def test_the_grid_finds_the_only_lead_when_chance_does_not(monkeypatch):
    sea, games, th = _two()
    w, g = sea.world, games[0]
    o = g.boat.state
    t = _ice(sea, g, th)
    monkeypatch.setattr("sim.isuppdrag.ICE_TRIES", 0)
    assert th._ice_spot(w, g.boat, o.x, o.y) is not None
    x0, y0 = t.at
    monkeypatch.setattr("sim.isuppdrag.wide_lead",
                        lambda ice, x, y, ahead: (x0, y0) if distance(x, y, x0, y0) < ICE_SEEN_NM else None)
    assert th._ice_spot(w, g.boat, o.x, o.y) == (x0, y0)


def test_a_place_within_reach_is_kept():
    sea, games, th = _two()
    g = games[0]
    t = _ice(sea, g, th)
    old = t.at
    th._give(th.assignment(g.boat), t)
    th.deliver(sea.world, g.boat)
    assert t.at == old


def test_a_long_lead_with_ice_over_the_ends_is_not_called_too_narrow():
    d = {"length": 300, "name": "platsen", "place": True, "depth": 60, "order": "fart 4, djup 60"}
    for cramped in (True, False):
        r = Report(0, "Navigatören", "nav.vak.narrow_station", {**d, **({"cramped": True} if cramped else {})}, kind="suggest")
        render(r, lambda t: "12.00")
        assert ("för- eller akterskeppet har tjock is" in r.text) == cramped and ("för smal" in r.text) != cramped
        assert ("над носом или кормой" in r.speech) == cramped


def test_down_from_a_lead_that_closed_the_search_goes_on_at_once():
    """Ja till djup 60 räknades som en egen order, och båten låg still tio minuter."""
    sea, games, g, nav, s = _far(depth=17.0)
    nav.steer = Lead(start_t=g.now, under_way=True, tried=True)
    _run(games, sea, 10)
    g.command("djup 60")
    s.depth = 58.0
    _run(games, sea, 60)
    assert s.ordered_speed > 0 and isinstance(nav.steer, Lead)


def test_the_report_says_how_the_ice_is_and_ends_the_order():
    sea, games, th = _two()
    w, g = sea.world, games[0]
    t = _ice(sea, g, th)
    a, _ = _tell(th, w, g, t)
    seen = _reports(g)
    _surface(g, w, *t.at)
    _run(games, sea, 45)
    assert any(r.type == "radio.suggest.ice" for r in seen) and not any(r.type == "radio.suggest.report" for r in seen)
    r = _send(g, sea, games)
    assert "GENOM ISEN" in report_text(r) and r.ice.startswith("öppet vatten") and r.kind == "short"
    _run(games, sea, 30)
    assert a.done[-1]["result"] == "rapporterad" and any(x.type == "radio.task_done" for x in seen)
    assert g.knowledge.order_tasks == frozenset({"patrull"})
    assert compose(g.knowledge, g.now, (0.0, 0.0, 0.1), "short", ice=g.station(NavigationStation).ice_word()).ice == ""


def test_a_report_far_from_the_place_solves_it_neither_aboard_nor_for_the_staff():
    """Lärdomen från 9.4: det besättningen räknar som löst ombord är det staben godtar."""
    sea, games, th = _two()
    w, g = sea.world, games[0]
    t = _ice(sea, g, th)
    a, _ = _tell(th, w, g, t)
    seen = _reports(g)
    _surface(g, w, t.at[0] + ICE_REPORT_NM + 1.0, t.at[1])
    _run(games, sea, 30)
    r = _send(g, sea, games)
    _run(games, sea, 30)
    assert not r.ice and not g.station(RadioStation)._ice_sent() and a.task is t
    assert not any(x.type in ("radio.task_done", "radio.suggest.ice") for x in seen)


def test_a_fix_that_moves_us_outside_sends_us_closer():
    """Uppe vid platsen enligt besticket, men fixen visar att vi är utanför: rapporten därifrån godtas inte av någon."""
    sea, games, th = _two()
    w, g = sea.world, games[0]
    t = _ice(sea, g, th)
    a, _ = _tell(th, w, g, t)
    nav = _surface(g, w, *t.at)
    _run(games, sea, 3)
    assert nav.ice_up is not None and nav.ice_word()
    _move(g, t.at[0] + ICE_REPORT_NM + 0.5, t.at[1])
    seen = _reports(g)
    r = _send(g, sea, games)
    _run(games, sea, 30)
    assert r.ice and not at_ice_place(r.position, t.at) and a.task is t and not g.station(RadioStation)._ice_sent()
    _run(games, sea, 200)
    assert any(x.type == "nav.suggest.lead" for x in seen)


def test_after_the_deadline_the_navigator_says_so_once():
    sea, games, th = _two()
    w, g = sea.world, games[0]
    t = _ice(sea, g, th)
    _tell(th, w, g, t)
    _run(games, sea, 40)
    g.command("nej")
    nav, seen = g.station(NavigationStation), _reports(g)
    nav.steer = Lead()
    nav.lead_place().t = g.now - 1
    _run(games, sea, 300)
    assert [r.type for r in seen].count("nav.lead.late") == 1 and nav.steer is None
    assert not any(r.type == "nav.suggest.lead" for r in seen)


def test_the_scenarios_under_the_ice_know_nothing_of_it():
    g = Game(build_scenario("arktis", random.Random(1)), seed=1)
    nav = g.station(NavigationStation)
    assert nav.lead_place() is None and nav.lead_here() == "" and nav.ice_word() == ""


# ------------------------------------------------------------------ hela vägen
def _ja(g, seen):
    """Kaptenen som svarar ja på förslagen efter tjugo sekunder."""
    if g.active_suggestion() is not None and seen and g.now - seen[-1] >= 20:
        seen.clear()
        g.command("ja")


@pytest.mark.slow
@pytest.mark.parametrize("seed", range(1, 5))
def test_the_crew_goes_up_through_the_ice_and_reports(seed):
    sea, games, th = _two(seed=seed)
    w, g = sea.world, games[0]
    sea.rest(1)
    a, _ = _tell(th, w, g, _ice(sea, g, th))
    seen, asked = _reports(g), []
    g.bus.subscribe(ReportDelivered, lambda e: asked.append(g.now) if e.report.kind == "suggest" else None)
    for _ in range(ICE_MAX_S):
        _run(games[:1], sea, 1)
        _ja(g, asked)
        if a.done:
            break
    _run(games[:1], sea, 30)
    assert a.done[-1]["result"] == "rapporterad" and any(r.type == "radio.task_done" for r in seen)


@pytest.mark.slow
def test_saved_in_the_middle_it_goes_on_the_same():
    sea, games, th = _two(seed=2)
    g = games[0]
    _tell(th, sea.world, g, _ice(sea, g, th))
    _run(games, sea, 30)
    g.command("sök råk")
    _run(games, sea, 1200)
    copy = Game.from_state(json.loads(json.dumps(g.to_state())))
    a, b = _reports(g), _reports(copy)
    _run(games, sea, 1200)
    _run(copy.sea.games, copy.sea, 1200)
    assert [r.text for r in a] == [r.text for r in b]
    assert (g.boat.state.x, g.boat.state.y) == (copy.boat.state.x, copy.boat.state.y)


@pytest.mark.parametrize("ordered,asks", [(100.0, False), (60.0, False), (40.0, True)])
def test_on_the_way_down_the_way_to_the_post_waits_without_a_new_depth(ordered, asks):
    """Radion bad om djup 100, kaptenen sade ja, och på 43 meter bad navigatören om djup 60 (nord3 fred sänder frö 101)."""
    sea, games, th = _two()
    g = games[0]
    nav = _surface(g, sea.world, 10.0, 10.0)
    s = g.boat.state
    s.depth, s.ordered_depth = 43.0, ordered
    _run(games, sea, 3)
    s.depth = 43.0
    g.queue.drop(lambda r: True)
    g.suggestion, nav._task_dive, nav.fix_sigma = None, None, 0.1
    g.knowledge.order_tasks, g.knowledge.task_place = frozenset({"bevakning"}), "posten 2"
    g.knowledge.waypoints["posten 2"] = Waypoint("posten 2", 16.0, 10.0, 0.3, g.now)
    assert nav.ice_first()
    asked = []
    nav.suggest = lambda key, type, data, **kw: asked.append(kw["order"]) or True
    nav._suggest_task_course("posten 2", 0)
    assert asked == ["djup 60"] * asks and nav._task_dive == "posten 2" and nav.waits is None
    s.depth = 60.0
    nav._task_dive_watch()
    assert asked[-1].startswith("kurs mot posten 2")        # kursen och farten när vi är under kölarna
