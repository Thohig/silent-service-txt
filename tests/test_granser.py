"""Gränserna mot missbruk (`server/granser.py`, planens A1): adressen som saltad hash, hinken, gränserna per adress,
meddelandets form (`sim.net.order_text`), väntan på en kapten som försvunnit, och fuzzprovet mot en lokal server."""
import asyncio
import contextlib
import json
import os
import stat
import threading
import time

import pytest
from websockets.sync.client import connect as ws_connect

from server import granser
from server.app import Server, run
from server.granser import (BOATS_PER_ADDRESS, CONNECTIONS_PER_MIN, KEY_MEMORY_S, KEYS_PER_NET, MARKS_PER_HOUR,
                            NEW_KEYS_PER_HOUR, ORDER_BURST, TOO_FAST, TOO_MANY_BOATS, TOO_MANY_KEYS, TOO_MANY_OWNED,
                            Bucket, Guard, load_salt)
from server.lobby import LobbyError
from server.omrade import Area, area_path
from server.spelare import new_key, owner
from sim.net import MAX_ORDER_CHARS, order_text

ORIGIN = "https://thohig.github.io"


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def _guard():
    clock = Clock()
    return Guard(b"s" * 32, clock), clock


# ---------------------------------------------------------------------- adressen
def test_the_address_is_a_salted_hash_and_never_the_address():
    a, b = Guard(b"a" * 32), Guard(b"b" * 32)
    h = a.address("203.0.113.7")
    assert "203" not in h and "113" not in h and len(h) == granser.HASH_CHARS
    assert h == a.address("203.0.113.7") != a.address("203.0.113.8")
    assert h != b.address("203.0.113.7")                                  # ett annat salt: en annan hash
    assert a.address("2001:db8::1") == a.address("2001:db8::ffff")       # samma /64
    assert a.address("::ffff:203.0.113.7") == h


def test_the_salt_is_kept_in_the_servers_state_readable_only_by_it(tmp_path):
    s = load_salt(tmp_path)
    p = tmp_path / granser.SALT_FILE
    assert len(s) == granser.SALT_BYTES and p.exists()
    assert stat.S_IMODE(os.stat(p).st_mode) == 0o600
    assert load_salt(tmp_path) == s                                      # samma salt efter en omstart


def test_a_refusal_is_logged_with_the_hash_once_an_hour(capsys):
    g, clock = _guard()
    addr = g.address("203.0.113.7")
    for _ in range(CONNECTIONS_PER_MIN + 3):
        with contextlib.suppress(LobbyError):
            g.connection(addr)
    err = capsys.readouterr().err
    assert err == f"gräns: {addr[:12]} anslutningar\n" and "203.0" not in err


# ---------------------------------------------------------------------- gränserna
def test_the_bucket_lets_a_burst_through_and_then_the_rate():
    b = Bucket(10.0, 20, 0.0)
    assert sum(b.take(0.0) for _ in range(50)) == 20
    assert sum(b.take(1.0) for _ in range(50)) == 10


def test_connections_per_minute_per_address():
    g, clock = _guard()
    for _ in range(CONNECTIONS_PER_MIN):
        g.connection("x")
    with pytest.raises(LobbyError):
        g.connection("x")
    g.connection("y")                                                    # en annan adress
    clock.t += 61
    g.connection("x")


def test_new_player_keys_per_hour_per_address_but_the_same_key_again_always(monkeypatch):
    monkeypatch.setattr(granser, "KEYS_PER_NET", 100)                    # bara timmens gräns här
    g, clock = _guard()
    keys = [owner(new_key()) for _ in range(NEW_KEYS_PER_HOUR + 1)]
    for k in keys[:-1]:
        g.player("x", k)
    g.player("x", keys[0])
    with pytest.raises(LobbyError, match=TOO_MANY_KEYS):
        g.player("x", keys[-1])
    clock.t += 3601
    g.player("x", keys[-1])


