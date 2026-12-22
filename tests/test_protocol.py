"""Snittet mellan spelet och gränssnittet (`sim/protocol.py`), tråden (`sim/wire.py`) och fjärrspelet
(`sim/remote.py`): allt gränssnittet läser går genom JSON och tillbaka oförändrat, och inget ur sanningen
följer med."""
import asyncio
import random
import re
from pathlib import Path

import pytest

from sim import wire
from sim.events import ReportDelivered
from sim.game import Game
from sim.protocol import NAMES, GameView
from sim.remote import GameHost, RemoteGame, local_remote_game
from sim.scenario import build_scenario

UI = Path(__file__).resolve().parents[1] / "ui"
ORDERS = {30: "kurs 090", 90: "fart 8", 150: "djup 60", 400: "kurs 200", 500: "tid 10", 700: "tid 1"}


def _game(key, seed):
    return Game(build_scenario(key, random.Random(seed)), seed=seed)


def test_ui_reads_only_the_protocol():
    """`ui/` når spelet bara genom `GameView`: inte världen, kunskapen, stationerna eller bussens inre."""
    used = {}
    for path in UI.glob("*.py"):
        for name in re.findall(r"\bgame\.([a-zA-Z_]\w*)", path.read_text()):
            used.setdefault(name, path.name)
    extra = {n: f for n, f in used.items() if n not in NAMES and n != "Game"}
    assert not extra, f"gränssnittet läser utanför protokollet: {extra}"


def test_game_and_remote_game_are_game_views():
    g = _game("kuba", 1)
    assert isinstance(g, GameView)
    assert isinstance(RemoteGame.local(g), GameView)


@pytest.mark.parametrize("key", ["kuba", "arktis", "ovning"])
def test_views_and_events_survive_the_wire(key):
    g = _game(key, 4)
    seen = []
    g.bus.subscribe(ReportDelivered, seen.append)
    for t in range(400):
        if t in ORDERS:
            g.command(ORDERS[t])
        g.tick()
        if t % 100 == 99:
            for name in ("status", "chart", "profile", "sonar", "systems", "overview", "rooms", "heard_contacts"):
                v = getattr(g, name)()
                assert wire.loads(wire.dumps(v)) == v, name
            for v in (g.bridge_picture, g.periscope_picture):
                assert wire.loads(wire.dumps(v)) == v
    assert seen and all(wire.loads(wire.dumps(e)) == e for e in seen)


def test_wire_reads_back_only_the_game_s_own_classes():
    with pytest.raises(TypeError):
        wire.loads('{"__c": "os:system", "f": {}}')
    with pytest.raises(TypeError):
        wire.loads('{"__c": "subprocess:Popen", "f": {}}')


def test_remote_game_plays_exactly_as_the_local_one():
    """Samma frö och samma order: samma rapporter, samma ögonblicksbilder, samma slut."""
    local, far = _game("kuba", 7), RemoteGame.local(_game("kuba", 7))
    a, b = [], []
    local.bus.subscribe(ReportDelivered, lambda e: a.append(e.report.text))
    far.bus.subscribe(ReportDelivered, lambda e: b.append(e.report.text))
    for t in range(900):
        for g in (local, far):
            if t in ORDERS:
                g.command(ORDERS[t])
            if g.status().suggestion and t % 7 == 0:
                g.command("ja")
            g.tick()
        assert far.status() == local.status()
        assert far.now == local.now and far.time_scale == local.time_scale and far.over == local.over
    assert a == b and len(a) > 5
    assert far.overview() == local.overview() and far.chart() == local.chart()
    assert far.clock_str() == local.clock_str() and far.secret_order == local.secret_order


def test_nothing_from_the_truth_goes_over_the_wire():
    """Sanningens id:n (`DD1`, `T1` …) finns aldrig i det som skickas, inte heller i händelserna."""
    g = _game("konvoj", 2)
    sent = []
    host = GameHost(g)

    def transport(req):
        reply = host.handle(req)
        sent.append(reply)
        return reply

    far = RemoteGame(transport)
    far.command("fart 4")
    for t in range(1200):
        if far.status().suggestion and t % 5 == 0:
            far.command("ja")
        far.tick()
        if t % 60 == 0:
            for name in ("chart", "profile", "sonar", "systems", "overview", "rooms", "heard_contacts"):
                getattr(far, name)()
            far.bridge_picture
    ids = {v.id for v in g.world.contacts} | {getattr(a, "id", None) for a in g.world.ais} - {None}
    assert ids
    text = "\n".join(sent)
    leaked = {i for i in ids if re.search(rf'(?<![\w-]){re.escape(i)}(?![\w-])', text)}
    assert not leaked, f"sanningens id:n i tråden: {leaked}"


@pytest.mark.slow
def test_the_interface_runs_against_a_remote_game(tmp_path):
    """Gränssnittet (`SubApp`) spelar mot ett `RemoteGame`: befälet, en order, kvittensen, vyerna."""
    from ui.app import SubApp
    from ui.chart import ChartScreen
    reports = []

    async def run():
        app = SubApp(seed=1, log_dir=tmp_path, scenario="kuba", game_factory=local_remote_game)
        assert isinstance(app.game, RemoteGame)
        app.game.bus.subscribe(ReportDelivered, lambda e: reports.append(e.report.text))
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.press("enter", "enter")      # fjärrskrivaren, befälet
            assert app.running
            await pilot.press(*"kurs 090", "enter")
            for _ in range(30):
                app.game.tick()
            for _ in range(5):                       # centralen, sjökortet, sonar, ubåten, utsikten
                await pilot.press("tab")
                await pilot.pause(0.05)
            await pilot.press(*"sjökort", "enter")
            assert isinstance(app.screen, ChartScreen)
            await pilot.press("escape")

    asyncio.run(run())
    assert "Jest, kurs 090." in reports
