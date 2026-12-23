"""Båten till en annan webbläsare (SP2, `server/flytten.py`, docs/SERVER.md § 3). Säkerhetsgenomgångens fall har var sitt test:
gissning, återspelning, två som löser in samtidigt, loggning och omstart mitt i flytten."""
import asyncio
import contextlib
import gzip
import json
import os
import re
import threading
import time

import pytest
from websockets.sync.client import connect as ws_connect

from server import admin, flytten, granser, handelser
from server.app import HasBoat, NotMoved, Server
from server.flytten import (ALPHABET, BAD_CODE, CODE_S, MOVED_AWAY, NO_BOAT, NOT_SAVED, SAME_BROWSER, Codes, MovedKey, Moves, clean)
from server.granser import CODE_TRIES, CODE_TRY_S, CODES_PER_HOUR, TOO_MANY_CODES, TOO_MANY_TRIES, Guard
from server.lobby import LobbyError
from server.spelare import new_key, owner
from tests.test_omraden import ORIGIN, _until, lobby  # noqa: F401  (fixturen)

CODE = re.compile(r"([0-9A-HJKMNP-TV-Z]{5}-){3}[0-9A-HJKMNP-TV-Z]{5}")


class _Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


# ---------------------------------------------------------------------- koderna
def test_a_code_has_a_hundred_bits_and_forgives_how_it_is_written():
    codes = Codes()
    seen = {codes.issue(f"{i:064x}") for i in range(200)}
    assert len(seen) == 200 and all(CODE.fullmatch(c) for c in seen)
    assert len(ALPHABET) ** flytten.CODE_CHARS >= 2 ** 80                       # uppdragets krav; här 2^100
    code = codes.issue("a" * 64)
    assert codes.whose(code) == codes.whose(f"  {code.lower().replace('-', ' ')} ") == "a" * 64
    assert codes.whose(code.replace("0", "o").replace("1", "l")) == "a" * 64
    for bad in (None, 7, "", "x", code[:-1], code + "A", "Ä" * 20, "U" * 20, "A" * 10_000, ["a"]):
        assert codes.whose(bad) is None and (clean(bad) is None), bad


def test_a_code_lives_ten_minutes_and_only_the_latest_holds():
    clock = _Clock()
    codes = Codes(clock)
    first, other = codes.issue("a" * 64), codes.issue("b" * 64)
    second = codes.issue("a" * 64)
    assert codes.whose(first) is None and codes.whose(second) == "a" * 64 and codes.whose(other) == "b" * 64
    assert CODE_S == 600
    clock.t += CODE_S - 1
    assert codes.whose(second) == "a" * 64
    clock.t += 1
    assert codes.whose(second) is None
    codes.issue("c" * 64)
    assert len(codes) == 1                                                      # de gamla är glömda


def test_the_codes_are_kept_only_as_hashes():
    codes = Codes()
    code = codes.issue("a" * 64)
    assert code not in str(vars(codes)) and clean(code) not in str(vars(codes))


# ---------------------------------------------------------------------- filen
def test_the_owner_stays_the_same_and_only_the_latest_key_holds(tmp_path):
    keys = [new_key() for _ in range(4)]
    me = owner(keys[0])
    m = Moves(tmp_path)
    assert m.me(keys[0]) == me and m.moved_to(keys[0]) is None
    for old, new in zip(keys, keys[1:]):
        m.move(m.me(old), new)
        for x in (m, Moves(tmp_path)):                                          # också efter en omstart
            assert x.me(new) == x.moved_to(new) == me
            for gone in keys[:keys.index(new)]:
                with pytest.raises(MovedKey):
                    x.me(gone)
                assert x.mark(owner(gone)) == me and x.known(gone) and x.current(gone) is None
    text = (tmp_path / flytten.FILE).read_text()
    assert not any(k in text for k in keys)                                     # aldrig en nyckel
    assert oct((tmp_path / flytten.FILE).stat().st_mode & 0o777) == "0o600"
    with pytest.raises(ValueError):
        m.move("b" * 64, keys[0])                                               # en använd nyckel går aldrig att ge en båt


