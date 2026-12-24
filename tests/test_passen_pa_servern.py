"""Ett spelat pass på servern (V4): resan Barents – Björnöpassagen – Norska havet, med exakt en båt i varje led också när
processen eller lobbyn dör, fyra platser, det fulla passet, och passet som kastas när den sista båten lämnat det."""
import contextlib
import json
import time

import pytest
from test_omraden import _until, lobby  # noqa: F401  (fixturen)
from test_overfarter import _bag, _cmd, _hello, _put
from websockets.sync.client import connect as ws_connect

from server import omrade, overfarter
from server.omrade import AREA_FULL, NO_AREA, NOT_HERE, PASS_BOATS, PASS_MENU, Area, Areas, all_areas, area_path, boats_of, world_areas
from server.overfarter import Crossings
from server.spelare import new_key, owner
from server.varldslaget import WorldState
from sim.events import TransferOrdered
from sim.overfart import AREA_NAMES, PASS_AREAS, leg, mend, past

ORIGIN = "https://thohig.github.io"
SEAS = ("nord3", "bjorno", "norska", "giuk", "clyde")


class Voyage:
    """Lobbyns sida utan nät: världens läge, överfarterna och områdena som `Area`. `die`: allt ur minnet, bara filerna är kvar."""

    def __init__(self, root, seas=SEAS[:3]):
        self.seas = seas
        self.root, self.c, self.open = root, 0, {}
        self._load()

    def _load(self):
        self.crossings = Crossings(self.root)
        self.world = WorldState(self.root, all_areas(), crossings=self.crossings)

    def area(self, key) -> Area:
        if key not in self.open:
            self.open[key] = Area(key, area_path(self.root, key), seed=5, now=0.0, world=self.world.message(key))
            self.hear(key, self.open[key].frame(0.0))
        return self.open[key]

    def die(self):
        self.open = {}
        self._load()

    def hear(self, key, frames, lose=()):
        """Ramarna som lobbyn: `f` till filen och kvitterad, `k` stryker överfarten. `lose`: sorterna som går förlorade."""
        for _, kind, text in frames:
            if kind == "f" and "f" not in lose and self.crossings.add(json.loads(text)) and "kvitto" not in lose:
                self.open[key].received(json.loads(text)["id"])
            if kind == "k" and "k" not in lose:
                self.crossings.arrived(json.loads(text)["id"])
        return frames

    def boats(self, h) -> list[str]:
        """Var spelaren har en båt: i områdena (också på väg ut och inte kvitterad) och hos lobbyn, samma nummer en gång."""
        out = []
        for key in self.seas:
            a = self.area(key)
            out += [key for o, g in zip(a.owners, a.room.games) if o == h and not g.over]
        on_way = {i: p["bag"]["to"] for a in self.open.values() for i, p in a.posts.items() if p["owner"] == h}
        on_way |= {p["id"]: p["bag"]["to"] for p in self.crossings.of(h)}
        return out + [f"till {to}" for i, to in on_way.items() if i not in self.area(to).arrived]

    def enter(self, key, player, crossing=None, lose=()):
        self.c += 1
        return self.hear(key, self.area(key).enter(self.c, player, crossing=crossing), lose), self.c


def _sail(v: Voyage, key: str, c: int, to: str, lose=()) -> list:
    """Kaptenen på anslutning c har ordern till `to`, är vid kanten och går."""
    a = v.area(key)
    g = a.room.games[a.conns[c].n]
    if g.knowledge.transfer != to:              # kaptenen har begärt resan
        g.scenario.theatre.assignment(g.boat).requested = True
        g.bus.publish(TransferOrdered(g.now, to))
    x, y = leg(key, to).point
    _put(g, min(max(x, 0.6), g.world.size_nm - 0.6), min(max(y, 0.6), g.world.size_nm - 0.6))
    a.message(c, _cmd("överfart"))
    out, t = [], a.clock.last
    for _ in range(400):
        t += 0.1
        out = a.frame(t)
        if any(k == "f" for _, k, _ in out):
            return v.hear(key, out, lose)
    raise AssertionError("båten kom inte iväg")


