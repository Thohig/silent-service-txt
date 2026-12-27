"""Den som var utloggad när hela världen slutade (VS1): varför, facit för sin egen patrull och patrullen dag för dag i menyn, som när bara
hans båt slutar (LB4). I stängda hav, i det hav som gick i mål och i dem där andra spelar klart; en gång, också efter en omstart."""
import contextlib
import json
import re
import time

import pytest
from test_berattelser import SWEDISH, WORD, _files, _order, _unpack
from test_byt_hav import _answer, _ws
from test_nybat import _posts
from test_omraden import _until, lobby  # noqa: F401  (fixturen)
from test_varldslaget import OVER_W, World, _sailing

from server import granser
from server.app import LostPlace, Server
from server.omrade import OLD_WORLD_S, RESTART_AFTER_S, Areas, area_path
from server.overfarter import Crossings
from server.overgivna import Abandoned
from server.spelare import new_key, owner
from server.varldslaget import WorldState
from sim import en
from sim.epok import WAR_LASTS_S, WAR_W

ENDS = {"avtal": OVER_W, "krigsslut": WAR_W + WAR_LASTS_S}


def _away(w, key: str, c: int, orders=("kurs 090", f"kurs mot {WORD}")) -> str:
    """En kapten som gett order och loggat ut; nyckeln."""
    _, me = w.enter(key, c)
    for o in orders:
        _order(w.seas[key], c, o)
    for _ in range(20):
        w.seas[key].room.step(1.0)
    w.seas[key].leave(c)
    return me


def _end(w, key: str, why: str = "avtal") -> list:
    """Havet `key` når världens slut, och lobbyn och de öppna haven får veta det: ramarna ur havet."""
    if why == "krigsslut":
        w.war(WAR_W)
    w.sea(key).time = ENDS[why] - 1
    w.step(key), w.sync(key)
    w.sea(key).time = ENDS[why]
    if w.sea(key).boats:
        w.sea(key)._check_outcome()
    else:
        w.sea(key).end("epoch_over")
    out = []
    for _, kind, text in w.seas[key].world_up(now=True):
        _, changed = w.ws.heard(key, json.loads(text))
        assert changed and kind == "v"
    for a in w.seas.values():
        out += a.world_state(w.ws.message())
    return out


def _lobby(root) -> Server:
    return Server(data=root)


def _give(srv, key: str, frames) -> list[dict]:
    posts = _posts(frames, "t")
    for p in posts:
        assert srv._taken(key, p)
    return posts


# ---------------------------------------------------------------------- havets process
@pytest.mark.parametrize("why", ENDS)
def test_the_closed_sea_gives_the_facit_and_the_days_when_it_is_opened(tmp_path, why):
    w = World(tmp_path, "clyde", "norska")
    mine = [_away(w, "clyde", c) for c in (1, 2)]
    names = w.seas["clyde"].owners_live()
    w.close("clyde")
    _end(w, "norska", why)
    assert w.ws.last["skal"] == why and all(w.ws.why(owner(k)) == why for k in mine)
    srv, a = _lobby(tmp_path), w.open("clyde")
    assert a.epoch == w.ws.number and a.owners_live() == {}
    posts = _give(srv, "clyde", a.unread())
    assert {p["spelare"]: p["bat"] for p in posts} == names and all(p["varld"] and p["slut"] == "slut" for p in posts)
    others = {b.id for b in a.room.games[0].world.all_boats}
    for p in posts:
        e = LostPlace(srv.abandoned.of(p["spelare"]))
        assert "medan ni var borta: " + {"avtal": "krisen löstes", "krigsslut": "kriget hade pågått i en vecka"}[why] in str(e)
        assert "Starpom hade befälet" in e.lost["slut"] and e.lost["facit"]["rubrik"] == f"{p['bat']} går hem"
        days, text = _unpack(p["dagar"]), json.dumps([p["facit"], _unpack(p["dagar"])], ensure_ascii=False)
        assert any("090" in r["text"] for d in days["sv"] for r in d["rader"])
        assert not SWEDISH.search(json.dumps([d["rader"] for d in days["en"]], ensure_ascii=False))
        assert WORD not in text.lower() and p["spelare"] not in text
        assert not any(re.search(rf"\b{re.escape(i)}\b", text) for i in others if i != p["bat"])
        assert srv._told_days(e, "en")["dagar"] == days["en"]
    # lobbyn och havet dör innan någon loggat in, och havet innan kvittensen
    b = Abandoned(tmp_path)
    assert all(b.of(owner(k))["varld"] == why and b.days(b.of(owner(k))["id"], "sv") for k in mine)
    again = w.open("clyde")
    assert again.epoch == a.epoch and sorted(p["id"] for p in _posts(again.unread(), "t")) == sorted(p["id"] for p in posts)
    for p in posts:
        again.told(p["id"])
    again.save()
    assert not w.open("clyde").taken