def test_an_unreadable_file_is_put_aside_and_never_written_over(tmp_path, capsys):
    (tmp_path / flytten.FILE).write_text("{halv")
    admin.Moves(tmp_path, tool=True)
    assert (tmp_path / flytten.FILE).exists()                                   # verktyget rör inget
    m = Moves(tmp_path)
    m.move("a" * 64, new_key())
    assert [p.read_text() for p in tmp_path.glob("flyttar-olasbar-*.json")] == ["{halv"]
    good = json.loads((tmp_path / flytten.FILE).read_text())
    good["flyttar"]["trasig"] = {"nu": 3}
    (tmp_path / flytten.FILE).write_text(json.dumps(good))
    assert list(Moves(tmp_path).rows) == ["a" * 64]                             # de andra raderna gäller
    assert "fel form" in capsys.readouterr().err


# ---------------------------------------------------------------------- gissning
def test_guessing_is_counted_per_address_before_the_code_is_tried():
    clock = _Clock()
    g = Guard(b"salt" * 8, clock)
    for _ in range(CODE_TRIES):
        g.code_try("a")
    for _ in range(3):
        with pytest.raises(LobbyError, match=TOO_MANY_TRIES):
            g.code_try("a")
    g.code_try("b")                                                             # en annan adress
    clock.t += CODE_TRY_S
    g.code_try("a")
    for _ in range(CODES_PER_HOUR):
        g.code_ask("a")
    with pytest.raises(LobbyError, match=TOO_MANY_CODES):
        g.code_ask("a")
    clock.t += 3601
    g.tend()
    assert g.size() == 0


# ---------------------------------------------------------------------- över nätet, med områdets process
@pytest.fixture
def boat(lobby, monkeypatch):  # noqa: F811
    """En båt i Karibien och spelarens nyckel; anslutningsgränsen är av (allt kommer från 127.0.0.1)."""
    monkeypatch.setattr(granser, "CONNECTIONS_PER_MIN", 1000)
    monkeypatch.setattr(granser, "NEW_KEYS_PER_HOUR", 1000)
    monkeypatch.setattr(granser, "KEYS_PER_NET", 1000)
    addr, srv, root = lobby
    key = new_key()
    with contextlib.ExitStack() as stack:
        ws, hello = _in(stack, addr, key)
        yield addr, srv, root, stack, key, ws, hello


def _ws(stack, addr):
    return stack.enter_context(ws_connect(f"ws://{addr}/k114", origin=ORIGIN, open_timeout=5, max_size=None))


def _ask(addr, **msg):
    with ws_connect(f"ws://{addr}/k114", origin=ORIGIN, open_timeout=5) as ws:
        ws.send(json.dumps(msg))
        return json.loads(ws.recv(timeout=40))


def _in(stack, addr, key, area="karibien", **more):
    ws = _ws(stack, addr)
    ws.send(json.dumps({"op": "enter", "area": area, "player": key, **more}))
    msg = json.loads(ws.recv(timeout=40))
    assert "hello" in msg, msg
    return ws, msg["hello"]


def _code(addr, key):
    return _ask(addr, op="flyttkod", player=key)["flyttkod"]["kod"]


def _last(ws):
    with contextlib.suppress(Exception):
        while True:
            msg = json.loads(ws.recv(timeout=20))
            if "error" in msg:
                return msg
    return None


@pytest.mark.slow
def test_the_boat_follows_the_new_browser_and_the_old_one_is_told(boat):
    addr, srv, root, stack, old, ws, hello = boat
    asked = _ask(addr, op="flyttkod", player=old)["flyttkod"]
    assert CODE.fullmatch(asked["kod"]) and asked["gar_ut_s"] == 600 and asked["bat"] == hello["name"]
    new = new_key()
    moved = _ask(addr, op="los_in", kod=asked["kod"], player=new)
    assert moved["flytt"]["omrade"] == "karibien" and moved["flytt"]["bat"] == hello["name"], moved
    told = _last(ws)                                                            # den gamla var ombord: ut, och får veta varför
    assert told == {"error": MOVED_AWAY, "flyttad": True}
    assert _ask(addr, op="enter", area="karibien", player=old) == {"error": MOVED_AWAY, "flyttad": True}
    assert _ask(addr, op="enter", area="clyde", player=old)["flyttad"] is True  # inte heller en ny båt med den
    assert _ask(addr, op="flyttkod", player=old)["flyttad"] is True             # och ingen kod tillbaka
    _, again = _in(stack, addr, new)
    assert again["name"] == hello["name"] and again["new_boat"] is False and again["player"] == new
    assert srv.keys.me(new) == owner(old)
    rows = list(handelser.read(handelser.files(root)))
    assert {r["spelare"] for r in rows if r.get("spelare")} == {owner(old)[:16]}        # samma märke i loggen före och efter
    assert [r["skal"] for r in rows if r["slag"] == "ut"] == ["flyttad"]
    back = new_key()                                                            # och tillbaka igen, med en ny nyckel
    assert "flytt" in _ask(addr, op="los_in", kod=_code(addr, new), player=back)
    assert srv.keys.me(back) == owner(old)