@pytest.mark.parametrize("kill", [None, "f", "kvitto", "k", "k2"])
def test_there_is_always_exactly_one_boat(tmp_path, kill):
    """Processen och lobbyn dör i varje led: innan lobbyn fått ramen, före kvittensen, och innan ankomsten nått den."""
    v, player = Voyage(tmp_path), new_key()
    h = owner(player)
    for key, to in (("nord3", "norska"), ("bjorno", "norska")):
        post = v.crossings.of(h)[0] if key == "bjorno" else None
        frames, c = v.enter(key, player, post, ("k",) if kill == "k" else ())
        assert any(k == "o" for _, k, _ in frames)
        assert v.boats(h) == [key]
        if kill == "k":
            v.area(key).save()
            v.die()
            assert v.boats(h) == [key]
            frames, c = v.enter(key, player, v.crossings.find(h, key))      # samma nummer en gång till: samma båt
            assert not v.crossings.posts and v.boats(h) == [key]
        v.area(key).save()                          # ett nytt hav sparas annars inte förrän efter en stund
        name = v.area(key).room.games[v.area(key).conns[c].n].scenario.boat_name
        _sail(v, key, c, to, (kill,) if kill in ("f", "kvitto") else ())
        step = "bjorno" if key == "nord3" else "norska"
        assert v.boats(h) == [f"till {step}"]
        v.die()
        assert v.boats(h) == [f"till {step}"]
        assert [p["bag"]["to"] for p in v.crossings.of(h)] == [step] and v.crossings.of(h)[0]["bag"]["name"] == name
    bag = v.crossings.of(h)[0]["bag"]
    assert bag["from"] == "bjorno" and bag["origin"] == "nord3" and bag["requested"]
    frames, c = v.enter("norska", player, v.crossings.of(h)[0], ("k",) if kill == "k2" else ())
    assert "Norska havet" in _hello(frames)["area"] or _hello(frames)["area"] == "norska"
    if kill == "k2":
        v.die()
        v.enter("norska", player, v.crossings.find(h, "norska"))
    assert v.boats(h) == ["norska"] and not v.crossings.posts


@pytest.mark.slow
@pytest.mark.parametrize("way", [("norska", "giuk", "clyde"), ("clyde", "giuk", "norska")])
def test_the_other_pass_both_ways(tmp_path, way):
    """Färö-Islandspassagen: in vid kanten man kom från, ut vid den andra, och på Norska havets södra kant norrut."""
    v, player = Voyage(tmp_path, way), new_key()
    h = owner(player)
    _, c = v.enter(way[0], player)
    v.area(way[0]).save()
    _sail(v, way[0], c, way[2])
    assert v.boats(h) == ["till giuk"]
    _, c = v.enter("giuk", player, v.crossings.of(h)[0])
    st = v.area("giuk").room.games[v.area("giuk").conns[c].n].boat.state
    assert (st.y > 20) == (way[0] == "norska") and v.boats(h) == ["giuk"]
    _sail(v, "giuk", c, way[2])
    _, c = v.enter(way[2], player, v.crossings.of(h)[0])
    assert v.boats(h) == [way[2]] and not v.crossings.posts
    if way[2] == "norska":
        assert v.area("norska").room.games[v.area("norska").conns[c].n].boat.state.y < 25


def test_without_a_request_starpom_takes_the_boat_through(tmp_path):
    """Staben skickar båten vidare själv: passet räknas ut som förut (kaptenens svar 9)."""
    v, player = Voyage(tmp_path), new_key()
    _, c = v.enter("nord3", player)
    a = v.area("nord3")
    g = a.room.games[a.conns[c].n]
    g.bus.publish(TransferOrdered(g.now, "norska"))
    _put(g, 10, 0.6)
    a.message(c, _cmd("överfart djupt"))
    t = a.clock.last
    while not v.crossings.posts:
        t += 0.1
        v.hear("nord3", a.frame(t))
    bag = v.crossings.of(owner(player))[0]["bag"]
    assert (bag["to"], bag["mode"], bag["hours"]) == ("norska", "djupt", 36.0) and "final" not in bag


def test_only_a_crossing_or_a_boat_already_there_gets_in(tmp_path):
    v = Voyage(tmp_path)
    frames, _ = v.enter("bjorno", new_key())
    assert frames[-1][1:] == ("e", NOT_HERE.format("Björnöpassagen")) and NOT_HERE.startswith(NO_AREA)     # klientens slutgiltiga
    assert not any(v.area("bjorno").owners)


def _into(name="B-59", **over) -> dict:
    return _bag("nord3", "bjorno", name, mode=None, hours=12.0, final="norska", requested=True, **over)


