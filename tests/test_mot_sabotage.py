"""Mekaniken mot sabotage i spelet (planens A3, kaptenens beslut 2026-12-20): den som sänkt en egen båt väntar på en ny
och spärras andra gången på ett dygn (`server/hemkallade.py`, lobbyn i `server/app.py`), takten bestäms inte av den som
inte ger order eller ensam håller havet under tid 5 (`sim/net.py`, `Room.scale`), och den som inte rört något på 20 min
lämnar befälet åt starpom (`server/omrade.py`, `Area._idle`). Allt på den egna datorn."""
import asyncio
import contextlib
import json
import re
import threading
import time
from pathlib import Path

import pytest
from websockets.sync.client import connect as ws_connect

from server import handelser
from server.app import BOAT_ENDED, Server, banned_text, recalled_text, run
from server.hemkallade import BAN_REASON, BAN_S, WAIT_S, WINDOW_S, Recalls
from server.omrade import IDLE_LEFT, SEA_OVER, Area, area_path
from server.spelare import new_key, owner
from sim.net import (HOLD_FLOOR, HOLD_MAX_S, IDLE_LEAVE_S, IDLE_SCALE_S, SHARED_SCALE_CAP, Room, is_presence,
                     order_text)

ORIGIN = "https://thohig.github.io"
ADDR = "a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6"
ROOT = Path(__file__).resolve().parents[1]


def _cmd(text):
    return json.dumps({"op": "command", "a": [text]})


def _two():
    room = Room("duell-ovning", 4)
    a, b = room.take(), room.take()
    return room, a, b


def _wish(room, a_scale, b_scale):
    ga, gb = room.games
    ga.time_scale, gb.time_scale = a_scale, b_scale


def _real(room, seconds, keep=(), every=60.0):
    """Rummets klocka `seconds` verkliga sekunder framåt; kaptenerna i `keep` ger en order var `every` sekund."""
    gone = 0.0
    while gone < seconds:
        for s in keep:
            s.handle(_cmd("läget"))
        room.advance(every)
        gone += every


# ---------------------------------------------------------------------- (2) takten
def test_a_captain_without_orders_for_five_minutes_does_not_set_the_pace():
    room, a, b = _two()
    _wish(room, 1, 10)
    assert room.scale() == 1                                  # den lägsta önskan
    _real(room, IDLE_SCALE_S - 60, keep=[b])
    _wish(room, 1, 10)
    assert room.scale() == 1                                  # fyra minuter utan order: räknas än
    _real(room, 120, keep=[b])
    _wish(room, 1, 10)
    assert room.scale() == 10                                 # fem: räknas inte
    a.handle(_cmd("kurs 090"))
    assert room.scale() == 1                                  # en order: räknas igen
    _real(room, IDLE_SCALE_S + 60)                            # ingen ger order: alla räknas, som förut
    _wish(room, 1, 10)
    assert room.scale() == 1


def test_a_mark_or_the_presence_is_no_order_for_the_pace():
    room, a, b = _two()
    room.journal, room.marks = [], []                         # som i världens områden: `fel` är en markering
    _real(room, IDLE_SCALE_S + 60, keep=[b])
    a.handle(_cmd("fel något"))
    a.touch()
    _wish(room, 1, 10)
    assert room.scale() == 10 and a.untouched_s == 0


def test_nobody_holds_the_sea_under_time_five_for_more_than_ten_minutes_when_the_others_want_higher():
    room, a, b = _two()
    _wish(room, 1, 10)
    _real(room, HOLD_MAX_S - 60, keep=[a, b])
    _wish(room, 1, 10)
    room.advance(0.0)
    assert room.scale() == 1 and not a.lifted
    _real(room, 120, keep=[a, b])
    _wish(room, 1, 10)
    room.advance(0.0)
    assert a.lifted and room.scale() == HOLD_FLOOR             # tid 5, inte de andras 10
    _wish(room, 5, 10)
    room.advance(0.0)
    assert not a.lifted and room.scale() == 5                 # han vill själv 5: inget att lyfta
    _wish(room, 1, 1)
    room.advance(0.0)
    assert not a.lifted and room.scale() == 1                 # de andra vill inte högre


def test_the_journal_notes_the_lift_for_the_replay():
    room, a, b = _two()
    room.journal = []
    _wish(room, 2, 10)
    _real(room, HOLD_MAX_S + 60, keep=[a, b])
    _wish(room, 2, 10)
    room.advance(0.0)
    assert [r[2:] for r in room.journal if r[3] == "lyft"] == [[0, "lyft", HOLD_FLOOR]]


