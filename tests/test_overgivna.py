"""Tolv kaptener på servern och övergivna båtar till sjöss (7.10): taket räknar kaptenerna som är inne, och i ett fullt hav
får den som vill in platsen vars kapten varit borta längst, minst ett dygn i verklig tid."""
import asyncio
import contextlib
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from test_omraden import ORIGIN, _until, lobby  # noqa: F401  (fixturen)
from websockets.exceptions import ConnectionClosed
from websockets.sync.client import connect as ws_connect

from server import granser, handelser, omrade, overfarter, sparande
from server.app import CLOSE_REASON_MAX, LostPlace, Server, close_reason, recalled_text
from server.granser import Guard
from server.lobby import Lobby, LobbyError
from server.omrade import (ABANDONED_S, AREA_FULL, BOATS, MAX_WORLD_BOATS, WORLD_AREAS, WORLD_FULL, Area, AreaFull,
                           Areas, area_path, memory_limit, migrate)
from server.overfarter import Crossings
from server.overgivna import KEPT, Abandoned
from server.spelare import new_key, owner
from sim.events import GameEnded

H = 3600.0


def _area(root, key: str = "karibien", seed: int = 5) -> Area:
    return Area(key, area_path(root, key), seed=seed, now=0.0)


def _hello(frames) -> dict:
    return json.loads(next(t for _, k, t in frames if k == "o" and '"hello"' in t))["hello"]


def _full(root, hours: list[float], rest: bool = True, key: str = "karibien") -> tuple[Area, list[str]]:
    """Ett hav där alla åtta båtar har en ägare som varit borta så många timmar, och båtarna vilar."""
    a = _area(root, key)
    keys = [new_key() for _ in range(BOATS)]
    for c, k in enumerate(keys):
        a.enter(c, k)
    for c in range(BOATS):
        a.leave(c)
    for n, h in enumerate(hours):
        a.seen[n] = time.time() - h * H
        if rest:
            a.room.rest(n)
    return a, keys


# ---------------------------------------------------------------------- regeln i området
def test_a_captain_away_for_less_than_a_day_keeps_the_place(tmp_path):
    a, _ = _full(tmp_path, [23] * BOATS)
    games = list(a.room.games)
    assert a.enter(50, new_key()) == [(50, "e", AREA_FULL)]
    assert a.room.games == games and not a.taken and not any(g.over for g in games)


def test_the_one_away_the_longest_gives_the_place(tmp_path):
    a, keys = _full(tmp_path, [1, 25, 23, 30, 26, 2, 3, 4])
    old, ended = a.room.games[3], []
    old.bus.subscribe(GameEnded, ended.append)
    hello = _hello(a.enter(50, new_key()))
    assert hello["boat"] == 3 and hello["new_boat"] and a.room.games[3] is not old
    assert not a.room.seats[3].resting and a.room.seats[3].who == "kapten"
    # patrullen är avbruten, inte förlorad, och loggen säger varför
    assert old.over and old.outcome_key() == "quit" and [e.outcome for e in ended] == ["quit"]
    row, = handelser.recent(tmp_path, slag="overgiven")
    assert (row["bat"], row["id"], row["borta_h"]) == (3, old.boat.id, 30.0)
    assert row["spelare"] == handelser.short(owner(keys[3]))
    assert _hello(a.enter(51, new_key()))["boat"] == 4                      # sedan den näst längsta …
    assert _hello(a.enter(52, new_key()))["boat"] == 1
    assert a.enter(53, new_key())[-1] == (53, "e", AREA_FULL)               # … men ingen under ett dygn
    assert [_hello(a.enter(60 + n, keys[n]))["boat"] for n in (0, 2, 5)] == [0, 2, 5]      # de andra har sina kvar


def test_no_boat_is_touched_while_there_is_a_place(tmp_path):
    a = _area(tmp_path)
    keys = [new_key() for _ in range(BOATS - 1)]
    for c, k in enumerate(keys):
        a.enter(c, k)
        a.leave(c)
        a.room.rest(c)
        a.seen[c] = time.time() - 1000 * H
    assert _hello(a.enter(50, new_key()))["boat"] == BOATS - 1 and not a.taken
    a.leave(50)
    # full, men en båt har slutat: dess plats först
    a.enter(51, keys[2])
    a.message(51, json.dumps({"op": "command", "a": ["avbryt patrullen bekräftat"]}))
    a.leave(51)
    a.room.games[0].sea.retire()
    assert _hello(a.enter(52, new_key()))["boat"] == 2 and not a.taken


