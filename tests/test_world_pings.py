"""P1: en samlad pingrapport när en båt går in i världen. Sonar lyssnar en stund efter inträdet och säger de avlägsna pingarna
en gång; sedan bara en ny riktning, en som blivit starkare eller kommit nära. Flera avlägsna pingare blir ingen ökad takt.
Nära pingar larmar som förut, och scenarierna är oförändrade."""
import math
import random

import pytest

from server.omrade import build_area
from sim.enemy import DestroyerAI
from sim.events import ReportDelivered
from sim.game import Game
from sim.net import Room
from sim.scenario import build_scenario
from sim.sea import Sea
from sim.sonar import TransientHeard
from sim.stations.sonar_room import BOARD_LISTEN_S, ENTRY_LISTEN_S, FAR_STRONGER_DB, PING_NEAR_RL, SonarRoom

FAR = PING_NEAR_RL - 20         # ~30 nm
SEEDS = range(1, 25)


def _room(key, seed, silent=True):
    scs = build_area(key, random.Random(seed))
    sea = Sea(scs[0].world)
    room = Room(key, seed, games=[Game(sc, seed=seed, sea=sea) for sc in scs])
    for n in range(len(room.games)):
        sea.rest(n)
    g = room.games[0]
    reports = []
    g.bus.subscribe(ReportDelivered, lambda e: reports.append((g.now, e.report)))
    room.seats[0].connect()             # en ledig båt går in: `Boarded`
    if silent:
        _silence(g.world)
    return room, g, g.station(SonarRoom), reports


def _silence(world):
    for ai in world.ais:                # områdets egna pingare tiger under provet
        if hasattr(ai, "next_ping"):
            ai.next_ping = 10**9


def _run_to(room, g, t):
    while g.now < t:
        room.advance(1.0)


def _ping(room, g, sonar, t, bearing, rl=FAR):
    _run_to(room, g, t)
    sonar._on_sound(TransientHeard("ping", bearing, 20.0, None, rl=rl))


def _pings(reports):
    return [(t, r) for t, r in reports if r.type.startswith("sonar.ping")]


def test_the_far_pings_after_boarding_are_one_report_after_the_briefing():
    room, g, sonar, reports = _room("karibien", 1)
    for t, b in ((5, 45.0), (9, 200.0), (14, 47.0), (23, 44.0), (27, 202.0), (36, 46.0)):
        _ping(room, g, sonar, t, b)
    _run_to(room, g, BOARD_LISTEN_S + 10)
    pings = _pings(reports)
    assert [r.type for _, r in pings] == ["sonar.ping.summary"]
    t, r = pings[0]
    assert t >= BOARD_LISTEN_S and not r.alarm
    got = sorted(r.data["bearings"])
    assert len(got) == 2 and abs(got[0] - 45) <= 3 and abs(got[1] - 201) <= 3
    assert "045" in r.text or "046" in r.text or "044" in r.text
    assert "200" in r.text or "202" in r.text
    assert "långt bort" in r.text and "S-" not in r.text and "eskort" not in r.text
    brief = [t for t, r in reports if r.type == "brief.patrol"]
    assert brief and brief[0] < t                     # efter starpoms genomgång, inte mitt i den


def test_afterwards_only_a_new_direction_a_stronger_or_a_near_pinger_is_reported():
    room, g, sonar, reports = _room("karibien", 2)
    for t in (5, 14, 23):
        _ping(room, g, sonar, t, 45.0)
    _run_to(room, g, BOARD_LISTEN_S + 5)
    reports.clear()
    for t in range(100, 400, 20):                     # samma eskort, i jämn takt: inget
        _ping(room, g, sonar, t, 45.0 + (t % 3))
    _run_to(room, g, 420)
    assert not _pings(reports)
    _ping(room, g, sonar, 430, 130.0)                 # en ny riktning
    _ping(room, g, sonar, 460, 131.0)
    _ping(room, g, sonar, 490, 46.0, FAR + FAR_STRONGER_DB + 1)     # starkare
    _ping(room, g, sonar, 520, 46.0, FAR + FAR_STRONGER_DB + 1)
    _run_to(room, g, 540)
    got = [(r.type, round(r.data["bearing"])) for _, r in _pings(reports)]
    assert got == [("sonar.ping.first", 130), ("sonar.ping.stronger", 46)]
    assert not any(r.alarm for _, r in _pings(reports))
    reports.clear()
    _ping(room, g, sonar, 550, 46.0, PING_NEAR_RL + 8)              # nära: larm
    _run_to(room, g, 570)
    near = _pings(reports)
    assert near and near[0][1].alarm and near[0][1].type == "sonar.ping.stronger" and near[0][1].data["near"]


