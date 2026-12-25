"""Ett hav vars process hänger (S4): de andra haven tar emot som vanligt, ingen får en andra båt, och processen byts mot en ny."""
import asyncio
import contextlib
import json
import os
import signal
import time

import pytest
from websockets.exceptions import ConnectionClosed
from websockets.sync.client import connect as ws_connect

from server import omrade
from server.app import HasBoat, Server
from server.omrade import ALIVE_S, NO_ANSWER, AreaProcess, Areas, NoAnswer, SeaHangs, area_path
from server.spelare import new_key, owner
from test_omraden import ORIGIN, _until, lobby  # noqa: F401
from test_intradet import _many  # noqa: F401


class Proc:
    """En process som aldrig svarar."""
    returncode = None
    stdin = None
    killed = 0

    def kill(self):
        self.killed += 1


async def _deliver(c, kind, text):
    pass


def _open(areas: Areas, key: str, silent: bool = True, loaded: bool = True) -> AreaProcess:
    p = areas.open[key] = AreaProcess(key, area_path(areas.root, key), 1, _deliver)
    p.proc = Proc()
    if loaded:
        p.loaded.set()
    if silent:
        p.heard_t -= ALIVE_S
    return p


def _summary(areas: Areas, key: str, **row) -> None:
    omrade.sparande.Store(area_path(areas.root, key), key).write_summary(row)


# ---------------------------------------------------------------------- utan nätet
def test_a_silent_sea_is_answered_for_by_its_summary(tmp_path):
    async def go():
        areas, me, other = Areas(tmp_path, _deliver), new_key(), new_key()
        p = _open(areas, "nord3")
        p.enter(9, me)                                                      # han är inne, och har fått sin hälsning
        p.entering.clear()
        _summary(areas, "nord3", owners={owner(me): "B-59"}, pa_vag=[])
        async with asyncio.timeout(1):
            assert await areas.boat_of("nord3", owner(me)) == "B-59"        # han känns igen
            assert await areas.boat_of("nord3", owner(other)) is None
            with pytest.raises(SeaHangs):
                await areas.enter("nord3", 1, other)                        # ingen skickas dit
            assert p.conns == {9} and not p.entering
            p.enter(2, other)                                               # gick in just före: processen kan ge honom en båt än
            p.leave(2)
            with pytest.raises(NoAnswer):
                await areas.boat_of("nord3", owner(other))
            _summary(areas, "nord3", epoch=1)                               # ett läge från före H2 säger inget
            with pytest.raises(NoAnswer):
                await areas.boat_of("nord3", owner(me))
            with pytest.raises(NoAnswer):
                await areas.give_up("nord3", owner(me))
        assert areas.open["nord3"] is p and not p.done.is_set()
    asyncio.run(go())


def test_a_boat_that_sailed_on_is_not_in_the_silent_sea(tmp_path):
    async def go():
        areas, me = Areas(tmp_path, _deliver), owner(new_key())
        _open(areas, "nord3")
        _summary(areas, "nord3", owners={me: "B-59"}, pa_vag=[{"id": "7", "owner": me, "bag": {"name": "B-59"}}])
        assert await areas.boat_of("nord3", me, {"7"}) is None
        assert await areas.boat_of("nord3", me, ()) == "B-59"
    asyncio.run(go())


