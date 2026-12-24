"""Överfarten på servern (7.7): områdets ramar och plats, lobbyns fil, och en hel resa mellan två processer."""
import asyncio
import contextlib
import json
import time

import pytest
from test_omraden import _until, lobby  # noqa: F401  (fixturen)
from websockets.sync.client import connect as ws_connect

from server import forbindelse, overfarter
from server.app import Server
from server.omrade import AREA_FULL, BOATS, HARBOR_ENV, WORLD_AREAS, WORLD_FULL, Area, AreaFull, area_path, migrate
from server.overfarter import Crossings, trip_s
from server.spelare import new_key, owner
from sim.goals import TrialGoal
from sim.overfart import AREA, AREA_NAMES, LEGS, WORLD, PASS_AREAS
from sim.stations.navigation import NavigationStation

ORIGIN = "https://thohig.github.io"


@pytest.fixture(autouse=True)
def _workshop(monkeypatch):
    """Överfarten från hamnen är verkstad sedan H2: miljövariabeln öppnar den. De fyra haven är desamma med och utan."""
    monkeypatch.setenv(HARBOR_ENV, "1")


def _hello(frames) -> dict:
    return json.loads(next(t for _, k, t in frames if k == "o" and '"hello"' in t))["hello"]


def _area(tmp_path, key: str, seed: int = 5) -> Area:
    return Area(key, area_path(tmp_path, key), seed=seed, now=0.0)


def _cmd(text: str) -> str:
    return json.dumps({"op": "command", "a": [text]})


def _put(g, x: float, y: float) -> None:
    st, nav = g.boat.state, g.station(NavigationStation)
    st.x, st.y, st.depth, st.ordered_depth = x, y, 80.0, 80.0
    nav.est_x, nav.est_y = x, y


def _leave_harbour(a: Area, c: int) -> list[tuple[int, str, str]]:
    """Kaptenen på anslutning c har gjort provturen och beordrar överfarten vid norra kanten; ramarna tills båten gått."""
    g = a.room.games[a.conns[c].n]
    g.boat.sys.moored = False
    _put(g, 8, 15.4)
    a.room.games[0].world.goal(TrialGoal).finish(g.boat.id, g.now)
    out, t = [], a.clock.last
    for _ in range(400):
        t += 0.1
        out += a.frame(t)
        if g.knowledge.transfer is not None and not any(k == "sagt" for _, k, _ in out):
            a.message(c, _cmd("överfart fort"))
            out.append((c, "sagt", ""))
        if any(k == "f" for _, k, _ in out):
            return out
    raise AssertionError("båten kom inte iväg")


def _post(frames) -> dict:
    return json.loads(next(text for _, k, text in frames if k == "f"))


def _bag(frm="kola", to="norska", name="B-59", **over) -> dict:
    return {"from": frm, "to": to, "mode": "djupt", "hours": 36.0, "detected": False, "seed": 3, "name": name, "hull": 1.0,
            "health": {}, "cap": {}, "eroded_db": 0.0, "sea_h": 38.0, "fired": 0, "bound": None, "armament": None, **over}


# ---------------------------------------------------------------------- områdena
@pytest.mark.parametrize("key", WORLD_AREAS)
def test_every_sea_is_entered_with_a_new_boat(tmp_path, key):
    """H2: alla fyra haven öppnas direkt, på inträdesplatserna (7.9), utan en överfart."""
    assert set(WORLD_AREAS) == set(AREA_NAMES) - {"kola"} - set(PASS_AREAS)
    a = _area(tmp_path, key)
    hello = _hello(a.enter(1, new_key()))
    g = a.room.games[a.conns[1].n]
    assert hello["new_boat"] and hello["area"] == key and g.world.boarded_t(g.boat.id) == g.now
    assert not g.boat.sys.moored and g.knowledge.transfer is None and not g.over