@pytest.mark.slow
def test_a_guessed_code_gets_nothing_and_the_address_is_stopped(boat):
    addr, srv, _, _, key, _, _ = boat
    code = _code(addr, key)
    for i in range(CODE_TRIES):
        guess = "-".join([ALPHABET[i] * 5] * 4)
        assert _ask(addr, op="los_in", kod=guess, player=new_key()) == {"error": BAD_CODE, "nej": True}
    late = new_key()
    assert _ask(addr, op="los_in", kod=code, player=late)["error"] == TOO_MANY_TRIES    # också den rätta koden, härifrån
    assert srv.keys.rows == {} and srv.codes.whose(code) == owner(key)          # … men koden gäller, från en annan adress


@pytest.mark.slow
def test_a_code_played_again_gives_nothing(boat):
    addr, srv, _, _, key, _, _ = boat
    code, first, thief = _code(addr, key), new_key(), new_key()
    assert "flytt" in _ask(addr, op="los_in", kod=code, player=first)
    assert _ask(addr, op="los_in", kod=code, player=thief)["error"] == BAD_CODE
    assert _ask(addr, op="los_in", kod=code, player=key)["error"] == BAD_CODE   # inte heller den gamla webbläsaren
    assert srv.keys.current(thief) == owner(thief) and srv.keys.me(first) == owner(key)
    # svaret kom aldrig fram: samma nya nyckel får samma svar, med eller utan koden, och ingen annan
    for kod in (code, ""):
        assert _ask(addr, op="los_in", kod=kod, player=first)["flytt"]["omrade"] == "karibien"
    assert _ask(addr, op="los_in", kod="", player=thief)["error"] == BAD_CODE


@pytest.mark.slow
def test_two_who_redeem_at_once_only_one_gets_the_boat(boat):
    addr, srv, root, _, key, _, _ = boat
    code = _code(addr, key)
    news, got = [new_key() for _ in range(3)], {}                               # anslutningarna per adress är högst tre
    ready = threading.Barrier(len(news))

    def go(k):
        ready.wait(10)
        got[k] = _ask(addr, op="los_in", kod=code, player=k)
    srv.guard._conns.clear()
    boat[5].close()                                                             # ge plats åt alla tre
    assert _until(lambda: not srv.who)
    ts = [threading.Thread(target=go, args=(k,)) for k in news]
    [t.start() for t in ts]
    [t.join(60) for t in ts]
    won = [k for k in news if "flytt" in got[k]]
    assert len(won) == 1 and all(got[k]["error"] == BAD_CODE for k in news if k not in won), got
    assert Moves(root).me(won[0]) == owner(key) and len(Moves(root).rows) == 1


@pytest.mark.slow
def test_neither_the_code_nor_a_key_is_ever_written_down(boat, capfd):
    addr, srv, root, _, key, _, _ = boat
    code, new = _code(addr, key), new_key()
    wrong = "-".join([ALPHABET[3] * 5] * 4)
    _ask(addr, op="los_in", kod=wrong, player=new)
    _ask(addr, op="los_in", kod={"kod": code}, player=new)
    _ask(addr, op="flyttkod", player=code + "å")                                # koden på fel plats
    real = srv.keys.move
    srv.keys.move = lambda me, k: (_ for _ in ()).throw(RuntimeError(f"{code} {k}"))    # ett fel vars text har båda
    assert _ask(addr, op="los_in", kod=code, player=new)["error"] == "felaktigt meddelande"
    srv.keys.move = real
    assert "flytt" in _ask(addr, op="los_in", kod=code, player=new)
    out = capfd.readouterr()
    assert "flytten: RuntimeError" in out.err
    texts = [out.out, out.err]
    for p in root.rglob("*"):
        if p.is_file():
            data = p.read_bytes()
            texts.append((gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data).decode())
    assert len(texts) > 5
    for secret in (code, clean(code), wrong, clean(wrong), key, new):
        assert not any(secret in t for t in texts), "en hemlighet står i en fil eller i serverns logg"
    slag = [r["slag"] for r in handelser.read(handelser.files(root, "lobby"))]
    assert [s for s in slag if s.startswith("flytt")] == ["flyttkod", "flytt"]                                        # att det hände står där


