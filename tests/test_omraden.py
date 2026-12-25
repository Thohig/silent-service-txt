"""Världens områden på servern (`server/omrade.py`, M5.1): ett område öppnas ur sin sparfil eller ett frö, båtarna går
in och ut, och när den sista gått sparas det och stängs; nästa gång går världen vidare där den stod. Över nätet:
lobbyn startar en process per område och stänger den när den sista båten gått."""
import asyncio
import contextlib
import json
import subprocess
import sys
import threading
import time
import urllib.request

import pytest
from websockets.sync.client import connect as ws_connect

from server.app import Server, run
from server import sparande
from server.omrade import (BOATS, FORMAT, MAX_WORLD_BOATS, SAVE_EVERY_GAME_S, SAVE_MIN_REAL_S, Area, area_path, frame,
                           read_frame)
from sim.epok import AGREEMENT_W, END_W, ENDING_S
from server.spelare import NO_KEY, new_key, owner, valid_key
from sim.remote import PushGame

ORIGIN = "https://thohig.github.io"
KEY = "spelarens-nyckel-0123456789"         # klienten skapar nyckeln och sparar den innan den går in


def _cmd(text):
    return json.dumps({"op": "command", "a": [text]})


def _run(area, game_s, start=0.0):
    """Klockan tills området gått `game_s` spelsekunder (i tid 10); verklig tid tillbaka."""
    g = area.room.games[0]
    end, now = g.now + game_s, start
    while g.now < end:
        now += 2.0
        for c in list(area.conns):
            area.touch(c)                        # kaptenerna är vid skärmen (planens A3: annars starpom efter 20 min)
        area.frame(now)
    return now


def test_an_area_is_saved_and_goes_on_where_it_stood(tmp_path):
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=7, now=0.0)
    out = a.enter(1, KEY)
    hello = json.loads(out[0][2])["hello"]
    assert out[0][:2] == (1, "o") and hello["area"] == "karibien" and hello["code"] == ""
    assert hello["player"] == KEY and hello["token"] == ""                 # spelarens nyckel, inte platsens
    assert hello["new_boat"]
    assert len(out) == 2 and json.loads(out[1][2])["push"]["views"]          # hälsningen och hela läget
    a.message(1, _cmd("kurs 090"))
    a.message(1, _cmd("tid 10"))
    _run(a, 120)
    g = a.room.games[0]
    t, pos = g.now, (g.boat.state.x, g.boat.state.y)
    a.leave(1)
    assert a.empty and a.frame(1e6) == []                                    # ingen kapten: världen står still
    assert g.now == t
    a.save()
    state = sparande.read(path)
    assert state["format"] == FORMAT and state["seed"] == 7 and state["seats"][0]["owner"] == owner(hello["player"])
    assert hello["player"] not in json.dumps(state)                        # nyckeln själv sparas aldrig
    assert sorted(p.name for p in path.parent.iterdir() if p.is_file()) == \
        sorted([path.name, "karibien.lage.json"])                           # ingen tillfällig fil kvar, och läget (5.6)

    b = Area("karibien", path, seed=99, now=0.0)                             # fröet gäller bara ett nytt hav
    h = b.room.games[0]
    assert b.room.seed == 7 and h.now == t and (h.boat.state.x, h.boat.state.y) == pos
    assert h.status().ordered_course == 90
    out = b.enter(5, player=hello["player"])                                 # nyckeln tar tillbaka båten
    assert json.loads(out[0][2])["hello"]["player"] == hello["player"] and not json.loads(out[0][2])["hello"]["new_boat"]
    assert b.enter(6, player=hello["player"])[0][1:] == ("e", "båten har redan en kapten")
    other = json.loads(b.enter(7, new_key())[0][2])["hello"]                # en annan spelare: en båt av sina egna
    assert other["boat"] == 1 and other["new_boat"]


