"""Order som legat i en död förbindelse (`server/forbindelse.py`, MV1): numren, kvittenserna, de kastade orderna och
livstecknet, först med en egen klocka och sedan över nätet mot lobbyn och ett område."""
import contextlib
import json
import os
import random
import signal
import time

import pytest
from test_omraden import lobby  # noqa: F401  (fixturen)
from test_server import ORIGIN, Clock, server, stack  # noqa: F401
from websockets.sync.client import connect as ws_connect

from server import forbindelse
from server.forbindelse import DROPPED_KEPT_S, LATE_S, LIFE_S, Links, order_fields, seen_text
from server.omrade import ALIVE_S, BEAT_S, Area, AreaProcess
from server.spelare import new_key, owner
from sim.net import GRACE_S


class Net:
    """En kapten på en förbindelse, med tiden i handen: `push` är en sändning som gått ut, `got` en som kommit fram."""

    def __init__(self, links=None, clock=None, captain="nyckel"):
        self.clock = clock or Clock()
        self.links = links or Links(self.clock)
        self.ws = object()
        self.link = self.links.enter(self.ws, captain)
        self.push('{"hello": {}}')

    def push(self, text='{"push": {}}'):
        msg = json.loads(self.link.wrap(text))
        self.link.sent(msg["nr"])
        return msg

    def run(self, seconds, dt=1.0):
        """Havet går: en sändning i sekunden."""
        for _ in range(round(seconds / dt)):
            self.clock.t += dt
            self.push()


def test_an_order_in_time_is_taken_and_acknowledged_in_the_next_message():
    n = Net()
    n.run(60)
    assert n.link.takes(n.link.nr, 7, "kurs 090") and not n.links.dropped
    n.link.done(7)
    msg = n.push()
    assert msg["kvitto"] == [7] and msg["push"] == {} and "kastade" not in msg
    assert "kvitto" not in n.push()


def test_an_order_from_a_dead_connection_is_dropped_and_told():
    n = Net()
    n.run(60)
    seen = n.link.nr
    n.run(LATE_S + 2)                                                # skriven före avbrottet, framme efter det
    assert not n.link.takes(seen, 8, "eld S-1")
    assert n.link.due                                                # sägs också om havet står still
    assert n.push()["kastade"] == [[8, "eld S-1", 0]] and "kastade" not in n.push()
    assert n.link.takes(n.link.nr, 9, "kurs 090") and not n.links.dropped        # klienten har fått beskedet


def test_the_limit_counts_from_the_oldest_unseen_message():
    n = Net()
    n.run(60)
    seen = n.link.nr
    n.run(LATE_S)
    assert n.link.takes(seen, 1, "kurs 090")                         # den första osedda gick för 9 s sedan
    n.run(2)
    assert not n.link.takes(seen, 2, "kurs 090")


def test_an_order_after_a_long_silence_from_the_server_is_not_old():
    n = Net()
    n.clock.t += 600
    assert n.link.takes(n.link.nr, 1, "eld S-1")
    n.push()                                                         # sändningen och ordern möts på vägen
    assert n.link.takes(n.link.nr - 1, 2, "kurs 090")


def test_a_slow_and_jittery_net_never_loses_an_order():
    """2–3 s åt varje håll, och en telefon som hackar till 4 s: 20 frön, order hela tiden."""
    for seed in range(20):
        rng, n = random.Random(seed), Net()
        down, up, seen = [], [], 1                                   # (framme, nummer) i ordning, som TCP
        for i in range(1, 1200):
            n.clock.t += 0.25
            now = n.clock.t
            lag = 4.0 if rng.random() < 0.05 else rng.uniform(2, 3)
            if i % 4 == 0:
                down.append((max(now + lag, down[-1][0] if down else 0), n.push()["nr"]))
            while down and down[0][0] <= now:
                seen = down.pop(0)[1]
            if rng.random() < 0.3:
                up.append((max(now + lag, up[-1][0] if up else 0), seen))
            while up and up[0][0] <= now:
                assert n.link.takes(up.pop(0)[1], i, "kurs 090"), (seed, i)