def test_a_connected_captain_is_never_touched(tmp_path):
    a, keys = _full(tmp_path, [25] + [1] * (BOATS - 1))
    a.enter(50, keys[0])
    a.seen[0] = time.time() - 100 * H                       # ombord i fyra dygn
    assert a.enter(51, new_key())[-1] == (51, "e", AREA_FULL)
    a.leave(50)
    assert a.enter(52, new_key())[-1] == (52, "e", AREA_FULL)       # klockan börjar när han går


def test_a_boat_still_in_the_sea_goes_to_rest_first(tmp_path):
    a, keys = _full(tmp_path, [1] * BOATS)
    a.enter(50, keys[0])                                    # någon är inne: havet går
    n = 5
    a.enter(51, keys[n])
    a.leave(51)
    a.seen[n] = time.time() - 30 * H
    assert not a.room.seats[n].resting
    assert a.enter(52, new_key())[-1] == (52, "e", AREA_FULL)       # hon är i havet: tas inte
    g, now = a.room.games[0], 0.0
    g.command("tid 10")
    while not a.room.seats[n].resting and g.now < 3000:
        now += 2.0
        a.touch(50)
        a.frame(now)
    assert a.room.seats[n].resting                          # starpoms kvart har gått: på det vanliga sättet
    assert _hello(a.enter(53, new_key()))["boat"] == n


def test_a_sea_that_stood_still_is_not_locked(tmp_path):
    """Alla åtta försvann samtidigt (en omstart): havet står still när ingen är inne, så ingen båt kom till vila."""
    a, _ = _full(tmp_path, [25] * BOATS, rest=False)
    a.seen[6] -= H
    assert not any(s.resting for s in a.room.seats)
    assert _hello(a.enter(50, new_key()))["boat"] == 6
    kinds = [r[3] for r in a.room.journal if r[2] == 6 and r[3] != "kapten"]
    assert kinds[-4:] == ["vila", "lamnad", "ny", "in"]     # till vila först, och uppspelningen gör detsamma
    assert a.room.in_sea == BOATS                           # de andra är kvar i havet


# ---------------------------------------------------------------------- omstarten och filen
def test_a_restart_neither_brings_the_captains_back_nor_starts_the_clock_again(tmp_path):
    a, keys = _full(tmp_path, [23.5] * BOATS)
    seen = list(a.seen)
    for _ in range(3):                                      # tre utläggningar
        a.save()
        a = _area(tmp_path)
        a.frame(0.1)
    assert a.seen == pytest.approx(seen)
    assert a.enter(50, new_key())[-1] == (50, "e", AREA_FULL)
    a.seen[4] -= H                                          # timmen gick medan servern var nere
    a.save()
    a = _area(tmp_path)
    assert _hello(a.enter(50, new_key()))["boat"] == 4


def test_a_captain_aboard_when_the_server_stops_is_away_from_then(tmp_path):
    a, keys = _full(tmp_path, [1] * BOATS)
    a.enter(50, keys[2])
    a.seen[2] = time.time() - 30 * H                        # gick in för trettio timmar sedan
    a.save()                                                # SIGTERM medan han spelar
    b = _area(tmp_path)
    assert abs(time.time() - b.seen[2]) < 60
    b.seen[2] -= 600
    for _ in range(2):                                      # öppnad och stängd utan honom: klockan börjar inte om
        t = b.seen[2]
        b.save()
        b = _area(tmp_path)
        assert b.seen[2] == pytest.approx(t)
    assert b.enter(51, new_key())[-1] == (51, "e", AREA_FULL)