def test_the_saved_area_runs_on_as_if_it_never_stopped(tmp_path):
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=3, now=0.0)
    a.enter(1, KEY)
    a.message(1, _cmd("tid 10"))
    _run(a, 60)
    a.save()
    b = Area("karibien", path, seed=3, now=0.0)
    ga, gb = a.room.games[0], b.room.games[0]
    ra, rb = [], []
    for _ in range(600):
        ra += ga.tick()
        rb += gb.tick()
    assert gb.now == ga.now and [(r.t_due, r.type, r.data) for r in rb] == [(r.t_due, r.type, r.data) for r in ra]
    assert [(v.id, v.state.x, v.state.y) for v in gb.world.contacts] == \
        [(v.id, v.state.x, v.state.y) for v in ga.world.contacts]


def test_an_area_closed_while_captains_play_goes_on_when_one_comes_back(tmp_path):
    """Området stängs med två kaptener ombord (lobbyn stängs eller driftsätts: sparas utan `leave`). Kommer bara den ene
    tillbaka tar starpom den andres båt och havet går; förut stod det still tills båda kommit (V3-granskningen)."""
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=5, now=0.0)
    a.enter(1, KEY)
    a.enter(2, "spelarens-nyckel-abcdefghij")
    _run(a, 50)
    a.save()                                                                # `close`: ingen `leave` före
    b = Area("karibien", path, seed=5, now=0.0)
    b.enter(1, KEY)
    t0 = b.room.games[0].now
    _run(b, 100)
    assert b.room.games[0].now - t0 >= 100 and b.room.manned
    back, gone = b.room.seats[0], b.room.seats[1]
    assert back.connected and not back.starpom                              # den som kom tillbaka har befälet
    assert gone.claimed and gone.starpom and not gone.connected
    assert [r[2:4] for r in b.room.journal if r[0] > a.room.journal_seq and r[3] != "kapten"][:3] == [[0, "in"], [1, "ut"], [1, "starpom"]]


def test_a_finished_patrol_starts_a_new_sea(tmp_path):
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=4, now=0.0)
    a.enter(1, KEY)
    a.room.games[0].world.end("patrol_end")                                 # världens patrull är slut (tiden)
    a.leave(1)
    a.save()
    b = Area("karibien", path, seed=11, now=0.0)
    assert b.room.seed == 11 and not b.room.over and b.room.games[0].now == 0
    assert not path.exists() and b.epoch == 2 and b.why == "havet"
    assert [p.name for p in (path.parent / "arkiv").iterdir()][0].startswith("karibien-epok1-")


def test_an_unreadable_save_starts_a_new_sea_and_an_old_key_takes_a_free_boat(tmp_path):
    path = area_path(tmp_path, "karibien")
    path.parent.mkdir(parents=True)
    path.write_text('{"format": "k114-omrade", "version": 999}')
    a = Area("karibien", path, seed=2, now=0.0)
    assert a.room.seed == 2 and not path.exists() and a.epoch == 2 and a.why == "driftsattning"
    out = a.enter(1, player="nyckel-till-ett-gammalt-hav")                  # samma nyckel, en ny båt
    assert out[0][1] == "o" and json.loads(out[0][2])["hello"]["player"] == "nyckel-till-ett-gammalt-hav"


def test_a_sunk_or_finished_boat_gives_the_same_key_a_new_boat_in_the_same_sea(tmp_path):
    """Varje båt slutar för sig (M5.4): kaptenen som avbrutit patrullen får en ny båt i samma hav, och den gamla
    är ur havet."""
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=4, now=0.0)
    key = json.loads(a.enter(1, KEY)[0][2])["hello"]["player"]
    a.message(1, _cmd("avbryt patrullen bekräftat"))
    assert a.room.games[0].over and not a.room.over and a.room.games[0].world.outcome is None
    a.leave(1)
    a.save()
    b = Area("karibien", path, seed=12, now=0.0)
    assert b.room.seed == 4 and b.owners[0] == owner(key) and b.room.seats[0].who == "slut"
    hello = json.loads(b.enter(1, player=key)[0][2])["hello"]
    assert hello["boat"] == 1 and hello["new_boat"] and b.owners[:2] == [owner(key), owner(key)]
    assert not b.room.games[1].over and b.room.in_sea == 1


