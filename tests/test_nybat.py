"""En ny båt efter slutet (SF1, `server/nybat.py`): långt från den förra i samma hav, stängt en stund där det inte går, aldrig
utelåst, och beskedet till den som var borta när båten slutade."""
import contextlib
import json
import math
import threading
import time

import pytest
from test_byt_hav import _answer, _area, _hello, _ws
from test_omraden import _until, lobby  # noqa: F401  (fixturen)

from server.app import LostPlace, read_end
from server.nybat import CLEAR_NM, CLOSED_S, FILE, KEPT_S, Ends, can_avoid
from server.omrade import BOATS, WORLD_AREAS
from server.overgivna import Abandoned
from server.spelare import new_key, owner
from sim.area import AREAS


class _Clock:
    t = 1_000_000.0

    def __call__(self) -> float:
        return self.t


def _frames(a, n: int = 30) -> list:
    out, t = [], a.clock.last
    for _ in range(n):
        t += 0.1
        out += a.frame(t)
    return out


def _posts(frames, kind: str) -> list[dict]:
    return [json.loads(text) for _, k, text in frames if k == kind]


def _lose(a, n: int, how: str = "lost") -> None:
    g = a.room.games[n]
    g.world.end(how, cause="krossad på djupet" if how == "lost" else None, boat=g.boat.id)


# ---------------------------------------------------------------------- reglerna och filen
def test_only_the_big_seas_reach_thirty_miles():
    mid = {k: AREAS[k].size_nm / 2 for k in WORLD_AREAS}
    assert can_avoid("karibien", 30.0, 30.0) and can_avoid("norska", 1.0, 1.0)
    assert not can_avoid("nord3", mid["nord3"], mid["nord3"]) and not can_avoid("clyde", mid["clyde"], 10.0)


def test_the_small_sea_is_closed_two_hours_also_after_a_restart(tmp_path):
    clock = _Clock()
    e = Ends(tmp_path, clock)
    e.add("a", "nord3", 10.0, 10.0, "SUB-1")
    until = clock.t + CLOSED_S
    assert e.closed_until("a", "nord3") == until and e.closed_until("b", "nord3") is None and e.closed_until("a", "clyde") is None
    clock.t += 60
    e.add("a", "nord3", 10.0, 10.0, "SUB-1")                        # samma slut en gång till förlänger inget
    e = Ends(tmp_path, clock)
    assert e.closed_until("a", "nord3") == until and (tmp_path / FILE).stat().st_mode & 0o777 == 0o600
    clock.t = until
    assert e.closed_until("a", "nord3") is None and e.avoid("a", "nord3") == [10.0, 10.0]
    clock.t += KEPT_S
    assert e.avoid("a", "nord3") is None
    e.add("c", "clyde", 1.0, 1.0, "SUB-2")
    assert list(json.loads((tmp_path / FILE).read_text())["slut"]) == ["c"]       # glömt i filen också


@pytest.mark.parametrize("text", ("{", "[]", '{"slut": []}', '{"slut": {"a": {"omrade": "clyde"}, "b": 3}}'))
def test_a_broken_file_is_no_ends(tmp_path, text):
    (tmp_path / FILE).write_text(text)
    assert Ends(tmp_path).posts == {}


# ---------------------------------------------------------------------- områdets process
@pytest.mark.slow
@pytest.mark.parametrize("area,seed", [("karibien", 5), ("karibien", 12), ("norska", 5), ("norska", 12)])
def test_the_new_boat_goes_in_thirty_miles_away_also_in_a_full_sea(tmp_path, area, seed):
    a, me = _area(tmp_path, area, seed), new_key()
    for c in range(2, BOATS + 1):
        a.enter(c, new_key())
    a.enter(1, me)
    n = a.conns[1].n
    _lose(a, n)
    frames = _frames(a)
    (end,) = _posts(frames, "n")
    assert end["spelare"] == owner(me) and not _posts(frames, "t")            # han såg det själv
    assert not _posts(_frames(a), "n")                                       # en gång
    a.leave(1)
    assert not _posts(_frames(a), "t")
    assert _hello(a.enter(9, me, avoid=[end["x"], end["y"]]))["new_boat"]
    s = a.room.games[a.conns[9].n].boat.state
    assert math.hypot(s.x - end["x"], s.y - end["y"]) >= CLEAR_NM
    assert a.room.games[0].world.mission["avoid"] == {} and any("undvik" in r for r in a.room.journal)