def test_a_file_from_before_says_when_the_captains_were_last_aboard(tmp_path):
    a, keys = _full(tmp_path, [40] * BOATS)
    a.save()
    old = sparande.read(a.path)
    old["version"], old["saved"] = 6, 5000.0
    del old["fransagna"]
    for s, (seen, starpom) in zip(old["seats"], [(1000.0, False), (1000.0, True), (None, True)]):
        s["seen"], s["starpom"] = seen, starpom
    old["seats"][3].update(owner=None, seen=None, claimed=False, starpom=False)
    new = migrate(old)
    assert [s["seen"] for s in new["seats"][:4]] == [5000.0, 1000.0, 5000.0, None]
    assert new["version"] == omrade.VERSION and new["fransagna"] == []


# ---------------------------------------------------------------------- beskedet
def test_the_lobby_hears_of_it_once_the_sea_is_saved(tmp_path):
    a, keys = _full(tmp_path, [25] + [1] * (BOATS - 1))
    name = a.room.games[0].scenario.boat_name
    out = a.enter(50, new_key())
    assert owner(keys[0]) not in [s["owner"] for s in sparande.read(a.path)["seats"]]
    post, = [json.loads(t) for _, k, t in out if k == "t"]
    assert (post["spelare"], post["bat"]) == (owner(keys[0]), name)
    assert not [1 for _, k, _ in a.frame(0.2) if k == "t"]
    a.save()
    b = _area(tmp_path)                                     # utan kvittens: en gång till när området öppnas
    assert [k for _, k, _ in b.frame(0.1)].count("t") == 1
    b.told(post["id"])
    b.save()
    assert not [1 for _, k, _ in _area(tmp_path).frame(0.1) if k == "t"]


def test_the_lobby_remembers_who_has_not_been_told(tmp_path):
    x = Abandoned(tmp_path)
    assert x.add("1", "h", "clyde", "B-59") and x.add("2", "h", "karibien", "K-119")
    x = Abandoned(tmp_path)
    assert x.of("h") == {"id": "2", "omrade": "karibien", "bat": "K-119"} and x.of("g") is None
    assert x.path.stat().st_mode & 0o777 == 0o600
    x.told("h")
    x = Abandoned(tmp_path)
    assert x.of("h") is None
    assert x.add("2", "h", "karibien", "K-119") and x.of("h") is None       # skickat en gång till: han har fått det
    for i in range(KEPT + 5):
        x.owed[f"h{i}"] = {"id": f"n{i}", "omrade": "clyde", "bat": "B-4"}
    x.add("3", "sist", "clyde", "B-4")
    assert len(x.owed) == KEPT and "sist" in x.owed and "h0" not in x.owed
    x.path.write_text("[1]")
    assert Abandoned(tmp_path).owed == {}


@pytest.mark.slow
def test_the_captain_who_comes_back_is_told_and_chooses_again(lobby, monkeypatch):  # noqa: F811
    addr, srv, root = lobby
    a, keys = _full(root, [25] + [1] * (BOATS - 1))
    a.save()
    name = a.room.games[0].scenario.boat_name

    def first(key, area):
        with ws_connect(f"ws://{addr}/k114", origin=ORIGIN, open_timeout=5, max_size=None) as ws:
            ws.send(json.dumps({"op": "enter", "area": area, "player": key}))
            return json.loads(ws.recv(timeout=30))
    assert first(new_key(), "karibien")["hello"]["boat"] == 0
    assert _until(lambda: srv.abandoned.of(owner(keys[0])) is not None, timeout=10)
    msg = first(keys[0], "clyde")                           # också när han väljer ett annat hav
    assert msg["borta"].pop("nr") and msg["borta"] == {"omrade": "karibien", "bat": name}
    assert msg["error"].startswith("er plats i Karibien har gått till en annan kapten") and name in msg["error"]
    assert _until(lambda: srv.abandoned.of(owner(keys[0])) is None, timeout=5)
    monkeypatch.setattr(granser, "KEYS_PER_NET", 10)
    hello = first(keys[0], "clyde")["hello"]                # en gång: sedan är han inne i en ny båt
    assert hello["area"] == "clyde" and hello["new_boat"]