def test_the_boat_leaves_with_a_frame_and_the_berth_is_free_again(tmp_path):
    a, key = _area(tmp_path, "kola"), new_key()
    a.enter(1, key)
    out = _leave_harbour(a, 1)
    c, _, _ = next(f for f in out if f[1] == "f")
    post = _post(out)
    assert c == 1 and post["owner"] == owner(key) and (post["bag"]["from"], post["bag"]["to"]) == ("kola", "norska")
    assert "transferred" in "".join(t for _, k, t in out if k == "o")               # slutet går ut före ramen
    assert a.owners[0] is None and list(a.posts) == [post["id"]]
    a.leave(1)
    again = _area(tmp_path, "kola")                                                 # ingen kvittens: en gång till
    a.enter(9, new_key())
    assert _post(again.frame(0.1)) == post and not [f for f in again.frame(0.2) if f[1] == "f"]
    again.received(post["id"])
    again.save()
    assert not [f for f in _area(tmp_path, "kola").frame(0.1) if f[1] == "f"]
    out = again.enter(2, key)                                                      # samma kapten: en ny båt vid kajen
    assert json.loads(out[0][2])["hello"]["new_boat"]


def test_the_boat_comes_in_once_and_is_acknowledged_after_the_save(tmp_path):
    a, key = _area(tmp_path, "norska"), new_key()
    crossing = {"id": "x1", "bag": _bag(name="B-4")}
    out = a.enter(1, key, crossing=crossing)
    kinds = [k for _, k, _ in out]
    assert kinds[0] == "k" and json.loads(out[0][2]) == {"id": "x1"} and "o" in kinds
    n = a.conns[1].n
    g = a.room.games[n]
    assert g.scenario.boat_name == "B-4"                                            # sitt namn, fast det är ett av Karibiens
    hello = json.loads(next(t for _, k, t in out if k == "o"))["hello"]
    assert hello["new_boat"] and "B-4" in hello["secret_order"]
    a.leave(1)
    b = _area(tmp_path, "norska")                                                   # sparat innan kvittensen gick
    out = b.enter(2, key, crossing=crossing)                                        # lobbyn dog: samma packning igen
    assert b.conns[2].n == n and b.owners.count(owner(key)) == 1 and out[0][1] == "k"
    assert not json.loads(next(t for _, k, t in out if k == "o"))["hello"]["new_boat"]


def test_a_full_area_lets_the_boat_wait_at_the_edge(tmp_path):
    a = _area(tmp_path, "norska")
    keys = [new_key() for _ in range(BOATS + 1)]
    for c in range(BOATS):
        a.enter(c, keys[c], crossing={"id": f"x{c}", "bag": _bag(name="B-59")})
    names = [g.scenario.boat_name for g in a.room.games]
    assert len(set(names)) == BOATS and len(a.conns) == BOATS                       # alla hette B-59: nya nummer
    late = {"id": "sen", "bag": _bag()}
    assert a.enter(20, keys[-1], crossing=late) == [(20, "w", "sen")] and 20 not in a.conns
    a.message(0, _cmd("avbryt uppdraget bekräftat"))
    a.frame(a.clock.last + 0.1)
    a.leave(0)
    assert a.enter(20, keys[-1], crossing=late)[0][1] == "k"                        # en plats blev ledig


def test_a_captain_with_a_boat_there_keeps_it_and_the_other_waits(tmp_path):
    a, key = _area(tmp_path, "karibien"), new_key()
    a.enter(1, key)
    n = a.conns[1].n
    a.leave(1)
    out = a.enter(2, key, crossing={"id": "y", "bag": _bag("clyde", "karibien")})
    assert a.conns[2].n == n and not [f for f in out if f[1] in ("k", "w")]


def test_a_boat_at_sea_with_orders_elsewhere_is_kept_as_long_as_any_other(tmp_path):
    """Granskningen av 7.7: en båt i Karibien med order till Clyde gavs bort. Sedan 7.10 gäller samma dygn för alla
    (`ABANDONED_S`), och ordern bort gör ingen skillnad (`tests/test_overgivna.py`)."""
    a = _area(tmp_path, "karibien")
    keys = [new_key() for _ in range(BOATS)]
    for c, k in enumerate(keys):
        a.enter(c, k)
    n = a.conns[3].n
    g = a.room.games[n]
    g.knowledge.transfer = "clyde"
    a.leave(3)
    a.room.seats[n].starpom = True
    g.sea.rest(n)
    a.seen[n] = time.time() - 80_000
    assert a.enter(50, new_key()) == [(50, "e", AREA_FULL)]
    assert a.room.games[n] is g and a.owners[n] == owner(keys[3])
    a.enter(51, keys[3])
    assert a.conns[51].n == n


