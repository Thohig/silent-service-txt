"""Servern för den gemensamma servern (`server/`): lobbyn med koder och gränser, och websocket-servern med
Origin, hälsan, rum som startas och hittas med kod, nyckeln tillbaka till sin båt och starpom vid frånvaro."""
import ast
import asyncio
import contextlib
import json
import threading
import time
import urllib.request
from pathlib import Path
from types import SimpleNamespace

import pytest
from websockets.exceptions import InvalidStatus
from websockets.sync.client import connect as ws_connect

from server import handelser
from server.app import ROOM_BROKE, Server, client_ip, run
from server.lobby import (CODE_CHARS, EMPTY_CLOSE_S, MAX_AGE_S, MAX_CONNECTIONS_PER_IP, MAX_NEW_ROOMS_PER_IP_HOUR,
                          MAX_ROOMS, Lobby, LobbyError, ip_key)
from sim.net import GRACE_S
from sim.remote import PROTOCOL, PushGame

ORIGIN = "https://thohig.github.io"


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


# ---------------------------------------------------------------------- lobbyn
def test_codes_are_four_letters_that_cannot_be_mistaken_and_are_found_in_any_case():
    lobby = Lobby()
    room = lobby.create("duell-ovning", "10.0.0.1")
    assert len(room.code) == 4 and set(room.code) <= set(CODE_CHARS)
    assert lobby.find(room.code.lower()) is room and lobby.find(f" {room.code} ") is room
    with pytest.raises(LobbyError, match="inget rum"):
        lobby.find("XXXX" if room.code != "XXXX" else "YYYY")
    with pytest.raises(LobbyError):
        lobby.create("kuba", "10.0.0.1")                      # bara rummen för flera båtar


def test_limits_per_address_and_in_all():
    clock = Clock()
    lobby = Lobby(clock=clock)
    for _ in range(MAX_NEW_ROOMS_PER_IP_HOUR):
        lobby.create("duell-ovning", "10.0.0.1")
    with pytest.raises(LobbyError, match="nya rum"):
        lobby.create("duell-ovning", "10.0.0.1")
    clock.t += 3601
    lobby.create("duell-ovning", "10.0.0.1")                  # en timme senare
    for n in range(MAX_ROOMS - len(lobby.rooms)):
        lobby.create("duell-ovning", f"10.0.1.{n}")
    with pytest.raises(LobbyError, match="full"):
        lobby.create("duell-ovning", "10.0.2.1")
    for _ in range(MAX_CONNECTIONS_PER_IP):
        lobby.connect("2001:db8::1")
    with pytest.raises(LobbyError, match="anslutningar"):
        lobby.connect("2001:db8::ffff")                       # samma /64
    lobby.disconnect("2001:db8::1")
    lobby.connect("2001:db8::2")
    assert ip_key("2001:db8::1") == ip_key("2001:db8::abcd") != ip_key("2001:db9::1")
    assert ip_key("::ffff:10.0.0.1") == "10.0.0.1"


def test_empty_and_old_rooms_close():
    clock = Clock()
    lobby = Lobby(clock=clock)
    empty = lobby.create("duell-ovning", "10.0.0.1")
    busy = lobby.create("duell-ovning", "10.0.0.2")
    seat = busy.take()
    clock.t += EMPTY_CLOSE_S - 1
    assert lobby.tend() == []
    clock.t += 2
    assert lobby.tend() == [empty.code] and busy.code in lobby.rooms
    assert lobby.health() == {"rum": 1, "spelare": 1, "alla_rum": 1}
    clock.t += MAX_AGE_S
    assert lobby.tend() == [busy.code] and seat.connected


def test_starpom_takes_the_boat_of_a_captain_who_is_gone():
    clock = Clock()
    lobby = Lobby(clock=clock)
    room = lobby.create("duell-ovning", "10.0.0.1")
    a, b = room.take(), room.take()
    room.release(a, now=clock.t)
    lobby.tend()
    assert not room.manned and a.who == "borta"
    clock.t += GRACE_S
    lobby.tend()
    assert room.manned and a.who == "starpom" and room.games[0].status().command == "starpom"
    assert room.take() is None and room.take(token="fel") is None
    assert room.take(token=a.token) is a and a.who == "kapten" and room.games[0].status().command == "captain"


def test_the_real_address_comes_from_caddy_only():
    def ws(ip, fwd=None):
        return SimpleNamespace(remote_address=(ip, 5000),
                               request=SimpleNamespace(headers={"X-Forwarded-For": fwd} if fwd else {}))
    assert client_ip(ws("127.0.0.1", "203.0.113.9")) == "203.0.113.9"
    assert client_ip(ws("127.0.0.1", "198.51.100.1, 203.0.113.9")) == "203.0.113.9"
    assert client_ip(ws("203.0.113.5", "10.0.0.1")) == "203.0.113.5"     # bara från Caddy på samma dator
    assert client_ip(ws("127.0.0.1")) == "127.0.0.1"