@pytest.mark.parametrize("seed", range(6))
def test_a_pinger_with_noisy_bearings_comes_closer_once(seed):
    """Lyssnandet sparar varje hörd bäring i riktningen: när pingaren blir starkare är det hela riktningen som blivit det."""
    room, g, sonar, reports = _room("karibien", 2)
    rng = random.Random(seed)
    for t in range(5, 45, 4):
        _ping(room, g, sonar, t, 45.0 + rng.gauss(0, 5))
    _run_to(room, g, BOARD_LISTEN_S + 5)
    reports.clear()
    for t in range(100, 600, 20):
        _ping(room, g, sonar, t, 45.0 + rng.gauss(0, 5), FAR + FAR_STRONGER_DB + 1)
    _run_to(room, g, 620)
    assert [r.type for _, r in _pings(reports)] == ["sonar.ping.stronger"]


def test_a_ping_in_the_second_the_listening_ends_is_only_in_the_summary():
    """Världens tick går före stationernas `update`: en ping i sista sekunden hörs innan sammanfattningen sägs. Den hör
    till sammanfattningen och sägs inte en gång till för sig."""
    room, g, sonar, reports = _room("karibien", 1)
    _ping(room, g, sonar, 10, 45.0)
    _run_to(room, g, 30)
    end = sonar._entry_until
    _run_to(room, g, end - 1)
    orig = sonar.update

    def update():
        if g.now == end:            # som ett ljud hört i världens tick, före update
            sonar._on_sound(TransientHeard("ping", 46.0, 20.0, None, rl=FAR))
        orig()
    sonar.update = update
    _run_to(room, g, end + 20)
    assert [r.type for _, r in _pings(reports)] == ["sonar.ping.summary"]


def test_a_weak_ping_from_the_destroyer_hunting_us_is_no_new_far_searcher():
    """Jagaren som har oss blir svag när vi gått under skiktet: ingen "någon söker långt bort" mitt i jakten."""
    room, g, sonar, reports = _room("karibien", 2)
    _run_to(room, g, BOARD_LISTEN_S + 5)
    reports.clear()
    for t in (100, 110, 120, 130):
        _ping(room, g, sonar, t, 300.0, PING_NEAR_RL + 8)
    assert [r.type for _, r in _pings(reports)] == ["sonar.ping.first", "sonar.ping.fast"]
    reports.clear()
    for t in (140, 150):
        _ping(room, g, sonar, t, 302.0, PING_NEAR_RL - 12)
    _run_to(room, g, 170)
    assert not _pings(reports)


def test_a_pinger_on_the_edge_of_near_alarms_once():
    room, g, sonar, reports = _room("karibien", 7)
    _ping(room, g, sonar, 5, 300.0)
    _run_to(room, g, BOARD_LISTEN_S + 5)
    reports.clear()
    for k, t in enumerate(range(BOARD_LISTEN_S + 20, 430, 25)):       # nära, avlägsen, nära … i glesa pingar (ingen jakt)
        _ping(room, g, sonar, t, 300.0, PING_NEAR_RL + 1 if k % 2 == 0 else PING_NEAR_RL - 1)
    _run_to(room, g, 450)
    alarms = [r for _, r in _pings(reports) if r.alarm]
    assert len(alarms) == 1 and alarms[0].type == "sonar.ping.stronger"


def test_several_far_pingers_in_one_bearing_are_no_faster_rate():
    room, g, sonar, reports = _room("karibien", 3)
    for t in range(5, 200, 7):                        # två eskorter i samma bäring, var 14:e s var
        _ping(room, g, sonar, t, 80.0 + (t % 2))
    _run_to(room, g, 220)
    assert [r.type for _, r in _pings(reports)] == ["sonar.ping.summary"]
    assert not any(r.type in ("off.battle_stations", "off.suggest.shake") for _, r in reports)


def test_a_near_pinger_alarms_at_once_also_while_sonar_listens():
    room, g, sonar, reports = _room("karibien", 4)
    _ping(room, g, sonar, 6, 300.0, PING_NEAR_RL + 8)
    _run_to(room, g, 12)
    first = [(t, r) for t, r in _pings(reports) if r.type == "sonar.ping.first"]
    assert first and first[0][1].alarm and first[0][0] <= 6 + 1 + 6 + 2      # sonars fördröjning (`report_delay`)
    assert not any(r.type == "sonar.ping.stronger" for _, r in _pings(reports))


