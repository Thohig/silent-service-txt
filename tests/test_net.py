"""Rummet äger klockan (`sim/net.py`) och klienten frågar aldrig (`remote.PushGame`): klockan i den lägsta
takten, havet går så snart en kapten kommit (starpom för den lediga båten), sändningarna (alla vyer när versionen ändrats, sjökortets
delar en gång), och samma sak över TCP med två klienter, fullt rum och en båt som tas igen."""
import asyncio
import dataclasses
import json
import random
import threading
import time

import pytest

from sim import wire
from sim.events import ReportDelivered
from sim.game import Game
from sim.net import Room, connect, serve
from sim.protocol import GameView
from sim.remote import (ChartItems, ChartTable, GameHost, ProfileItems, ProfileTable, PushGame, SonarItems,
                        SonarTable)
from sim.sonar_view import BearingTrace, HeardMark, SolutionTrace, SonarView
from sim.reports import Quality
from sim.scenario import build_scenario


# ---------------------------------------------------------------------- rummet utan nät
def _manned(seed=1):
    room = Room("duell-ovning", seed)
    seats = [room.take(), room.take()]
    return room, seats


def test_the_first_captain_plays_at_once_and_starpom_has_the_free_boat():
    room = Room("duell-ovning", 1)
    assert room.advance(5.0) == 0                    # ingen kapten: havet står
    a = room.take()
    assert room.advance(1.0) == 1 and room.games[0].now == room.games[1].now == 1
    b = room.seats[1]
    assert a.who == "kapten" and b.who == "starpom" and room.games[1].status().command == "starpom"
    assert room.take() is b and b.who == "kapten"    # den andra kaptenen tar befälet från starpom
    assert room.games[1].status().command == "captain"
    assert room.take() is None                       # två båtar, två platser
    room.release(b)
    assert room.advance(1.0) == 0                    # en kapten nyss borta: havet väntar in den
    assert a.connected and not b.connected


def test_the_sea_stands_when_no_captain_is_connected():
    room, (a, b) = _manned()
    room.release(a, now=0.0)
    room.release(b, now=0.0)
    room.tend(now=1e6)                               # starpom har båda båtarna
    assert a.who == b.who == "starpom" and room.advance(1.0) == 0


def test_a_captain_alone_sets_the_time_scale():
    room = Room("duell-ovning", 1)
    a = room.take()
    room.advance(1.0)
    room.games[0].command("tid 10")
    assert room.scale() == 10 and room.advance(1.0) == 10     # starpoms båt håller inte tillbaka tiden


def test_the_room_runs_at_the_lowest_time_scale_any_captain_chose():
    room, _ = _manned()
    a, b = room.games
    a.command("tid 10")
    assert room.scale() == 1 and room.advance(1.0) == 1
    b.command("tid 5")
    assert room.scale() == 5 and room.advance(1.0) == 5
    b.command("tid 10")
    assert room.advance(1.0) == 10 and a.now == b.now == 16


def test_the_first_push_has_every_view_and_nothing_is_sent_twice():
    room, (a, _) = _manned()
    msg = wire.loads(a.push())["push"]
    assert set(msg["views"]) == {"status", "chart", "profile", "sonar", "systems", "overview", "rooms", "pictures", "heard"}
    assert a.push() is None                          # inget hänt
    room.advance(1.0)
    again = wire.loads(a.push())["push"]
    assert again["s"]["now"] == 1 and again["views"]
    assert len(again["views"]["chart"]["new"]) <= len(msg["views"]["chart"]["new"])


def test_orders_are_the_only_thing_a_client_may_send():
    room, (a, _) = _manned()
    a.handle('{"op": "command", "a": ["kurs 090"]}')
    assert room.games[0].status().ordered_course == 90
    for bad in ('{"op": "tick"}', '{"op": "warm_up"}', '{"op": "command", "a": ["' + "x" * 300 + '"]}',
                "[]", "5", '"x"', "null"):
        with pytest.raises(ValueError):
            a.handle(bad)


def test_chart_parts_go_once_and_the_chart_comes_back_the_same():
    g = Game(build_scenario("clyde", random.Random(1)), seed=1, warm_up=False)
    host, items, table = GameHost(g), ChartItems(), ChartTable()
    for _ in range(30):
        g.tick()
    first_raw = wire.dumps(items.pack(g.chart()))
    assert table.unpack(wire.loads(first_raw)) == g.chart()
    for _ in range(10):
        g.tick()
    second_raw = wire.dumps(items.pack(g.chart()))
    assert table.unpack(wire.loads(second_raw)) == g.chart()
    assert len(second_raw) < len(first_raw) / 20    # lodningarna och de gamla spåren är kvar hos klienten
    assert host.views()["chart"] == g.chart()