def test_the_owner_on_his_way_in_when_the_place_goes_gets_no_boat_without_the_notice(tmp_path):
    """Platsen togs innan hans order kom, och lobbyn vet det inte än (granskningen av 7.10): förut fick han en ny båt utan
    besked, och beskedet nästa gång, fast han då hade en levande båt."""
    a, keys = _full(tmp_path, [40, 30] + [1] * (BOATS - 2))
    P = keys[0]
    a.taken["gammalt"] = {"id": "gammalt", "spelare": owner(P), "bat": "K-1"}       # hans båt lever: gammalt, stryks
    assert _hello(a.enter(49, P))["boat"] == 0 and not a.taken
    a.leave(49)
    a.seen[0] = time.time() - 40 * H
    a.room.rest(0)
    a.enter(50, new_key())
    owners = list(a.owners)
    assert a.enter(51, P) == [(51, "b", "")] and a.owners == owners and 51 not in a.conns
    a._untold = list(a.taken)                               # beskedet är inte skickat än: det går före nejet
    assert [k for _, k, _ in a.enter(51, P)] == ["t", "b"]
    a.told(next(iter(a.taken)))                             # lobbyn har det: nu får han en ny båt
    hello = _hello(a.enter(52, P))
    assert hello["boat"] == 1 and hello["new_boat"]


def test_a_captain_with_a_boat_elsewhere_is_not_stopped_by_an_old_notice(tmp_path):
    for more in ({"tell": False}, {"crossing": {"id": "x", "bag": _bag()}}):
        a, keys = _full(tmp_path / str(len(more)) / next(iter(more)), [40, 30] + [1] * (BOATS - 2), key="clyde")
        a.enter(50, new_key())
        assert a.taken and _hello(a.enter(51, keys[0], **more))["boat"] == 1
        assert owner(keys[0]) not in [p["spelare"] for p in a.taken.values()]


def test_the_notice_is_tried_again_when_the_order_goes_to_the_area(tmp_path):
    class Fake:
        closing, closed, staff, asking, hangs = False, 0, 0, 0, False

        def __init__(self):
            self.conns, self.aboard, self.captains, self.done = set(), set(), {}, asyncio.Event()

        def enter(self, c, *a):
            self.conns.add(c)

        async def wind_down(self):
            self.closed += 1
            return True

    async def go():
        srv = Server(data=tmp_path)
        p = srv.areas.open["karibien"] = Fake()
        srv._still_there("h", "karibien")
        srv.abandoned.add("1", "h", "karibien", "B-59")     # kom medan processen startade
        srv._still_there("h", "clyde")
        with pytest.raises(LostPlace):
            await srv.areas.enter("karibien", 1, new_key(), check=lambda: srv._still_there("h", "karibien"))
        assert not p.conns and p.closed == 1 and "karibien" not in srv.areas.open      # ingen process blir kvar
    asyncio.run(go())


def _first(addr, key, area, **more):
    with ws_connect(f"ws://{addr}/k114", origin=ORIGIN, open_timeout=5, max_size=None) as ws:
        ws.send(json.dumps({"op": "enter", "area": area, "player": key, **more}))
        return json.loads(ws.recv(timeout=60))


@pytest.mark.slow
def test_two_at_once_the_one_who_loses_the_place_is_told(lobby, monkeypatch):  # noqa: F811
    monkeypatch.setattr(granser, "KEYS_PER_NET", 10)
    addr, srv, root = lobby
    a, keys = _full(root, [40, 30] + [1] * (BOATS - 2))
    a.save()
    P, name = keys[0], a.room.games[0].scenario.boat_name
    with ThreadPoolExecutor(1) as pool:
        q = pool.submit(_first, addr, new_key(), "karibien")
        time.sleep(0.1)                                     # processen startar än
        msg = _first(addr, P, "karibien")
        assert q.result()["hello"]["boat"] == 0
    assert msg["borta"].pop("nr") and msg["borta"] == {"omrade": "karibien", "bat": name}, msg
    assert _until(lambda: srv.abandoned.of(owner(P)) is None, timeout=5)
    hello = _first(addr, P, "karibien")["hello"]
    assert hello["new_boat"] and hello["boat"] == 1
    assert srv.abandoned.of(owner(P)) is None
    assert not _first(addr, P, "karibien", igen=True)["hello"]["new_boat"]