def test_the_server_imports_neither_textual_nor_the_interface():
    for path in (Path(__file__).resolve().parents[1] / "server").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            mods = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            assert not any(m.split(".")[0] in ("textual", "ui", "web") for m in mods), path


# ---------------------------------------------------------------------- över websocket
@pytest.fixture
def server(tmp_path):
    """Lobbyn på en ledig port i en egen tråd; (adress, Server)."""
    box = {}
    ready = threading.Event()
    srv = Server(data=tmp_path)          # inte hemkatalogens: låset där delas av testerna som går samtidigt

    def go():
        loop = asyncio.new_event_loop()
        box["loop"] = loop

        def up(port):
            box["port"] = port
            ready.set()
        try:
            loop.run_until_complete(run("127.0.0.1", 0, [ORIGIN], ready=up, server=srv))
        except asyncio.CancelledError:
            pass

    th = threading.Thread(target=go, daemon=True)
    th.start()
    assert ready.wait(10)
    yield f"127.0.0.1:{box['port']}", srv
    loop = box["loop"]
    loop.call_soon_threadsafe(lambda: [t.cancel() for t in asyncio.all_tasks(loop)])
    th.join(5)


class WsChannel:
    """En `PushGame`-kanal över en websocket i testet."""

    def __init__(self, ws):
        self.ws = ws

    def send(self, text):
        self.ws.send(text)

    def receive(self):
        out = []
        while True:
            try:
                out.append(self.ws.recv(timeout=0.01))
            except TimeoutError:
                return out


@pytest.fixture
def stack():
    """Testets websockets, stängda när testet är klart."""
    with contextlib.ExitStack() as st:
        yield st


def _open(stack, addr, first, origin=ORIGIN):
    ws = stack.enter_context(ws_connect(f"ws://{addr}/k114", origin=origin, open_timeout=5, max_size=None))
    ws.send(json.dumps(first))
    msg = json.loads(ws.recv(timeout=5))
    if "error" in msg:
        raise LobbyError(msg["error"])
    game = PushGame(msg["hello"], WsChannel(ws))
    end = time.monotonic() + 5
    while not game.ready and time.monotonic() < end:
        game.poll()
    return game, msg["hello"]