def test_four_boats_and_the_fifth_is_taken_through_by_starpom(tmp_path):
    v = Voyage(tmp_path)
    assert boats_of("bjorno") == PASS_BOATS == 4 and boats_of("nord3") == 8
    for n in range(4):
        frames, _ = v.enter("bjorno", new_key(), {"id": f"i{n}", "bag": _into(f"B-{(59, 57, 4, 130)[n]}")})
        assert any(k == "o" for _, k, _ in frames)
    boats = [g.boat.state for g in v.area("bjorno").room.games]
    assert min(((a.x - b.x) ** 2 + (a.y - b.y) ** 2) ** 0.5 for i, a in enumerate(boats) for b in boats[:i]) > 2.5
    frames, _ = v.enter("bjorno", new_key(), {"id": "i4", "bag": _into("B-85")})
    assert frames[-1][1:] == ("w", "i4")
    assert v.crossings.add({"id": "i4", "owner": "h", "bag": _into("B-85", health={"sonar": 0.1}, cap={"sonar": 0.9})})
    post = v.crossings.posts["i4"]
    assert v.crossings.past(post) and not v.crossings.past(post)            # en gång
    bag = Crossings(tmp_path).posts["i4"]["bag"]
    assert (bag["from"], bag["to"], bag["mode"], bag["hours"]) == ("nord3", "norska", "djupt", 36.0) and "final" not in bag
    assert bag["health"] == {"sonar": 0.9} and past(_into(health={}, cap={})) == past(_into(health={}, cap={}))


def test_two_halves_mend_as_much_as_the_whole_and_no_more():
    health, cap = {"sonar": 0.1, "propulsion": 0.7}, {"sonar": 1.0, "propulsion": 0.8}
    half = mend(health, cap, 12)
    assert half == {"sonar": 0.6, "propulsion": 0.8} and mend(half, cap, 12) == mend(health, cap, 24) == mend(health, cap, None)


def test_the_pass_is_thrown_away_after_the_last_boat_and_kept_while_one_is_there(tmp_path):
    v, player = Voyage(tmp_path), new_key()
    h = owner(player)
    v.enter("bjorno", player, {"id": "a", "bag": _into()})
    a = v.area("bjorno")
    sea = a.room.games[0].sea
    chart = a.room.games[0].scenario.chart_seabed.depth_at(5, 5)
    ships = sorted(s.id for s in sea.world.contacts)
    a.save()
    v.die()
    assert v.boats(h) == ["bjorno"] and sorted(s.id for s in v.area("bjorno").room.games[0].world.contacts) == ships     # kvar
    _, c = v.enter("bjorno", player)
    _sail(v, "bjorno", c, "norska")
    v.area("bjorno").save()
    seed = v.area("bjorno").room.seed
    v.die()
    b = v.area("bjorno")
    assert b.room.seed != seed and not any(b.owners) and b.arrived == ["a"]     # ett nytt, som minns överfarterna
    assert b.room.games[0].scenario.chart_seabed.depth_at(5, 5) == chart        # samma kort


def test_a_pass_behind_the_world_is_rebuilt_with_the_boat_at_the_edge_it_came_in_at(tmp_path):
    v, player = Voyage(tmp_path), new_key()
    _, c = v.enter("bjorno", player, {"id": "a", "bag": _into(bound="clyde")})
    a = v.area("bjorno")
    st = a.room.games[a.conns[c].n].boat.state
    assert st.x > 20
    st.x = 8.0
    a.leave(c)
    a.seen = [t and t - 9 * 3600 for t in a.seen]
    a.save()
    v.world.w += 20 * 3600
    v.world.save()
    v.die()
    a = v.area("bjorno")
    assert a.rebuilt and v.boats(owner(player)) == ["bjorno"]
    _, c = v.enter("bjorno", player)
    g = a.room.games[a.conns[c].n]
    t = a.clock.last
    for _ in range(100):
        t += 0.1
        a.frame(t)
    assert g.boat.state.x > 20 and g.knowledge.transfer == "norska"
    assert g.scenario.theatre.assignment(g.boat).requested and g.scenario.theatre.assignment(g.boat).bound == "clyde"