def test_a_sea_that_is_read_in_answers_at_once_for_those_without_a_boat(tmp_path):
    """Processen startade nyss och kan hänga: havet har aldrig öppnats, eller har sitt läge från förut."""
    async def go():
        areas, me, other = Areas(tmp_path, _deliver), new_key(), owner(new_key())
        p = _open(areas, "nord3", silent=False, loaded=False)
        p.enter(1, me)
        async with asyncio.timeout(1):
            assert await areas.boat_of("nord3", other) is None              # aldrig öppnat: ingen fil och inget läge
        for silent in (False, True):                                        # han som är på väg in kan få en båt där än
            if silent:
                p.heard_t -= ALIVE_S
            with pytest.raises((TimeoutError, NoAnswer)):
                async with asyncio.timeout(0.1):
                    await areas.boat_of("nord3", owner(me))
        p.entering.clear()
        _summary(areas, "nord3", owners={owner(me): "B-59"}, pa_vag=[])
        async with asyncio.timeout(1):
            assert await areas.boat_of("nord3", other) is None
            assert await areas.boat_of("nord3", owner(me)) == "B-59"
        area_path(areas.root, "nord3").parent.joinpath("nord3.lage.json").unlink()
        omrade.sparande.write(area_path(areas.root, "nord3"), {"seats": []})        # filen men inget läge: det går inte att veta
        with pytest.raises((TimeoutError, NoAnswer)):
            async with asyncio.timeout(0.1):
                await areas.boat_of("nord3", other)
    asyncio.run(go())


def test_a_question_that_waits_never_holds_the_other_seas(tmp_path):
    """Havet slutade höras nyss: frågan dit väntar, men inträdet i ett annat hav gör det inte."""
    async def go():
        areas, me = Areas(tmp_path, _deliver), new_key()
        _open(areas, "nord3", silent=False)
        _open(areas, "norska", silent=False)
        asked = asyncio.ensure_future(areas.boat_of("nord3", owner(me)))
        await asyncio.sleep(0.05)
        async with asyncio.timeout(1):
            assert 1 in (await areas.enter("norska", 1, new_key())).conns
            assert 2 in (await areas.enter("nord3", 2, new_key())).conns    # inte heller i samma hav
        assert not asked.done()
        asked.cancel()
    asyncio.run(go())


def test_a_sea_that_hangs_while_it_closes_holds_nobody_and_is_not_killed_early(tmp_path, monkeypatch):
    """Den siste går när processen fastnar: de andra haven väntar bara tills den slutat höras, och den får spara klart."""
    monkeypatch.setattr(omrade, "ALIVE_S", 0.4)
    monkeypatch.setattr(omrade, "WATCH_S", 0.05)
    monkeypatch.setattr(omrade, "CLOSE_TIMEOUT_S", 0.1)

    async def go():
        areas, me, other = Areas(tmp_path, _deliver), new_key(), new_key()
        p = _open(areas, "nord3", silent=False)
        p.enter(1, me)
        p.entering.clear()
        _summary(areas, "nord3", owners={owner(me): "B-59"}, pa_vag=[])
        async with asyncio.timeout(3):
            left = asyncio.ensure_future(areas.leave(p, 1))
            await asyncio.sleep(0.05)
            assert p.closing and p.alive
            assert await areas.boat_of("nord3", owner(other)) is None        # väntan började medan den hördes
            assert not p.alive
            assert await areas.boat_of("nord3", owner(me)) == "B-59"
            await left
            with pytest.raises(SeaHangs):
                await areas.enter("nord3", 2, other)                         # ingen andra process på samma fil
            assert p.proc.killed == 0 and areas.open["nord3"] is p
            p.done.set()                                                     # den kom tillbaka och stängde
            assert await areas.boat_of("nord3", owner(me)) == "B-59"
    asyncio.run(go())


@pytest.mark.parametrize("loaded", [True, False])
@pytest.mark.parametrize("late", [False, True])
def test_a_boat_in_a_sea_that_is_not_heard_is_never_left_for_another(tmp_path, monkeypatch, loaded, late):
    """Också medan havet läses in, och också om det slutar höras först när det nya havet startar."""
    async def go():
        srv, player = Server(data=tmp_path), new_key()
        me, areas = owner(player), srv.areas
        old = _open(areas, "nord3", silent=not late, loaded=loaded)
        new = _open(areas, "norska", silent=False)
        new.conns.add(77)                           # någon annan är inne där
        opened = areas._opened

        async def slow(key):
            old.heard_t -= ALIVE_S
            return await opened(key)
        if late:
            monkeypatch.setattr(areas, "_opened", slow)
        async with asyncio.timeout(1):
            with pytest.raises(NoAnswer):
                await srv._new_sea("norska", 1, player, "a", None, None, [HasBoat("nord3", "B-59", False, 1)])
        assert new.conns == {77} and me not in new.entering.values()
    asyncio.run(go())


