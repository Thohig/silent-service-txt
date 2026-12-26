"""Hamnen avvecklad och haven öppna direkt (H2): en båt i världen åt gången, bytet av hav, hamnen som stängde, och
erbjudandena när en ny båt går in."""
import contextlib
import gzip
import json
import shutil
import time
from pathlib import Path

import pytest
from test_omraden import ORIGIN, _until, lobby  # noqa: F401  (fixturen)
from websockets.sync.client import connect as ws_connect

from server import overfarter
from server.app import Server, leave_areas
from server.hamnen import ClosedHarbor
from server.omrade import HARBOR_CLOSED, HARBOR_ENV, LEFT_BOAT, ON_ITS_WAY, WORLD_AREAS, Area, area_path
from server.overfarter import Crossings
from server.spelare import new_key, owner
from sim.events import ReportDelivered
from sim.stations.harbor_officer import OFFERS, HarborOfficer

# Hamnen sparad av 9856930, commiten före H2: A har sin båt vid kajen, B:s båt har lämnat fjorden mot Norska havet men
# lobbyn har inte tagit emot den.
OLD = Path(__file__).parent / "data" / "hamnen-9856930.json.gz"
A, B = "A" * 22, "B" * 22


@pytest.fixture(autouse=True)
def _closed(monkeypatch):
    monkeypatch.delenv(HARBOR_ENV, raising=False)


def _area(root, key: str, seed: int = 5) -> Area:
    return Area(key, area_path(root, key), seed=seed, now=0.0)


def _hello(frames) -> dict:
    return json.loads(next(t for _, k, t in frames if k == "o" and "hello" in t))["hello"]


def _old(root) -> None:
    area_path(root, "kola").parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(OLD, area_path(root, "kola").parent / "kola.json.gz")


# ---------------------------------------------------------------------- områdets process
def test_a_boat_given_up_leaves_the_place_free_at_once(tmp_path):
    a, key = _area(tmp_path, "karibien"), new_key()
    a.enter(1, key)
    n, old = a.conns[1].n, a.room.games[a.conns[1].n].boat.id
    a.leave(1)
    assert a.owners_live() == {owner(key): a.room.games[n].scenario.boat_name} == a.summary()["owners"]
    a.give_up(owner(key))
    assert a.owners_live() == {} and a.owners[n] is None and a.room.games[n].boat.id != old
    assert a.room.games[0].world.outcome is None                    # havet går vidare för de andra
    assert _hello(a.enter(2, new_key()))["new_boat"]
    b = _area(tmp_path, "karibien")                                 # sparat genast: han får inte tillbaka båten
    assert owner(key) not in b.owners_live()


def test_giving_up_throws_out_the_other_tab(tmp_path):
    a, key = _area(tmp_path, "clyde"), new_key()
    a.enter(1, key)
    assert a.give_up(owner(key))[0] == (1, "e", LEFT_BOAT) and not a.conns


def test_giving_up_does_not_touch_the_others(tmp_path):
    a, me, other = _area(tmp_path, "karibien"), new_key(), new_key()
    a.enter(1, me)
    a.enter(2, other)
    g = a.room.games[a.conns[2].n]
    t = a.clock.last
    a.give_up(owner(me))
    for _ in range(100):
        t += 0.1
        a.frame(t)
    assert not g.over and a.room.games[a.conns[2].n] is g and g.now > 2


def test_a_boat_on_its_way_out_is_still_the_players_boat(tmp_path):
    a, key = _area(tmp_path, "norska"), new_key()
    a.posts["p"] = {"id": "p", "owner": owner(key), "bag": {"name": "B-59", "from": "norska", "to": "clyde"}}
    assert a.owners_live()[owner(key)] == "B-59"
    assert a.enter(1, key)[-1] == (1, "e", ON_ITS_WAY)
    a.give_up(owner(key))
    assert not a.posts


