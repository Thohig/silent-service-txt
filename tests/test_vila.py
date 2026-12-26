"""Hytten som utloggning (planens 5.3, `docs/historik/VARLDEN.md` § 7): ensam i området har starpom befälet genast och havet
står still; spelar andra för starpom båten i `REST_AFTER_S`, sedan vilar den utanför havet (`Sea.rest`) tills
kaptenen kommer tillbaka, där den låg eller på närmaste säkra plats, och starpom ger lägesrapporten."""
import json

import random

from sim.events import BY_ROOM, OrderIssued, ReportDelivered
from sim.game import Game
from sim.geo import distance
from sim.goals import PatrolGoal
from sim.net import GRACE_S, REST_AFTER_S, Room
from sim.scenario.varld import world_patrol_room
from sim.reports import Report
from sim.sea import RETURN_CLEAR_NM, Sea
from sim.stations.navigation import NavigationStation
from sim.stations.starpom import FirstOfficer

from server import sparande
from server.omrade import Area, area_path

KEY = "spelarens-nyckel-0123456789"


def _away(room, seat):
    """Kaptenen går; starpom tar befälet efter `GRACE_S` och havet går med den andra kaptenen."""
    room.release(seat, now=0.0)
    room.tend(now=GRACE_S)
    assert seat.who == "starpom"


def _until_rest(room, seat, limit=REST_AFTER_S + 60):
    for _ in range(limit):
        room.step(1.0, now=GRACE_S + 1)
        if seat.resting:
            return
    raise AssertionError("båten gick aldrig till vila")


def test_starpom_has_the_boat_a_while_then_it_rests_outside_the_sea():
    room = Room("duell-ovning", 4)
    a, b = room.take(), room.take()
    ga, gb = room.games
    _away(room, b)
    t0 = gb.now
    _until_rest(room, b)
    assert gb.now - t0 >= REST_AFTER_S and b.who == "vila"
    assert gb.boat not in ga.world.boats and gb.boat in ga.world.resting
    t, pos = ga.now, (gb.boat.state.x, gb.boat.state.y)
    heard = []
    gb.bus.subscribe(ReportDelivered, lambda e: heard.append(e.report))
    for _ in range(120):
        room.step(1.0, now=GRACE_S + 2)
    assert ga.now > t                                         # havet går …
    assert (gb.boat.state.x, gb.boat.state.y) == pos and heard == []   # … och båten som vilar står, tyst
    assert room.scale() == ga.time_scale                     # den som vilar håller inte tillbaka tiden


def test_the_captain_comes_back_where_the_boat_lay_and_gets_the_situation_report():
    room = Room("duell-ovning", 4)
    a, b = room.take(), room.take()
    ga, gb = room.games
    heard = []
    gb.bus.subscribe(ReportDelivered, lambda e: heard.append(e.report.type))
    ga.boat.state.x, ga.boat.state.y = gb.boat.state.x + 2 * RETURN_CLEAR_NM, gb.boat.state.y
    _away(room, b)
    _until_rest(room, b)
    pos = (gb.boat.state.x, gb.boat.state.y)
    assert room.take(token=b.token) is b
    assert not b.resting and gb.boat in ga.world.boats and ga.world.boats.index(gb.boat) == 1
    assert (gb.boat.state.x, gb.boat.state.y) == pos
    for _ in range(30):
        room.step(1.0, now=GRACE_S + 3)
    assert gb.status().command == "captain" and "xo.handback" in heard