def test_an_address_cannot_take_every_boat_in_the_area_by_going_in_and_out_with_new_keys():
    # granskningen av A1: tre nya nycklar i timmen, och varje nyckel fick en båt för gott; på 2 h 40 min hade
    # adressen alla 8 båtarna i karibien. Nu räknar nätet de nycklar som gått in de senaste KEY_MEMORY_S.
    g, clock = _guard()
    keys = []
    for _ in range(10):
        k = owner(new_key())
        try:
            g.player("x", k)
            keys.append(k)
        except LobbyError as e:
            assert str(e) in (TOO_MANY_KEYS, TOO_MANY_OWNED)
        clock.t += 3601
    assert len(keys) == KEYS_PER_NET < 8
    for k in keys:
        g.player("x", k)                                                 # de egna går alltid in igen
    with pytest.raises(LobbyError, match=TOO_MANY_OWNED):
        g.player("x", owner(new_key()))
    g.player("y", owner(new_key()))                                      # en annan adress
    clock.t += KEY_MEMORY_S
    g.tend()
    g.player("x", owner(new_key()))                                      # glömda efter en vecka utan att gå in


def test_an_ipv6_net_counts_its_keys_per_48_not_per_64():
    g, clock = _guard()
    a64 = [g.address(f"2001:db8:0:{i:x}::1") for i in range(8)]
    assert len(set(a64)) == 8                                            # var /64 är en egen adress
    nets = {g.network(f"2001:db8:0:{i:x}::1") for i in range(8)}
    assert len(nets) == 1 and g.network("2001:db8:1::1") not in nets     # men samma /48
    assert g.network("203.0.113.7") == g.address("203.0.113.7")          # IPv4: adressen
    net = nets.pop()
    got = 0
    for a in a64:
        try:
            g.player(a, owner(new_key()), net)
            got += 1
        except LobbyError as e:
            assert str(e) == TOO_MANY_OWNED
    assert got == KEYS_PER_NET


def test_two_boats_at_a_time_per_address():
    g, _ = _guard()
    for _ in range(BOATS_PER_ADDRESS):
        g.boat_in("x")
    with pytest.raises(LobbyError, match=TOO_MANY_BOATS):
        g.boat_in("x")
    g.boat_out("x")
    g.boat_in("x")


def test_marks_per_hour_per_address():
    g, clock = _guard()
    assert [g.mark("x") for _ in range(MARKS_PER_HOUR + 2)] == [True] * MARKS_PER_HOUR + [False, False]
    clock.t += 3601
    assert g.mark("x")


def test_the_wait_is_per_key_and_only_used_when_others_are_left_in_the_area(tmp_path):
    # granskningen av A1: väntan räknades per adress och förbrukades också när den inte behövdes (den siste i
    # området, en vanlig utloggning). Två spelare i ett hem: A går, B tappar förbindelsen strax efter.
    srv = Server(data=tmp_path, salt=b"s" * 32)

    class P:
        def __init__(self, *conns):
            self.conns = set(conns)
    a, b, c = new_key(), new_key(), new_key()
    assert not srv._grace(P(1), 1, a, 1200.0)                            # A var ensam: ingen väntan behövs
    assert srv._grace(P(1, 2), 1, a, 1200.0)                             # A går medan B spelar: havet väntar
    assert srv._grace(P(2, 3), 2, b, 1200.0)                             # B tappar förbindelsen: väntar ändå
    assert not srv._grace(P(1, 3), 1, a, 1200.0)                         # A igen inom tio minuter: ingen
    assert srv._grace(P(3, 4), 3, c, 1200.0)
    # A ensam ut och in igen, sedan tappad medan andra spelar: väntan fanns kvar
    srv2 = Server(data=tmp_path, salt=b"s" * 32)
    assert not srv2._grace(P(1), 1, a, 1200.0)
    assert srv2._grace(P(5, 6), 5, a, 1200.0)


def test_the_sea_waits_for_a_lost_captain_only_after_a_real_session_and_once_in_ten_minutes():
    g, clock = _guard()
    assert not g.grace("x", 5.0)                                         # in och ut: ingen väntan
    assert g.grace("x", 300.0)
    assert not g.grace("x", 300.0)                                       # igen strax efter: ingen
    assert g.grace("y", 300.0)
    clock.t += granser.GRACE_EVERY_S
    assert g.grace("x", 300.0)


def test_the_counters_are_forgotten():
    g, clock = _guard()
    for i in range(50):
        g.connection(f"a{i}")
        g.player(f"a{i}", owner(new_key()))
        g.mark(f"a{i}")
    assert g.size() >= 150
    clock.t += KEY_MEMORY_S + 100
    g.tend()
    assert g.size() == 0