def test_the_sea_that_reached_the_end_tells_everyone_away_and_they_are_in_the_lobbys_list(tmp_path):
    w = World(tmp_path, "norska")
    away = [_away(w, "norska", c) for c in (1, 2)]
    _, aboard = w.enter("norska", 3)
    w.seas["norska"].acks.add(3)
    a, srv = w.seas["norska"], None
    n = a.conns[3].n
    a.room.rest(a.owners.index(owner(away[0])))                     # den ena vilar: havet når henne aldrig
    frames = _end(w, "norska")
    assert {p["spelare"] for p in _posts(frames, "t")} == {owner(k) for k in away}
    assert all(w.ws.why(owner(k)) == "avtal" for k in away)
    srv = _lobby(tmp_path)
    _give(srv, "norska", frames)
    assert all(srv.abandoned.of(owner(k))["varld"] == "avtal" for k in away)
    # han som var inne ser slutet som förut, och läser han det klart kommer inget besked
    assert a.owners[n] == owner(aboard) and a.room.seats[n].connected and not _posts(a.frame(1.0), "t")
    a.end_seen(3)
    a.leave(3)
    assert not _posts(a.unread(), "t") and srv.abandoned.of(owner(aboard)) is None


def test_who_leaves_the_end_unread_gets_the_notice_too(tmp_path):
    w = World(tmp_path, "norska")
    _, me = w.enter("norska", 1)
    a = w.seas["norska"]
    a.acks.add(1)
    for _ in range(5):
        a.room.step(1.0)
    assert not _posts(_end(w, "norska"), "t")
    a.leave(1)
    (p,) = _posts(a.unread(), "t")
    srv = _lobby(tmp_path)
    assert p["ombord"] and p["varld"] and srv._taken("norska", p)
    e = LostPlace(srv.abandoned.of(owner(me)))
    assert "medan ni var borta" not in str(e) and "krisen löstes" in str(e)


def test_the_end_of_the_world_closes_no_sea_for_the_new_boat(tmp_path):
    w = World(tmp_path, "clyde")
    _, me = w.enter("clyde", 1)
    w.seas["clyde"].acks.add(1)
    (n,) = _posts(_end(w, "clyde"), "n")
    srv = _lobby(tmp_path)
    srv._finished("clyde", n)
    assert n["varld"] and srv.ends.last(owner(me)) is None and srv.ends.closed_until(owner(me), "clyde") is None


def test_the_boats_in_a_sea_where_others_play_on_end_when_they_do(tmp_path):
    w = World(tmp_path, "clyde", "norska")
    away = _away(w, "clyde", 1)
    w.enter("clyde", 2), w.enter("norska", 1)
    w.seas["clyde"].acks.add(2)
    assert not _posts(_end(w, "norska"), "t")
    a = w.seas["clyde"]
    assert owner(away) in a.owners_live()                           # båten lever än: han får gå ombord och spela klart
    a.over_t = time.time() - OLD_WORLD_S
    a._ending()
    frames = a.frame(1.0)
    assert [p["spelare"] for p in _posts(frames, "t")] == [owner(away)]
    # kvar när havet börjar om, utan att ha läst klart: också de, sparat med det nya havet
    a.ended_t = time.time() - RESTART_AFTER_S
    (p,) = _posts(a.frame(2.0), "t")
    assert p["ombord"] and a.epoch == w.ws.number and p["id"] in w.open("clyde").taken


def test_an_open_sea_with_nobody_in_it_tells_them_before_it_starts_over(tmp_path):
    w = World(tmp_path, "clyde", "norska")
    away = _away(w, "clyde", 1)
    frames = _end(w, "norska")
    assert [p["spelare"] for p in _posts(frames, "t")] == [owner(away)] and w.seas["clyde"].epoch == w.ws.number