def test_starpom_keeps_the_command_in_danger_when_the_captain_has_logged_out():
    """Förut kallade han kaptenen i högtalaren och lämnade över till ingen (V6): båten hade ingen som svarade på råden."""
    room = Room("duell-ovning", 4)
    _, b = room.take(), room.take()
    gb = room.games[1]
    xo = gb.station(FirstOfficer)
    heard = []
    gb.bus.subscribe(ReportDelivered, lambda e: heard.append(e.report))
    _away(room, b)
    assert b.starpom and xo.in_command and xo.logged_out
    xo._wake("danger", {"kind": "hunted"})
    xo._wake("question", {"kind": "convoy"})
    xo._wake("danger", {"kind": "hunted"})
    for _ in range(40):
        room.step(1.0, now=GRACE_S + 2)
    assert xo.in_command and xo.ring_t is None and gb.status().command == "starpom"
    assert not {"xo.danger", "xo.ring", "xo.orderly", "xo.handback"} & {r.type for r in heard}
    gb._deliver(Report(gb.now, "", "off.suggest.shake", {"order": "djup 90", "depth": 90, "advice": {
        "by": "OfficerStation", "key": "down", "level": 2, "follows": "", "deadline": None, "needed": False, "about": "",
        "before": [None, None]}}, kind="suggest", alarm=True))
    assert gb.boat.state.ordered_depth == 90                    # han beslutar själv
    room.take(token=b.token)
    for _ in range(30):
        room.step(1.0, now=GRACE_S + 3)
    back = [r for r in heard if r.type == "xo.handback"]
    assert len(back) == 1 and "fienden troligen har kontakt" in back[0].text and "konvoj" in back[0].text
    assert not xo.in_command and not xo.logged_out
    gb.command("starpom har befälet")
    xo._wake("danger", {"kind": "hunted"})
    assert not xo.in_command                                    # kaptenen ombord kallas till centralen som förut


def test_a_boat_coming_back_next_to_another_is_moved_to_the_nearest_safe_place():
    room = Room("duell-ovning", 4)
    a, b = room.take(), room.take()
    ga, gb = room.games
    _away(room, b)
    _until_rest(room, b)
    ga.boat.state.x, ga.boat.state.y = gb.boat.state.x + 0.5, gb.boat.state.y
    pos = (gb.boat.state.x, gb.boat.state.y)
    room.take(token=b.token)
    x, y = gb.boat.state.x, gb.boat.state.y
    assert distance(x, y, ga.boat.state.x, ga.boat.state.y) >= RETURN_CLEAR_NM
    assert distance(x, y, *pos) <= RETURN_CLEAR_NM + 1.5        # den närmaste, inte vilken som helst


def test_the_dead_reckoning_follows_the_boat_moved_out_of_the_rest_and_starpom_says_so():
    """Flytten är starpoms gång dit: besticket följer med (felet som förut), osäkrare, och lägesrapporten säger det."""
    room = Room("duell-ovning", 4)
    a, b = room.take(), room.take()
    ga, gb = room.games
    nav = gb.station(NavigationStation)
    heard = []
    gb.bus.subscribe(ReportDelivered, lambda e: heard.append(e.report))
    _away(room, b)
    _until_rest(room, b)
    ga.boat.state.x, ga.boat.state.y = gb.boat.state.x + 0.5, gb.boat.state.y
    err0 = distance(*gb.own_position_estimate(), gb.boat.state.x, gb.boat.state.y)
    sigma0, pos = nav.uncertainty(), (gb.boat.state.x, gb.boat.state.y)
    room.take(token=b.token)
    moved = distance(*pos, gb.boat.state.x, gb.boat.state.y)
    assert moved >= RETURN_CLEAR_NM - 0.6
    err1 = distance(*gb.own_position_estimate(), gb.boat.state.x, gb.boat.state.y)
    assert abs(err1 - err0) < 0.01                             # felet är detsamma: besticket följde med
    assert nav.uncertainty() > sigma0 + 0.05 * moved            # … och σ växte för gången
    for _ in range(30):
        room.step(1.0, now=GRACE_S + 3)
    back = [r for r in heard if r.type == "xo.handback"]
    assert back and "flyttat båten" in back[0].text


