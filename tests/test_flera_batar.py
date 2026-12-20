"""Flera båtar i samma område (planens M5.4): upp till åtta båtar i ett område på servern, en takt (den lägsta önskan,
högst 10× med mer än en båt i havet), lediga båtar som väntar utanför havet, varje båt som slutar för sig, och lobbyn
som säger nej till den nionde."""
import asyncio
import json
import random

import pytest

from server import omrade
from server.lobby import Lobby
from server.omrade import (AREA_FULL, BOATS, MAX_WORLD_BOATS, WORLD_FULL, Area, AreaFull, Areas, area_path)
from server.spelare import new_key
from sim.entities import ShipState, Vessel
from sim.events import Boarded, ReportDelivered
from sim.game import Game
from sim.net import SHARED_SCALE_CAP, Room
from sim.scenario.varld import world_patrol_room
from sim.sea import Sea
from sim.stations.navigation import NavigationStation
from sim.world import SINK_ENDING_DELAY


def _cmd(text):
    return json.dumps({"op": "command", "a": [text]})


def _run(area, game_s, now=0.0):
    g = next(g for s, g in zip(area.room.seats, area.room.games) if s.connected)
    end = g.now + game_s
    while g.now < end:
        now += 2.0
        area.frame(now)
    return now


def test_an_area_has_eight_boats_that_wait_outside_the_sea_until_someone_takes_one(tmp_path):
    a = Area("karibien", area_path(tmp_path, "karibien"), seed=7, now=0.0)
    assert len(a.room.games) == BOATS == 8 and a.room.in_sea == 0
    assert [s.who for s in a.room.seats] == ["ledig"] * BOATS
    w = a.room.games[0].world
    assert w.separate and w.boats == [] and len(w.resting) == BOATS
    keys = [new_key() for _ in range(BOATS)]
    for c, k in enumerate(keys):
        hello = json.loads(a.enter(c, k)[0][2])["hello"]
        assert hello["boat"] == c and hello["new_boat"]
    assert a.room.in_sea == BOATS and len(set(a.owners)) == BOATS
    assert a.enter(99, new_key())[0][1:] == ("e", AREA_FULL)             # den nionde spelaren
    a.leave(3)
    assert a.enter(99, new_key())[0][1:] == ("e", AREA_FULL)             # båten är fortfarande den förres
    assert json.loads(a.enter(100, keys[3])[0][2])["hello"]["boat"] == 3


def test_the_time_scale_is_the_lowest_wish_and_at_most_ten_with_more_than_one_boat_in_the_sea(tmp_path):
    a = Area("karibien", area_path(tmp_path, "karibien"), seed=7, now=0.0)
    a.enter(1, new_key())
    ga = a.room.games[0]
    ga.set_time_scale(60, "sömn")                    # ensam i havet: sömnen och mässen i 60× (5.3)
    assert a.room.scale() == 60
    a.enter(2, new_key())
    gb = a.room.games[1]
    gb.set_time_scale(5, "order")
    assert a.room.in_sea == 2 and a.room.scale() == 5                # den lägsta önskan
    gb.set_time_scale(30, "sömn")
    assert a.room.scale() == SHARED_SCALE_CAP == 10                  # taket
    _run(a, 60)
    push = json.loads(a.room.seats[0].push())["push"]
    assert push["s"]["room_scale"] == 10 and push["s"]["time_scale"] == 60
    a.leave(2)                                       # B:s kapten går: starpom för båten, den är kvar i havet
    assert a.room.scale() == 10


def test_lobby_rooms_on_the_server_have_the_same_cap():
    room = Lobby().create("duell-ovning", "10.0.0.1")
    assert room.shared_cap == SHARED_SCALE_CAP
    a, b = room.take(), room.take()
    room.games[0].set_time_scale(60, "sömn")
    room.games[1].set_time_scale(60, "sömn")
    assert room.scale() == 10
    assert Room("duell-ovning", 1).shared_cap is None                 # på samma dator (TCP, workern): inget tak


def test_a_fresh_boat_counts_its_windows_and_its_fix_from_when_it_enters():
    from sim.stations.radio import RadioStation
    scs = world_patrol_room(random.Random(3), boats=2)
    sea = Sea(scs[0].world)
    ga, gb = [Game(sc, seed=3, sea=sea) for sc in scs]
    sea.rest(1)
    sea.world.time = 2 * 3600                        # området har gått utan B (ett snabbt sätt att komma dit)
    sea.wake(1, fresh=True)
    radio, nav = gb.station(RadioStation), gb.station(NavigationStation)
    assert 0 in radio._handled and 0 in radio._closed and nav.last_fix_t == 2 * 3600
    assert gb.last_command_t == 2 * 3600
    heard = []
    gb.bus.subscribe(ReportDelivered, lambda e: heard.append(e.report.type))
    for _ in range(20):
        ga.tick()
        gb.tick()
    assert "radio.missed" not in heard