def test_a_pass_is_no_exception(tmp_path):
    w = World(tmp_path, "norska")
    p = w.open("bjorno")
    p.owners[0], p.seen[0] = owner(new_key()), time.time()
    h = p.owners[0]
    w.close("bjorno")
    _end(w, "norska")
    assert w.ws.why(h) is None                                      # `World` känner bara haven
    assert [q["spelare"] for q in _posts(w.open("bjorno").unread(), "t")] == [h]


def test_a_boat_on_its_way_to_another_sea_goes_on_in_the_new_world_and_gets_no_notice(tmp_path):
    w = World(tmp_path, "clyde", "norska")
    crossings = w.ws.crossings = Crossings(tmp_path)
    sailor, me = _sailing(w), _away(w, "clyde", 7)
    w.close("clyde")
    _end(w, "norska")
    assert [p["bag"]["to"] for p in crossings.of(owner(sailor))] == ["norska"] and w.ws.why(owner(sailor)) is None
    assert [p["spelare"] for p in _posts(w.open("clyde").unread(), "t")] == [owner(me)]


def test_an_older_file_and_one_that_cannot_be_read_say_only_why(tmp_path, capsys, monkeypatch):
    from server import omrade, sparande
    w = World(tmp_path, "clyde", "norska")
    me = _away(w, "clyde", 1)
    w.close("clyde")
    _end(w, "norska")
    path = area_path(tmp_path, "clyde")
    state = sparande.read(path)
    for k in ("slut_klara", "slut_sagda", "slut_ombord", "slut_nr"):        # från före SF1
        del state[k]
    monkeypatch.setattr(sparande, "read", lambda p: json.loads(json.dumps(state)))
    keep = path.read_bytes()
    assert [p["spelare"] for p in _posts(w.open("clyde").unread(), "t")] == [owner(me)]
    path.write_bytes(keep)
    state["sea"] = {"trasigt": 1}
    a = w.open("clyde")
    assert not a.taken and a.epoch == w.ws.number and w.ws.why(owner(me)) == "avtal" and "sluten i den förra världen" in capsys.readouterr().err
    path.write_bytes(keep)
    monkeypatch.setattr(omrade, "EPOCH", omrade.EPOCH + 1)                  # en ändring som inte går att migrera
    assert not w.open("clyde").taken


# ---------------------------------------------------------------------- havets process dör, eller filen går inte att läsa in
class _Dead(BaseException):
    """Processen dog: inget `except Exception` hinner göra något."""


def _closed_and_over(tmp_path, n=1):
    w = World(tmp_path, "clyde", "norska")
    mine = [_away(w, "clyde", c) for c in range(1, n + 1)]
    w.close("clyde")
    _end(w, "norska")
    return w, mine


def _dies(*_, **__):
    raise _Dead


def test_a_sea_that_hangs_or_kills_the_process_starts_over_without_the_notices(tmp_path, monkeypatch):
    from server.omrade import AreaProcess, Sea
    w, (me,) = _closed_and_over(tmp_path)
    path, reads = area_path(tmp_path, "clyde"), []
    keep = path.read_bytes()

    def dies(state):
        reads.append(1)
        raise _Dead
    monkeypatch.setattr(Sea, "from_state", dies)
    for _ in range(2):                                              # dog den kan det ha varit en omstart: ett försök till
        with pytest.raises(_Dead):
            w.open("clyde")
    a = w.open("clyde")
    assert a.epoch == w.ws.number and not a.taken and len(reads) == 2 and a.store.read_fall() is None
    assert w.ws.why(owner(me)) == "avtal"                           # varför får han veta som förut
    path.write_bytes(keep)
    with pytest.raises(_Dead):                                      # hängde den räknar lobbyn också, när den dödat processen: aldrig en gång till
        w.open("clyde")
    AreaProcess("clyde", path, 1, None)._note_hang()
    assert w.open("clyde").epoch == w.ws.number and len(reads) == 3


def test_a_process_that_died_once_while_reading_still_gives_the_notices(tmp_path, monkeypatch):
    from server.omrade import Sea
    w, (me,) = _closed_and_over(tmp_path)
    with monkeypatch.context() as m, pytest.raises(_Dead):
        m.setattr(Sea, "from_state", _dies)
        w.open("clyde")
    a = w.open("clyde")
    assert [p["spelare"] for p in a.taken.values()] == [owner(me)] and a.store.read_fall() is None