@pytest.mark.slow
def test_an_old_notice_does_not_stop_a_captain_with_a_living_boat(lobby):  # noqa: F811
    addr, srv, _ = lobby
    P = new_key()
    assert _first(addr, P, "karibien")["hello"]["new_boat"]
    srv.abandoned.add("gammalt", owner(P), "clyde", "B-4")
    hello = _first(addr, P, "karibien", igen=True)["hello"]
    assert not hello["new_boat"] and srv.abandoned.of(owner(P)) is None
    srv.abandoned.add("gammalt2", owner(P), "clyde", "B-4")
    assert _first(addr, P, "norska")["har"]["omrade"] == "karibien"          # frågan om båten han har, inte beskedet
    assert srv.abandoned.of(owner(P)) is None


# ---------------------------------------------------------------------- båten som väntar vid kanten
@pytest.mark.slow
def test_those_waiting_at_the_edge_do_not_shut_an_owner_out(lobby):  # noqa: F811
    """Sex ombord och två som väntar vid kanten är åtta anslutningar, men ägaren till den sjunde båten kommer in."""
    addr, srv, root = lobby
    a, keys = _full(root, [1] * BOATS, key="clyde")
    a.save()
    n = 0

    def go_in(key):
        nonlocal n
        n += 1
        ws = stack.enter_context(ws_connect(f"ws://{addr}/k114", origin=ORIGIN, open_timeout=5, max_size=None,
                                            additional_headers={"X-Forwarded-For": f"203.0.{n}.1"}))
        ws.send(json.dumps({"op": "enter", "area": "clyde", "player": key}))
        return ws, json.loads(ws.recv(timeout=60))
    with contextlib.ExitStack() as stack:
        for i in range(6):
            assert go_in(keys[i])[1]["hello"]["boat"] == i
        for i in range(2):
            srv.crossings.add({"id": f"x{i}", "owner": owner(k := new_key()), "bag": _bag(f"B-{70 + i}")})
            srv.crossings.posts[f"x{i}"]["due"] = 0.0       # framme
            ws, msg = go_in(k)
            while not msg["overfart"]["vantar"]:
                msg = json.loads(ws.recv(timeout=30))
        p = srv.areas.open["clyde"]
        assert (len(p.conns), len(p.aboard)) == (8, 6)
        row = next(r for r in srv.areas.status()["omraden"] if r["nyckel"] == "clyde")
        assert row["kaptener"] == 6 and srv.areas.boats() == 8          # världens tak räknar alla anslutna
        hello = go_in(keys[6])[1]["hello"]
        assert hello["boat"] == 6 and not hello["new_boat"]
        assert go_in(new_key())[1]["error"] == AREA_FULL                # en ny kapten får områdets nej
        assert go_in(keys[7])[1]["hello"]["boat"] == 7


def _bag(name: str = "B-59") -> dict:
    return {"from": "norska", "to": "clyde", "mode": "djupt", "hours": 36.0, "detected": False, "seed": 3, "name": name,
            "hull": 1.0, "health": {}, "cap": {}, "eroded_db": 0.0, "sea_h": 38.0, "fired": 0, "bound": None, "armament": None}


def test_a_boat_waiting_at_the_edge_gets_an_abandoned_place(tmp_path):
    a, keys = _full(tmp_path, [23] * BOATS, key="clyde")
    crossing = {"id": "x", "bag": _bag()}
    assert a.enter(50, B := new_key(), crossing=crossing) == [(50, "w", "x")]
    a.seen[6] -= 2 * H
    out = a.enter(50, B, crossing=crossing)
    assert out[0][1] == "k" and _hello(out)["boat"] == 6 and a.owners[6] == owner(B)
    assert [p["spelare"] for p in a.taken.values()] == [owner(keys[6])]


def test_the_mark_of_a_full_sea_goes_when_a_place_is_free(tmp_path):
    srv = Server(data=tmp_path)
    a, _ = _full(tmp_path, [20] * BOATS, key="clyde")
    a.save()
    assert not srv.areas.place_free("clyde")
    a.seen[1] -= 5 * H
    a.save()
    assert srv.areas.place_free("clyde")
    assert not srv.areas.place_free("karibien")             # aldrig öppnat: inget märke att ta bort
    srv.crossings.add({"id": "a", "owner": "h", "bag": _bag()})
    p, = srv.crossings.of("h")
    srv.crossings.wait(p, overfarter.AREA)
    assert srv.crossings.find("h", "norska") is None        # fullt: han frågas
    srv.crossings.freed(p)
    assert Crossings(tmp_path).find("h", "norska") is not None