def test_a_restart_before_or_after_the_write_leaves_one_browser_with_the_boat(tmp_path, monkeypatch):
    """Flytten är en enda atomär skrivning: dör servern före den gäller den gamla nyckeln (och koden är borta), efter den den nya."""
    old, new = new_key(), new_key()
    srv = Server(data=tmp_path)
    code = srv.codes.issue(owner(old))

    def dies(src, dst):
        raise KeyboardInterrupt                                                 # processen dör när den nya filen skrivits men inte bytts
    with monkeypatch.context() as m:
        m.setattr(flytten.os, "replace", dies)
        with pytest.raises(KeyboardInterrupt):
            srv.keys.move(owner(old), new)
    up = Server(data=tmp_path)
    assert up.keys.me(old) == owner(old) and up.keys.moved_to(new) is None
    assert up.codes.whose(code) is None                                         # koden överlever inte omstarten: begär en ny
    up.keys.move(owner(old), new)                                               # … och nu dör den strax efter
    again = Server(data=tmp_path)
    assert again.keys.moved_to(new) == owner(old) and again.keys.current(old) is None
    assert asyncio.run(again._move_here({"player": new, "kod": ""}, "a", "n")) == {"flytt": {}}     # svaret fås på nytt


@pytest.mark.slow
def test_a_disk_that_is_full_moves_nothing_and_the_code_still_holds(boat, monkeypatch):
    addr, srv, _, _, key, _, _ = boat
    code, new = _code(addr, key), new_key()

    def full(self, rows):
        raise OSError(28, "disken är full")
    with monkeypatch.context() as m:
        m.setattr(Moves, "_write", full)
        assert _ask(addr, op="los_in", kod=code, player=new)["error"] == NOT_SAVED
    assert srv.keys.me(key) == owner(key) and srv.areas.boats() == 1            # den gamla är kvar ombord
    assert "flytt" in _ask(addr, op="los_in", kod=code, player=new)


@pytest.mark.slow
def test_a_ban_follows_the_boat_and_the_tool_knows_both_keys(boat):
    addr, srv, root, _, old, _, _ = boat
    code, new = _code(addr, old), new_key()
    assert admin.who_hash(new, root) == owner(new)
    srv.bans.add("spelare", owner(old)[:16], 3600, "")
    assert _ask(addr, op="flyttkod", player=old)["error"].startswith("spärrad")
    assert _ask(addr, op="los_in", kod=code, player=new)["error"].startswith("spärrad")
    srv.bans.lift(owner(old)[:16])
    assert "flytt" in _ask(addr, op="los_in", kod=code, player=new)
    srv.bans.add("spelare", owner(old)[:16], 3600, "")
    assert _ask(addr, op="enter", area="karibien", player=new)["error"].startswith("spärrad")
    assert admin.who_hash(new, root) == admin.who_hash(old, root) == owner(old)


@pytest.mark.slow
def test_a_browser_with_a_boat_of_its_own_is_asked_first(boat):
    addr, srv, _, stack, key, ws, hello = boat
    ws.close()
    assert _until(lambda: not srv.areas.boats())
    mine = new_key()
    other, h2 = _in(stack, addr, mine, "clyde")
    other.close()
    assert _until(lambda: not srv.areas.boats())
    assert _ask(addr, op="flyttkod", player=new_key())["error"] == NO_BOAT
    code, new = _code(addr, key), new_key()
    assert _ask(addr, op="los_in", kod=code, player=new, forra=key)["error"] == SAME_BROWSER
    asks = _ask(addr, op="los_in", kod=code, player=new, forra=mine)
    assert asks["har"]["omrade"] == "clyde" and asks["har"]["bat"] == h2["name"]
    assert srv.keys.rows == {}                                                  # frågan flyttar inget
    done = _ask(addr, op="los_in", kod=code, player=new, forra=mine, lamna=True)
    assert done["flytt"]["bat"] == hello["name"]

    async def left():
        return await srv.areas.boat_of("clyde", owner(mine))
    assert asyncio.run(left()) is None


