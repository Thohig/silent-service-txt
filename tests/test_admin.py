"""Händelseloggen, spärrlistan och `k114-admin` (planens A2, mot missbruk): `server/handelser.py`, `server/sparrar.py`,
`server/admin.py` och lobbyns del i `server/app.py`. Allt på den egna datorn: aldrig mot den riktiga servern."""
import asyncio
import contextlib
import json
import os
import shutil
import tempfile
import threading
import time
from pathlib import Path

import pytest
from websockets.sync.client import connect as ws_connect

from server import admin, handelser, sparande, sparrar
from server.app import KICKED, Server, banned_text, run
from server.handelser import EventLog, recent
from server.omrade import RESTARTING, Area, Areas, area_path
from server.sparrar import BanError, Bans, normalize, parse_duration
from server.spelare import new_key, owner

ORIGIN = "https://thohig.github.io"
ADDR = "a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6"           # en adress som lobbyn ser den: den saltade hashen


def _cmd(text):
    return json.dumps({"op": "command", "a": [text]})


def _rows(root, name="karibien"):
    return list(handelser.read(handelser.files(root, name)))


# ---------------------------------------------------------------------- händelseloggen
def test_the_log_is_json_lines_and_rotates_at_its_size(tmp_path):
    log = EventLog(tmp_path, "karibien", max_bytes=400, keep=2)
    for i in range(30):
        log.write("in", omrade="karibien", bat=i % 8, spelare="ab" * 8)
    names = sorted(p.name for p in (tmp_path / "logg").iterdir())
    assert names == ["karibien.1.jsonl", "karibien.2.jsonl", "karibien.jsonl"]        # den äldsta faller bort
    assert all(p.stat().st_size <= 400 for p in (tmp_path / "logg").iterdir())
    rows = _rows(tmp_path)
    assert 3 <= len(rows) < 30 and rows[-1]["bat"] == 29 % 8                          # äldst först, nyast sist
    assert all(r["tid"].endswith("Z") and r["slag"] == "in" for r in rows)
    assert oct((tmp_path / "logg" / "karibien.jsonl").stat().st_mode & 0o777) == "0o600"


def test_the_latest_events_are_filtered_by_area_kind_and_who(tmp_path):
    EventLog(tmp_path, "karibien").write("in", omrade="karibien", spelare="1111222233334444", adress="aaaabbbbccccdddd")
    EventLog(tmp_path, "karibien").write("skott", omrade="karibien", spelare="1111222233334444")
    EventLog(tmp_path, "lobby").write("sparr", sparr="adress", vem="aaaabbbbcccc")
    (tmp_path / "logg" / "karibien.jsonl").open("a").write("{halv rad\n")             # disken full: hoppas över
    assert [r["slag"] for r in recent(tmp_path)] == ["in", "skott", "sparr"]
    assert [r["slag"] for r in recent(tmp_path, area="karibien")] == ["in", "skott"]
    assert [r["slag"] for r in recent(tmp_path, slag="skott")] == ["skott"]
    assert [r["slag"] for r in recent(tmp_path, who="aaaabbbbcccc")] == ["in", "sparr"]
    assert [r["slag"] for r in recent(tmp_path, n=1)] == ["sparr"]


def test_an_area_logs_who_comes_and_goes_and_never_the_key_or_the_address(tmp_path):
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=3, now=0.0)
    key = new_key()
    a.enter(1, key, ADDR)
    a.message(1, _cmd("fel båten går fel"))
    a.leave(1, grace=False, why="sparkad")
    rows = _rows(tmp_path)
    assert [r["slag"] for r in rows] == ["in", "fel", "ut"]
    inn, fel, ut = rows
    assert inn["spelare"] == owner(key)[:16] and inn["adress"] == ADDR[:16] and inn["ny"] and inn["bat"] == 0
    assert fel["nr"] >= 1 and "text" not in fel and ut["skal"] == "sparkad" and ut["vantan"] is False
    text = (tmp_path / "logg" / "karibien.jsonl").read_text()
    assert key not in text and owner(key) not in text and ADDR not in text and "går fel" not in text