def test_a_known_crossing_is_acknowledged_also_when_the_boat_is_gone(tmp_path):
    """Granskningen av 7.7: utan kvittensen spärrade överfarten både målet och hamnen för gott."""
    a, key = _area(tmp_path, "norska"), new_key()
    a.arrived = ["q"]
    lobby = Crossings(tmp_path / "lobby")
    assert lobby.add({"id": "q", "owner": owner(key), "bag": _bag()})
    crossing = lobby.find(owner(key), "kola")
    out = a.enter(1, key, crossing=crossing)
    assert [(c, k) for c, k, _ in out][:2] == [(-1, "k"), (1, "o")]                 # en ny båt i samma hav
    assert json.loads(out[1][2])["hello"]["new_boat"]
    lobby.arrived(json.loads(out[0][2])["id"])
    assert lobby.find(owner(key), "kola") is None and lobby.find(owner(key), "norska") is None


def test_the_end_of_the_sea_gives_a_new_boat_in_the_same_sea(tmp_path):
    a, key = _area(tmp_path, "norska"), new_key()
    a.enter(1, key, crossing={"id": "x", "bag": _bag()})
    a.leave(1)
    a.room.games[0].world.end("patrol_end")
    for g in a.room.games:
        g.over = True
    out = a.enter(2, new_key())
    assert _hello(out)["new_boat"] and a.epoch == 2
    hello = _hello(a.enter(3, key))
    assert hello["new_boat"] and hello["epoch_end"] == "havet"
    assert a.enter(4, new_key(), crossing={"id": "z", "bag": _bag()})[0][1] == "k"


def test_an_area_saved_before_the_crossings_is_migrated(tmp_path):
    a = _area(tmp_path, "karibien")
    state = a.to_state()
    old = {k: v for k, v in state.items() if k not in ("posts", "arrived")} | {"version": 5}
    new = migrate(old)
    assert new["posts"] == [] and new["arrived"] == [] and new["version"] == state["version"]
    assert AREA_FULL


@pytest.mark.slow
def test_the_replay_gets_the_same_boat_from_the_other_area(tmp_path):
    """Packningen står i områdets journal: uppspelningen (V3) ger samma båt och samma rapporter efter inträdet."""
    from test_spela_upp import _Clock, _tool
    a = _area(tmp_path, "norska", seed=11)
    clock = _Clock()
    a.enter(1, new_key(), crossing={"id": "x", "bag": _bag(name="B-59")})
    a.message(1, _cmd("fel här började det"))
    clock.run(a, 30)
    a.enter(2, new_key(), crossing={"id": "y", "bag": _bag("clyde", "norska", name="B-4", hull=0.8, detected=True)})
    clock.run(a, 120)
    n = a.conns[2].n
    a.save()
    lines: list[str] = []
    rp = _tool().main([str(area_path(tmp_path, "norska")), "--fel", "1", "--tyst"], out=lines.append)
    assert "uppspelningen följer servern" in "\n".join(lines), lines
    g, h = a.room.games[n], rp.room.games[n]
    assert h.scenario.boat_name == g.scenario.boat_name and h.boat.sys.hull == g.boat.sys.hull < 1
    assert "passage.arrived" in [r.type for _, _, r, bid in rp.reports if bid == g.boat.id]


# ---------------------------------------------------------------------- lobbyns fil
def test_the_voyage_is_one_to_two_minutes():
    for leg in LEGS.values():
        for h in (leg.days * 24, leg.days * 36):
            assert 60 <= trip_s(h) <= 120
    assert trip_s(216) > trip_s(24)