def test_orders_without_the_fields_are_always_taken():
    n = Net()
    n.run(60)
    assert order_fields('{"op": "command", "a": ["eld"]}') == (None, None)
    assert order_fields('{"op": "command", "a": ["eld"], "sedd": 4, "lop": 5}') == (4, 5)
    assert order_fields('{"op": "command", "a": ["eld"], "sedd": true, "lop": "5"}') == (None, None)
    assert order_fields('{"op": "command", "a": ["eld"], "sedd": -1, "lop": 1.5}') == (None, None)
    assert n.link.takes(None, None, "eld S-1")
    n.link.done(None)
    assert "kvitto" not in n.push()


def test_an_order_on_a_replaced_connection_is_dropped_and_told_on_the_new_one():
    old = Net()
    old.run(5)
    old.links.replace(old.link.id, "en annan kapten")
    assert old.link.takes(old.link.nr, 1, "kurs 090")                # bara samma kapten kan ersätta den
    old.links.replace(old.link.id, "nyckel")
    assert not old.link.takes(old.link.nr, 2, "eld S-1")
    assert "kastade" not in old.push()
    old.links.leave(old.ws)
    new = Net(old.links, old.clock)                                  # hälsningen: ingen skärm än
    assert new.push()["kastade"] == [[2, "eld S-1", 0]]
    assert new.link.takes(new.link.nr, 3, "eld S-1") and not new.links.dropped


def test_what_was_told_on_a_dying_connection_is_told_again_on_the_next():
    a = Net()
    seen = a.link.nr
    a.run(LATE_S + 5)
    assert not a.link.takes(seen, 2, "eld S-1") and a.push()["kastade"]
    a.links.leave(a.ws)
    b = Net(a.links, a.clock)
    assert b.push()["kastade"] == [[2, "eld S-1", 0]]
    other = Net(a.links, a.clock, "en annan kapten")
    assert "kastade" not in other.push()
    a.clock.t += DROPPED_KEPT_S
    a.links.tend()
    assert not a.links.dropped                                       # ingen kom tillbaka: glömt


def test_the_sign_of_life_and_the_memory_of_a_captain_who_never_orders():
    n = Net()
    assert not n.link.due
    n.clock.t += LIFE_S
    assert n.link.due and n.push("{}") == {"nr": 2} and not n.link.due
    n.run(3600, dt=0.25)
    assert len(n.link._sent) <= LATE_S / 0.25 + 2


def test_the_sign_of_life_on_a_voyage_comes_before_the_greeting():
    """S7: utan det vet klienten inte om förbindelsen lever medan båten är på väg till ett annat hav."""
    clock = Clock()
    link = Links(clock).enter(object(), "nyckel")
    clock.t += LIFE_S
    assert not link.due                                              # inte inne än, och inte på väg: tyst som förut
    link.voyage = True
    assert link.due
    link.last_t = clock.t
    assert not link.due
    link.sent(json.loads(link.wrap('{"hello": {}}'))["nr"])          # framme: numrerad som vanligt
    clock.t += LIFE_S
    assert link.due and link.wrap() == '{"nr": 2}'


def test_the_area_acknowledges_an_order_it_has_carried_out(tmp_path):
    a = Area("karibien", tmp_path / "karibien.json", 3)
    a.enter(1, new_key())
    text = json.dumps({"op": "command", "a": ["kurs 090"]})
    out = a.message(1, text, 41)
    assert out[0] == (1, "q", "41") and out[1][1] == "o"
    assert [k for _, k, _ in a.message(1, text)] == ["o"]            # utan löpnummer: som förut
    assert a.message(1, "[]", 42) == [(1, "e", "felaktigt meddelande")]
    assert a.message(9, text, 43) == []


def test_the_captain_who_has_read_it_is_not_told_again_after_a_reload():
    a = Net()
    seen = a.link.nr
    a.run(LATE_S + 5)
    assert not a.link.takes(seen, 2, "eld 1")
    a.clock.t += 40
    assert a.push()["kastade"] == [[2, "eld 1", 40]]                 # när det var
    a.links.heard(a.link, seen_text(json.dumps({"op": "sedd", "sedd": a.link.nr})))
    a.links.leave(a.ws)                                              # sidan laddas om, utan någon order emellan
    b = Net(a.links, a.clock)
    assert "kastade" not in b.push()
    for other in ("[]", "{", '{"op": "sedd"}', '{"op": "sedd", "sedd": true}', '{"op": "command", "a": ["sedd"]}'):
        assert seen_text(other) is None