def test_two_captains_together_may_hold_the_sea_and_one_alone_is_unchanged():
    room = Room("duell-ovning", 4)
    a = room.take()
    room.games[0].time_scale = 1
    _real(room, HOLD_MAX_S + 120, keep=[a])
    room.games[0].time_scale = 1
    assert room.scale() == 1 and not a.lifted                 # ensam: hans takt (ensamspelet i workern som förut)
    assert SHARED_SCALE_CAP >= HOLD_FLOOR


def test_a_captain_who_wants_higher_but_gives_no_orders_still_counts_against_the_one_holding_the_sea():
    """Granskningen av A3: B ber om tid 10 och tiger sedan; A håller havet i tid 1 med en order var 4:e minut. Efter 5
    min räknas B inte i takten, men hans önskan räknas mot A: efter 10 min är A lyft till tid 5."""
    room, a, b = _two()
    b.handle(_cmd("tid 10"))
    t = 0.0
    while t < HOLD_MAX_S - 120:
        _wish(room, 1, 10)
        _real(room, 240, keep=[a])
        t += 240
    _wish(room, 1, 10)
    room.advance(0.0)
    assert not a.lifted and room.scale() == 1                 # åtta minuter: han håller än
    _real(room, 240, keep=[a])
    _wish(room, 1, 10)
    room.advance(0.0)
    assert a.lifted and room.scale() == HOLD_FLOOR             # tolv: lyft, fast B inte gett någon order på 11 min


def test_two_captains_at_one_hold_the_sea_against_a_third_who_wants_ten(tmp_path):
    area = _area(tmp_path)                                    # tre båtar: ett av världens områden
    for c in (1, 2, 3):
        area.enter(c, new_key(), ADDR)
    room = area.room
    a, b, c = (area.conns[c] for c in (1, 2, 3))
    for g, w in zip(room.games, (1, 1, 10)):
        g.time_scale = w
    _real(room, HOLD_MAX_S + 120, keep=[a, b, c])
    for g, w in zip(room.games, (1, 1, 10)):
        g.time_scale = w
    room.advance(0.0)
    assert room.scale() == 1 and not a.lifted and not b.lifted    # två tillsammans: ingen ensam håller havet


def test_an_alarm_that_lowers_the_pace_counts_as_an_order_for_the_hunted_captain():
    """En jagad kapten som tiger: larmet sänker hans takt till 1, och det räknas som en order (han räknas i 5 min
    efter larmet, och lyftet efter 10 min gäller honom som alla andra)."""
    room, a, b = _two()
    _wish(room, 10, 10)
    _real(room, IDLE_SCALE_S + 60, keep=[b])                  # A tiger
    room.games[0].set_time_scale(1, "larm")                   # som `Game` vid ett larm
    room.advance(0.0)
    assert room.scale() == 1                                  # larmet: han räknas igen
    _real(room, IDLE_SCALE_S - 60, keep=[b])
    _wish(room, 1, 10)
    assert room.scale() == 1                                  # fyra minuter efter larmet: räknas än
    _real(room, 120, keep=[b])
    _wish(room, 1, 10)
    assert room.scale() == 10                                 # sex: tiger han räknas han inte


def test_presence_is_only_the_small_message_and_never_an_order():
    assert is_presence('{"op": "narvaro"}') and is_presence(b'{"op":"narvaro"}')
    assert not is_presence(_cmd("narvaro")) and not is_presence("[") and not is_presence('"narvaro"')
    assert not is_presence('{"op": "narvaro", "x": "' + "a" * 100 + '"}')
    with pytest.raises(ValueError):
        order_text('{"op": "narvaro"}')


# ---------------------------------------------------------------------- (3) borta i 20 minuter
def _area(tmp_path):
    return Area("karibien", area_path(tmp_path, "karibien"), seed=3, now=0.0)


def test_a_captain_who_touched_nothing_for_twenty_minutes_leaves_the_boat_to_starpom(tmp_path):
    a = _area(tmp_path)
    k1, k2 = new_key(), new_key()
    a.enter(1, k1, ADDR)
    a.enter(2, k2, ADDR)
    s1, s2 = a.conns[1], a.conns[2]
    now = 0.0
    out = []
    while now < IDLE_LEAVE_S + 120:
        now += 120.0
        if int(now) % 600 == 0:
            a.touch(2)                                        # den andra rör en tangent ibland, utan order
        out += a.frame(now)
    assert (1, "e", IDLE_LEFT) in out and 1 not in a.conns
    assert 2 in a.conns and not any(c == 2 and k == "e" for c, k, _ in out)
    assert s1.who == "starpom" and s2.who == "kapten"
    assert a.room.games[s1.n].status().command == "starpom"
    rows = list(handelser.read(handelser.files(tmp_path, "karibien")))
    assert [r.get("skal") for r in rows if r["slag"] == "ut"] == ["overksam"]
    hello = [json.loads(t) for c, k, t in a.enter(3, k1, ADDR) if k == "o" and t.startswith('{"hello"')]
    assert hello and hello[0]["hello"]["boat"] == s1.n and not hello[0]["hello"]["new_boat"]   # båten väntade