def test_the_captain_back_from_rest_gets_the_summary_again():
    room, g, sonar, reports = _room("karibien", 5)
    _ping(room, g, sonar, 5, 45.0)
    _run_to(room, g, BOARD_LISTEN_S + 5)
    assert [r.type for _, r in _pings(reports)] == ["sonar.ping.summary"]
    reports.clear()
    g.sea.rest(0)
    g.sea.wake(0)                                     # kaptenen tillbaka (`Seat.connect` utan `fresh`)
    start = g.now
    _ping(room, g, sonar, start + 4, 47.0)
    _ping(room, g, sonar, start + 30, 47.0)
    _run_to(room, g, start + ENTRY_LISTEN_S + 5)
    assert [r.type for _, r in _pings(reports)] == ["sonar.ping.summary"]


def test_without_pings_nothing_is_said():
    room, g, sonar, reports = _room("karibien", 6)
    _run_to(room, g, BOARD_LISTEN_S + 20)
    assert not _pings(reports)


def test_the_missions_still_report_each_far_pinger():
    g = Game(build_scenario("kuba", random.Random(1)), seed=1)
    _silence(g.world)
    reports = []
    g.bus.subscribe(ReportDelivered, lambda e: reports.append(e.report))
    for t, b in ((100, 45.0), (104, 200.0)):
        g.world.time = t
        g.station(SonarRoom)._on_sound(TransientHeard("ping", b, 20.0, None, rl=FAR))
    for _ in range(ENTRY_LISTEN_S + 10):
        g.tick()
    types = [r.type for r in reports if r.type.startswith("sonar.ping")]
    assert types == ["sonar.ping.first", "sonar.ping.first"]


# --- över många hav ------------------------------------------------------------------------------------------------
def _nearest(g):
    b = g.boat.state
    return min((math.hypot(v.state.x - b.x, v.state.y - b.y) for v in g.world.enemy_ships), default=1e9)


@pytest.mark.slow
@pytest.mark.parametrize("key", ["karibien", "norska"])
def test_at_most_one_ping_report_in_the_first_two_minutes_when_nobody_is_near(key):
    checked = 0
    for seed in SEEDS:
        room, g, sonar, reports = _room(key, seed, silent=False)
        near = 1e9
        for _ in range(120):
            room.advance(1.0)
            near = min(near, _nearest(g))
        if near < 10:
            continue
        checked += 1
        n = len([1 for t, _ in _pings(reports) if t <= 120])
        assert n <= 1, (key, seed, [(t, r.type) for t, r in _pings(reports)])
    assert checked >= 15


def _alarm_time(key, seed, world, monkeypatch):
    """När sonar larmar (säger det, före sin fördröjning) när en jagare 4 nm bort börjar pinga strax efter inträdet."""
    with monkeypatch.context() as m:
        if not world:
            m.setattr(SonarRoom, "_in_world", lambda self: False)
        said = []
        say = SonarRoom.say

        def note(self, type, data=None, **kw):
            if kw.get("alarm") and type.startswith("sonar.ping"):
                said.append(self.now)
            say(self, type, data, **kw)
        m.setattr(SonarRoom, "say", note)
        room, g, sonar, reports = _room(key, seed, silent=False)
        pingers = set()
        for _ in range(40):                       # en jagare som pingar (en eskort): den flyttas till 4 nm
            room.advance(1.0)
            pingers |= {tr.source_id for tr in g.world.transients if tr.kind == "ping"}
        ai = next((a for a in g.world.ais if isinstance(a, DestroyerAI) and a.vessel.id in pingers), None)
        if ai is None:
            return None
        said.clear()
        b, s = g.boat.state, ai.vessel.state
        b.depth = b.ordered_depth = 30.0          # över skiktet: pingarna från 4 nm är starka
        s.x, s.y = b.x + 4.0 * math.sin(math.radians(seed * 17)), b.y + 4.0 * math.cos(math.radians(seed * 17))
        ai.next_ping, start = g.now + 3, g.now
        for _ in range(180):
            room.advance(1.0)
            if said:
                return said[0] - start
        return -1


@pytest.mark.slow
@pytest.mark.parametrize("key", ["karibien", "norska"])
def test_a_destroyer_within_five_miles_alarms_as_soon_as_before(key, monkeypatch):
    compared = 0
    for seed in SEEDS:
        before = _alarm_time(key, seed, False, monkeypatch)
        if before is None:
            continue
        after = _alarm_time(key, seed, True, monkeypatch)
        if before < 0:
            continue                              # larmade inte förut heller (under skiktet, i döda sektorn …)
        assert 0 <= after <= before, (key, seed, before, after)
        assert after <= 60, (key, seed, after)
        compared += 1
    assert compared >= 12
