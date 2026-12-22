"""Tolv kaptener på servern och övergivna båtar till sjöss (7.10): taket räknar kaptenerna som är inne, och i ett fullt hav
får den som vill in platsen vars kapten varit borta längst, minst ett dygn i verklig tid."""
import asyncio
import json
import time

import pytest
from test_omraden import ORIGIN, _until, lobby  # noqa: F401  (fixturen)
from websockets.exceptions import ConnectionClosed
from websockets.sync.client import connect as ws_connect

from server import granser, handelser, omrade, overfarter, sparande
from server.app import CLOSE_REASON_MAX, Server, close_reason, recalled_text
from server.granser import Guard
from server.lobby import Lobby, LobbyError
from server.omrade import (ABANDONED_S, AREA_FULL, BOATS, MAX_WORLD_BOATS, WORLD_AREAS, WORLD_FULL, Area, AreaFull,
                           Areas, area_path, migrate)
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
    kinds = [r[3] for r in a.room.journal if r[2] == 6]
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
        with ws_connect(f"ws://{addr}/k114", origin=ORIGIN, open_timeout=5) as ws:
            ws.send(json.dumps({"op": "enter", "area": area, "player": key}))
            return json.loads(ws.recv(timeout=30))
    assert first(new_key(), "karibien")["hello"]["boat"] == 0
    assert _until(lambda: srv.abandoned.of(owner(keys[0])) is not None, timeout=10)
    msg = first(keys[0], "clyde")                           # också när han väljer ett annat hav
    assert msg["borta"] == {"omrade": "karibien", "bat": name}
    assert msg["error"].startswith("er plats i Karibien har gått till en annan kapten") and name in msg["error"]
    assert _until(lambda: srv.abandoned.of(owner(keys[0])) is None, timeout=5)
    monkeypatch.setattr(granser, "KEYS_PER_NET", 10)
    hello = first(keys[0], "clyde")["hello"]                # en gång: sedan är han inne i en ny båt
    assert hello["area"] == "clyde" and hello["new_boat"]


# ---------------------------------------------------------------------- båten som väntar vid kanten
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
        closing = False

        def __init__(self, key):
            self.key, self.conns, self.done = key, set(), asyncio.Event()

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
    with ws_connect(f"ws://{addr}/k114", origin=ORIGIN, open_timeout=5) as ws:
        ws.send(json.dumps({"op": "enter", "area": "karibien", "player": key}))
        text = json.loads(ws.recv(timeout=10))["error"]
        with pytest.raises(ConnectionClosed):
            ws.recv(timeout=10)
        assert ws.close_code == 1008 and text.startswith(ws.close_reason) and len(ws.close_reason) > 60