# ---------------------------------------------------------------------- meddelandet
def test_only_a_plain_order_is_read():
    assert order_text('{"op": "command", "a": ["kurs 090"]}') == "kurs 090"
    assert order_text(b'{"op": "command", "a": ["kurs 090", "captain"]}') == "kurs 090"
    bad = ["", "kurs", "[]", "null", '{"op": "tick"}', '{"op": "command"}', '{"op": "command", "a": []}',
           '{"op": "command", "a": [5]}', '{"op": "command", "a": "kurs"}',
           '{"op": "command", "a": [{"__c": "sim.world:World", "f": {}}]}',
           '{"op": "command", "a": ["' + "x" * (MAX_ORDER_CHARS + 1) + '"]}',
           "[" * 5000 + "]" * 5000, '{"op": "command", "a": ' + "[" * 3000 + "]" * 3000 + "}", b"\xff\xfe"]
    for b in bad:
        with pytest.raises(ValueError):
            order_text(b)


def test_a_client_cannot_make_the_room_build_objects(monkeypatch):
    import sim.wire as wire
    monkeypatch.setattr(wire, "decode", lambda v: pytest.fail("decode på klientens meddelande"))
    with pytest.raises(ValueError):
        order_text('{"op": "command", "a": [{"__c": "sim.world:World", "f": {}}]}')


# ---------------------------------------------------------------------- området
def test_without_grace_starpom_takes_the_boat_at_once_while_others_play(tmp_path):
    a = Area("karibien", area_path(tmp_path, "karibien"), 1, now=0.0)
    a.enter(1, new_key())
    a.enter(2, new_key())
    s2 = a.conns[2]
    a.leave(2, grace=False)
    assert s2.starpom and s2.who == "starpom" and a.room.manned
    a.enter(3, new_key())
    s3 = a.conns[3]
    a.leave(3)                                                           # med väntan: borta, havet väntar
    assert not s3.starpom and s3.who == "borta" and not a.room.manned


# ---------------------------------------------------------------------- över nätet
@pytest.fixture
def lobby(tmp_path):
    box = {}
    ready = threading.Event()
    srv = Server(data=tmp_path, choose_sea=True)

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
    yield f"127.0.0.1:{box['port']}", srv, tmp_path
    loop = box["loop"]
    loop.call_soon_threadsafe(lambda: [t.cancel() for t in asyncio.all_tasks(loop)])
    th.join(15)


def _ws(stack, addr, ip):
    return stack.enter_context(ws_connect(f"ws://{addr}/k114", origin=ORIGIN, open_timeout=5, max_size=None,
                                          additional_headers={"X-Forwarded-For": ip}))


def _enter(stack, addr, ip, key):
    ws = _ws(stack, addr, ip)
    ws.send(json.dumps({"op": "enter", "area": "karibien", "player": key}))
    msg = json.loads(ws.recv(timeout=30))
    return (None, msg["error"]) if "error" in msg else (ws, msg["hello"])


def _error(ws, timeout=10.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            msg = json.loads(ws.recv(timeout=0.5))
        except TimeoutError:
            continue
        except Exception:
            return None
        if "error" in msg:
            return msg["error"]
    return None


@pytest.mark.slow
def test_bad_and_flooding_connections_close_alone_and_the_area_lives_on(lobby):
    addr, srv, root = lobby
    with contextlib.ExitStack() as stack:
        honest, _ = _enter(stack, addr, "198.51.100.1", new_key())
        pid = srv.areas.open["karibien"].proc.pid
        bad, _ = _enter(stack, addr, "203.0.113.1", new_key())
        bad.send('{"op": "command", "a": [{"__c": "sim.world:World", "f": {}}]}')
        assert _error(bad) == "felaktigt meddelande"
        flood, _ = _enter(stack, addr, "203.0.113.2", new_key())
        for _ in range(ORDER_BURST * 5):
            with contextlib.suppress(Exception):
                flood.send('{"op": "command", "a": ["kurs 090"]}')
        assert _error(flood) == TOO_FAST
        third = [_enter(stack, addr, "203.0.113.3", new_key()) for _ in range(BOATS_PER_ADDRESS + 1)]
        assert [h for ws, h in third if ws is None] == [TOO_MANY_BOATS]
        honest.send('{"op": "command", "a": ["kurs 135"]}')
        assert _error(honest, 2.0) is None and srv.areas.open["karibien"].proc.pid == pid


@pytest.mark.slow
def test_the_fuzz_test_finds_nothing(tmp_path):
    from kalibrering.fuzzprov import run as fuzz
    r = fuzz(seconds=45, out=None)
    assert r["larm"] == [], r["larm"]
    assert r["stoppade"]["skräp"] == 14 and r["stoppade"]["flod"] == 1 and r["sanna_id"] > 3