def test_an_order_or_a_mark_is_touching(tmp_path):
    a = _area(tmp_path)
    a.enter(1, new_key(), ADDR)
    now = 0.0
    while now < IDLE_LEAVE_S * 2:
        now += 120.0
        if int(now) % 600 == 0:
            a.message(1, _cmd("läget" if int(now) % 1200 else "fel prov"))
        assert all(k != "e" for _, k, _ in a.frame(now))
    assert 1 in a.conns


# ---------------------------------------------------------------------- (1) hemkallad för en sänkt egen båt
def test_the_area_tells_the_lobby_who_was_recalled_for_sinking_an_own_boat(tmp_path):
    a = _area(tmp_path)
    key = new_key()
    a.enter(1, key, ADDR)
    world = a.room.games[0].world
    shooter = a.conns[1]
    world.end("own_boat_sunk", boat=a.room.games[shooter.n].boat.id, cause="prov")
    out = a.frame(1.0)
    assert (-1, "h", json.dumps({"spelare": owner(key)})) in out
    assert not any(k == "h" for _, k, _ in a.frame(2.0))       # en gång
    rows = [r for r in handelser.read(handelser.files(tmp_path, "karibien")) if r["slag"] == "hemkallad"]
    assert len(rows) == 1 and rows[0]["skal"] == "egen_bat" and rows[0]["spelare"] == owner(key)[:16]
    a.save()
    b = Area("karibien", area_path(tmp_path, "karibien"), seed=3, now=0.0)
    assert not any(k == "h" for _, k, _ in b.frame(1.0))       # det som redan hänt när området öppnas skrivs inte


def test_a_recalled_player_waits_half_an_hour_and_twice_in_a_day_is_banned_a_day(tmp_path):
    clock = [1_000_000.0]
    r = Recalls(tmp_path, clock=lambda: clock[0])
    h = owner(new_key())
    assert r.wait_until(h) is None
    assert r.add(h) == 1 and r.wait_until(h) == clock[0] + WAIT_S
    clock[0] += WAIT_S
    assert r.wait_until(h) is None
    assert Recalls(tmp_path, clock=lambda: clock[0]).times[h]          # efter en omstart
    clock[0] += WINDOW_S
    assert r.add(h) == 1                                               # mer än ett dygn sedan: den första är glömd
    clock[0] += 3600
    assert r.add(h) == 2
    assert oct((tmp_path / "hemkallade.json").stat().st_mode & 0o777) == "0o600"


def test_the_lobby_bans_the_key_the_second_time_and_says_why(tmp_path):
    srv = Server(data=tmp_path, salt=b"s" * 32)
    h = owner(new_key())
    srv._recalled(h)
    assert srv.bans.match("spelare", h) is None and srv.recalls.wait_until(h) is not None
    srv._recalled(h)
    ban = srv.bans.match("spelare", h)
    assert ban is not None and abs(ban.till - ban.satt - BAN_S) < 1 and ban.skal == BAN_REASON
    assert banned_text(ban).endswith(f": {BAN_REASON}")
    rows = list(handelser.read(handelser.files(tmp_path, "lobby")))
    assert [(r["slag"], r.get("auto")) for r in rows] == [("sparr", True)]
    assert h not in json.dumps(rows) and rows[0]["vem"] == h[:16]
    t = recalled_text(1_000_000.0)
    assert t.startswith("hemkallad till Poljarnyj") and "(UTC)" in t


def test_the_automatic_ban_never_shortens_a_longer_ban_by_the_administrator(tmp_path):
    srv = Server(data=tmp_path, salt=b"s" * 32)
    h = owner(new_key())
    srv._recalled(h)
    srv.bans.add("spelare", h[:16], 7 * 86400, "administratören")    # `k114-admin spärra <hash ur loggen> 7d`
    srv._recalled(h)
    assert len(srv.bans.bans) == 1
    ban = srv.bans.match("spelare", h)
    assert abs(ban.till - ban.satt - 7 * 86400) < 1 and ban.skal == "administratören"
    srv.bans.lift(h)
    srv.bans.add("spelare", h[:16], 3600, "en timme")                 # en kortare: dygnet gäller
    srv._recalled(h)
    ban = srv.bans.match("spelare", h)
    assert abs(ban.till - ban.satt - BAN_S) < 1 and ban.skal == BAN_REASON