# ---------------------------------------------------------------------- hamnen som stängde
def test_a_harbour_from_before_is_closed_once_and_the_players_are_told(tmp_path):
    _old(tmp_path)
    crossings = Crossings(tmp_path)
    h = ClosedHarbor(tmp_path)
    assert h.close(crossings)
    post, = crossings.posts.values()
    assert post["owner"] == owner(B) and (post["bag"]["from"], post["bag"]["to"]) == ("kola", "norska")
    assert h.why(owner(A)) == "hamnen" and h.why(owner(B)) is None  # B:s båt lever: den är på väg
    assert not h.close(crossings)                                   # en gång
    assert list((tmp_path / "omraden" / "arkiv").glob("kola-epok*")) and not list((tmp_path / "omraden").glob("kola*"))
    h = ClosedHarbor(tmp_path)                                      # också efter en omstart
    assert h.why(owner(A)) == "hamnen"
    h.told(owner(A))
    assert ClosedHarbor(tmp_path).why(owner(A)) is None and not (tmp_path / "hamnen.json").exists()


def test_the_crossing_from_the_old_harbour_comes_in(tmp_path):
    _old(tmp_path)
    crossings = Crossings(tmp_path)
    ClosedHarbor(tmp_path).close(crossings)
    a = _area(tmp_path, "norska")
    out = a.enter(1, B, crossing=crossings.find(owner(B), "norska"))
    assert out[0][1] == "k" and _hello(out)["area"] == "norska"
    t, g, said = 0.0, a.room.games[a.conns[1].n], []
    g.bus.subscribe(ReportDelivered, lambda e: said.append(e.report.text))
    while g.now < 30:
        t += 0.05
        a.frame(t)
    assert any("Överfarten från Kolafjorden" in x for x in said), said


def test_a_harbour_that_cannot_be_read_is_put_away(tmp_path):
    p = area_path(tmp_path, "kola").parent
    p.mkdir(parents=True)
    (p / "kola.json.gz").write_bytes(gzip.compress(b"{}"))
    h = ClosedHarbor(tmp_path)
    assert h.close(Crossings(tmp_path)) and h.owed == [] and not list(p.glob("kola*"))


def test_the_open_harbour_is_left_alone(tmp_path, monkeypatch):
    _old(tmp_path)
    monkeypatch.setattr("server.omrade.EPOCH", 1)           # hamnens fil är från kodens första epok
    monkeypatch.setenv(HARBOR_ENV, "1")
    Server(data=tmp_path)
    a = _area(tmp_path, "kola")
    assert not _hello(a.enter(1, A))["new_boat"] and a.room.games[a.conns[1].n].boat.sys.moored


# ---------------------------------------------------------------------- erbjudandena vid inträdet
def test_only_what_the_client_asks_for_is_offered(tmp_path):
    for key, offers in ((new_key(), None), (new_key(), ["manöverprov"]), (new_key(), ["rundtur", "manöverprov", "första uppdraget"]), (new_key(), list(OFFERS))):
        a = _area(tmp_path / str(offers), "karibien")
        a.enter(1, key, offers=offers)
        g, t, seen = a.room.games[a.conns[1].n], 0.0, []
        while g.now < 45:
            t += 0.05
            a.frame(t)
            s = g.active_suggestion()
            if s and s[0] not in seen:
                seen.append(s[0])
        # ordningen är serverns, också när en äldre klient räknar upp dem i en annan
        assert [s for s in seen if s in OFFERS] == [o for o in OFFERS if o in (offers or [])][:1], (offers, seen)
        assert g.station(HarborOfficer).offers == (() if len(offers or []) < 2 else OFFERS[1:])


# ---------------------------------------------------------------------- genom lobbyn
def _ws(stack, addr, area, player, **more):
    ws = stack.enter_context(ws_connect(f"ws://{addr}/k114", origin=ORIGIN, open_timeout=5, max_size=None))
    ws.send(json.dumps({"op": "enter", "area": area, "player": player, **more}))
    return ws


def _answer(ws, timeout: float = 60.0) -> dict:
    end = time.monotonic() + timeout
    while True:
        msg = json.loads(ws.recv(timeout=end - time.monotonic()))
        if "hello" in msg or "error" in msg or "overfart" in msg:
            return msg


def _owners(root, area: str) -> dict:
    """Ägarna i det sparade läget bredvid områdets fil (`Area.summary`)."""
    path = area_path(root, area).parent / f"{area}.lage.json"
    return json.loads(path.read_text())["owners"] if path.exists() else {}