def test_a_bad_message_is_an_error_for_that_connection_only(tmp_path):
    a = Area("karibien", area_path(tmp_path, "karibien"), seed=1, now=0.0)
    a.enter(1, KEY)
    assert a.message(1, '{"op": "tick"}') == [(1, "e", "felaktigt meddelande")]
    assert a.message(2, _cmd("kurs 010")) == []                               # ingen sådan anslutning


def test_a_message_that_is_no_object_is_an_error_for_that_connection_only(tmp_path):
    a = Area("karibien", area_path(tmp_path, "karibien"), seed=1, now=0.0)
    a.enter(1, KEY)
    for text in ("[]", "5", '"x"', "null", '{"op": "command", "a": 5}'):
        assert a.message(1, text) == [(1, "e", "felaktigt meddelande")]
    a.message(1, _cmd("kurs 010"))
    assert a.room.games[0].status().ordered_course == 10                     # området går vidare


def test_the_boat_belongs_to_the_players_key_and_to_no_other(tmp_path):
    a = Area("karibien", area_path(tmp_path, "karibien"), seed=1, now=0.0)
    key = json.loads(a.enter(1, KEY)[0][2])["hello"]["player"]
    a.message(1, _cmd("kurs 200"))
    a.leave(1)
    assert json.loads(a.enter(2, new_key())[0][2])["hello"]["boat"] == 1      # en ny spelare får inte den förres båt
    assert json.loads(a.enter(3, player="en-annan-spelares-nyckel")[0][2])["hello"]["boat"] == 2
    assert a.seen[0] is not None
    out = a.enter(4, player=key)                                             # ägaren får tillbaka den
    assert out[0][1] == "o" and a.room.games[0].status().ordered_course == 200
    assert json.loads(out[0][2])["hello"]["player"] == key


def test_without_a_key_nobody_gets_a_boat_and_the_area_stays_open(tmp_path):
    """Servern skapar aldrig nyckeln: en sida utan nyckel (gammal, cachad), en flik som stängs innan hälsningen eller
    en klient som bara skickar `enter` får ingen båt, och båten väntar på den som har en nyckel (granskningen av 5.2)."""
    a = Area("karibien", area_path(tmp_path, "karibien"), seed=1, now=0.0)
    for bad in ("", "kort", "x" * 65, "ä" * 20, "nyckel med mellanslag!!", 12345, None):
        assert valid_key(bad) is None
        assert a.enter(1, bad) == [(1, "e", NO_KEY)]
        a.leave(1)
    assert a.owners == [None] * BOATS and a.empty
    assert a.enter(2, KEY)[0][1] == "o" and a.owners[0] == owner(KEY)


def test_an_area_saved_before_the_players_key_is_migrated(tmp_path, monkeypatch):
    monkeypatch.setattr("server.omrade.EPOCH", 1)           # filen är från kodens första epok, som migreringen skriver
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=5, now=0.0)
    a.enter(1, KEY)
    a.leave(1)
    state = a.to_state()                                                    # som 5.1 sparade: platsens nyckel
    state["version"] = 1
    state["seats"] = [{"token": "platsens-gamla-nyckel", "claimed": True, "starpom": False}]
    sparande.write(path, state)
    b = Area("karibien", path, seed=5, now=0.0)
    assert b.owners[0] == owner("platsens-gamla-nyckel") and b.room.seats[0].claimed
    assert json.loads(b.enter(2, new_key())[0][2])["hello"]["boat"] == 1     # inte den gamla nyckelns båt
    assert b.enter(3, player="platsens-gamla-nyckel")[0][1] == "o"          # den gamla nyckeln tar tillbaka båten