def test_a_patrol_does_not_end_while_a_boat_that_is_not_recalled_rests():
    scs = world_patrol_room(random.Random(2), boats=2)
    sea = Sea(scs[0].world)
    games = [Game(sc, seed=2, sea=sea) for sc in scs]
    w = sea.world
    goal = w.goal(PatrolGoal)
    sea.rest(1)
    w.mission["recalled_boats"] = [games[0].boat.id]
    games[0].boat.state.x = w.size_nm + 5.0                 # A kallad hem och utanför kanten, i undervattensläge
    assert not goal.check(w) and w.outcome is None and goal.done == [games[0].boat.id]
    w.mission["recalled_boats"].append(games[1].boat.id)
    games[1].boat.sunk = True                                # den som vilar är klar (sänkt): då slutar patrullen
    assert goal.check(w) and w.outcome["outcome"] == "patrol_done"


def test_a_resting_boat_is_saved_with_the_sea():
    room = Room("duell-ovning", 4)
    a, b = room.take(), room.take()
    _away(room, b)
    _until_rest(room, b)
    sea = Sea.from_state(room.games[0].sea.to_state())
    assert sea.resting == (1,) and len(sea.world.boats) == 1 and sea.world.resting[0] is sea.games[1].boat
    sea.wake(1)
    assert sea.world.boats == [sea.games[0].boat, sea.games[1].boat]


def test_alone_in_the_area_starpom_takes_the_command_at_once_and_the_sea_stands(tmp_path):
    path = area_path(tmp_path, "karibien")
    area = Area("karibien", path, seed=7, now=0.0)
    area.enter(1, KEY)
    g = area.room.games[0]
    area.frame(1.0)
    area.leave(1)
    t = g.now
    assert g.status().command == "starpom" and area.frame(1e6) == [] and g.now == t
    area.save()
    seat = sparande.read(path)["seats"][0]
    assert seat["starpom"] and seat["starpom_t"] == t

    back = Area("karibien", path, seed=7, now=0.0)
    out = back.enter(2, KEY)
    h = back.room.games[0]
    assert h.status().command == "captain" and h.now == t
    types = []
    now = 0.0
    for _ in range(40):
        now += 0.5
        for _, _, text in back.frame(now):
            for e in json.loads(text)["push"]["ev"]:
                if isinstance(e, dict) and "report" in json.dumps(e):
                    types.append(json.dumps(e))
    assert any("xo.handback" in x for x in types) and out
    assert not any("xo.took" in x for x in types)            # överlämningen vid utloggningen hördes inte


def test_logging_out_alone_hands_over_silently_and_only_the_handback_is_heard_on_return(tmp_path):
    path = area_path(tmp_path, "karibien")
    area = Area("karibien", path, seed=7, now=0.0)
    area.enter(1, KEY)
    g = area.room.games[0]
    now = 0.0
    for _ in range(20):
        now += 0.5
        area.frame(now)
    last = g.last_command_t
    issued = []
    g.bus.subscribe(OrderIssued, lambda e: issued.append(e.by))
    area.leave(1)
    assert issued == [BY_ROOM] and g.status().command == "starpom"
    assert g.last_command_t == last                          # rummets överlämning är ingen order från kaptenen
    area.save()
    back = Area("karibien", path, seed=7, now=0.0)
    h = back.room.games[0]
    heard = []
    h.bus.subscribe(ReportDelivered, lambda e: heard.append(e.report.type))
    back.enter(2, KEY)
    now = 0.0
    for _ in range(60):
        now += 0.5
        back.frame(now)
    assert "xo.handback" in heard and "xo.took" not in heard


def test_a_captain_who_already_handed_over_leaves_starpom_in_command_without_a_second_handover(tmp_path):
    area = Area("karibien", area_path(tmp_path, "karibien"), seed=7, now=0.0)
    area.enter(1, KEY)
    g = area.room.games[0]
    heard = []
    g.bus.subscribe(ReportDelivered, lambda e: heard.append(e.report.type))
    area.message(1, json.dumps({"op": "command", "a": ["gå hytten"]}))
    area.leave(1)
    area.enter(2, KEY)
    for _ in range(30):
        g.tick()
    assert "xo.already" not in heard and "xo.handback" in heard
    assert g.status().command == "captain"