def test_every_mark_is_logged_also_when_the_area_keeps_only_its_latest(tmp_path, monkeypatch):
    """Granskningen av A2: raden `fel` skrevs bara när antalet markeringar ändrades, och det står still när rummet har
    sina `MARKS_KEPT` (de äldsta går först)."""
    import sim.net
    monkeypatch.setattr(sim.net, "MARKS_KEPT", 2)
    a = Area("karibien", area_path(tmp_path, "karibien"), seed=3, now=0.0)
    a.enter(1, new_key(), ADDR)
    for i in range(5):
        a.message(1, _cmd(f"fel nummer {i}"))
    a.message(1, _cmd("tid 1"))                                                     # ingen markering: ingen rad
    assert len(a.room.marks) == 2
    assert sum(r["slag"] == "fel" for r in _rows(tmp_path)) == 5


def test_the_watch_logs_live_shots_sinkings_recalls_and_the_crisis(tmp_path):
    from sim.weapons import TORPEDO_TYPES, _sink, launch_torpedo
    a = Area("karibien", area_path(tmp_path, "karibien"), seed=3, now=0.0)
    key = new_key()
    a.enter(1, key, ADDR)
    g = a.room.games[0]
    w = g.world
    launch_torpedo(w, TORPEDO_TYPES["53-61"], 90.0, boat=g.boat)
    launch_torpedo(w, TORPEDO_TYPES["övning"], 90.0, boat=g.boat)           # ingen stridsspets: inget skarpt skott
    target = w.enemy_ships[0]
    w.mission.setdefault("sunk_by", {})[target.id] = g.boat.id
    _sink(w, target)
    w.mission.setdefault("recalled_boats", []).append(g.boat.id)
    w.mission.setdefault("crisis", []).append("blockaden")
    a.frame(2.0)
    a.frame(4.0)                                                           # inget nytt: inga nya rader
    rows = [r for r in _rows(tmp_path) if r["slag"] != "in"]
    assert [r["slag"] for r in rows] == ["skott", "sankt", "hemkallad", "kris"]
    skott, sankt, hem, kris = rows
    assert skott["torped"] == "53-61" and skott["spelare"] == owner(key)[:16] and skott["adress"] == ADDR[:16]
    assert sankt["fartyg"] == target.id and sankt["av"] == g.boat.id and sankt["bat"] == 0
    assert hem["id"] == g.boat.id and kris["steg"] == "blockaden"


def test_the_watch_does_not_log_what_happened_before_the_area_opened(tmp_path):
    from sim.weapons import TORPEDO_TYPES, launch_torpedo
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=3, now=0.0)
    a.enter(1, new_key(), ADDR)
    launch_torpedo(a.room.games[0].world, TORPEDO_TYPES["53-61"], 90.0, boat=a.room.games[0].boat)
    a.leave(1)
    a.save()
    shutil.rmtree(tmp_path / "logg")
    b = Area("karibien", path, seed=3, now=0.0)
    b.frame(1.0)
    assert [r["slag"] for r in _rows(tmp_path)] == []


def test_the_admin_sees_the_boats_of_an_open_area(tmp_path):
    a = Area("karibien", area_path(tmp_path, "karibien"), seed=3, now=0.0)
    key = new_key()
    a.enter(4, key, ADDR)
    boats = a.boats()
    assert len(boats) == 8 and boats[0]["lage"] == "kapten" and boats[0]["anslutning"] == 4
    assert boats[0]["spelare"] == owner(key)[:16] and boats[0]["adress"] == ADDR[:16]
    assert boats[1]["lage"] == "ledig" and boats[1]["spelare"] is None
    a.leave(4, grace=False)
    assert a.boats()[0]["adress"] is None


# ---------------------------------------------------------------------- spärrlistan
def test_a_ban_holds_until_its_time_and_survives_a_restart(tmp_path):
    now = [1000.0]
    bans = Bans(tmp_path, clock=lambda: now[0])
    h = owner(new_key())
    bans.add("spelare", h[:16], 3600, "sänker andras båtar")
    assert bans.match("spelare", h) is not None and bans.match("adress", h) is None
    assert bans.match("spelare", owner(new_key())) is None
    again = Bans(tmp_path, clock=lambda: now[0])                             # en omstart: filen
    assert again.match("spelare", h).skal == "sänker andras båtar"
    assert oct((tmp_path / "sparrar.json").stat().st_mode & 0o777) == "0o600"
    now[0] += 3600
    assert again.match("spelare", h) is None and again.active() == []      # gått ut
    bans.add("adress", ADDR[:12], 60)
    assert [b.hash for b in bans.lift(ADDR[:20])] == [ADDR[:12]] and bans.match("adress", ADDR) is None