@pytest.mark.slow
def test_the_harbour_is_no_area_on_the_server(lobby):  # noqa: F811
    addr, _, _ = lobby
    with contextlib.ExitStack() as stack:
        said = _answer(_ws(stack, addr, "kola", new_key()))["error"]
    assert said == HARBOR_CLOSED and said.startswith("det finns inget sådant område")   # en äldre sida försöker inte igen


@pytest.mark.slow
def test_changing_sea_asks_once_and_frees_the_place(lobby):  # noqa: F811
    addr, srv, root = lobby
    key = new_key()
    with contextlib.ExitStack() as stack:
        ws = _ws(stack, addr, "karibien", key)
        name = _answer(ws)["hello"]["name"]
        no = _answer(_ws(stack, addr, "clyde", key))                # samma nyckel i en annan flik: bara en fråga
        assert no["har"] == {"omrade": "karibien", "bat": name, "pavag": False, "epok": srv.world.number} and name in no["error"]
        ws.close()
        assert _until(lambda: "karibien" not in srv.areas.open)
        assert "har" in _answer(_ws(stack, addr, "clyde", key))     # också när havet är stängt
        ws = _ws(stack, addr, "clyde", key, lamna="karibien")
        assert _answer(ws)["hello"]["new_boat"]
        assert _until(lambda: _owners(root, "karibien") == {}, timeout=60)
        ws.close()
        assert _until(lambda: not srv.areas.open)
        ws = _ws(stack, addr, "clyde", key)                         # fortsätt med sin båt: ingen fråga
        assert not _answer(ws)["hello"]["new_boat"]
        assert _answer(_ws(stack, addr, "karibien", key, lamna="norska"))["har"]["omrade"] == "clyde"   # fel hav: frågan igen


@pytest.mark.slow
def test_the_same_key_in_many_tabs_never_gets_two_boats(lobby):  # noqa: F811
    addr, srv, root = lobby
    key = new_key()
    with contextlib.ExitStack() as stack:
        socks = [_ws(stack, addr, k, key) for k in WORLD_AREAS[:2]]                # högst två båtar per adress (A1)
        got = [_answer(ws, 120) for ws in socks]
        assert sum("hello" in m for m in got) == 1 and sum("har" in m for m in got) == 1, got
    assert _until(lambda: not srv.areas.open, timeout=60)
    assert sum(owner(key) in _owners(root, k) for k in WORLD_AREAS) == 1


@pytest.mark.slow
def test_a_boat_between_two_seas_can_be_left(lobby):  # noqa: F811
    from test_overfarter import _bag
    addr, srv, _ = lobby
    key = new_key()
    srv.crossings.add({"id": "x", "owner": owner(key), "bag": _bag("norska", "clyde")})
    with contextlib.ExitStack() as stack:
        assert _answer(_ws(stack, addr, "karibien", key))["har"] == {"omrade": "clyde", "bat": "B-59", "pavag": True, "epok": srv.world.number}
        assert _answer(_ws(stack, addr, "karibien", key, lamna="clyde"))["hello"]["new_boat"]
        assert _until(lambda: not srv.crossings.posts)


def _put_boat(root, area: str, key: str) -> str:
    """En sparad båt i havet (från före H2, eller från ett byte som avbröts); namnet."""
    a = _area(root, area)
    a.enter(1, key)
    name = a.owners_live()[owner(key)]
    a.leave(1)
    a.save()
    return name


@pytest.mark.slow
def test_boats_in_two_other_seas_are_asked_about_one_at_a_time(lobby):  # noqa: F811
    """Granskningen av H2: svaret på den ena frågan glömdes, och frågorna växlade utan slut."""
    addr, _, root = lobby
    key = new_key()
    for area in ("karibien", "norska"):
        _put_boat(root, area, key)
    with contextlib.ExitStack() as stack:
        left: list[str] = []
        for _ in range(2):
            left.append(_answer(_ws(stack, addr, "clyde", key, lamna=left))["har"]["omrade"])
        assert sorted(left) == ["karibien", "norska"]
        assert all(owner(key) in _owners(root, k) for k in left)     # inget är lämnat förrän han är inne
        assert _answer(_ws(stack, addr, "clyde", key, lamna=left))["hello"]["new_boat"]
        assert _until(lambda: not any(owner(key) in _owners(root, k) for k in left), timeout=60)