@pytest.mark.parametrize("loaded, beats, killed", [(True, False, True), (True, True, False), (False, False, False)])
def test_only_a_process_silent_for_long_is_killed(tmp_path, monkeypatch, loaded, beats, killed):
    monkeypatch.setattr(omrade, "WATCH_S", 0.01)
    monkeypatch.setattr(omrade, "HUNG_S", 0.2)                              # LOAD_HUNG_S: medan havet läses in är den alltid tyst

    async def go():
        p = _open(Areas(tmp_path, _deliver), "nord3", silent=False, loaded=loaded)
        watch = asyncio.ensure_future(p._watch())
        for _ in range(12):
            await asyncio.sleep(0.05)
            if beats:
                p.heard_t = time.monotonic()
        assert (p.proc.killed, p.closing) == ((1, True) if killed else (0, False))
        watch.cancel()
    asyncio.run(go())


@pytest.mark.parametrize("loaded", [True, False])
@pytest.mark.parametrize("slow", [True, False])
def test_the_process_that_is_killed_leaves_a_fall_unless_the_computer_was_slow(tmp_path, monkeypatch, loaded, slow):
    monkeypatch.setattr(omrade, "WATCH_S", 0.05)
    monkeypatch.setattr(omrade, "SLOW_LAP", 0.1 if slow else 20.0)
    monkeypatch.setattr(omrade, "HUNG_S" if loaded else "LOAD_HUNG_S", 0.2)

    async def go():
        p = _open(Areas(tmp_path, _deliver), "nord3", silent=False, loaded=loaded)
        p.sea_t = 700
        async with asyncio.timeout(5):
            await p._watch()
        assert p.proc.killed == 1
        fall = omrade.sparande.Store(p.path, "nord3").read_fall()
        assert fall is None if slow else (fall["i_rad"], fall["hangt"], fall["hav"]) == ((1, 0, 700) if loaded else (0, 1, 0))
    asyncio.run(go())


def test_time_when_the_lobby_itself_stood_still_is_not_the_process_silence():
    """Datorn i viloläge i en timme, eller en lobby som varit upptagen: ett varv, inte en timmes tystnad."""
    assert AreaProcess._quiet(0.0, 3600.0) <= 2 * omrade.WATCH_S < omrade.HUNG_S / 10
    assert AreaProcess._quiet(10.0, 1.0) == 11.0


# ---------------------------------------------------------------------- med processerna
def _first(stack, addr, key, area, timeout=60.0, **more):
    ws = stack.enter_context(ws_connect(f"ws://{addr}/k114", origin=ORIGIN, open_timeout=5, max_size=None))
    ws.send(json.dumps({"op": "enter", "area": area, "player": key, **more}))
    return ws, json.loads(ws.recv(timeout=timeout))