def test_a_ban_is_a_hash_and_a_time_and_nothing_else():
    with pytest.raises(BanError):
        normalize("203.0.113.7")                                           # en adress i klartext är ingen hash
    with pytest.raises(BanError):
        normalize("abc123")                                                # för kort
    assert normalize(" ABCDEF0123456789 ") == "abcdef0123456789"
    assert [parse_duration(t) for t in ("30m", "12h", "7d", "2w", "90", "1,5h")] == \
        [1800, 43200, 604800, 1209600, 90, 5400]
    with pytest.raises(BanError):
        parse_duration("länge")
    with pytest.raises(BanError):
        Bans(Path(tempfile.mkdtemp())).add("adress", ADDR, 0)


def test_a_broken_ban_file_bans_nobody(tmp_path, capsys):
    (tmp_path / "sparrar.json").write_text("{trasig")
    assert Bans(tmp_path).bans == []
    assert "inga spärrar" in capsys.readouterr().err


def test_the_players_no_says_until_when():
    b = sparrar.Ban("adress", ADDR, 1_766_325_900.0, 0.0)
    assert banned_text(b) == "spärrad från servern till den 21 december kl. 14.05 (UTC)"


# ---------------------------------------------------------------------- lobbyns del, utan nät
def test_the_lobby_bans_lifts_and_logs_through_the_admin_requests(tmp_path):
    srv = Server(data=tmp_path, salt=b"s" * 32)

    async def go(req):
        return await srv.admin_op(req)
    r = asyncio.run(go({"op": "sparra", "slag": "adress", "vem": ADDR[:16], "s": 3600, "skal": "fuzz"}))
    assert r["ok"] and r["sparr"]["hash"] == ADDR[:16] and r["sparkade"] == 0
    assert asyncio.run(go({"op": "sparrar"}))["sparrar"][0]["skal"] == "fuzz"
    assert Server(data=tmp_path, salt=b"s" * 32).bans.match("adress", ADDR) is not None       # efter en omstart
    assert asyncio.run(go({"op": "sparra", "slag": "adress", "vem": "203.0.113.7", "s": 60}))["fel"]
    assert asyncio.run(go({"op": "hav", "vem": ADDR[:12]}))["havda"][0]["hash"] == ADDR[:16]
    assert asyncio.run(go({"op": "sparrar"}))["sparrar"] == []
    assert asyncio.run(go({"op": "något"}))["fel"].startswith("okänd")
    assert [r["slag"] for r in _rows(tmp_path, "lobby")] == ["sparr", "sparr_hav"]


# ---------------------------------------------------------------------- att starta om från en kopia
def _two_saves(tmp_path, monkeypatch):
    """Ett område sparat två gånger med en kopia emellan; kopians havstid."""
    clock = [1_000_000.0]
    monkeypatch.setattr(sparande, "_now", lambda: clock[0])
    a = Area("karibien", area_path(tmp_path, "karibien"), seed=3, now=0.0)
    a.enter(1, new_key())
    a.message(1, _cmd("tid 10"))
    now = 0.0
    while a.room.games[0].now < 60:
        now += 2.0
        a.frame(now)
    a.save()
    t_copy = a.room.games[0].now
    clock[0] += sparande.BACKUP_EVERY_S + 1
    while a.room.games[0].now < 180:
        now += 2.0
        a.frame(now)
    a.save()
    return t_copy


def test_an_area_starts_over_from_a_backup_and_the_old_file_goes_to_the_archive(tmp_path, monkeypatch):
    _two_saves(tmp_path, monkeypatch)
    store = sparande.Store(area_path(tmp_path, "karibien"), "karibien")
    backups = store.backups()
    assert len(backups) == 2
    older = backups[-1]
    want = sparande.read(older)["sea_s"]

    async def nothing(*_):
        pass
    r = asyncio.run(Areas(tmp_path, nothing).restart("karibien", older.name))
    assert r["kopia"] == older.name and r["kaptener"] == 0 and r["arkiverad"][0].startswith("karibien-ersatt-")
    assert sparande.read(store.path)["sea_s"] == want and older.exists()     # kopian står kvar
    b = Area("karibien", store.path, seed=9, now=0.0)
    assert b.room.games[0].world.time == want
    with pytest.raises(ValueError, match="ingen kopia"):
        asyncio.run(Areas(tmp_path, nothing).restart("karibien", "../../etc/passwd"))
    with pytest.raises(ValueError, match="inget sådant område"):
        asyncio.run(Areas(tmp_path, nothing).restart("atlantis"))