@pytest.mark.slow
def test_a_small_sea_gives_the_place_furthest_away(tmp_path):
    a = _area(tmp_path, "nord3")
    a.enter(1, new_key(), avoid=[2.0, 2.0])
    s = a.room.games[a.conns[1].n].boat.state
    assert math.hypot(s.x - 2.0, s.y - 2.0) >= 0.6 * AREAS["nord3"].size_nm


def test_a_loss_in_the_new_world_is_told_though_the_boat_has_the_same_id(tmp_path):
    """Världen börjar om med samma id:n: förut fick ingen veta om nästa förlust, och regeln om platsen gällde inte."""
    a, me = _area(tmp_path, "karibien"), new_key()
    ends = Ends(tmp_path, world=lambda: a.epoch)
    seen = []
    for world in (1, 2):
        a.enter(1, me)
        a.enter(2, new_key())                   # havet går
        n = a.conns[1].n
        a.room.games[n].boat.state.x = 10.0 * world
        a.leave(1, grace=False)
        _lose(a, n)
        frames = _frames(a)
        (end,), (post,) = _posts(frames, "n"), _posts(frames, "t")
        seen.append((a.room.games[n].boat.id, end["epok"]))
        ends.add(end["spelare"], "karibien", end["x"], end["y"], end["id"], end["epok"])
        assert ends.avoid(owner(me), "karibien") == [round(end["x"], 2), round(end["y"], 2)] and post["slut"] == "forlorad"
        if world == 1:
            a.room = a._end_epoch(7, a.epoch, {}, [], "havet")
            assert not a._end_told and not a._end_done and ends.avoid(owner(me), "karibien") is None      # den förra världens
            a.taken.clear()
            a.save()
            a = _area(tmp_path, "karibien")                 # också ur sparfilen
    assert seen == [(seen[0][0], 1), (seen[0][0], 2)]


def test_every_sea_has_its_own_end_and_the_old_file_is_read(tmp_path):
    (tmp_path / FILE).write_text(json.dumps({"slut": {"a": {"omrade": "nord3", "x": 10.0, "y": 10.0, "tid": 1_000_000.0, "bat": "OWN"}}}))
    clock = _Clock()
    clock.t += 60
    e = Ends(tmp_path, clock)
    until = e.closed_until("a", "nord3")
    assert until == 1_000_000.0 + CLOSED_S
    e.add("a", "clyde", 5.0, 5.0, "x1", 1)                  # ett slut i ett annat hav öppnar inte det stängda
    e.add("a", "karibien", 5.0, 5.0, "x2", 1)
    e = Ends(tmp_path, clock)
    assert e.closed_until("a", "nord3") == until and e.closed_until("a", "clyde") == clock.t + CLOSED_S and e.avoid("a", "karibien")
    e = Ends(tmp_path, clock, world=lambda: 2)              # en ny värld: den gamlas slut gäller inte
    assert e.closed_until("a", "clyde") is None and e.avoid("a", "karibien") is None


@pytest.mark.parametrize("read", (True, False))
def test_the_end_is_seen_first_when_the_last_sheet_is_read(tmp_path, read):
    """En sida som laddas om under de sista sekunderna får facit i menyn, också om området stänger direkt."""
    a, me = _area(tmp_path, "karibien"), new_key()
    a.acks.add(1)
    a.enter(1, me)
    n = a.conns[1].n
    _lose(a, n)
    frames = _frames(a)
    assert _posts(frames, "n") and not _posts(frames, "t")
    if read:
        a.end_seen(1)
    a.leave(1)
    posts = _posts(a.unread(), "t")
    assert len(posts) == (0 if read else 1) and (read or posts[0]["facit"]["rubrik"])
    a.save()
    b = _area(tmp_path, "karibien")
    assert not _posts(_frames(b), "n") and len(b.taken) == len(posts)


def test_a_captain_aboard_when_the_process_died_is_told_too(tmp_path):
    a, me = _area(tmp_path, "karibien"), new_key()
    a.acks.add(1)
    a.enter(1, me)
    _lose(a, a.conns[1].n)
    _frames(a)
    a.save()
    b = _area(tmp_path, "karibien")
    (post,) = b.taken.values()
    assert b.enter(2, me) == [(-1, "t", json.dumps(post)), (2, "b", "")]        # han går in först: beskedet, ingen ny båt
    assert post["ombord"] and post["facit"]["rubrik"] and not _posts(_frames(b), "t")
    assert str(LostPlace({**post, "omrade": "karibien"})) == f"{post['bat']} gick förlorad i Karibien"
    b.told(post["id"])                                              # lobbyn har beskedet: nu får han en ny båt
    assert _hello(b.enter(3, me))["new_boat"]