def _until(cond, games, timeout=10.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        for g in games:
            g.poll()
        if cond():
            return True
        time.sleep(0.02)
    return False


def test_health_answers_without_origin(server):
    addr, _ = server
    with urllib.request.urlopen(f"http://{addr}/k114/halsa", timeout=5) as r:
        assert json.loads(r.read()) == {"rum": 0, "spelare": 0, "alla_rum": 0, "omraden": 0, "i_omraden": 0, "medbatar": 0,
                                        "tillstand": True, "las": True, "proto": PROTOCOL}      # den sparar (U2)
    with pytest.raises(urllib.error.HTTPError):
        urllib.request.urlopen(f"http://{addr}/annat", timeout=5)


def test_only_the_game_s_own_page_may_open_a_websocket(server):
    addr, _ = server
    for origin in ("https://example.com", None):
        with pytest.raises(InvalidStatus):
            with ws_connect(f"ws://{addr}/k114", origin=origin, open_timeout=5, max_size=None):
                pass


def test_two_captains_meet_with_a_code_and_the_sea_runs(server, stack):
    addr, srv = server
    a, hello_a = _open(stack, addr, {"op": "create", "room": "duell-ovning"})
    code = hello_a["code"]
    time.sleep(0.2)
    a.poll()
    assert ["K-119", "starpom"] in a._state["seats"]                  # havet går, starpom för K-119 tills den andra kommer
    b, hello_b = _open(stack, addr, {"op": "join", "code": code.lower()})
    assert (hello_a["name"], hello_b["name"]) == ("K-114", "K-119") and hello_a["token"] != hello_b["token"]
    a.command("kurs 090")
    a.command("tid 10")
    b.command("tid 10")
    assert _until(lambda: a.status().ordered_course == 90 and a.now >= 20, [a, b])
    with urllib.request.urlopen(f"http://{addr}/k114/halsa", timeout=5) as r:
        assert json.loads(r.read())["spelare"] == 2
    with pytest.raises(LobbyError, match="fullt"):
        _open(stack, addr, {"op": "join", "code": code})
    with pytest.raises(LobbyError, match="inget rum"):
        _open(stack, addr, {"op": "join", "code": "QQQQ"})
    a._ch.ws.close()                                                   # A tappar anslutningen
    assert _until(lambda: ["K-114", "borta"] in b._state["seats"], [b])
    with pytest.raises(LobbyError, match="redan en kapten"):
        _open(stack, addr, {"op": "join", "code": code, "token": hello_b["token"]})
    again, _ = _open(stack, addr, {"op": "join", "code": code, "token": hello_a["token"]})
    assert again.status().ordered_course == 90 and again.hello["boat"] == 0


def test_every_message_is_compressed(server, stack):
    """Sjökortet går hel första gången; komprimerad är den en tjugondel (Clyde 4,6 MB ⇒ ~210 kB)."""
    addr, _ = server
    a, _ = _open(stack, addr, {"op": "create", "room": "duell-ovning"})
    exts = a._ch.ws.protocol.extensions
    assert [type(e).__name__ for e in exts] == ["PerMessageDeflate"]
    # hela fönstret: med 12 bitar (websockets standard) blev trafiken på servern ~9 gånger större
    assert exts[0].remote_max_window_bits == 15


@pytest.mark.slow
def test_the_first_clyde_chart_is_small_once_compressed():
    import random
    import zlib
    from sim import wire
    from sim.game import Game
    from sim.remote import ChartItems
    from sim.scenario import build_scenario
    g = Game(build_scenario("clyde-in", random.Random(3)), seed=3, warm_up=False)
    g.tick()
    raw = wire.dumps(ChartItems().pack(g.chart())).encode()
    assert len(raw) > 4_000_000 and len(zlib.compress(raw, 6)) < 300_000


def test_a_bad_message_closes_only_that_connection(server, stack):
    addr, _ = server
    a, hello = _open(stack, addr, {"op": "create", "room": "duell-ovning"})
    b, _ = _open(stack, addr, {"op": "join", "code": hello["code"]})
    b._ch.ws.send('{"op": "tick"}')
    got = []
    end = time.monotonic() + 5
    while time.monotonic() < end and not got:
        try:
            msg = json.loads(b._ch.ws.recv(timeout=0.2))
            if "error" in msg:
                got.append(msg["error"])
        except TimeoutError:
            pass
        except Exception:
            break
    assert got == ["felaktigt meddelande"]
    a.command("kurs 045")
    assert _until(lambda: a.status().ordered_course == 45, [a])


def _planted(*_a, **_k):
    raise RuntimeError("planterat")


def _error_of(game, timeout=5.0):
    """Felet som servern skickar till en ansluten kapten, eller None."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            msg = json.loads(game._ch.ws.recv(timeout=0.2))
        except TimeoutError:
            continue
        except Exception:
            return None
        if "error" in msg:
            return msg["error"]
    return None


@pytest.mark.parametrize("where", ["advance", "tend", "push"])
def test_a_room_that_fails_is_closed_and_the_others_go_on(server, stack, where):
    """S3 i granskningen av helheten: ett undantag i ett privat rum stannade klockan för alla rum, tyst."""
    addr, srv = server
    bad, hello = _open(stack, addr, {"op": "create", "room": "duell-ovning"})
    good, _ = _open(stack, addr, {"op": "create", "room": "duell-ovning"})
    room = srv.lobby.rooms[hello["code"]].room
    if where == "push":
        room.seats[hello["boat"]].push = _planted
    else:
        setattr(room, where, _planted)
    assert _error_of(bad) == ROOM_BROKE
    now = good.now
    good.command("tid 5")
    assert _until(lambda: good.now >= now + 10, [good])
    with pytest.raises(LobbyError, match="inget rum"):
        _open(stack, addr, {"op": "join", "code": hello["code"], "token": hello["token"]})
    rows = [r for r in handelser.read(handelser.files(srv.root, handelser.LOBBY)) if r["slag"] == "rum_fel"]
    assert [(r["rum"], r["fel"]) for r in rows] == [(hello["code"], "RuntimeError")]


def test_the_lobby_s_own_clocks_survive_an_error(server, stack, monkeypatch):
    """S3: varken rummens klocka eller livstecknet dör av ett enstaka undantag i lobbyn."""
    addr, srv = server
    a, _ = _open(stack, addr, {"op": "create", "room": "duell-ovning"})
    fell = {"tend": 0, "life": 0}
    tend, life = srv.guard.tend, srv.life

    def once(name, real):
        def go(*args):
            fell[name] += 1
            if fell[name] == 1:
                raise RuntimeError("planterat")
            return real(*args)
        return go
    monkeypatch.setattr(srv.guard, "tend", once("tend", tend))
    monkeypatch.setattr(srv, "life", once("life", life))
    a.command("tid 5")
    assert _until(lambda: a.now >= 10 and min(fell.values()) >= 2, [a])