def test_a_restart_without_a_copy_goes_back_to_an_older_sea(tmp_path, monkeypatch):
    """Granskningen av A2: att spara tar en kopia om den senaste är äldre än en timme, så den nyaste kopian var ofta
    samma hav som huvudfilen, och `starta-om` utan kopia startade om utan att gå tillbaka."""
    t_copy = _two_saves(tmp_path, monkeypatch)
    store = sparande.Store(area_path(tmp_path, "karibien"), "karibien")
    assert store.backups()[0].read_bytes() == store.path.read_bytes()            # den nyaste kopian är huvudfilen
    now = sparande.read(store.path)["sea_s"]

    async def nothing(*_):
        pass
    r = asyncio.run(Areas(tmp_path, nothing).restart("karibien"))
    assert r["kopia"] == store.backups()[1].name
    assert sparande.read(store.path)["sea_s"] == int(t_copy) < now
    for p in store.backups()[1:]:                                                   # bara samma hav kvar: nej
        p.unlink()
    shutil.copy2(store.backups()[0], store.path)
    with pytest.raises(ValueError, match="äldre än huvudfilen"):
        asyncio.run(Areas(tmp_path, nothing).restart("karibien"))


# ---------------------------------------------------------------------- verktyget utan server
def _admin(tmp_path, *argv, capsys):
    nowhere = Path(tempfile.mkdtemp(prefix="k114a", dir="/tmp"))            # en kort väg (macOS: 104 tecken)
    try:
        code = admin.main(["--data", str(tmp_path), "--socket", str(nowhere / "ingen.sock"), *argv])
    finally:
        shutil.rmtree(nowhere, ignore_errors=True)
    out = capsys.readouterr()
    return code, out.out, out.err


def test_the_tool_bans_in_the_file_when_the_server_is_down(tmp_path, capsys):
    key = new_key()
    code, out, _ = _admin(tmp_path, "sparra", "spelare", key, "2d", "--skal", "test", capsys=capsys)
    assert code == 0 and "Servern går inte" in out and owner(key)[:16] in out and key not in out
    assert Bans(tmp_path).match("spelare", owner(key)) is not None
    assert key not in (tmp_path / "sparrar.json").read_text()                # nyckeln själv sparas aldrig
    code, out, _ = _admin(tmp_path, "sparrar", capsys=capsys)
    assert owner(key) in out and "(test)" in out
    code, out, _ = _admin(tmp_path, "logg", capsys=capsys)
    assert "sparr" in out and key not in out
    code, out, _ = _admin(tmp_path, "hav", owner(key)[:12], capsys=capsys)
    assert code == 0 and "Hävd" in out
    code, _, err = _admin(tmp_path, "sparra", "adress", "203.0.113.7", "1h", capsys=capsys)
    assert code == 2 and "ingen hash" in err
    assert _admin(tmp_path, "sparka", ADDR, capsys=capsys)[0] == 1


@pytest.mark.parametrize("key", ["-kQ3vXz81LmNo_pR5tUwYa", "--skalXz81LmNo_pR5tUwY", "-n5vXz81LmNo-pR5tUwYa7"])
def test_a_key_that_begins_with_a_dash_is_no_flag(tmp_path, capsys, monkeypatch, key):
    """Var 64:e nyckel börjar med "-": argparse läste den som en flagga ("required: tid")."""
    assert len(key) == 22
    seen = []

    def run_tool(*argv):
        code, out, err = _admin(tmp_path, *argv, capsys=capsys)
        seen.append(out + err)
        return code, out
    code, out = run_tool("sparra", "spelare", key, "2d", "--skal", "test")
    assert code == 0 and owner(key) in out and "(test)" in out
    assert run_tool("sparra", "--skal=före", "spelare", key, "3d")[0] == 0           # flaggan före nyckeln
    assert Bans(tmp_path).match("spelare", owner(key)).skal == "före"
    for vem in (("--vem", key), (f"--vem={key}",)):
        code, out = run_tool("logg", "-n", "5", *vem)
        assert code == 0 and out.count(" sparr ") == 2
    code, out = run_tool("hav", key)
    assert code == 0 and "Hävd" in out and Bans(tmp_path).match("spelare", owner(key)) is None
    asked = []
    monkeypatch.setattr(admin, "ask", lambda sock, req, **_: asked.append(req) or {"ok": True, "sparkade": 1})
    assert run_tool("sparka", key)[0] == 0 and asked == [{"op": "sparka", "vem": owner(key)}]
    assert not any(key in text for text in seen)
    files = [p for p in tmp_path.rglob("*") if p.is_file()]
    assert files and not any(key.encode() in p.read_bytes() for p in files)