def test_an_unread_end_survives_that_the_sea_is_rebuilt(tmp_path):
    from test_varldsdatum import World2, _away
    w = World2(tmp_path)
    a, me = w.open("karibien"), new_key()
    a.acks.add(1)
    a.enter(1, me)
    _lose(a, a.conns[1].n)
    _frames(a)
    a.conns.clear()                                                 # processen dog: `leave` kördes aldrig
    a.room.release(a.room.seats[a.owners.index(owner(me))])
    _away(a, 9)
    assert a.summary()["slut_olast"] == [owner(me)]
    w.reach(60 * 3600)
    b = w.open("karibien", seed=9)
    (post,) = b.taken.values()
    assert b.rebuilt and post["spelare"] == owner(me) and post["ombord"] and post["slut"] == "forlorad"
    assert b.enter(2, me)[-1] == (2, "b", "")


def test_the_old_boat_is_his_wherever_the_last_one_ended(tmp_path):
    a, me = _area(tmp_path, "karibien"), new_key()
    a.enter(1, me)
    s = a.room.games[a.conns[1].n].boat.state
    at = (s.x, s.y)
    a.leave(1)
    assert not _hello(a.enter(2, me, avoid=[*at]))["new_boat"]
    s = a.room.games[a.conns[2].n].boat.state
    assert math.hypot(s.x - at[0], s.y - at[1]) < 1.0


@pytest.mark.parametrize("how", ("lost", "patrol_done", "quit"))
def test_who_was_away_when_the_boat_ended_is_told_once_with_the_facit(tmp_path, how):
    a, me, other = _area(tmp_path, "karibien"), new_key(), new_key()
    a.enter(1, me)
    a.enter(2, other)
    n = a.conns[1].n
    a.leave(1, grace=False)
    _lose(a, n, how)
    frames = _frames(a)
    if how == "quit":
        assert not _posts(frames, "t") and not _posts(frames, "n")
        return
    (post,) = _posts(frames, "t")
    assert post["slut"] == ("forlorad" if how == "lost" else "slut") and post["facit"]["rubrik"] and _posts(frames, "n")
    assert not _posts(_frames(a), "t")
    a.save()
    b = _area(tmp_path, "karibien")                                 # lobbyn hann inte kvittera: samma besked, inget nytt slut
    assert list(b.taken) == [post["id"]] and not _posts(_frames(b), "n") and len(b.taken) == 1
    ab = Abandoned(tmp_path)
    assert ab.add(post["id"], owner(me), "karibien", post["bat"], post["slut"], post["facit"])
    e = LostPlace(Abandoned(tmp_path).of(owner(me)))
    assert e.lost["facit"] == post["facit"] and "medan ni var borta" in str(e)


def test_a_file_from_before_tells_nothing_old(tmp_path):
    a, me = _area(tmp_path, "karibien"), new_key()
    a.enter(1, me)
    n = a.conns[1].n
    _lose(a, n)
    _frames(a)
    a.leave(1, grace=False)
    state = a.to_state()
    del state["slut_sagda"], state["slut_klara"], state["raknade_bragder"]
    a.store.save(iter([json.dumps(state)]))
    b = _area(tmp_path, "karibien")
    assert not [f for f in _frames(b) if f[1] in "nt"] and not b.taken


# ---------------------------------------------------------------------- över nätet
@pytest.mark.slow
def test_the_lobby_closes_the_small_sea_but_never_locks_anyone_out(lobby, monkeypatch):  # noqa: F811
    addr, srv, _ = lobby
    key = new_key()
    srv.ends.add(owner(key), "nord3", 10.0, 10.0, "SUB-9")
    with contextlib.ExitStack() as stack:
        no = _answer(_ws(stack, addr, "nord3", key))
        assert no["stangt"]["omrade"] == "nord3" and "för litet" in no["error"] and "(UTC)" in no["error"]
        assert _answer(_ws(stack, addr, "nord3", new_key()))["hello"]["new_boat"]         # bara hans hav är stängt
        # inget annat hav har plats: han får gå in ändå
        monkeypatch.setattr(srv.areas, "has_room", lambda k, *a: k == "nord3")
        ws = _ws(stack, addr, "nord3", key)
        assert _answer(ws)["hello"]["new_boat"]
        ws.close()
        monkeypatch.undo()
        assert not _answer(_ws(stack, addr, "nord3", key))["hello"]["new_boat"]          # båten han fick är hans
        assert _until(lambda: srv.ends.avoid(owner(key), "nord3") == [10.0, 10.0])