@pytest.mark.slow
@pytest.mark.usefixtures("_many")
def test_a_hanging_sea_closes_no_other_and_is_opened_again(lobby, monkeypatch):  # noqa: F811
    monkeypatch.setattr(omrade, "HUNG_S", 25.0)
    addr, srv, _ = lobby
    stuck, well, late = new_key(), new_key(), new_key()
    with contextlib.ExitStack() as st:
        ws, h = _first(st, addr, stuck, "nord3")
        boat = h["hello"]["boat"]
        mate, _ = _first(st, addr, well, "norska")
        old = srv.areas.open["nord3"]
        os.kill(old.proc.pid, signal.SIGSTOP)
        t0 = time.monotonic()
        try:
            late_ws = st.enter_context(ws_connect(f"ws://{addr}/k114", origin=ORIGIN, open_timeout=5, max_size=None))
            late_ws.send(json.dumps({"op": "enter", "area": "nord3", "player": late}))      # på väg in när det stannade
            assert _until(lambda: owner(late) in old.entering.values(), timeout=5)
            mate.close()
            _, back = _first(st, addr, well, "norska")                       # laddar om sidan i det friska havet
            assert "hello" in back, back
            assert "hello" in _first(st, addr, new_key(), "norska")[1]       # och en ny kapten
            assert time.monotonic() - t0 < 18                                # det märks efter `ALIVE_S`, aldrig 60 s
            assert "har" in _first(st, addr, stuck, "norska")[1]             # hans båt är i det hängda havet: frågan
            assert _first(st, addr, stuck, "norska", lamna=["nord3"])[1] == {"error": NO_ANSWER}    # … och ingen båt till
            assert _first(st, addr, late, "norska")[1] == {"error": NO_ANSWER}
            assert _first(st, addr, new_key(), "nord3")[1] == {"error": NO_ANSWER}
            srv.areas.turns.points = {"nord3": 100}                          # havet på tur är det som hänger
            sent = _first(st, addr, new_key(), "staben", ny=False, senast="nord3", forslag="nord3")[1]["hello"]     # staben tar nästa
            assert sent["area"] != "nord3" and "svarar inte" in sent["bytt"]
            assert not old.done.is_set()
            assert _until(old.done.is_set, timeout=30)                       # dödad, och först nu kan en ny starta
            assert old.proc.returncode == -signal.SIGKILL
        finally:
            with contextlib.suppress(ProcessLookupError):
                os.kill(old.proc.pid, signal.SIGCONT)
        with pytest.raises(ConnectionClosed):
            while True:
                last = json.loads(ws.recv(timeout=5))
        assert last == {"error": "området stängdes"}
        _, again = _first(st, addr, stuck, "nord3")
        assert again["hello"]["boat"] == boat and srv.areas.open["nord3"] is not old


@pytest.mark.slow
def test_a_slow_process_keeps_its_sea(lobby):  # noqa: F811
    """Tyst längre än `ALIVE_S` men långt under `HUNG_S`: samma process går vidare, och kaptenen är kvar."""
    addr, srv, _ = lobby
    with contextlib.ExitStack() as st:
        ws, _ = _first(st, addr, key := new_key(), "nord3")
        p = srv.areas.open["nord3"]
        os.kill(p.proc.pid, signal.SIGSTOP)
        try:
            time.sleep(ALIVE_S + 3)
            assert p.hangs
        finally:
            os.kill(p.proc.pid, signal.SIGCONT)
        assert _until(lambda: p.alive, timeout=10)
        assert srv.areas.open["nord3"] is p and not p.closing and p.conns
        assert owner(key) in p.captains.values()


@pytest.mark.slow
def test_a_slow_process_is_not_killed_when_its_only_captain_gives_up(lobby, monkeypatch):  # noqa: F811
    """Klienten stänger efter några sekunders tystnad: processen får sina `HUNG_S`, sparar när den kommer tillbaka och slutar."""
    monkeypatch.setattr(omrade, "CLOSE_TIMEOUT_S", 1.0)
    addr, srv, _ = lobby
    with contextlib.ExitStack() as st:
        ws, h = _first(st, addr, key := new_key(), "nord3")
        p = srv.areas.open["nord3"]
        os.kill(p.proc.pid, signal.SIGSTOP)
        try:
            ws.close()
            assert _until(lambda: p.closing, timeout=5)
            time.sleep(ALIVE_S + 2)
            assert p.proc.returncode is None
            assert _first(st, addr, key, "nord3")[1] == {"error": NO_ANSWER}
        finally:
            os.kill(p.proc.pid, signal.SIGCONT)
        assert _until(p.done.is_set, timeout=20) and p.proc.returncode == 0
        assert _first(st, addr, key, "nord3")[1]["hello"]["boat"] == h["hello"]["boat"]