def test_every_flag_of_the_tool_is_shorter_than_a_key():
    """`admin.dash_keys` skiljer en nyckel från en flagga på längden: en flagga på 16 tecken skulle bli en hash."""
    top = admin.parser()
    subs = next(a for a in top._actions if a.dest == "cmd").choices.values()
    flags = [f for p in (top, *subs) for a in p._actions for f in a.option_strings]
    assert "--skal" in flags and admin.dash_keys(flags) == flags


def test_the_tool_changes_no_files_under_a_lobby_without_a_socket(tmp_path, monkeypatch, capsys):
    """Granskningen av A2: utan socket trodde verktyget att servern inte gick och ändrade filerna under en lobby som går
    (utan `--data`, eller när socketen inte gick att öppna); lobbyn skrev sedan över spärren med sin lista."""
    _two_saves(tmp_path, monkeypatch)
    main = sparande.Store(area_path(tmp_path, "karibien"), "karibien").path.read_bytes()
    lock = sparande.hold_lobby_lock(tmp_path)
    assert lock is not None and sparande.lobby_running(tmp_path)
    try:
        for argv in (("sparra", "spelare", ADDR, "1h"), ("hav", ADDR), ("starta-om", "karibien")):
            code, out, err = _admin(tmp_path, *argv, capsys=capsys)
            assert code == 1 and "Lobbyn går" in err and "Servern går inte" not in out, argv
        assert not (tmp_path / "sparrar.json").exists()
        assert sparande.Store(area_path(tmp_path, "karibien"), "karibien").path.read_bytes() == main
        assert _admin(tmp_path, "sparrar", capsys=capsys)[0] == 0                  # läsa går
    finally:
        lock.close()
    assert not sparande.lobby_running(tmp_path)
    assert _admin(tmp_path, "sparra", "spelare", ADDR, "1h", capsys=capsys)[0] == 0


def test_the_lobby_keeps_a_ban_written_beside_it(tmp_path):
    """En spärr i filen som lobbyn inte har i minnet skrivs inte över när lobbyn själv spärrar eller häver."""
    mine = Bans(tmp_path)
    Bans(tmp_path).add("spelare", "aa" * 8, 3600)                                   # verktyget, vid sidan av
    mine.add("adress", "bb" * 8, 3600)
    assert Bans(tmp_path).match("spelare", "aa" * 32) is not None
    mine.lift("bb" * 8)
    assert Bans(tmp_path).match("spelare", "aa" * 32) is not None and mine.match("spelare", "aa" * 32) is not None


def test_the_tool_lists_the_boats_and_copies_of_a_closed_area(tmp_path, monkeypatch, capsys):
    _two_saves(tmp_path, monkeypatch)
    code, out, _ = _admin(tmp_path, "batar", capsys=capsys)
    assert code == 0 and "karibien (stängt, ur sparfilen)" in out and out.count("spelare") == 8
    code, out, _ = _admin(tmp_path, "kopior", "karibien", capsys=capsys)
    assert out.count("  kopia") == 2
    code, out, _ = _admin(tmp_path, "starta-om", "karibien", capsys=capsys)
    assert code == 0 and "startar om från" in out
    code, out, _ = _admin(tmp_path, "logg", "--slag", "starta_om", capsys=capsys)
    assert "starta_om" in out