def test_the_hello_never_carries_the_seed_of_the_sea(tmp_path):
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=7, now=0.0)
    hello = json.loads(a.enter(1, KEY)[0][2])["hello"]
    assert hello["seed"] == a.public and a.public != 7                       # telegrammets nummer, inte fröet
    a.leave(1)
    a.save()
    b = Area("karibien", path, seed=7, now=0.0)
    again = json.loads(b.enter(1, player=hello["player"])[0][2])["hello"]
    assert again["seed"] == a.public                                         # samma nummer när havet går vidare


def test_the_area_is_saved_during_play(tmp_path):
    a = Area("karibien", area_path(tmp_path, "karibien"), seed=1, now=0.0)
    a.enter(1, KEY)
    a.save()                                                    # båten var ny
    a.message(1, _cmd("tid 10"))
    real = time.monotonic()
    assert not a.save_due(real + SAVE_MIN_REAL_S + 1)
    _run(a, SAVE_EVERY_GAME_S)
    assert not a.save_due(real + SAVE_MIN_REAL_S / 2) and a.save_due(time.monotonic() + SAVE_MIN_REAL_S + 1)
    a.save()
    assert not a.save_due(time.monotonic() + SAVE_MIN_REAL_S + 1)


def test_a_new_boat_is_saved_at_once_but_never_more_often_than_the_limit(tmp_path):
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=1, now=0.0)
    assert not a.save_due()                                     # ingen har gått in
    a.enter(1, KEY)
    assert not path.exists() and a.save_due()                   # klockans nästa varv
    a.save()
    assert not a.save_due()
    a.enter(2, KEY + "-tva")
    real = time.monotonic()
    assert not a.save_due(real + SAVE_MIN_REAL_S / 2) and a.save_due(real + SAVE_MIN_REAL_S)      # strax efter: väntar ut spärren
    a.save()
    a.leave(2)
    a.enter(3, KEY + "-tva")                                    # tillbaka i sin båt: ingen ny
    assert not a.save_due(time.monotonic() + SAVE_MIN_REAL_S + 1)


def test_a_save_that_fails_is_not_tried_again_every_lap(tmp_path, monkeypatch):
    a = Area("karibien", area_path(tmp_path, "karibien"), seed=1, now=0.0)
    a.enter(1, KEY)

    def full(parts):
        raise OSError("disken är full")
    monkeypatch.setattr(a.store, "save", full)
    with pytest.raises(OSError):
        a.save()
    assert not a.save_due() and a.save_due(time.monotonic() + SAVE_MIN_REAL_S)