@pytest.mark.parametrize("restart", [False, True])
def test_a_lost_answer_never_takes_the_boat_he_got_since(tmp_path, monkeypatch, restart):
    """Svaret på flytten kom aldrig fram (eller servern dog efter skrivningen), och spelaren tog en ny båt under tiden: han frågas."""
    old, new, since = new_key(), new_key(), new_key()

    async def run():
        srv = Server(data=tmp_path)
        srv.codes.issue(owner(old))
        srv.keys.move(owner(old), new)                                          # flytten är skriven, svaret borta
        if restart:
            srv = Server(data=tmp_path)
        left, cleared = [], []
        boats = {owner(old): ("karibien", "B-59"), owner(since): ("clyde", "B-130")}

        async def elsewhere(me, key):
            return [HasBoat(*boats[me], False)] if me in boats else []

        async def give_up(key, me):
            left.append((key, me))

        async def clear(me, text, **more):
            cleared.append(me)
        monkeypatch.setattr(srv, "_elsewhere", elsewhere)
        monkeypatch.setattr(srv.areas, "give_up", give_up)
        monkeypatch.setattr(srv, "_clear", clear)
        ask = {"player": new, "kod": "", "forra": since}
        with pytest.raises(HasBoat) as e:
            await srv._move_here(ask, "a", "n")
        assert e.value.has["bat"] == "B-130" and left == cleared == []          # frågan rör inget
        out = await srv._move_here({**ask, "lamna": True}, "a", "n")
        assert out["flytt"]["bat"] == "B-59" and left == [("clyde", owner(since))] and cleared == [owner(since)]
        # utan båt, eller med samma nyckel redan bytt i webbläsaren: svaret genast
        for forra in (new_key(), new, old):
            assert (await srv._move_here({**ask, "forra": forra}, "a", "n"))["flytt"]["bat"] == "B-59"
        assert len(left) == 1
    asyncio.run(run())


def test_what_cannot_be_a_code_is_no_try_and_the_key_is_told_it_has_nothing(tmp_path):
    async def run():
        srv = Server(data=tmp_path)
        for kod in ["", "ABCDE", None, {"kod": 1}] * CODE_TRIES:
            with pytest.raises(NotMoved, match=BAD_CODE):
                await srv._move_here({"player": new_key(), "kod": kod}, "a", "n")
        for _ in range(CODE_TRIES):
            with pytest.raises(NotMoved, match=BAD_CODE):
                await srv._move_here({"player": new_key(), "kod": "ABCDE" * 4}, "a", "n")
        with pytest.raises(LobbyError, match=TOO_MANY_TRIES) as e:
            await srv._move_here({"player": new_key(), "kod": "ABCDE" * 4}, "a", "n")
        assert not isinstance(e.value, NotMoved)
    asyncio.run(run())


def test_a_second_question_with_the_same_key_waits_for_the_first(tmp_path, monkeypatch):
    """Sidan slutade vänta och frågar igen medan flytten pågår: nej då hade fått webbläsaren att glömma nyckeln som strax har båten."""
    old, new = new_key(), new_key()

    async def run():
        srv = Server(data=tmp_path)
        code, slow = srv.codes.issue(owner(old)), asyncio.Event()

        async def elsewhere(me, key):
            await slow.wait()
            return [HasBoat("clyde", "B-59", False)]
        monkeypatch.setattr(srv, "_elsewhere", elsewhere)
        first = asyncio.create_task(srv._move_here({"player": new, "kod": code}, "a", "n"))
        await asyncio.sleep(0.01)
        again = asyncio.create_task(srv._move_here({"player": new, "kod": ""}, "a", "n"))
        await asyncio.sleep(0.01)
        assert not again.done()
        slow.set()
        assert (await first) == (await again) and srv.keys.me(new) == owner(old) and not srv._choosing
    asyncio.run(run())


def test_the_file_survives_an_older_server_and_says_nothing_about_the_player(tmp_path):
    """Läggs en äldre version tillbaka läser den inte filen: den gamla nyckeln gäller då igen, och filen står kvar."""
    m = Moves(tmp_path)
    m.move("a" * 64, new_key())
    row = json.loads((tmp_path / flytten.FILE).read_text())["flyttar"]["a" * 64]
    assert set(row) == {"nu", "gamla", "t"} and abs(row["t"] - time.time()) < 5
    assert os.listdir(tmp_path) == [flytten.FILE]