class _Ws:
    close_code = 1008
    def __init__(self):
        self.sent, self.closed = [], None

    async def send(self, text):
        self.sent.append(text)

    async def close(self, code=1000, reason=""):
        self.closed = code


def test_only_the_idle_close_skips_the_wait_and_other_errors_keep_it(tmp_path):
    srv = Server(data=tmp_path, salt=b"s" * 32)

    async def tell(c, text):
        await srv._deliver(c, "e", text)
        await srv.settle()                      # felet går genom anslutningens kö, och sedan stängs den
    for c, text in ((1, "felaktigt meddelande"), (2, SEA_OVER), (3, IDLE_LEFT)):
        srv.area_conns[c] = ws = _Ws()
        asyncio.run(tell(c, text))
        assert json.loads(ws.sent[0])["error"] == text and ws.closed == 1008
    assert srv._area_closed == {3}


def test_the_client_gives_up_on_these_answers_and_does_not_retry():
    """Klientens slutgiltiga fel (`web/client/src/anslutning.ts`) börjar som serverns texter."""
    src = (ROOT / "web/client/src/anslutning.ts").read_text()
    block = src[src.index("const SLUTGILTIGA"):src.index("];", src.index("const SLUTGILTIGA"))]
    prefixes = re.findall(r'"([^"]+)"', block)
    for text in (recalled_text(1_000_000.0), IDLE_LEFT, BOAT_ENDED):
        assert any(text.startswith(p) for p in prefixes), text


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
    yield f"127.0.0.1:{box['port']}", srv
    loop = box["loop"]
    loop.call_soon_threadsafe(lambda: [t.cancel() for t in asyncio.all_tasks(loop)])
    th.join(15)


@pytest.mark.slow
def test_over_the_net_the_presence_keeps_the_connection_and_a_recalled_player_gets_the_answer(lobby):
    addr, srv = lobby
    key = new_key()
    with contextlib.ExitStack() as stack:
        ws = stack.enter_context(ws_connect(f"ws://{addr}/k114", origin=ORIGIN, open_timeout=5, max_size=None))
        ws.send(json.dumps({"op": "enter", "area": "karibien", "player": key}))
        assert "hello" in json.loads(ws.recv(timeout=30))
        for _ in range(3):
            ws.send(json.dumps({"op": "narvaro"}))
        ws.send(_cmd("läget"))
        end = time.monotonic() + 5
        while time.monotonic() < end:                       # sändningarna går vidare: ingen stängning
            msg = json.loads(ws.recv(timeout=5))
            assert "error" not in msg
    srv._recalled(owner(key))                               # som när områdets process sagt till (ramen `h`)
    with ws_connect(f"ws://{addr}/k114", origin=ORIGIN, open_timeout=5, max_size=None) as ws:
        ws.send(json.dumps({"op": "enter", "area": "karibien", "player": key}))
        msg = json.loads(ws.recv(timeout=30))
        assert msg["error"].startswith("hemkallad till Poljarnyj")


@pytest.mark.slow
def test_over_the_net_an_own_boat_sunk_in_the_area_process_recalls_the_player_in_the_lobby(lobby):
    """Hela vägen: `OwnBoatSunk` i områdets egen process, ramen `h` genom `AreaProcess._read`, och lobbyns väntan."""
    addr, srv = lobby
    root = srv.areas.root
    a = Area("karibien", area_path(root, "karibien"), seed=3, now=0.0)
    k1, k2 = new_key(), new_key()
    a.enter(1, k1, ADDR)
    a.enter(2, k2, ADDR)
    games = a.room.games
    shooter, victim = games[a.conns[1].n], games[a.conns[2].n]
    world = shooter.world
    world.mission.setdefault("boats_torpedoed", {})[victim.boat.id] = (shooter.boat.id, world.time)
    a.leave(1, grace=False)
    a.leave(2, grace=False)
    a.save()
    with ws_connect(f"ws://{addr}/k114", origin=ORIGIN, open_timeout=5, max_size=None) as ws:
        ws.send(json.dumps({"op": "enter", "area": "karibien", "player": k1}))
        assert "hello" in json.loads(ws.recv(timeout=30))
        ws.send(_cmd("tid 10"))
        end = time.monotonic() + 120
        while srv.recalls.wait_until(owner(k1)) is None and time.monotonic() < end:
            with contextlib.suppress(TimeoutError):
                ws.recv(timeout=1)
    assert srv.recalls.wait_until(owner(k1)) is not None
    assert srv.recalls.wait_until(owner(k2)) is None