def test_no_sign_of_life_for_a_sea_that_hangs():
    n = Net()
    n.link.alive = lambda: False
    n.clock.t += 5 * LIFE_S
    assert not n.link.due
    n.link.done(4)
    assert n.link.due                                                # en kvittens går ändå
    p = AreaProcess("karibien", None, 1, None)
    assert p.alive and BEAT_S < ALIVE_S < LIFE_S
    p.heard_t -= ALIVE_S
    assert not p.alive


def test_an_order_that_lay_in_the_pipe_to_a_hanging_area_is_not_given(tmp_path):
    a, key = Area("karibien", tmp_path / "karibien.json", 3), new_key()
    a.enter(1, key)
    text, now = json.dumps({"op": "command", "a": ["kurs 222"]}), time.monotonic()
    (c, kind, late), = a.message(1, text, 7, now - LATE_S - 1)
    assert (c, kind) == (1, "s") and json.loads(late) == {"spelare": owner(key), "lop": 7, "order": "kurs 222"}
    assert a.room.games[0].status().ordered_course != 222
    assert a.message(1, text, 8, now - LATE_S + 5)[0] == (1, "q", "8")
    assert a.room.games[0].status().ordered_course == 222


# ---------------------------------------------------------------------- över nätet
class Phone:
    """En klient som bara läser när testet vill, som en telefon vars nät hackar."""

    def __init__(self, stack, addr, first):
        self.ws = stack.enter_context(ws_connect(f"ws://{addr}/k114", origin=ORIGIN, open_timeout=5, max_size=None))
        self.ws.send(json.dumps(first))
        self.got = []

    def until(self, cond, timeout=10.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if (hit := next((m for m in self.got if cond(m)), None)) is not None:
                return hit
            try:
                self.got.append(json.loads(self.ws.recv(timeout=0.1)))
            except TimeoutError:
                pass
        raise AssertionError(f"kom aldrig: {[list(m) for m in self.got[-5:]]}")

    def order(self, text, lop, sedd=None):
        self.ws.send(json.dumps({"op": "command", "a": [text], "lop": lop, "sedd": self.got[-1]["nr"] if sedd is None else sedd}))


def _orders(monkeypatch, game):
    given, command = [], game.command
    monkeypatch.setattr(game, "command", lambda text, *a, **kw: (given.append(text), command(text, *a, **kw))[1])
    return given


def test_a_late_shot_never_reaches_the_boat(server, stack, monkeypatch):  # noqa: F811
    monkeypatch.setattr(forbindelse, "LATE_S", 1.5)
    addr, srv = server
    p = Phone(stack, addr, {"op": "create", "room": "duell-ovning"})
    hello = p.until(lambda m: "hello" in m)
    p.until(lambda m: "push" in m)
    assert hello["nr"] == 1 and hello["forb"]
    room = next(iter(srv.lobby.rooms.values())).room
    given = _orders(monkeypatch, room.games[0])
    p.order("kurs 090", 5)
    p.until(lambda m: 5 in m.get("kvitto", ()))
    seen = p.got[-1]["nr"]
    p.until(lambda m: m["nr"] >= seen + 4)                            # havet går, en sändning i sekunden
    p.order("eld 1", 6, sedd=seen)
    assert p.until(lambda m: "kastade" in m)["kastade"][0][:2] == [6, "eld 1"]
    p.ws.send(json.dumps({"op": "command", "a": ["fart 5"]}))        # en äldre sida: gäller som förut
    p.order("djup 90", 7)
    p.until(lambda m: 7 in m.get("kvitto", ()))
    assert given == ["kurs 090", "fart 5", "djup 90"]


def test_the_acknowledgement_is_no_order_and_ends_the_telling(server, stack, monkeypatch):  # noqa: F811
    monkeypatch.setattr(forbindelse, "LATE_S", 1.5)
    addr, srv = server
    p = Phone(stack, addr, {"op": "create", "room": "duell-ovning"})
    p.until(lambda m: "push" in m)
    seen = p.got[-1]["nr"]
    p.until(lambda m: m["nr"] >= seen + 4)
    p.order("eld 1", 6, sedd=seen)
    nr = p.until(lambda m: "kastade" in m)["nr"]
    assert srv.links.dropped
    p.ws.send(json.dumps({"op": "sedd", "sedd": nr}))
    p.until(lambda m: m["nr"] >= nr + 3)                              # förbindelsen lever
    assert not srv.links.dropped


def test_a_replaced_connection_gives_no_more_orders(server, stack, monkeypatch):  # noqa: F811
    addr, srv = server
    old = Phone(stack, addr, {"op": "create", "room": "duell-ovning"})
    hello = old.until(lambda m: "hello" in m)
    old.until(lambda m: "push" in m)
    given = _orders(monkeypatch, next(iter(srv.lobby.rooms.values())).room.games[0])
    join = {"op": "join", "code": hello["hello"]["code"], "token": hello["hello"]["token"], "ersatter": hello["forb"]}
    assert "redan en kapten" in Phone(stack, addr, join).until(lambda m: "error" in m)["error"]
    old.order("eld 1", 3)                                            # låg i den gamla ledningen
    time.sleep(0.3)
    old.ws.close()
    time.sleep(0.3)
    new = Phone(stack, addr, join)
    assert new.until(lambda m: "kastade" in m)["kastade"][0][:2] == [3, "eld 1"]
    assert "eld 1" not in given


def test_the_server_gives_a_sign_of_life_while_the_sea_waits_for_a_captain(server, stack, monkeypatch):  # noqa: F811
    monkeypatch.setattr(forbindelse, "LIFE_S", 1.0)
    addr, _ = server
    a = Phone(stack, addr, {"op": "create", "room": "duell-ovning"})
    code = a.until(lambda m: "hello" in m)["hello"]["code"]
    b = Phone(stack, addr, {"op": "join", "code": code})
    b.until(lambda m: "push" in m)
    b.ws.close()
    a.until(lambda m: ["K-119", "borta"] in m.get("push", {}).get("s", {}).get("seats", []))
    assert GRACE_S > 10
    n = len(a.got)
    a.until(lambda m: any(set(x) == {"nr"} for x in a.got[n:]))
    a.order("kurs 090", 8)                                           # havet står still: ordern gäller och kvitteras
    a.until(lambda m: 8 in m.get("kvitto", ()))


@pytest.mark.slow
def test_a_late_order_in_the_world_never_reaches_the_area(lobby, stack, monkeypatch):  # noqa: F811
    monkeypatch.setattr(forbindelse, "LATE_S", 1.5)
    addr, _, _ = lobby
    p = Phone(stack, addr, {"op": "enter", "area": "karibien", "player": new_key()})
    p.until(lambda m: "push" in m, timeout=60)
    p.order("kurs 135", 1)
    p.until(lambda m: 1 in m.get("kvitto", ()))
    seen = p.got[-1]["nr"]
    p.until(lambda m: m["nr"] >= seen + 4)
    p.order("kurs 200", 2, sedd=seen)
    assert p.until(lambda m: "kastade" in m)["kastade"][0][:2] == [2, "kurs 200"]
    p.order("fart 5", 3)
    p.until(lambda m: 3 in m.get("kvitto", ()))
    status = [m["push"]["views"]["status"] for m in p.got if "status" in m.get("push", {}).get("views", {})][-1]
    assert status["f"]["ordered_course"] == 135


@pytest.mark.slow
def test_a_hanging_area_gives_no_sign_of_life_and_no_old_shot(lobby, stack, monkeypatch):  # noqa: F811
    monkeypatch.setattr(forbindelse, "LIFE_S", 1.0)
    addr, srv, _ = lobby
    p = Phone(stack, addr, {"op": "enter", "area": "karibien", "player": new_key()})
    p.until(lambda m: "push" in m, timeout=60)
    p.order("kurs 135", 1)
    p.until(lambda m: 1 in m.get("kvitto", ()))
    pid = srv.areas.open["karibien"].proc.pid
    os.kill(pid, signal.SIGSTOP)
    try:
        time.sleep(0.5)
        p.order("kurs 222", 2)
        end = time.monotonic() + ALIVE_S + 1
        while time.monotonic() < end:
            with contextlib.suppress(TimeoutError):
                p.got.append(json.loads(p.ws.recv(timeout=0.1)))
        n = len(p.got)
        with pytest.raises(AssertionError):                          # lobbyn lever, men säger inte att havet gör det
            p.until(lambda m: len(p.got) > n, timeout=2.5)
    finally:
        os.kill(pid, signal.SIGCONT)
    assert p.until(lambda m: "kastade" in m)["kastade"][0][:2] == [2, "kurs 222"]
    p.order("fart 5", 3)
    p.until(lambda m: 3 in m.get("kvitto", ()))
    status = [m["push"]["views"]["status"] for m in p.got if "status" in m.get("push", {}).get("views", {})][-1]
    assert status["f"]["ordered_course"] == 135