def test_the_menu_says_when_the_next_place_is_free_but_never_whose(tmp_path):
    """SP3: alla platser hör till frånvarande kaptener. Menyn får tiden då den som varit borta längst tidigast mister sin."""
    srv = Server(data=tmp_path)
    a, keys = _full(tmp_path, [20, 23, 1, 2, 3, 4, 5, 6], key="clyde")
    a.save()

    def rows():
        return {o["nyckel"]: o for o in srv.areas.status()["omraden"]}
    row = rows()["clyde"]
    assert abs(row["plats_kl"] - (time.time() + 1 * H)) < 5                 # 23 timmar borta: en timme kvar till dygnet
    text = json.dumps(row)
    assert not any(k in text or owner(k)[:16] in text for k in keys)
    assert all("plats_kl" not in o for k, o in rows().items() if k != "clyde")
    a.seen[1] -= 2 * H                                                      # någon har varit borta ett dygn: det finns en plats
    a.save()
    assert "plats_kl" not in rows()["clyde"]


def test_a_boat_between_two_seas_is_never_taken(tmp_path):
    now = [0.0]
    c = Crossings(tmp_path, clock=lambda: now[0])
    c.add({"id": "a", "owner": "h", "bag": _bag()})
    now[0] = 1000 * H
    assert Crossings(tmp_path, clock=lambda: now[0]).find("h", "clyde") is not None


# ---------------------------------------------------------------------- tolv på servern, åtta i ett hav
def test_the_twelfth_captain_comes_in_and_the_thirteenth_does_not(tmp_path):
    assert (BOATS, MAX_WORLD_BOATS) == (8, 12)

    class Fake:
        closing, staff, hangs = False, 0, False

        def __init__(self, key):
            self.key, self.done = key, asyncio.Event()
            self.conns = self.aboard = set()        # alla har en båt
            self.captains = {}

        def enter(self, c, *a):
            self.conns.add(c)

    async def go():
        async def deliver(c, kind, text):
            pass
        areas = Areas(tmp_path, deliver)
        areas.open = {k: Fake(k) for k in WORLD_AREAS}
        for c in range(8):
            await areas.enter("karibien", c, new_key())
        with pytest.raises(AreaFull, match=AREA_FULL):      # den nionde i ett hav …
            await areas.enter("karibien", 8, new_key())
        for c in range(8, 12):                              # … men inte i ett annat, och den tolfte i världen
            await areas.enter("norska", c, new_key())
        status = areas.status()
        assert (status["kaptener"], status["max"]) == (12, 12)
        with pytest.raises(AreaFull, match=WORLD_FULL):
            await areas.enter("clyde", 12, new_key())
        areas.open["karibien"].conns.discard(3)             # en går: taket räknar dem som är inne, inte båtarna
        await areas.enter("clyde", 12, new_key())
        assert areas.boats() == 12
    asyncio.run(go())


def test_the_one_who_lost_the_net_is_not_shut_out_by_his_own_dead_connection(tmp_path):
    """L1: alla platser är tagna, och en av kaptenerna går in igen innan servern märkt att hans förra anslutning är död. Området får
    frågan ("båten har redan en kapten", som klienten försöker igen på), i stället för att lobbyn säger fullt."""
    from server.omrade import AreaProcess

    async def go():
        async def deliver(c, kind, text):
            pass
        areas = Areas(tmp_path, deliver)
        keys = [new_key() for _ in range(MAX_WORLD_BOATS)]
        for k, mine in (("karibien", keys[:8]), ("norska", keys[8:])):
            p = areas.open[k] = AreaProcess(k, tmp_path / k, 1, deliver)
            for key in mine:
                c = keys.index(key)
                p.enter(c, key)
                p.aboard.add(c)
        with pytest.raises(AreaFull, match=AREA_FULL):
            await areas.enter("karibien", 20, new_key())
        assert 20 not in areas.open["karibien"].conns
        assert 21 in (await areas.enter("karibien", 21, keys[2])).conns             # hans egen båt, i ett fullt hav och en full värld
        with pytest.raises(AreaFull, match=AREA_FULL):                              # de andra haven är fulla för honom som för alla
            await areas.enter("karibien", 22, keys[9])
        with pytest.raises(AreaFull, match=WORLD_FULL):
            await areas.enter("norska", 23, new_key())
        areas.open["karibien"].leave(21)
        areas.open["karibien"].leave(2)                                             # den döda är borta: platsen är ledig
        assert 24 in (await areas.enter("karibien", 24, new_key())).conns
    asyncio.run(go())