def test_a_full_table_starts_over():
    """`reset` räknar numren (gallringen håller tabellen liten): vid `LIMIT` tömmer båda och numren börjar om."""
    g = Game(build_scenario("kuba-kort", random.Random(1)), seed=1, warm_up=False)
    for _ in range(5):
        g.tick()
    items, table = ChartItems(), ChartTable()
    items.LIMIT = len(g.chart().items) + 1
    table.unpack(items.pack(g.chart()))
    for _ in range(60):
        g.tick()
    packed = items.pack(g.chart())
    assert packed["reset"] and table.unpack(packed) == g.chart()
    assert items.next == len(g.chart().items)


def test_the_chart_table_forgets_what_left_the_view():
    """Kuba-kort i 12 min med kursbyten och en fix: varje sändning blir samma sjökort, och tabellerna (delarna och
    blocken) håller sig nära vyn; bestickets sista bit, ny varje sekund, går som ett block och ett huvud (block om
    4 punkter här: besticket får en punkt i minuten)."""
    g = Game(build_scenario("kuba-kort", random.Random(1)), seed=1, warm_up=False)
    items, table = ChartItems(), ChartTable()
    items.BLOCK = 4
    pruned, tracks = 0, 0
    for s in range(720):
        if s in (60, 300, 540):
            g.command(f"kurs {(s * 3) % 360:03d}")
        if s == 400:
            g.command("fix")
        g.tick()
        chart = g.chart()
        packed = items.pack(chart)
        assert table.unpack(wire.loads(wire.dumps(packed))) == chart, s
        pruned += packed["pruned"]
        n = len(set(chart.items))
        live = {j for b in items.track_blocks.values() for j in b}
        assert len(items.ids) <= 2 * n + ChartItems.PRUNE_SLACK and len(items.blocks) == len(live)
        assert len(table.items) <= 2 * n + ChartItems.PRUNE_SLACK
        assert table.items.keys() == set(items.ids.values()) or not packed["pruned"]
        if s > 10:
            heads = [e for e in packed["new"] if len(e) == 3]
            tracks += len(heads)
            assert len(packed["blocks"]) <= len(heads) + 1    # bara de sista blocken
    assert pruned > 0 and tracks > 0