def test_the_lobby_remembers_the_boats_on_their_way(tmp_path):
    now = [1000.0]
    c = Crossings(tmp_path, clock=lambda: now[0])
    post = {"id": "a", "owner": "h", "bag": _bag()}
    assert c.add(post) and c.add(post) and len(c.posts) == 1
    now[0] += 30
    c = Crossings(tmp_path, clock=lambda: now[0])                                   # efter en omstart
    p = c.find("h", "norska")
    assert p is not None and c.find("h", "kola") is p and c.find("h", "karibien") is None and c.find("g", "norska") is None
    assert c.left_s(p) == pytest.approx(trip_s(36) - 30)
    msg = json.loads(c.message(p, AREA))["overfart"]
    assert (msg["fran"], msg["till"], msg["vantar"]) == ("kola", "norska", True)
    assert msg["dygn"] >= 1 and "Alla platser i Norska havet är tagna" in msg["rader"][-1]
    world = json.loads(c.message(p, WORLD))["overfart"]
    assert world["vantar"] and "Världen är full" in world["rader"][-1] and "Norska havet" not in world["rader"][-1]
    assert "detected" not in json.dumps(msg) and "h" not in msg.values()            # inget om passets utfall, ingen ägare
    c.arrived("a")
    assert c.find("h", "norska") is None and c.add(post) and not c.posts            # skickad en gång till: redan framme
    assert not c.add({"id": "b", "owner": "h", "bag": {"from": "kola", "to": "karibien"}})
    assert (tmp_path / overfarter.FILE).stat().st_mode & 0o777 == 0o600


def test_a_captain_whose_boat_waits_at_a_full_area_can_go_back_to_the_one_it_left(tmp_path):
    """Granskningen av 7.7: åtta frånvarande kaptener i Norska havet låste ute den nionde också från hamnen."""
    c = Crossings(tmp_path)
    c.add({"id": "a", "owner": "h", "bag": _bag()})
    p = c.find("h", "kola")
    c.wait(p, WORLD)                                                                # hela världen full: båten är på väg
    assert c.find("h", "kola") is p
    c.wait(p, AREA)
    c = Crossings(tmp_path)                                                         # också efter en omstart
    assert c.find("h", "kola") is None
    p = c.find("h", "norska")
    assert p is not None and p["bag"]["waited"]                                     # den väntar fortfarande vid kanten


@pytest.mark.parametrize("full,said", [(AREA_FULL, "Alla platser i Norska havet"), (WORLD_FULL, "Världen är full")])
def test_starpom_says_that_the_boat_waited_whatever_was_full(tmp_path, monkeypatch, full, said):
    """Granskningen av 7.7: med för många kaptener i världen sade hytten att havet var fullt, och starpom teg om väntan."""
    srv = Server(data=tmp_path)
    sent, tries = [], []

    async def send(ws, text):
        sent.append(json.loads(text))

    async def pause(ws, seconds):
        pass

    async def enter(key, c, player, addr, chart, crossing, me=None, acks=False):
        tries.append(crossing["bag"].get("waited"))
        if len(tries) == 1:
            raise AreaFull(full)
        return "området"
    monkeypatch.setattr(srv, "_send", send)
    monkeypatch.setattr(srv, "_pause", pause)
    monkeypatch.setattr(srv.areas, "enter", enter)
    srv.crossings.add({"id": "a", "owner": "h", "bag": _bag()})
    crossing = srv.crossings.find("h", "norska")
    assert asyncio.run(srv._cross(None, 1, "norska", "nyckel", "adress", None, crossing)) == "området"
    assert tries == [None, True]
    last = sent[-1]["overfart"]
    assert last["vantar"] and said in last["rader"][-1]
    assert (srv.crossings.find("h", "kola") is None) == (full == AREA_FULL)