class _AreaProc:
    """Områdets process med en tråd som läser ramarna (annars fylls röret och processen står)."""

    def __init__(self, path):
        import queue
        self.proc = subprocess.Popen([sys.executable, "-m", "server.omrade", "karibien", str(path), "5"],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.frames = queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        out = self.proc.stdout
        while head := out.readline():
            c, kind, n = head.decode().split()
            self.frames.put((int(c), kind, out.read(int(n)).decode()))
        self.frames.put(None)

    def send(self, msg):
        self.proc.stdin.write(((msg if isinstance(msg, str) else json.dumps(msg)) + "\n").encode())
        self.proc.stdin.flush()

    def until(self, cond, timeout=60.0):
        """Nästa ram som uppfyller `cond`, eller None om processen slutat."""
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            f = self.frames.get(timeout=end - time.monotonic())
            if f is None or cond(f):
                return f
        return None


def _wait_file(path, timeout=30.0):
    end = time.monotonic() + timeout
    while not path.exists() and time.monotonic() < end:
        time.sleep(0.05)
    return path.exists()


@pytest.mark.slow
def test_the_area_process_survives_bad_lines_and_saves_when_a_captain_leaves(tmp_path):
    path = area_path(tmp_path, "karibien")
    p = _AreaProc(path)
    try:
        p.send({"op": "enter", "c": 1, "player": KEY})
        first = p.until(lambda f: f[0] == 1)
        assert first[1] == "o"
        key = KEY
        p.send({"op": "msg", "c": 1, "text": "[]"})                          # klientens skräp: bara den anslutningen
        assert p.until(lambda f: f[1] == "e") == (1, "e", "felaktigt meddelande")
        p.send({"op": "leave", "c": 1})                                      # lobbyn stänger den anslutningen
        assert _wait_file(path)                                              # kaptenen gick: sparat
        path.unlink()
        p.send("inte json")                                                  # en rad som inte går att läsa
        p.send({"op": "enter"})
        p.send({"op": "enter", "c": 2, "player": key})                       # processen läser vidare
        assert p.until(lambda f: f[0] == 2)[1] == "o"
        p.send({"op": "leave", "c": 2})
        assert _wait_file(path)
        path.unlink()
        p.send({"op": "close"})
        p.proc.stdin.close()
        assert p.until(lambda f: f[1] == "x") == (-1, "x", "")
        assert p.proc.wait(15) == 0 and path.exists()                        # sparat när det stängdes
    finally:
        if p.proc.poll() is None:
            p.proc.kill()


@pytest.mark.slow
def test_the_boat_is_still_there_when_the_process_dies_right_after_the_captain_entered(tmp_path):
    """Processen dödas strax efter inträdet: havet öppnas igen med samma båt åt samma kapten, och nästa får en annan."""
    path, names = area_path(tmp_path, "karibien"), []
    for c, key in ((1, KEY), (2, KEY), (3, KEY + "-tva")):
        p = _AreaProc(path)
        try:
            p.send({"op": "enter", "c": c, "player": key})
            hello = json.loads(p.until(lambda f: f[0] == c)[2])["hello"]
            names.append((hello["name"], hello["new_boat"]))
            if c == 1:
                assert _wait_file(path, 15.0)
        finally:
            p.proc.kill()                                       # SIGKILL: inget hinner sparas på vägen ut
            p.proc.wait(15)
    assert names[0][1] and names[1] == (names[0][0], False) and names[2][1] and names[2][0] != names[0][0]


def test_frames_carry_any_text():
    async def go():
        r = asyncio.StreamReader()
        r.feed_data(frame(3, "o", "Jest – курс 090\n{}") + frame(-1, "x", ""))
        r.feed_eof()
        return [await read_frame(r), await read_frame(r), await read_frame(r)]
    assert asyncio.run(go()) == [(3, "o", "Jest – курс 090\n{}"), (-1, "x", ""), None]


# ---------------------------------------------------------------------- över nätet, med processerna
@pytest.fixture
def lobby(tmp_path):
    box = {}
    ready = threading.Event()
    srv = Server(data=tmp_path, choose_sea=True)        # proven väljer hav; på den riktiga väljer staben (UT9, `test_staben_valjer`)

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


class _Ch:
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


def _enter(stack, addr, player=KEY):
    ws = stack.enter_context(ws_connect(f"ws://{addr}/k114", origin=ORIGIN, open_timeout=5, max_size=None))
    ws.send(json.dumps({"op": "enter", "area": "karibien", **({"player": player} if player else {})}))
    msg = json.loads(ws.recv(timeout=30))
    if "error" in msg:
        return None, msg["error"]
    game = PushGame(msg["hello"], _Ch(ws))
    end = time.monotonic() + 10
    while not game.ready and time.monotonic() < end:
        game.poll()
    return game, msg["hello"]


def _until(cond, games=(), timeout=20.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        for g in games:
            g.poll()
        if cond():
            return True
        time.sleep(0.05)
    return False


def _health(addr):
    with urllib.request.urlopen(f"http://{addr}/k114/halsa", timeout=5) as r:
        return json.loads(r.read())


@pytest.mark.slow
def test_the_lobby_starts_an_area_process_and_closes_it_when_the_last_boat_goes(lobby):
    addr, srv, root = lobby
    stack = contextlib.ExitStack()
    game, hello = _enter(stack, addr)
    assert game is not None and hello["area"] == "karibien" and game.ready
    h = _health(addr)
    assert (h["omraden"], h["i_omraden"], h["alla_rum"]) == (1, 1, 1)
    pid = srv.areas.open["karibien"].proc.pid
    game.command("kurs 135")
    game.command("tid 10")
    # Inte 60 s: i karibien har ~4 % av haven en pingande jagare nära starten, och den nya kontakten och förslaget om
    # smygmotorn sätter takten till 1 (60 spelsekunder tog då > 20 s, föll i Actions 2026-12-21). 15 s räcker för att
    # visa att havet sparas med tiden och kursen, och hinns också i takt 1.
    assert _until(lambda: game.status().ordered_course == 135 and game.now >= 15, [game], timeout=30.0)
    t = game.now
    game._ch.ws.close()
    assert _until(lambda: _health(addr)["omraden"] == 0)                     # sparat och stängt
    assert area_path(root, "karibien").exists()
    other, h_other = _enter(stack, addr, new_key())                          # en annan spelare: en båt av sina egna
    assert other is not None and h_other["boat"] != hello["boat"] and h_other["new_boat"]
    other._ch.ws.close()
    assert _until(lambda: _health(addr)["omraden"] == 0)
    assert _enter(stack, addr, None) == (None, NO_KEY)                     # utan nyckel: ingen båt, ingen process
    again, hello2 = _enter(stack, addr, player=hello["player"])
    assert again is not None and srv.areas.open["karibien"].proc.pid != pid   # en ny process, samma hav
    assert hello2["seed"] == hello["seed"] and again.status().ordered_course == 135 and again.now >= t
    again._ch.ws.close()
    assert _until(lambda: _health(addr)["omraden"] == 0)
    stack.close()


@pytest.mark.slow
def test_an_unknown_area_is_refused(lobby):
    addr, _, _ = lobby
    with ws_connect(f"ws://{addr}/k114", origin=ORIGIN, open_timeout=5, max_size=None) as ws:
        ws.send(json.dumps({"op": "enter", "area": "atlantis"}))
        assert json.loads(ws.recv(timeout=5)) == {"error": "det finns inget sådant område"}


# ---------------------------------------------------------------------- menyns läge (5.6)
def _status(root, key="karibien"):
    from server.omrade import Areas

    async def nothing(*_):
        pass
    return next(r for r in Areas(root, nothing).status()["omraden"] if r["nyckel"] == key)


def test_the_menu_sees_a_new_world_before_anyone_has_been_there(tmp_path):
    r = _status(tmp_path)
    assert r == {"nyckel": "karibien", "kaptener": 0, "platser": BOATS, "epok": 1, "borjar_om": None, "ny": True,
                 "ledig": True, "vilar": True, "datum": "21 oktober",
                 "nasta": {"datum": "21 oktober", "lage": "fred"}}


def test_the_menu_sees_the_epoch_and_the_seas_date_from_the_summary_beside_the_save(tmp_path):
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=4, now=0.0)
    a.enter(1, KEY)
    _run(a, 600)
    a.leave(1)
    a.save()
    r = _status(tmp_path)
    assert (r["epok"], r["borjar_om"], r["kaptener"], r["datum"]) == (1, None, 0, "21 oktober")
    assert r["havet_s"] >= 600 and r["havet_slut_s"] == AGREEMENT_W + ENDING_S     # ett dygn efter avtalet (E3)
    assert "ny" not in r and KEY not in json.dumps(r) and owner(KEY) not in json.dumps(r)   # inga spelare
    a.room.games[0].world.end("patrol_end")                                 # havets tid är slut
    a.save()
    assert _status(tmp_path)["borjar_om"] == "havet"
    b = Area("karibien", path, seed=5, now=0.0)                             # nästa som öppnar: en ny epok
    assert b.epoch == 2
    assert (_status(tmp_path)["epok"], _status(tmp_path)["borjar_om"]) == (2, None)


def test_the_menus_day_is_counted_like_its_date(tmp_path):
    from server.omrade import sea_date, sea_day
    # Karibien börjar 14.16 den 21 oktober (V1): 17,5 h senare (07.46) är det den 22, dygn 2, inte dygn 1 ur sekunderna
    assert (sea_date("karibien", 63000), sea_day("karibien", 63000)) == ("22 oktober", 2)
    assert (sea_date("karibien", 0), sea_day("karibien", 0)) == ("21 oktober", 1)
    for t in range(0, END_W, 1800):                    # dygnet byter samma halvtimme som datumet, hela epoken
        assert int(sea_date("karibien", t).split()[0]) - 20 == sea_day("karibien", t) - (sea_day("karibien", t) > 11) * 31
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=4, now=0.0)
    a.room.games[0].world.time = 63000
    a.save()
    r = _status(tmp_path)
    assert (r["datum"], r["dygn"], r["dygn_av"]) == ("22 oktober", 2, 9)   # 21 oktober 14.16 till 29 oktober 09.16


