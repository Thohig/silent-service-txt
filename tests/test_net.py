"""Servern för ett rum (`sim/net.py`, `server.py`) och klienten (`main.py --anslut`): två båtar över TCP på
samma dator, låstakten genom nätet, fullt rum, och att en båt kan tas igen efter tappad anslutning."""
import asyncio
import threading
import time

import pytest

from sim.events import ReportDelivered
from sim.net import connect, serve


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


def test_two_boats_play_over_the_network(server):
    a, b = connect(server), connect(server)
    assert a.hello["boat"] == 0 and b.hello["boat"] == 1 and a.hello["room"] == "duell-ovning"
    assert (a.hello["name"], b.hello["name"]) == ("K-114", "K-119")
    assert "UBÅT K-114" in a.secret_order and "UBÅT K-119" in b.secret_order
    got = []
    a.bus.subscribe(ReportDelivered, lambda e: got.append(e.report.text))
    a.command("kurs 090")
    for _ in range(3):
        a.tick()
    assert a.now == 0                          # B har inte bett om någon sekund
    for _ in range(20):
        b.tick()
        a.tick()
    assert a.now == b.now >= 20
    assert "Jest, kurs 090." in got
    assert a.status().ordered_course == 90 and b.status().ordered_course != 90


def test_the_room_is_full_with_two_and_a_lost_boat_can_be_taken_again(server):
    a, b = connect(server), connect(server)
    with pytest.raises(ConnectionError):
        connect(server)
    a._send.close()                            # A tappar anslutningen
    c = None
    for _ in range(50):                        # servern märker det
        try:
            c = connect(server)
            break
        except ConnectionError:
            time.sleep(0.05)
    assert c.hello["boat"] == 0 and "K-114" in c.secret_order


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
            assert app.running and app.scenario_key == "duell-ovning"
            await pilot.press(*"kurs 090", "enter")
            for _ in range(15):
                other.tick()
                app.game.tick()
            await pilot.press("tab")
            await pilot.pause(0.1)

    asyncio.run(run())
    assert "Jest, kurs 090." in reports