def test_twelve_captains_fit_within_the_limits_but_no_address_gets_more_than_before():
    guard, lob = Guard(b"s" * 32), Lobby()
    for i in range(MAX_WORLD_BOATS):
        addr = guard.address(f"203.0.113.{i}")
        guard.connection(addr)
        lob.connect(addr)
        guard.player(addr, owner(new_key()), addr)
        guard.boat_in(addr)
    one = guard.address("198.51.100.7")
    for _ in range(2):
        guard.player(one, owner(new_key()), one)
        guard.boat_in(one)
    with pytest.raises(LobbyError):
        guard.boat_in(one)
    guard.player(one, owner(new_key()), one)
    with pytest.raises(LobbyError):
        guard.player(one, owner(new_key()), one)


def test_the_old_memory_limit_keeps_the_old_ceiling(tmp_path, monkeypatch, capsys):
    """Tjänstfilen följer inte med en utläggning (`deploy/installera.sh`): med 256 MB släpper lobbyn inte in tolv."""
    proc, unit = tmp_path / "cgroup", tmp_path / "fs" / "system.slice" / "k114.service"
    unit.mkdir(parents=True)
    proc.write_text("0::/system.slice/k114.service\n")
    limits = {}
    for text in ("268435456\n", "1073741824\n", "max\n"):
        (unit / "memory.max").write_text(text)
        limits[text] = memory_limit(proc, tmp_path / "fs")
    assert list(limits.values()) == [256 << 20, 1 << 30, None] and memory_limit(tmp_path / "saknas") is None

    async def deliver(c, kind, text):
        pass
    for limit, most in ((256 << 20, 8), (1 << 30, MAX_WORLD_BOATS), (None, MAX_WORLD_BOATS)):
        monkeypatch.setattr(omrade, "memory_limit", lambda limit=limit: limit)
        assert Areas(tmp_path, deliver).status()["max"] == most
        assert ("installera.sh" in capsys.readouterr().err) == (most == 8)
    unit_file = (Path(__file__).parents[1] / "deploy" / "k114.service").read_text()
    assert "MemoryMax=1536M\n" in unit_file and omrade.WORLD_MEMORY == 1 << 30


# ---------------------------------------------------------------------- stängningsramen
def test_the_reason_in_the_closing_frame_fits_in_bytes():
    text = recalled_text(1.8e9)
    assert len(text[:120].encode()) > CLOSE_REASON_MAX      # det som gav "control frame too long"
    for t in (text, "å" * 200, "x" + "ö" * 200, "kort"):
        r = close_reason(t)
        assert len(r.encode()) <= CLOSE_REASON_MAX and t.startswith(r)
    assert close_reason("x" + "ö" * 200) == "x" + "ö" * 61


@pytest.mark.slow
def test_a_long_no_closes_the_connection_properly(lobby):  # noqa: F811
    addr, srv, _ = lobby
    key = new_key()
    srv.recalls.add(owner(key))
    with ws_connect(f"ws://{addr}/k114", origin=ORIGIN, open_timeout=5, max_size=None) as ws:
        ws.send(json.dumps({"op": "enter", "area": "karibien", "player": key}))
        text = json.loads(ws.recv(timeout=10))["error"]
        with pytest.raises(ConnectionClosed):
            ws.recv(timeout=10)
        assert ws.close_code == 1008 and text.startswith(ws.close_reason) and len(ws.close_reason) > 60