@pytest.mark.slow
def test_the_chart_table_of_a_long_world_patrol_stays_the_size_of_the_view():
    """Världspatrullen i 2 h i tid 1 (en sändning per spelsekund), kaptenen säger ja och byter kurs var 30:e minut:
    tabellerna hos servern och klienten blir aldrig mer än dubbelt så stora som vyn (förut ~31 000 delar efter 2 h),
    och bestickets block gör sändningen liten."""
    g = Game(build_scenario("karibien", random.Random(1)), seed=1, warm_up=False)
    items, table = ChartItems(), ChartTable()
    due, sizes = [], []
    g.bus.subscribe(ReportDelivered, lambda e: due.append(g.now + 20) if e.report.kind == "suggest" else None)
    for _ in range(2 * 3600):
        g.tick()
        if due and g.now >= due[0]:
            due.pop(0)
            if g.active_suggestion():
                g.command("ja")
        if g.now % 1800 == 900:
            g.command(f"kurs {(90 * (g.now // 1800)) % 360:03d}")
        chart = g.chart()
        raw = wire.dumps(items.pack(chart))
        view = table.unpack(wire.loads(raw))
        if g.now % 60 == 0:
            assert view == chart, g.now
        limit = 2 * len(chart.items) + ChartItems.PRUNE_SLACK
        assert len(items.ids) <= limit and len(table.items) <= limit
        assert len(items.blocks) == len(table.blocks) <= len(items.track_blocks) + limit // ChartItems.BLOCK
        if g.now > 600:
            sizes.append(len(raw))
    assert sorted(sizes)[len(sizes) // 2] < 4_000, sorted(sizes)[len(sizes) // 2]


def test_a_part_that_comes_back_is_sent_again():
    from sim.chart import Mark
    a, b, c = (Mark(float(k), 1.0, "◆", "contact", f"S-{k}") for k in (1, 2, 3))
    chart = Game(build_scenario("kuba-kort", random.Random(1)), seed=1, warm_up=False).chart()
    items, table = ChartItems(), ChartTable()
    items.PRUNE_SLACK = 0                       # glömmer när tabellen är mer än dubbelt så stor som vyn
    for parts, sent, pruned in (([a, b, c], [a, b, c], False), ([a], [], True), ([a, b, c], [b, c], False)):
        view = dataclasses.replace(chart, items=parts)
        packed = items.pack(view)
        assert [item for _, item in packed["new"]] == sent and packed["pruned"] == pruned
        assert table.unpack(wire.loads(wire.dumps(packed))) == view
        assert len(table.items) == len(items.ids)


def test_a_long_track_goes_in_blocks_and_only_its_last_block_again():
    from sim.chart import Track
    pts = tuple((float(i), float(i % 7)) for i in range(100))
    chart = Game(build_scenario("kuba-kort", random.Random(1)), seed=1, warm_up=False).chart()
    items, table = ChartItems(), ChartTable()
    first = dataclasses.replace(chart, items=[Track(pts, "track")])
    packed = items.pack(first)
    assert len(packed["blocks"]) == 4 and table.unpack(wire.loads(wire.dumps(packed))) == first
    longer = dataclasses.replace(chart, items=[Track(pts + ((100.0, 2.0),), "track")])
    packed = items.pack(longer)
    assert len(packed["new"]) == 1 and len(packed["new"][0]) == 3 and packed["new"][0][1].points == ()
    assert [len(p) for _, p in packed["blocks"]] == [5]      # 96 punkter i tre fulla block står kvar
    assert table.unpack(wire.loads(wire.dumps(packed))) == longer


def _sonar(t, traces, marks=(), solution=None):
    items = [BearingTrace(d, pts) for d, pts in traces] + list(marks)
    if solution:
        items.append(SolutionTrace("S-1", solution, Quality.GOD))
    return SonarView(clock="", now=t, start_clock=0, course=0.0, items=items)


def test_sonar_goes_as_additions_and_comes_back_the_same():
    items, table = SonarItems(), SonarTable()
    pts = tuple((t, 90.0 + t / 10, 12.0) for t in range(100))
    views = [
        _sonar(100, [("S-1", pts)], [HeardMark(5, "ping", 80.0, "*", "red")], solution=((90, 99.0), (100, 100.0))),
        _sonar(101, [("S-1", pts + ((100, 100.0, 11.0),))], [HeardMark(5, "ping", 80.0, "*", "red")],
               solution=((91, 99.5), (101, 100.5))),                           # lösningen räknad om
        _sonar(102, [("S-1", pts[3:] + ((100, 100.0, 11.0), (101, 100.1, 10.0))), ("S-2", ((101, 200.0, 5.0),))],
               [HeardMark(5, "ping", 80.0, "*", "red"), HeardMark(101, "plask", 10.0, "o", "")]),   # början föll bort
        _sonar(103, [("S-2", ((101, 200.0, 5.0), (102, 201.0, 5.0)))]),          # S-1 tappad
        _sonar(104, [("S-2", ((7, 1.0, 1.0),))]),                              # helt nya punkter
    ]
    sizes = []
    for v in views:
        raw = wire.dumps(items.pack(v))
        sizes.append(len(raw))
        assert table.unpack(wire.loads(raw)) == v
    assert sizes[1] < sizes[0] / 3                  # bara den nya punkten, lösningen och inga transienter


def test_the_point_for_now_is_cut_not_the_whole_series_sent_again():
    """Kurslinjen och plottets lösning slutar med en punkt för just nu som byts varje sekund: bara den kapas."""
    items, table = SonarItems(), SonarTable()
    pts = tuple((t, 90.0 + t / 10, 12.0) for t in range(0, 600, 10))
    a = _sonar(600, [], solution=pts + ((600, 150.0),))
    b = _sonar(601, [], solution=pts + ((601, 150.1),))
    c = _sonar(611, [], solution=pts[1:] + ((610, 151.0), (611, 151.1)))
    first = wire.dumps(items.pack(a))
    assert table.unpack(wire.loads(first)) == a
    for v in (b, c):
        packed = items.pack(v)
        [entry] = packed["items"]
        assert entry[2] == 1 and len(entry[3]) <= 2           # kapa en, några nya
        raw = wire.dumps(packed)
        assert len(raw) < len(first) / 5
        assert table.unpack(wire.loads(raw)) == v


def test_the_sonar_of_a_game_comes_back_the_same_every_second():
    g = Game(build_scenario("kuba-kort", random.Random(2)), seed=2, warm_up=False)
    items, table = SonarItems(), SonarTable()
    for _ in range(240):
        g.tick()
        assert table.unpack(wire.loads(wire.dumps(items.pack(g.sonar())))) == g.sonar()


@pytest.mark.slow
def test_a_convoy_sonar_after_half_an_hour_is_small_to_send():
    g = Game(build_scenario("konvoj-kort", random.Random(3)), seed=3)
    for _ in range(1800):
        g.tick()
    items, table = SonarItems(), SonarTable()
    first = wire.dumps(items.pack(g.sonar()))
    assert table.unpack(wire.loads(first)) == g.sonar() and len(first) > 100_000
    for _ in range(4):
        g.tick()
        raw = wire.dumps(items.pack(g.sonar()))
        assert table.unpack(wire.loads(raw)) == g.sonar()
        assert len(raw) < len(first) / 30, len(raw)   # hel ~268 kB, tillägg 1–6 kB: lösningar som räknats om
        # (förut ~15 kB: punkten för just nu i kurslinjen skickade om hela serien varje gång)



class _OldSonarTable(SonarTable):
    """En klient från före gallringen: läser inte `pruned` och behåller allt."""

    def unpack(self, packed: dict):
        return super().unpack({k: v for k, v in packed.items() if k != "pruned"})


def test_parts_that_leave_the_view_are_forgotten_on_both_sides():
    """Ljud som kommer och går (pingarna i tre timmar): tabellerna blir inte större än vyn, numren återanvänds
    aldrig, och en klient som inte gallrar packar ändå upp rätt."""
    items, table, old = SonarItems(), SonarTable(), _OldSonarTable()
    pts = tuple((t, 90.0, 12.0) for t in range(5))
    numbers, pruned, total = set(), 0, 0
    for now in range(0, 6000, 7):
        marks = [HeardMark(t, "ping", float(t % 360), "*", "red") for t in range(max(0, now - 700), now, 3)]
        v = _sonar(now, [("S-1", pts)], marks)
        packed = items.pack(v)
        if packed["reset"]:                     # numren börjar om vid LIMIT
            numbers = set()
        for i, _ in packed["new"]:
            assert i not in numbers
            numbers.add(i)
        total += len(packed["new"])
        pruned += packed["pruned"]
        raw = wire.dumps(packed)
        assert table.unpack(wire.loads(raw)) == v
        assert old.unpack(wire.loads(raw)) == v
        assert len(items.ids) <= 2 * len(marks) + SonarItems.PRUNE_SLACK
        assert len(table.items) <= 2 * len(marks) + SonarItems.PRUNE_SLACK
    assert pruned > 0 and total > 1500 and len(old.items) == len(numbers)


def test_a_client_that_does_not_prune_is_emptied_when_the_numbers_reach_the_limit():
    """Gallringen håller serverns tabell liten, så `reset` räknar numren: en klient som inte läser `pruned` får
    sin rensning ändå och växer inte utan gräns."""
    items, old = SonarItems(), _OldSonarTable()
    items.LIMIT = 400
    pts = tuple((t, 90.0, 12.0) for t in range(5))
    resets = 0
    for now in range(0, 6000, 7):
        marks = [HeardMark(t, "ping", float(t % 360), "*", "red") for t in range(max(0, now - 700), now, 3)]
        v = _sonar(now, [("S-1", pts)], marks)
        packed = items.pack(v)
        resets += packed["reset"]
        assert old.unpack(wire.loads(wire.dumps(packed))) == v
        assert len(old.items) <= items.LIMIT and items.next <= items.LIMIT
    assert resets > 0


def test_the_profile_of_a_game_comes_back_the_same_every_second():
    g = Game(build_scenario("jagad-kort", random.Random(2)), seed=2, warm_up=False)
    items, table = ProfileItems(), ProfileTable()
    for _ in range(240):
        g.tick()
        assert table.unpack(wire.loads(wire.dumps(items.pack(g.profile())))) == g.profile()


@pytest.mark.slow
def test_the_profile_after_three_quarters_of_an_hour_is_small_to_send():
    """Djupprofilen växer med en punkt var 10:e s (vårt djup, sjökortets djup) i tre timmar: hel 14 kB efter 45 min i
    clyde-in och upp mot 50 kB efter tre timmar, fyra gånger i sekunden. Tilläggen är några hundra byte."""
    g = Game(build_scenario("clyde-in", random.Random(1)), seed=1)
    for _ in range(2700):
        g.tick()
    items, table = ProfileItems(), ProfileTable()
    first = wire.dumps(items.pack(g.profile()))
    assert table.unpack(wire.loads(first)) == g.profile() and len(first) > 8_000
    for _ in range(12):
        g.tick()
        raw = wire.dumps(items.pack(g.profile()))
        assert table.unpack(wire.loads(raw)) == g.profile()
        assert len(raw) < 1_000, len(raw)


class _Loop:
    """En kanal i samma process: det som skickas samlas, det som läggs i inkorgen tas emot."""

    def __init__(self):
        self.sent, self.inbox = [], []

    def send(self, text):
        self.sent.append(text)

    def receive(self):
        out, self.inbox = self.inbox, []
        return out


def test_the_push_game_is_a_game_view_and_never_asks():
    room, (a, _) = _manned()
    ch = _Loop()
    pg = PushGame(json.loads(a.hello())["hello"], ch)
    assert isinstance(pg, GameView) and not pg.ready
    ch.inbox.append(a.push())
    pg.poll()
    g = room.games[0]
    assert pg.ready and pg.status() == g.status() and pg.chart() == g.chart()
    assert pg.clock_str() == g.clock_str() and pg.overview() == g.overview() and pg.profile() == g.profile()
    pg.command("kurs 090")
    for _ in range(5):
        pg.tick()                                    # tick frågar ingenting
    assert len(ch.sent) == 1
    a.handle(ch.sent[0])
    room.advance(1.0)
    ch.inbox.append(a.push())
    pg.poll()
    assert pg.now == 1 and pg.status().ordered_course == 90


# ---------------------------------------------------------------------- över TCP
@pytest.fixture
def server():
    """Rummet duell-ovning på en ledig port i en egen tråd; adressen."""
    box = {}
    ready = threading.Event()

    def run():
        loop = asyncio.new_event_loop()
        box["loop"] = loop

        def up(port):
            box["port"] = port
            ready.set()
        try:
            loop.run_until_complete(serve("duell-ovning", 4, port=0, ready=up))
        except asyncio.CancelledError:
            pass

    th = threading.Thread(target=run, daemon=True)
    th.start()
    assert ready.wait(10)
    yield f"127.0.0.1:{box['port']}"
    loop = box["loop"]
    loop.call_soon_threadsafe(lambda: [t.cancel() for t in asyncio.all_tasks(loop)])
    th.join(5)


def _until(cond, games, timeout=10.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        for g in games:
            g.poll()
        if cond():
            return True
        time.sleep(0.02)
    return False


def test_two_boats_play_over_the_network_and_the_room_keeps_the_time(server):
    a = connect(server)
    time.sleep(0.3)
    a.poll()
    assert a.now == 0                                # ensam: havet väntar på den andra
    b = connect(server)
    assert (a.hello["name"], b.hello["name"]) == ("K-114", "K-119")
    assert "UBÅT K-114" in a.secret_order and "UBÅT K-119" in b.secret_order
    got = []
    a.bus.subscribe(ReportDelivered, lambda e: got.append(e.report.text))
    a.command("kurs 090")
    a.command("tid 10")
    b.command("tid 10")
    assert _until(lambda: "Jest, kurs 090." in got and a.now >= 20, [a, b])
    assert a.status().ordered_course == 90 and b.status().ordered_course != 90
    assert abs(a.now - b.now) <= 10 and a.room_scale == 10


def test_the_room_is_full_with_two_and_a_lost_boat_can_be_taken_again(server):
    a, b = connect(server), connect(server)
    with pytest.raises(ConnectionError):
        connect(server)
    a.command("kurs 045")
    assert _until(lambda: a.status().ordered_course == 45, [a, b])
    a._ch.close()                                    # A tappar anslutningen
    c = None
    for _ in range(50):                              # servern märker det
        try:
            c = connect(server)
            break
        except ConnectionError:
            time.sleep(0.05)
    assert c is not None and c.hello["boat"] == 0
    assert c.status().ordered_course == 45 and c.chart() is not None


@pytest.mark.slow
def test_the_interface_plays_a_boat_on_the_server(server, tmp_path):
    from ui.app import SubApp
    other = connect(server)
    me = connect(server)
    reports = []
    me.bus.subscribe(ReportDelivered, lambda e: reports.append(e.report.text))

    async def run():
        app = SubApp(remote=me, log_dir=tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.press("enter", "enter")
            assert app.running and app.scenario_key == "duell-ovning" and app.title == "K-119"
            await pilot.press(*"kurs 090", "enter")
            for _ in range(200):                # svaret kommer med en sändning; högst 10 s när datorn är belastad
                other.poll()
                await pilot.pause(0.05)
                if "Jest, kurs 090." in reports:
                    break
            await pilot.press("tab")
            await pilot.pause(0.1)

    asyncio.run(run())
    assert "Jest, kurs 090." in reports