# ---------------------------------------------------------------------- hela vägen, med processerna
@pytest.mark.slow
def test_a_boat_goes_from_the_harbour_to_the_norwegian_sea(lobby, monkeypatch):  # noqa: F811
    addr, srv, root = lobby
    monkeypatch.setattr(overfarter, "TRIP_BASE_S", 2.0)
    monkeypatch.setattr(overfarter, "TRIP_PER_DAY_S", 0.0)
    key = new_key()
    a = Area("kola", area_path(root, "kola"), seed=3)                               # hamnen, med båten vid norra kanten
    a.enter(1, key)
    g = a.room.games[0]
    g.boat.sys.moored = False
    _put(g, 8, 15.4)
    g.world.goal(TrialGoal).finish(g.boat.id, g.now)
    a.leave(1)
    a.save()

    def enter(stack, area, **more):
        ws = stack.enter_context(ws_connect(f"ws://{addr}/k114", origin=ORIGIN, open_timeout=5, max_size=None))
        ws.send(json.dumps({"op": "enter", "area": area, "player": key, **more}))
        return ws

    def until(ws, what, timeout=60.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            msg = json.loads(ws.recv(timeout=end - time.monotonic()))
            assert "error" not in msg, msg
            if what in msg:
                return msg[what]
        raise AssertionError(what)

    with contextlib.ExitStack() as stack:
        ws = enter(stack, "kola")
        until(ws, "hello")
        ws.send(_cmd("jag har befälet"))
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:                                        # stabens order först
            if "PROVTUREN GODK" in str(ws.recv(timeout=30)):
                break
        ws.send(_cmd("överfart fort"))
        trip = until(ws, "overfart")
        assert (trip["fran"], trip["till"]) == ("kola", "norska")
        assert trip["rader"][1] == "Fort genom Björnöpassagen."
        assert _until(lambda: "kola" not in srv.areas.open)
        ws = enter(stack, "kola", igen=True)                                       # tillbaka till hamnen: båten är på väg
        assert until(ws, "overfart")["till"] == "norska"
        hello = until(ws, "hello")
        assert hello["area"] == "norska" and "B-59" in hello["secret_order"]
        assert _until(lambda: not srv.crossings.posts)
        ws.close()
        assert _until(lambda: not srv.areas.open)
        ws = enter(stack, "norska")                                                # nästa gång: båten där den är
        assert not until(ws, "hello")["new_boat"]


@pytest.mark.slow
def test_a_dead_connection_on_the_voyage_never_makes_two_boats(lobby, monkeypatch):  # noqa: F811
    """S7: klienten går in igen under resan, medan servern ännu tror att den gamla förbindelsen lever. Servern ger livstecken, bara en
    av dem får båten, och den andra får försöka igen."""
    monkeypatch.setattr(overfarter, "TRIP_BASE_S", 3.0)
    monkeypatch.setattr(overfarter, "TRIP_PER_DAY_S", 0.0)
    monkeypatch.setattr(forbindelse, "LIFE_S", 1.0)
    addr, srv, root = lobby
    key = new_key()
    srv.crossings.add({"id": "x", "owner": owner(key), "bag": _bag("norska", "clyde")})

    def enter(stack, **more):
        ws = stack.enter_context(ws_connect(f"ws://{addr}/k114", origin=ORIGIN, open_timeout=5, max_size=None))
        ws.send(json.dumps({"op": "enter", "area": "clyde", "player": key, **more}))
        return ws

    def until(ws, *what):
        seen = []
        while True:
            msg = json.loads(ws.recv(timeout=60))
            seen.append(msg)
            if any(w in msg for w in what):
                return msg, seen

    with contextlib.ExitStack() as stack:
        old = enter(stack)
        assert until(old, "overfart")[0]["overfart"]["liv"] is True
        new = enter(stack, igen=True)
        until(new, "overfart")
        got, seen = until(old, "hello", "error")
        got2, seen2 = until(new, "hello", "error")
        assert {"liv": True} in seen and {"liv": True} in seen2
        assert ["hello" in got, "hello" in got2].count(True) == 1, (got, got2)
        old.close()
        new.close()
        assert _until(lambda: not srv.areas.open)
        hello = until(enter(stack, igen=True), "hello", "error")[0]["hello"]
        assert hello["name"] == "B-59" and not hello["new_boat"] and not srv.crossings.posts
    assert _until(lambda: not srv.areas.open)
    assert list(json.loads((area_path(root, "clyde").parent / "clyde.lage.json").read_text())["owners"]) == [owner(key)]