def test_a_file_that_made_the_clock_fall_is_not_read_twice_when_its_world_is_over(tmp_path, monkeypatch):
    from server.omrade import Sea
    w, _ = _closed_and_over(tmp_path)
    store = w.seas["norska"].store.__class__(area_path(tmp_path, "clyde"), "clyde")
    store.write_fall({"hav": 20, "i_rad": 2, "fore": time.time()})
    reads, real = [], Sea.from_state
    monkeypatch.setattr(Sea, "from_state", lambda state: reads.append(1) or real(state))
    assert len(w.open("clyde").taken) == 1 and len(reads) == 1


@pytest.mark.parametrize("still_open", [False, True])
def test_the_process_dies_between_the_archive_and_the_new_file(tmp_path, monkeypatch, still_open):
    from server.sparande import Store
    if still_open:                                                  # havet är öppet när världen slutar: `Area._restart`
        w = World(tmp_path, "clyde", "norska")
        me = _away(w, "clyde", 1)
    else:
        w, (me,) = _closed_and_over(tmp_path)
    real = Store.end_epoch

    def dies(self, *a, **k):
        real(self, *a, **k)
        raise _Dead
    with monkeypatch.context() as m, pytest.raises(_Dead):
        m.setattr(Store, "end_epoch", dies)
        _end(w, "norska") if still_open else w.open("clyde")
    a = w.open("clyde")
    (p,) = a.taken.values()
    assert p["spelare"] == owner(me) and p["facit"] and p["dagar"] and a.epoch == w.ws.number
    again = w.open("clyde")                                         # nu är de sparade
    assert again.epoch == a.epoch and list(again.taken) == [p["id"]] and again.store.epochs() and not again.owners_live()


def test_one_boat_whose_report_cannot_be_built_costs_nobody_else_theirs(tmp_path, monkeypatch, capsys):
    from sim import facit
    w, mine = _closed_and_over(tmp_path, 3)
    real, bad = facit.build, []

    def build(world, boat, *a, **k):
        bad.append(boat.id)
        if boat.id == bad[0]:
            raise ValueError("trasig")
        return real(world, boat, *a, **k)
    monkeypatch.setattr(facit, "build", build)
    a = w.open("clyde")
    posts = {p["spelare"]: p for p in a.taken.values()}
    assert set(posts) == {owner(k) for k in mine} and sum("facit" in p for p in posts.values()) == 2
    assert "slutrapporten för" in capsys.readouterr().err
    srv = _lobby(tmp_path)
    _give(srv, "clyde", a.unread())
    poor = next(h for h, p in posts.items() if "facit" not in p)
    assert "krisen löstes" in str(LostPlace(srv.abandoned.of(poor)))


@pytest.mark.parametrize("read", [False, True])
def test_the_only_captain_reads_the_end_when_everything_dies(tmp_path, read):
    """Ingen annan är borta: förut sparades havet inte, och han fick en ny båt utan ett ord."""
    from server import sparande
    w = World(tmp_path, "norska")
    _, me = w.enter("norska", 1)
    a = w.seas["norska"]
    a.acks.add(1)
    _order(a, 1, "kurs 090")
    for _ in range(20):
        a.room.step(1.0)
    a.save()
    w.sea("norska").time = OVER_W - 1
    w.step("norska"), w.sync("norska")
    w.sea("norska").time = OVER_W
    w.sea("norska")._check_outcome()
    frames = a.frame(1.0)
    assert not _posts(frames, "t") and w.ws.number == 1             # sparat innan lobbyn får veta att världen är slut
    assert sparande.read(area_path(tmp_path, "norska"))["slut_ombord"] == [a.room.games[a.conns[1].n].boat.id]
    for f in _posts(frames, "v"):
        w.ws.heard("norska", f)
    a.world_state(w.ws.message())
    if read:
        a.end_seen(1)
    b = w.open("norska")                                            # kill -9 på lobbyn och havet
    srv = _lobby(tmp_path)
    assert b.epoch == w.ws.number == 2 and w.ws.why(owner(me)) is None
    if read:
        assert not b.taken                                          # läst: inte en gång till
        return
    (p,) = _give(srv, "norska", b.unread())
    e = LostPlace(srv.abandoned.of(owner(me)))
    assert p["ombord"] and p["facit"] and p["dagar"] and "krisen löstes" in str(e) and "medan ni var borta" not in str(e)