def test_a_shot_in_the_pass_counts_in_the_world_and_never_tips_it_alone(tmp_path):
    v = Voyage(tmp_path)
    msg = {"nummer": v.world.number, "w": v.world.w, "batar": {}, "handelser": [
        {"id": "x", "rev": 1, "slag": "skott", "i": 0, "t": 0, "bat": "B-59", "kapten": "K1", "vikt": 3, "skott": 1, "sankt": 0}]}
    acks, _ = v.world.heard("bjorno", msg)
    assert acks == [["x", 1]] and v.world.phase == "fred" and [e["hav"] for e in v.world.events] == ["bjorno"]


def test_the_two_lists():
    assert set(PASS_AREAS) == set(PASS_MENU) and not set(PASS_AREAS) & set(world_areas())
    assert set(all_areas()) == set(world_areas()) | set(PASS_AREAS)
    areas = Areas.__new__(Areas)
    areas.low_memory = True
    assert areas.plays("norska") and not areas.plays("bjorno")


# ---------------------------------------------------------------------- hela vägen, med processerna och lobbyn
def _player(addr, stack, key):
    def enter(area, **more):
        ws = stack.enter_context(ws_connect(f"ws://{addr}/k114", origin=ORIGIN, open_timeout=5, max_size=None))
        ws.send(json.dumps({"op": "enter", "area": area, "player": key, **more}))
        return ws
    return enter