@pytest.mark.slow
def test_who_comes_back_after_a_break_to_an_ended_boat_gets_no_new_one(lobby):  # noqa: F811
    addr, srv, _ = lobby
    key = new_key()
    srv.ends.add(owner(key), "karibien", 10.0, 10.0, "x", srv.world.number)
    with contextlib.ExitStack() as stack:
        no = _answer(_ws(stack, addr, "karibien", key, igen=True))
        assert no["error"].startswith("servern tog er ur spelet") and "patrull är slut" in no["error"]
        assert _answer(_ws(stack, addr, "karibien", key))["hello"]["new_boat"]            # ur menyn: en ny båt


@pytest.mark.slow
def test_the_notice_waits_until_the_captain_has_read_it(lobby):  # noqa: F811
    addr, srv, _ = lobby
    new, old = new_key(), new_key()
    facit = {"rubrik": "B-4 är förlorad", "rader": [], "ledde": [], "sista": []}
    for i, k in enumerate((new, old)):
        srv.abandoned.add(f"id{i}", owner(k), "karibien", "B-4", "forlorad", facit)
    with contextlib.ExitStack() as stack:
        for _ in range(2):                          # läst av webbläsaren, men sidan laddades om
            assert _answer(_ws(stack, addr, "clyde", new, kvitterar=True))["borta"]["facit"] == facit
        assert _until(lambda: srv.abandoned.of(owner(new)) is not None)
        assert _answer(_ws(stack, addr, "clyde", new, kvitterar=True, sett=True))["hello"]["new_boat"]
        assert srv.abandoned.of(owner(new)) is None
        srv.abandoned.add("id9", owner(new), "clyde", "B-4", "slut", facit)
        srv.recalls.wait_until = lambda h: time.time() + 600 if h == owner(new) else None      # hemkallad för ett skott: facit först
        assert _answer(_ws(stack, addr, "clyde", new, kvitterar=True))["borta"]["facit"] == facit
        assert _answer(_ws(stack, addr, "clyde", new, kvitterar=True, sett=True))["error"].startswith("hemkallad till Poljarnyj")
        ws = _ws(stack, addr, "clyde", old)         # en äldre klient säger inget: stängningen räcker
        assert _answer(ws)["borta"]
        ws.close()
        assert _until(lambda: srv.abandoned.of(owner(old)) is None)


@pytest.mark.slow
def test_a_quick_reload_waits_for_the_notice(lobby):  # noqa: F811
    """Provet i Actions 2026-12-23: sidan laddades om fortare än havet hann lämna beskedet, och spärren svarade i stället för facit."""
    addr, srv, _ = lobby
    key = new_key()
    me, facit = owner(key), {"rubrik": "B-4 är hemkallad", "rader": [], "ledde": [], "sista": []}
    with contextlib.ExitStack() as stack:
        assert _answer(_ws(stack, addr, "karibien", key, kvitterar=True))["hello"]
        srv.recalls.wait_until = lambda h: time.time() + 600 if h == me else None
        srv._finished("karibien", {"spelare": me, "x": 1.0, "y": 1.0, "id": "s1", "epok": srv.world.number})
        assert srv._reading[me][0] == "karibien"
        late = threading.Timer(1.0, srv._taken, ("karibien", {"id": "t1", "spelare": me, "bat": "B-4", "slut": "slut", "facit": facit}))
        late.start()                                # den gamla anslutningen är kvar: servern har inte märkt att sidan laddats om
        assert _answer(_ws(stack, addr, "clyde", key, kvitterar=True))["borta"]["facit"] == facit
        assert me not in srv._reading


@pytest.mark.slow
def test_an_end_read_on_a_dead_connection_is_not_told_again(lobby):  # noqa: F811
    """Ledningen är tyst men inte bruten: kvittensen kom aldrig fram, och den nya anslutningen säger att han har läst slutet."""
    addr, srv, _ = lobby
    key = new_key()
    with contextlib.ExitStack() as stack:
        assert _answer(_ws(stack, addr, "karibien", key, kvitterar=True))["hello"]
        area = srv.areas.open["karibien"]
        seen, real = [], area.end_seen
        area.end_seen = lambda c: (seen.append(c), real(c))
        srv._finished("karibien", {"spelare": owner(key), "x": 1.0, "y": 1.0, "id": "s1", "epok": srv.world.number})
        t = time.monotonic()
        assert "hello" in _answer(_ws(stack, addr, "karibien", key, kvitterar=True, sett=True))
        assert seen and time.monotonic() - t < 7 and owner(key) not in srv._reading and srv.abandoned.of(owner(key)) is None
        # … också när beskedet redan var på väg
        srv._reading[owner(key)] = ("karibien", 999)
        late = threading.Timer(0.5, srv._taken, ("karibien", {"id": "t1", "spelare": owner(key), "bat": "B-4", "slut": "slut"}))
        late.start()
        assert "borta" not in _answer(_ws(stack, addr, "karibien", key, kvitterar=True, sett=True))
        assert srv.abandoned.of(owner(key)) is None