def test_the_menu_says_a_deployment_that_cannot_be_migrated_starts_the_world_over(tmp_path, monkeypatch):
    import server.omrade as O
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=4, now=0.0)
    a.save()
    monkeypatch.setattr(O, "EPOCH", O.EPOCH + 1)                            # koden efter driftsättningen
    assert _status(tmp_path)["borjar_om"] == "driftsattning"


def test_a_save_from_before_the_summary_shows_no_epoch(tmp_path):
    path = area_path(tmp_path, "karibien")
    Area("karibien", path, seed=4, now=0.0).save()
    (path.parent / "karibien.lage.json").unlink()
    r = _status(tmp_path)
    assert r["epok"] is None and r["borjar_om"] is None and "ny" not in r


def test_the_measurements_copies_of_the_caribbean_exist_only_with_the_variable(monkeypatch):
    from server.omrade import HARBOR_ENV, PROV_ENV, world_areas
    monkeypatch.delenv(PROV_ENV, raising=False)
    monkeypatch.delenv(HARBOR_ENV, raising=False)
    alla = ("karibien", "clyde", "nord3", "norska")
    assert world_areas() == alla
    monkeypatch.setenv(PROV_ENV, "2")
    assert world_areas() == (*alla, "karibien_prov1", "karibien_prov2")