@pytest.mark.slow
def test_the_other_boat_is_given_up_when_the_crossing_comes_in(lobby, monkeypatch):  # noqa: F811
    from test_overfarter import _bag
    monkeypatch.setattr(overfarter, "TRIP_BASE_S", 2.0)
    monkeypatch.setattr(overfarter, "TRIP_PER_DAY_S", 0.0)
    addr, srv, root = lobby
    key = new_key()
    _put_boat(root, "karibien", key)
    srv.crossings.add({"id": "x", "owner": owner(key), "bag": _bag("norska", "clyde")})
    with contextlib.ExitStack() as stack:
        assert _answer(_ws(stack, addr, "clyde", key))["har"]["omrade"] == "karibien"
        ws = _ws(stack, addr, "clyde", key, lamna=["karibien"])
        assert _answer(ws)["overfart"]["till"] == "clyde"
        assert owner(key) in _owners(root, "karibien")              # kvar tills Clyde har tagit emot båten
        while "hello" not in (msg := _answer(ws)):
            assert "error" not in msg, msg
        assert _until(lambda: owner(key) not in _owners(root, "karibien"), timeout=60)
        ws.close()
        assert _until(lambda: not srv.areas.open)
        assert owner(key) in _owners(root, "clyde") and not srv.crossings.posts


@pytest.mark.slow
def test_the_sea_the_boat_just_left_asks_when_chosen_and_follows_on_reconnect(lobby):  # noqa: F811
    from test_overfarter import _bag
    addr, srv, _ = lobby
    key = new_key()
    srv.crossings.add({"id": "x", "owner": owner(key), "bag": _bag("norska", "clyde")})
    with contextlib.ExitStack() as stack:
        ws = _ws(stack, addr, "norska", key, igen=True)             # ett avbrott: dit båten går
        assert _answer(ws)["overfart"]["till"] == "clyde"
        ws.close()
        assert _answer(_ws(stack, addr, "norska", key))["har"] == {"omrade": "clyde", "bat": "B-59", "pavag": True, "epok": srv.world.number}
        assert _answer(_ws(stack, addr, "norska", key, lamna=["clyde"]))["hello"]["new_boat"]
        assert _until(lambda: not srv.crossings.posts)


@pytest.mark.parametrize("value,areas", [("clyde", {"clyde"}), (["clyde", "norska"], {"clyde", "norska"}), (None, set()),
                                         ([{"a": 1}, 5, "clyde"], {"clyde"}), ({"clyde": 1}, set())])
def test_the_seas_to_leave_are_read_whatever_the_client_sends(value, areas):
    assert leave_areas(value) == areas


def test_leaving_one_crossing_keeps_the_other(tmp_path):
    from test_overfarter import _bag
    c = Crossings(tmp_path)
    c.add({"id": "x", "owner": "h", "bag": _bag("norska", "clyde")})
    c.add({"id": "y", "owner": "h", "bag": _bag("norska", "nord3")})
    c.drop("h", "clyde")
    assert list(c.posts) == ["y"] and c.done == ["x"]


@pytest.fixture
def old_harbour(tmp_path):
    _old(tmp_path)


@pytest.mark.slow
def test_the_player_from_the_old_harbour_chooses_a_sea_and_is_told_why_once(old_harbour, lobby):  # noqa: F811
    addr, srv, _ = lobby                                            # lobbyn startade utan miljövariabeln
    with contextlib.ExitStack() as stack:
        ws = _ws(stack, addr, "karibien", A)
        hello = _answer(ws)["hello"]
        assert hello["new_boat"] and hello["epoch_end"] == "hamnen"
        assert _until(lambda: srv.harbor.why(owner(A)) is None)
        ws.close()
        assert _until(lambda: not srv.areas.open)
        assert "epoch_end" not in _answer(_ws(stack, addr, "karibien", A))["hello"]
        # B:s båt hade lämnat fjorden: den är på väg till Norska havet, och går att lämna för ett annat hav
        assert _answer(_ws(stack, addr, "clyde", B))["har"]["omrade"] == "norska"
        assert _answer(_ws(stack, addr, "norska", B)).get("overfart", {}).get("till") == "norska"