# ---------------------------------------------------------------------- lobbyn
def test_who_has_been_told_why_gets_no_late_notice(tmp_path):
    """Clyde öppnas först långt efter att han fått en ny båt: beskedet om den gamla är gammalt, och tränger aldrig undan ett nyare."""
    w = World(tmp_path, "clyde", "norska")
    me = _away(w, "clyde", 1)
    w.close("clyde")
    _end(w, "norska")
    w.ws.told(owner(me))
    srv = _lobby(tmp_path)
    srv.abandoned.add("nytt", owner(me), "norska", "B-98", "forlorad", {"rubrik": "x"})
    assert len(_give(srv, "clyde", w.open("clyde").unread())) == 1          # kvitterat, men inget besked
    assert srv.abandoned.of(owner(me))["id"] == "nytt"


def test_the_reason_is_the_one_for_his_world_when_two_have_ended(tmp_path):
    w = World(tmp_path, "clyde", "norska")
    me = _away(w, "clyde", 1)
    w.close("clyde")
    _end(w, "norska", "krigsslut")
    _end(w, "norska", "avtal") if w.seas["norska"].epoch == w.ws.number else None
    assert w.ws.number == 3 and w.ws.last["skal"] == "avtal"
    srv = _lobby(tmp_path)
    _give(srv, "clyde", w.open("clyde").unread())
    assert srv.abandoned.of(owner(me))["varld"] == "krigsslut"


def test_only_a_sea_from_an_ended_world_where_he_had_a_boat_is_opened(tmp_path):
    import asyncio
    w = World(tmp_path, "clyde", "norska", "karibien")
    me = _away(w, "clyde", 1)
    _away(w, "karibien", 1)
    for k in ("clyde", "karibien"):
        w.close(k)
    asked = []

    async def nothing(*_):
        pass
    areas = Areas(tmp_path, nothing, world=w.ws)

    async def ask(key, op, h, **_):
        asked.append(key)
    areas._ask = ask
    assert not asyncio.run(areas.unread(owner(me)))                         # världen går
    _end(w, "norska")
    assert asyncio.run(areas.unread(owner(me))) and asked == ["clyde"]
    w.ws.told(owner(me))
    assert not asyncio.run(areas.unread(owner(me))) and asked == ["clyde"]


# ---------------------------------------------------------------------- en riktig server
@pytest.mark.slow
@pytest.mark.parametrize("why", ENDS)
def test_over_the_server_two_tabs_and_a_new_boat(lobby, why, monkeypatch):  # noqa: F811
    """Världen slutar medan en kapten är inne i Norska havet; två var borta i stängda hav och en i samma hav."""
    addr, srv, root = lobby
    for limit in ("BOATS_PER_ADDRESS", "NEW_KEYS_PER_HOUR", "KEYS_PER_NET"):
        monkeypatch.setattr(granser, limit, 20)
    w = World(root, "clyde", "karibien", "norska")
    away = {k: _away(w, k, 1) for k in ("clyde", "karibien", "norska")}
    if why == "krigsslut":
        w.war(WAR_W)
    w.sea("norska").time = ENDS[why] - 8
    w.step("norska"), w.sync("norska")
    for k in list(w.seas):
        w.close(k)
    srv.world.__dict__.update(WorldState(root, srv.world.areas, crossings=srv.crossings).__dict__)
    number = srv.world.number
    with contextlib.ExitStack() as stack:
        ws = _ws(stack, addr, "norska", new_key(), kvitterar=True)
        assert "hello" in _answer(ws)
        assert _until(lambda: srv.world.number == number + 1, timeout=60)
        assert _until(lambda: srv.abandoned.of(owner(away["norska"])) is not None)
        for k, me in away.items():
            with contextlib.ExitStack() as tabs:
                tab, other = (_answer(_ws(tabs, addr, "staben", me, kvitterar=True, **more)) for more in ({}, {"sprak": "en"}))
                assert tab["borta"]["nr"] == other["borta"]["nr"] and tab["borta"]["facit"]["rubrik"].endswith("går hem"), tab
                assert tab["borta"]["omrade"] == k and tab["borta"]["dagar"] and other["borta"]["dagar"]
                assert {"avtal": "krisen löstes", "krigsslut": "en vecka"}[why] in tab["borta"]["slut"]
                for word in (tab["borta"]["slut"], tab["error"]):
                    assert "the world has begun again" in en.tr(word) and not SWEDISH.search(en.tr(word)), en.tr(word)
                hello = _answer(_ws(tabs, addr, "staben", me, kvitterar=True, sett=tab["borta"]["nr"]))["hello"]
                assert hello["new_boat"] and hello["epoch_end"] == why and srv.abandoned.of(owner(me)) is None
        assert _until(lambda: not _files(root))