@pytest.mark.slow
def test_the_lobby_tells_the_menu_about_the_areas_to_its_own_pages_only(lobby):
    addr, _, _ = lobby

    def get(origin):
        req = urllib.request.Request(f"http://{addr}/k114/omraden", headers={"Origin": origin})
        with urllib.request.urlopen(req, timeout=5) as r:
            return json.loads(r.read()), r.headers.get("Access-Control-Allow-Origin")
    body, allow = get(ORIGIN)
    assert allow == ORIGIN and body["max"] == MAX_WORLD_BOATS and body["kaptener"] == 0
    assert [r["nyckel"] for r in body["omraden"]] == ["karibien", "clyde", "nord3", "norska"]
    assert "owners" not in json.dumps(body)
    assert get("https://annan.example")[1] is None
    stack = contextlib.ExitStack()
    game, _ = _enter(stack, addr)
    assert game is not None
    body, _ = get(ORIGIN)
    assert body["kaptener"] == 1 and body["omraden"][0]["kaptener"] == 1 and body["omraden"][0]["epok"] == 1
    stack.close()


def test_the_area_is_written_piece_by_piece_as_the_same_json(tmp_path):
    # 5.6: havet kodas ett objekt i taget när området sparas (hela dicten var halva processens minne)
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=4, now=0.0)
    a.enter(1, KEY)
    _run(a, 300)
    sea = a.room.games[0].sea
    assert "".join(sea.state_text()) == json.dumps(sea.to_state(), separators=(",", ":"))
    a.save()
    saved, now = sparande.read(path), a.to_state()
    saved.pop("saved"), now.pop("saved")
    assert saved["seats"][0].pop("seen") <= now["seats"][0].pop("seen")      # kaptenen är inne: nu (7.10)
    assert saved == json.loads(json.dumps(now))
    b = Area("karibien", path, seed=9, now=0.0)                             # och går att öppna
    assert b.room.games[0].now == a.room.games[0].now and b.epoch == a.epoch