def test_only_the_end_he_has_read_is_struck(tmp_path):
    """Två flikar: den gamla stängde bladet om hans förra båt medan beskedet om nästa väntade, och det ströks oläst (granskningen av LB4, 2026-12-27)."""
    b = Abandoned(tmp_path)
    b.add("nytt", "h", "norska", "B-98", "forlorad", {"rubrik": "x"}, days="eA==")
    b.told("h", "gammalt")
    assert b.of("h")["id"] == "nytt" and list(tmp_path.glob("berattelse-*")) and Abandoned(tmp_path).of("h")
    b.told("h", "nytt")
    assert b.of("h") is None and not list(tmp_path.glob("berattelse-*"))
    said = [read_end({"sett": x}) for x in ("n1", True, None, "", "x" * 41, 1, ["n1"], {})]
    assert said == ["n1", True] + [False] * 6 and read_end({}) is False


def test_the_boat_and_the_notice_have_the_same_number(tmp_path):
    a, me = _area(tmp_path, "karibien"), new_key()
    a.acks.update((1, 2))
    hello = json.loads(next(t for _, k, t in a.enter(1, me) if k == "o"))["hello"]
    other = json.loads(next(t for _, k, t in a.enter(2, new_key()) if k == "o"))["hello"]
    n = a.conns[1].n
    assert hello["slutnr"] != other["slutnr"]
    a.save()
    assert not _area(tmp_path, "karibien")._end_nrs                             # en kopia där båten lever: nästa slut är ett annat
    _lose(a, n)
    (end,) = _posts(_frames(a), "n")
    assert end["id"] == hello["slutnr"]
    a.save()                                                                    # datorn dör medan han läser
    b = _area(tmp_path, "karibien")
    assert [p["id"] for p in _posts(_frames(b), "t")] == [hello["slutnr"]]


@pytest.mark.slow
def test_an_old_end_read_in_another_tab_leaves_the_new_notice(lobby):  # noqa: F811
    addr, srv, _ = lobby
    key = new_key()
    me, facit = owner(key), {"rubrik": "B-4 är förlorad", "rader": [], "ledde": [], "sista": []}
    srv._taken("norska", {"id": "nytt", "spelare": me, "bat": "B-98", "slut": "forlorad", "facit": facit})
    with contextlib.ExitStack() as stack:
        no = _answer(_ws(stack, addr, "clyde", key, kvitterar=True, sett="gammalt"))
        assert no["borta"]["facit"] == facit and no["borta"]["nr"] == "nytt"
        assert _answer(_ws(stack, addr, "clyde", key, kvitterar=True, sett="nytt"))["hello"]["new_boat"]
        assert srv.abandoned.of(me) is None
        # … också när han var ombord och laddade om sidan medan slutet visades
        srv._finished("clyde", {"spelare": me, "x": 1.0, "y": 1.0, "id": "ombord", "epok": srv.world.number})
        srv.recalls.wait_until = lambda h: time.time() + 600 if h == me else None      # beskedet före spärren, fast båten lever i det här provet
        late = threading.Timer(0.5, srv._taken, ("clyde", {"id": "ombord", "spelare": me, "bat": "B-4", "slut": "slut", "facit": facit, "ombord": True}))
        late.start()
        assert _answer(_ws(stack, addr, "karibien", key, kvitterar=True, sett="nytt"))["borta"]["nr"] == "ombord"


@pytest.mark.slow
@pytest.mark.parametrize("sea", ("karibien", "staben"))
def test_after_a_restart_the_captain_gets_the_notice_and_not_a_new_boat(lobby, sea):  # noqa: F811
    """Datorn startade om medan han läste slutet: beskedet också om staben hade valt ett annat hav."""
    addr, srv, root = lobby
    a, key = _area(root, "karibien"), new_key()
    a.world = srv.world.message("karibien")
    a.epoch = srv.world.number
    a.acks.add(1)
    a.enter(1, key)
    _lose(a, a.conns[1].n)
    _frames(a)
    a.save()
    a._write_summary()
    with contextlib.ExitStack() as stack:
        no = _answer(_ws(stack, addr, sea, key, kvitterar=True, ny=False, senast="karibien", forslag="norska"))
        assert no["borta"]["facit"] and "medan ni var borta" not in no["error"], no
        assert _answer(_ws(stack, addr, "norska", key, kvitterar=True, sett=True))["hello"]["new_boat"]