# ---------------------------------------------------------------------- över nätet, med processerna
@pytest.fixture
def lobby(tmp_path):
    box = {}
    ready = threading.Event()
    sock_dir = Path(tempfile.mkdtemp(prefix="k114a", dir="/tmp"))          # en unix-socket har en kort väg (macOS 104)
    srv = Server(data=tmp_path, admin_socket=sock_dir / "a.sock", choose_sea=True)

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
    shutil.rmtree(sock_dir, ignore_errors=True)


def _enter(stack, addr, player):
    """Gå in; "båten har redan en kapten" är tillfälligt (lobbyn har inte hunnit släppa den förra anslutningen)."""
    end = time.monotonic() + 15
    while True:
        ws = stack.enter_context(ws_connect(f"ws://{addr}/k114", origin=ORIGIN, open_timeout=5, max_size=None))
        ws.send(json.dumps({"op": "enter", "area": "karibien", "player": player}))
        msg = json.loads(ws.recv(timeout=30))
        if msg.get("error") not in ("båten har redan en kapten", "högst två båtar från samma adress") \
                or time.monotonic() > end:
            return ws, msg
        ws.close()
        time.sleep(0.2)


def _until(cond, timeout=20.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.05)
    return False


def _tool(srv, root, *argv, capsys):
    code = admin.main(["--data", str(root), "--socket", str(srv.admin_socket), *argv])
    out = capsys.readouterr()
    return code, out.out, out.err


def _error_of(ws):
    """Det sista felet innan anslutningen stängs (sändningarna före hoppas över)."""
    with contextlib.suppress(Exception):
        while True:
            msg = json.loads(ws.recv(timeout=10))
            if "error" in msg:
                return msg["error"]
    return None


@pytest.mark.slow
def test_the_tool_kicks_bans_and_restarts_through_the_lobby(lobby, capsys):
    addr, srv, root = lobby
    stack = contextlib.ExitStack()
    assert oct(os.stat(srv.admin_socket).st_mode & 0o777) == "0o600"
    key = new_key()
    ws, msg = _enter(stack, addr, key)
    assert "hello" in msg
    me = owner(key)[:16]
    code, out, _ = _tool(srv, root, "batar", capsys=capsys)
    assert code == 0 and "karibien (öppet, 1 kaptener inne)" in out and me in out

    code, out, _ = _tool(srv, root, "sparka", me, capsys=capsys)              # båten till starpom
    assert code == 0 and "1 anslutningar" in out
    assert _error_of(ws) == KICKED
    assert _until(lambda: any(r["slag"] == "ut" for r in _rows(root)))
    ut = next(r for r in _rows(root) if r["slag"] == "ut")
    assert ut["skal"] == "sparkad" and ut["vantan"] is False

    ws, msg = _enter(stack, addr, key)                                              # en ny anslutning går in igen
    assert "hello" in msg
    code, out, _ = _tool(srv, root, "sparra", "spelare", me, "1h", "--skal", "prov", capsys=capsys)
    assert code == 0 and "1 anslutningar tagna ur spelet" in out
    assert _error_of(ws) == KICKED
    ws, msg = _enter(stack, addr, key)
    assert msg["error"].startswith("spärrad från servern till den")
    ws.close()
    assert _tool(srv, root, "hav", me, capsys=capsys)[0] == 0
    ws, msg = _enter(stack, addr, key)
    assert "hello" in msg

    assert _until(lambda: sparande.Store(area_path(root, "karibien"), "karibien").backups())
    code, out, _ = _tool(srv, root, "starta-om", "karibien", capsys=capsys)
    assert code == 0 and "1 kaptener ute" in out
    assert _error_of(ws) == RESTARTING
    assert _until(lambda: srv.health()["omraden"] == 0)

    code, out, _ = _tool(srv, root, "logg", "-n", "100", capsys=capsys)
    for slag in ("in", "ut", "sparkad", "sparr", "nekad", "sparr_hav", "starta_om"):
        assert f" {slag} " in out, slag
    assert key not in out and "127.0.0.1" not in out
    code, out, _ = _tool(srv, root, "statistik", "--json", capsys=capsys)          # S1: bara antal och tider
    alla = json.loads(out)["alla"]
    assert code == 0 and alla["spelare"] == 1 and alla["besok"] == 3 and alla["sparrar"]["administratoren"] == 1
    assert me[:12] not in out
    for p in (root / "logg").iterdir():
        text = p.read_text()
        assert key not in text and "127.0.0.1" not in text
    stack.close()