@pytest.mark.slow
def test_a_boat_that_comes_late_starts_its_patrol_when_it_enters(tmp_path):
    """Området har gått i tre timmar utan båten: inga missade sambandstider, besticket från inträdet."""
    a = Area("karibien", area_path(tmp_path, "karibien"), seed=7, now=0.0)
    a.enter(1, new_key())
    a.message(1, _cmd("tid 10"))
    now = _run(a, 3 * 3600)
    late = a.room.games[1]
    assert late.now >= 3 * 3600 and 1 in late.sea.resting
    heard, boarded = [], []
    late.bus.subscribe(ReportDelivered, lambda e: heard.append(e.report.type))
    late.bus.subscribe(Boarded, boarded.append)
    a.enter(2, new_key())
    assert boarded and late.boat in late.world.boats and late.last_command_t == late.now
    nav = late.station(NavigationStation)
    assert nav.last_fix_t == late.now
    a.message(2, _cmd("tid 10"))
    _run(a, 900, now)
    assert "radio.missed" not in heard


def test_each_boat_ends_for_itself_and_the_sea_goes_on(tmp_path):
    a = Area("karibien", area_path(tmp_path, "karibien"), seed=7, now=0.0)
    a.enter(1, new_key())
    a.enter(2, new_key())
    ga, gb = a.room.games[:2]
    _run(a, 30)
    ga.boat.sys.hull = 0.0                           # A sjunker
    _run(a, 5)
    w = ga.world
    assert ga.over and ga.outcome_key() == "lost" and w.outcome is None and not gb.over
    assert ga.boat in w.resting and ga.boat not in w.boats and a.room.seats[0].who == "kapten"
    a.leave(1)
    assert a.room.seats[0].who == "slut" and a.room.manned            # havet väntar inte på en båt som är slut
    assert a.room.in_sea == 1
    t = gb.now
    _run(a, 60)                                      # (`_run` följer nu B)
    assert gb.now >= t + 60 and not gb.over          # B går vidare
    gb.command("avbryt patrullen bekräftat")
    assert gb.over and gb.outcome_key() == "quit" and w.outcome is None and a.room.in_sea == 0


def test_a_neutral_sunk_by_one_boat_ends_only_that_boats_patrol():
    scs = world_patrol_room(random.Random(3), boats=2)
    sea = Sea(scs[0].world)
    ga, gb = [Game(sc, seed=3, sea=sea) for sc in scs]
    w = sea.world
    o = ga.boat.state
    v = Vessel("NX", "merchant", ShipState(x=o.x + 30, y=o.y + 30, course=0, speed=0), side="neutral")
    w.contacts.append(v)
    v.sunk = True
    w.mission["sunk_by"] = {"NX": ga.boat.id}
    for _ in range(SINK_ENDING_DELAY + 2):
        ga.tick()
        gb.tick()
    assert ga.over and ga.outcome_key() == "neutral_sunk" and not gb.over and w.outcome is None


def test_the_lobby_says_no_to_the_ninth_boat(tmp_path, monkeypatch):
    async def go():
        sent = []

        async def deliver(c, kind, text):
            sent.append((c, kind, text))
        areas = Areas(tmp_path, deliver)

        class Fake:
            key, closing = "karibien", False
            done = asyncio.Event()
            conns = set(range(BOATS))

            def enter(self, c, player):
                self.conns.add(c)
        areas.open["karibien"] = Fake()
        with pytest.raises(AreaFull, match=AREA_FULL):
            await areas.enter("karibien", 100, new_key())
        Fake.conns = set(range(3))
        monkeypatch.setattr(omrade, "MAX_WORLD_BOATS", 3)            # alla områdena tillsammans
        with pytest.raises(AreaFull, match=WORLD_FULL):
            await areas.enter("karibien", 101, new_key())
        monkeypatch.setattr(omrade, "MAX_WORLD_BOATS", MAX_WORLD_BOATS)
        p = await areas.enter("karibien", 102, new_key())
        assert 102 in p.conns and areas.boats() == 4
    asyncio.run(go())


def test_a_sea_saved_for_fewer_boats_starts_over(tmp_path, monkeypatch):
    path = area_path(tmp_path, "karibien")
    monkeypatch.setattr(omrade, "BOATS", 1)
    a = Area("karibien", path, seed=5, now=0.0)
    a.enter(1, new_key())
    a.leave(1)
    a.save()
    monkeypatch.setattr(omrade, "BOATS", BOATS)
    b = Area("karibien", path, seed=6, now=0.0)
    assert len(b.room.games) == BOATS and b.room.seed == 6 and path.with_suffix(".farre.json").exists()


# ---------------------------------------------------------------------- över nätet, med processen
from tests.test_omraden import _enter, _health, _until, lobby  # noqa: E402,F401  (fixturen)


@pytest.mark.slow
def test_two_captains_share_one_area_process_over_the_network(lobby):
    import contextlib
    addr, srv, _ = lobby
    stack = contextlib.ExitStack()
    a, ha = _enter(stack, addr, new_key())
    b, hb = _enter(stack, addr, new_key())
    assert a is not None and b is not None and ha["boat"] != hb["boat"] and ha["area"] == hb["area"]
    h = _health(addr)
    assert (h["omraden"], h["i_omraden"]) == (1, 2)
    a.command("tid 10")
    b.command("tid 5")
    # den lägsta önskan (ett larm kan ha sänkt en av dem till 1)
    assert _until(lambda: a.now >= 10 and b.status().time_scale in (1, 5) and a.room_scale == b.room_scale
                  == min(a.status().time_scale, b.status().time_scale), [a, b], timeout=60)
    assert abs(a.now - b.now) <= 10                  # samma hav, samma klocka
    b._ch.ws.close()
    assert _until(lambda: _health(addr)["i_omraden"] == 1)
    a._ch.ws.close()
    assert _until(lambda: _health(addr)["omraden"] == 0)
    stack.close()