def _read(ws, what, timeout=60.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        msg = json.loads(ws.recv(timeout=end - time.monotonic()))
        if what in msg:
            return msg if what == "error" else msg[what]
        assert "error" not in msg, msg
    raise AssertionError(what)


@pytest.mark.slow
@pytest.mark.parametrize("low", [False, True])
def test_the_lobby_takes_the_boat_into_the_pass_and_asks_before_another_sea(lobby, monkeypatch, low):  # noqa: F811
    addr, srv, root = lobby
    monkeypatch.setattr(overfarter, "TRIP_BASE_S", 1.0)
    monkeypatch.setattr(overfarter, "TRIP_PER_DAY_S", 0.0)
    srv.areas.low_memory = low
    key = new_key()
    srv.crossings.add({"id": "a", "owner": owner(key), "bag": _into()})
    with contextlib.ExitStack() as stack:
        enter = _player(addr, stack, key)
        ws = enter("bjorno")
        assert _read(ws, "overfart")["till"] == "bjorno"
        if low:                                     # för lite minne: uträknat, hela vägen till havet
            assert _read(ws, "overfart")["till"] == "norska"
            assert _read(ws, "hello")["area"] == "norska"
            return
        assert _read(ws, "hello")["area"] == "bjorno"
        assert _until(lambda: not srv.crossings.posts)
        asked = _read(enter("karibien"), "error")   # båten syns fast överfarten är struken
        assert asked["error"].startswith("ni har redan en båt i Björnöpassagen")
        ws.close()
        assert _until(lambda: not srv.areas.open)
        assert not _read(enter("bjorno"), "hello")["new_boat"]      # "Fortsätt i Björnöpassagen"
        omr = srv.areas.status()["omraden"]
        assert "bjorno" not in [o["nyckel"] for o in omr]


@pytest.mark.slow
def test_a_full_pass_takes_the_captain_on_to_the_next_sea(lobby, monkeypatch):  # noqa: F811
    addr, srv, root = lobby
    monkeypatch.setattr(overfarter, "TRIP_BASE_S", 1.0)
    monkeypatch.setattr(overfarter, "TRIP_PER_DAY_S", 0.0)
    v = Voyage(root / "forst")
    for n in range(4):
        v.enter("bjorno", new_key(), {"id": f"i{n}", "bag": _into(f"B-{(59, 57, 4, 130)[n]}")})
    a = v.area("bjorno")
    a.save()
    area_path(root, "bjorno").parent.mkdir(parents=True, exist_ok=True)
    for f in area_path(root / "forst", "bjorno").parent.glob("bjorno.*"):
        (area_path(root, "bjorno").parent / f.name).write_bytes(f.read_bytes())
    key = new_key()
    srv.crossings.add({"id": "a", "owner": owner(key), "bag": _into("B-85")})
    with contextlib.ExitStack() as stack:
        enter = _player(addr, stack, key)
        ws = enter("bjorno")
        assert _read(ws, "overfart")["till"] == "bjorno"
        trip = _read(ws, "overfart")
        assert trip["till"] == "norska" and trip["rader"][1] == "Djupt och långsamt genom Björnöpassagen."
        ws = enter("norska")                        # klienten går in igen av sig själv
        assert _read(ws, "hello")["area"] == "norska"
        assert _until(lambda: not srv.crossings.posts)


def test_the_names():
    assert all(PASS_MENU[k][0] == AREA_NAMES[k] for k in PASS_AREAS) and AREA_FULL and omrade.PASS_BOATS == 4


# ---------------------------------------------------------------------- granskningen 2026-12-23
def _filled(v):
    keys = [new_key() for _ in range(4)]
    conns = [v.enter("bjorno", k, {"id": f"i{n}", "bag": _into(f"B-{(59, 57, 4, 130)[n]}")})[1] for n, k in enumerate(keys)]
    return v.area("bjorno"), keys, conns


@pytest.mark.parametrize("others", [0, 3])
def test_a_full_pass_never_takes_the_boat_of_a_captain_who_is_away(tmp_path, others):
    v = Voyage(tmp_path)
    a, keys, conns = _filled(v)
    for c in conns[others:]:
        a.leave(c, grace=False)
    t = a.clock.last
    for _ in range(20):
        t += 0.1
        a.frame(t)
    a.seen = [time.time() - 30 * 3600 for _ in a.seen]
    frames, _ = v.enter("bjorno", new_key(), {"id": "i4", "bag": _into("B-85")})
    assert frames[-1][1:] == ("w", "i4") and not a.taken
    assert set(a.owners) == {owner(k) for k in keys} and a.place_from() > time.time()


def test_a_boat_the_lobby_already_has_is_not_also_left_in_the_pass(tmp_path):
    """Passets process dog efter avfärden, före kvittensen: läget bredvid filen har båten kvar i `pa_vag`."""
    import asyncio
    v, player = Voyage(tmp_path), new_key()
    h = owner(player)
    _, c = v.enter("bjorno", player, {"id": "a", "bag": _into()})
    _sail(v, "bjorno", c, "norska", ("kvitto",))
    v.die()

    async def no(*_):
        raise AssertionError

    areas = Areas(tmp_path, no)
    post = v.crossings.of(h)[0]
    assert asyncio.run(areas.boat_of("bjorno", h)) is not None
    assert asyncio.run(areas.boat_of("bjorno", h, v.crossings)) is None
    v.crossings.arrived(post["id"])                 # framme i Norska havet, och läget är lika gammalt
    assert asyncio.run(areas.boat_of("bjorno", h, v.crossings)) is None
    assert asyncio.run(areas.boat_of("bjorno", h, {"annan"})) is not None


@pytest.mark.parametrize("aboard", [False, True])
def test_a_boat_lost_in_the_pass_while_the_captain_is_away_is_told_once(tmp_path, aboard):
    from server.app import LostPlace
    from server.overgivna import Abandoned
    v, player, other = Voyage(tmp_path), new_key(), new_key()
    h = owner(player)
    _, c = v.enter("bjorno", player, {"id": "a", "bag": _into()})
    v.enter("bjorno", other, {"id": "b", "bag": _into("B-57")})
    a = v.area("bjorno")
    n = a.owners.index(h)
    if not aboard:
        a.leave(c, grace=False)
    a.room.games[n].world.end("lost", boat=a.room.games[n].boat.id)
    frames, t = [], a.clock.last
    for _ in range(30):                             # spelet märker utfallet vid nästa tick
        t += 0.1
        frames += a.frame(t)
    if aboard:                                      # han såg det själv: inget besked, också när han gått
        a.leave(c, grace=False)
        frames += a.frame(a.clock.last + 0.1)
        assert not a.taken and a.owners[n] is None and not [1 for _, k, _ in frames if k == "t"]
        return
    post = json.loads(next(text for _, k, text in frames if k == "t"))
    assert post["spelare"] == h and post["slut"] == "forlorad" and a.owners[n] is None
    assert not [1 for _, k, _ in a.frame(a.clock.last + 0.1) if k == "t"]
    ab = Abandoned(tmp_path)
    assert ab.add(post["id"], h, "bjorno", post["bat"], post["slut"])
    e = LostPlace(Abandoned(tmp_path).of(h))
    assert "gick förlorad i Björnöpassagen medan ni var borta" in str(e) and "Starpom hade befälet" in e.lost["slut"]
    v.die()                                         # beskedet står i sparfilen tills lobbyn kvitterat
    assert post["id"] in v.area("bjorno").taken
