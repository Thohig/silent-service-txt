"""Gemensamt datum (V2, `docs/PLAN_EN_VARLD.md`): ett hav som legat stilla byggs om på världens dag när det öppnas, med båtarna,
takten för det främsta havet, namnen som bara finns en gång, och datumen efter den 31 oktober."""
import json
import math
import random
import time

import pytest

from server import omrade, varldslaget
from server.omrade import ABANDONED_S, BOATS, WORLD_AREAS, Area, area_path
from server.spelare import new_key, owner
from server.varldslaget import LEAD_CAP, LEAD_OFF_S, LEAD_S, REBUILD_AWAY_S, REBUILD_BEHIND_S, WorldState
from sim.area import AREAS, date_day
from sim.broadcasts import day_words, order_day
from sim.campaign import CRISIS_FLOOR, Transfer
from sim.epok import AGREEMENT_W, CRISIS, CRISIS_W, END_W, PEACE, WAR, WAR_LASTS_S, WAR_W, Epoch, local_time
from sim.ownship import BOAT_NAMES, NAMED_SEAS, NAMES_PER_SEA, boat_id, boat_name, home_names
from sim.stations.passage import ORDERS_S, PassageStation
from sim.stations.torpedo_room import TorpedoRoom
from test_varldslaget import SHARP, Torpedo, World

H = 3600


class World2(World):
    """Som `World`, med båtarnas namn per hav i ordern (V2)."""

    def open(self, key, seed=3):
        self.seas[key] = Area(key, area_path(self.root, key), seed, now=0.0, world=self.ws.message(key))
        return self.seas[key]

    def tell(self):
        for k, a in self.seas.items():
            a.world_state(self.ws.message(k))

    def reach(self, w):
        """Världen har gått till `w` i ett annat hav."""
        self.ws.w = w
        self.ws._advance()

    def war(self, w=WAR_W):
        self.ws._step(WAR, w, [])


def _away(a: Area, hours: float) -> None:
    """Kaptenerna gick för så länge sedan: i filen, som om tiden gått."""
    a.seen = [None if s is None else time.time() - hours * H for s in a.seen]
    a.save()


def _boat(a: Area, h: str):
    return next(g for o, g in zip(a.owners, a.room.games) if o == h)


def _reports(g, seconds: int) -> list:
    from sim.events import ReportDelivered
    out = []
    g.bus.subscribe(ReportDelivered, out.append)
    for _ in range(seconds):
        g.tick()
    g.bus.unsubscribe(ReportDelivered, out.append)
    return [e.report for e in out]


# ---------------------------------------------------------------------- ombyggnaden
@pytest.mark.parametrize("key", [pytest.param(k, marks=pytest.mark.slow) if k != "karibien" else k for k in WORLD_AREAS])
@pytest.mark.parametrize("w0, w1, phase", [
    (1 * H, 31 * H, CRISIS),                        # över krisen
    (WAR_W - 20 * H, WAR_W + 10 * H, WAR),          # över kriget
    (WAR_W + 20 * H, WAR_W + 50 * H, WAR),          # mitt i kriget
])
def test_a_sea_left_behind_is_rebuilt_on_the_worlds_day(tmp_path, key, w0, w1, phase):
    w = World2(tmp_path)
    w.reach(w0)
    if w0 > WAR_W:
        w.war()
    a = w.open(key)
    ep = a.room.games[0].world.epoch
    assert ep.base_s == w0 and a._world_t() == w0
    _, player = w.enter(key, 1)
    h = owner(player)
    g = _boat(a, h)
    g.world.time += 5 * H                           # fem timmar på patrull
    g.boat.sys.hull = 0.7
    room = g.station(TorpedoRoom)
    room.inventory = {k: 1 for k in room.inventory}
    loads, name, public = [t.load for t in room.tubes], g.scenario.boat_name, a.public
    recall = g.scenario.theatre._recall_at(g.world, g.boat) - g.world.time
    a.leave(1)
    _away(a, 9)
    seen = list(a.seen)
    if phase == WAR and w.ws.phase != WAR:
        w.war()
    w.reach(w1)

    b = w.open(key, seed=9)
    assert b.rebuilt and b.epoch == w.ws.number and b.public == public and b._world_t() == w1 // 60 * 60
    ep = b.room.games[0].world.epoch
    assert ep.phase == phase and b.room.games[0].scenario.at_war == (phase == WAR)
    assert ep.start == Epoch.begin(key, state=w.ws.message()).start
    assert b.room.games[0].world.sea_end == w.ws.end_w - ep.base_s
    assert b.room.games[0].world.spawners[0].readiness.level >= CRISIS_FLOOR
    n = b.owners.index(h)
    assert b.owners.count(None) == BOATS - 1 and b.seen[n] == seen[a.owners.index(h)] and not b.former
    g2 = b.room.games[n]
    assert g2.scenario.boat_name == name and g2.boat.sys.hull == pytest.approx(0.7)
    room2 = g2.station(TorpedoRoom)
    assert [t.load for t in room2.tubes] == loads and room2.inventory == {k: 1 for k in room2.inventory}
    frames = b.enter(2, player, captain="K1")
    hello = next(json.loads(t)["hello"] for _, k, t in frames if k == "o" and "hello" in t)
    assert hello["name"] == name and hello["new_boat"] is False and "epoch_end" not in hello
    left = g2.scenario.theatre._recall_at(g2.world, g2.boat) - g2.world.time
    # medan krisen pågår slutar världen ett dygn efter den 28; ett krig ger båten hela sin tid igen (E3)
    assert left == pytest.approx(recall, abs=2) or w0 < WAR_W <= w1 and left > recall
    assert g2.world.boarded_t(g2.boat.id) == g2.world.time          # aldrig negativ: sonars rad och loggboken räknar därifrån
    said = [r for r in _reports(g2, 90) if r.type.startswith("passage")]
    assert [r.type for r in said] == ["passage.rebuilt"]
    assert said[0].text == ("Kapten, starpom. Staben har flyttat oss medan ni var borta. "
                            f"Det är den {day_words(ep.day(g2.now))}.")


@pytest.mark.parametrize("hours", [1 / 3, 2, 7])
def test_a_short_break_changes_nothing(tmp_path, hours):
    w = World2(tmp_path, "karibien")
    a = w.seas["karibien"]
    _, player = w.enter("karibien", 1)
    a.leave(1)
    _away(a, hours)
    where = [(g.boat.id, g.boat.state.x, g.boat.state.y) for g in a.room.games]
    w.reach(40 * H)
    b = w.open("karibien")
    assert not b.rebuilt and b._world_t() < H and b.room.games[0].world.epoch.phase == CRISIS     # läget är gemensamt ändå
    assert [(g.boat.id, g.boat.state.x, g.boat.state.y) for g in b.room.games] == where


def test_a_sea_that_is_not_far_behind_is_left_alone(tmp_path):
    w = World2(tmp_path, "karibien")
    a = w.seas["karibien"]
    w.enter("karibien", 1)
    a.leave(1)
    _away(a, 30)
    w.reach(REBUILD_BEHIND_S - 60)
    assert not w.open("karibien").rebuilt
    w.reach(REBUILD_BEHIND_S + 60)
    assert w.open("karibien").rebuilt


@pytest.mark.parametrize("step", ["_boats_to_move", "_build", "renew_boat", "keep_rebuilt", "save", "replace"])
def test_the_process_dies_in_every_step_of_the_rebuilding(tmp_path, monkeypatch, step):
    """Vad som än avbryter ombyggnaden finns båtarna, ägarna och numret kvar, och den görs om likadant."""
    w = World2(tmp_path, "karibien")
    a = w.seas["karibien"]
    players = [w.enter("karibien", c)[1] for c in range(3)]
    names = {owner(p): _boat(a, owner(p)).scenario.boat_name for p in players}
    for c in range(3):
        a.leave(c)
    _away(a, 9)
    copies = {p.name: p.read_bytes() for p in a.store.backups()}
    w.reach(30 * H)

    class Dead(BaseException):
        pass

    def die(*_, **__):
        raise Dead
    with monkeypatch.context() as m:
        target = {"renew_boat": omrade, "keep_rebuilt": a.store.__class__, "replace": omrade.sparande.os}.get(step, Area)
        m.setattr(target, step, staticmethod(die) if step == "_boats_to_move" else die)
        with pytest.raises(Dead):
            w.open("karibien")
    raw = omrade.migrate(omrade.sparande.read(area_path(tmp_path, "karibien")))
    assert {s["owner"] for s in raw["seats"]} == {*names, None} and raw["epoch"] == w.ws.number
    b = w.open("karibien")
    assert b.rebuilt and b.owners_live() == names
    assert {p.name: p.read_bytes() for p in b.store.backups()}.items() >= copies.items()     # kopiorna är orörda
    c = Area("karibien", area_path(tmp_path, "karibien"), 5, now=0.0, world=w.ws.message("karibien"))
    assert not c.rebuilt and c.owners_live() == names
    assert len(list(b.store.archive.glob("karibien-ombyggd-*"))) >= 1


def test_only_the_last_three_files_from_before_a_rebuilding_are_kept(tmp_path):
    w = World2(tmp_path, "karibien")
    a = w.seas["karibien"]
    w.enter("karibien", 1)
    a.leave(1)
    for i in range(1, 6):
        _away(a, 9)
        w.reach(i * 13 * H)
        time.sleep(0.002)
        a = w.open("karibien")
        assert a.rebuilt
    assert len(list(a.store.archive.glob("karibien-ombyggd-*"))) == 3


def test_a_boat_nobody_boarded_in_between_keeps_its_patrol_time(tmp_path):
    """Två ombyggnader utan att kaptenen varit inne: skicket och den använda tiden är från den första."""
    w = World2(tmp_path, "karibien")
    a = w.seas["karibien"]
    _, player = w.enter("karibien", 1)
    g = _boat(a, owner(player))
    g.world.time += 4 * H
    g.boat.sys.hull = 0.6
    a.leave(1)
    for i in (1, 2, 3):
        _away(a, 9)
        w.reach(i * 18 * H)
        a = w.open("karibien")
        assert a.rebuilt
    a.enter(1, player)
    g = _boat(a, owner(player))
    assert g.world.used_s(g.boat.id) == pytest.approx(4 * H, abs=5) and g.boat.sys.hull == pytest.approx(0.6)
    assert g.logbook.sea[0] == pytest.approx(4, abs=0.01)


def test_the_abandoned_captain_loses_the_place_also_after_a_rebuilding(tmp_path):
    """Ägaren borta i 25 h med en ombyggnad efter 10 h: i ett fullt hav går platsen till nästa, och ägaren får veta det."""
    w = World2(tmp_path, "karibien")
    a = w.seas["karibien"]
    players = [w.enter("karibien", c)[1] for c in range(BOATS)]
    for c in range(BOATS):
        a.leave(c)
    _away(a, 10)
    w.reach(20 * H)
    b = w.open("karibien")
    assert b.rebuilt and None not in b.owners
    new = new_key()
    assert b.enter(20, new)[-1][1:] == ("e", omrade.AREA_FULL)
    b.seen[b.owners.index(owner(players[3]))] -= ABANDONED_S - 9 * H
    frames = b.enter(21, new)
    assert owner(new) in b.owners and owner(players[3]) not in b.owners
    lost = [json.loads(t) for _, k, t in frames if k == "t"]
    assert [p["spelare"] for p in lost] == [owner(players[3])]


def test_a_live_torpedo_or_an_open_verdict_puts_the_rebuilding_off(tmp_path):
    w = World2(tmp_path, "karibien")
    a = w.seas["karibien"]
    _, player = w.enter("karibien", 1)
    g = _boat(a, owner(player))
    v = Torpedo("T900", SHARP, g.boat.state.x, g.boat.state.y, 0.0, g.world.time)
    v.owner_id = g.boat.id
    g.world.contacts.append(v)
    a.leave(1)
    _away(a, 9)
    w.reach(30 * H)
    b = w.open("karibien")
    assert not b.rebuilt
    next(c for c in b.room.games[0].world.contacts if c.id == "T900").done = True
    g = _boat(b, owner(player))
    b.room.games[0].world.epoch.peace_shots[g.boat.id] = g.world.time       # hemkallelsen kommer: slutrapporten är hans
    b.save()
    c = w.open("karibien")
    assert not c.rebuilt
    c.room.games[0].world.epoch.peace_shots.clear()
    c.save()
    assert w.open("karibien").rebuilt


def test_the_staffs_order_to_another_area_is_given_again(tmp_path):
    w = World2(tmp_path, "karibien")
    a = w.seas["karibien"]
    (_, p1), (_, p2) = w.enter("karibien", 1), w.enter("karibien", 2)
    g1, g2 = _boat(a, owner(p1)), _boat(a, owner(p2))
    th = g1.scenario.theatre
    th._transfer(th.assignment(g1.boat), "clyde", "norska")
    until = time.time() + 600
    a.room.move_out(a.owners.index(owner(p2)), "clyde", until)      # omplacerad, och inte ute än (A4)
    a.leave(1), a.leave(2)
    _away(a, 9)
    w.reach(30 * H)
    b = w.open("karibien")
    assert b.rebuilt
    g2 = _boat(b, owner(p2))
    assert g2.station(PassageStation).moved == until
    assert g2.station(PassageStation).leaving is not None and b.room.seats[b.owners.index(owner(p2))].starpom
    b.enter(1, p1)
    g1 = _boat(b, owner(p1))
    order = next(i for i in g1.scenario.theatre.assignment(g1.boat).queue if isinstance(i, Transfer))
    assert (order.area, order.final) == ("clyde", "norska")
    for _ in range(400):                            # starpom för ut den omplacerade, och den packas som vanligt
        g1.tick() if not g1.over else None
        g2.tick() if not g2.over else None
        if g2.over:
            break
    assert (g2.world.boat_outcome(g2.boat.id) or {}).get("outcome") == "transferred"
    assert json.loads(next(t for _, k, t in b._departures() if k == "f"))["bag"]["to"] == "clyde"


def test_two_moved_boats_start_apart(tmp_path):
    w = World2(tmp_path, "karibien")
    a = w.seas["karibien"]
    players = [w.enter("karibien", c)[1] for c in range(2)]
    a.leave(0), a.leave(1)
    _away(a, 9)
    w.reach(30 * H)
    b = w.open("karibien")
    for c, p in enumerate(players):
        b.enter(c, p)
    s, t = (_boat(b, owner(p)).boat.state for p in players)
    assert math.hypot(s.x - t.x, s.y - t.y) >= AREAS["karibien"].apart_nm


@pytest.mark.slow
@pytest.mark.parametrize("key", WORLD_AREAS)
def test_a_rebuilt_sea_goes_on_and_its_journal_can_be_replayed(tmp_path, key):
    """Ombyggnad, inträde, sparat och läst, och sedan 24 h framåt; uppspelningen följer."""
    import shutil

    from kalibrering import spela_upp
    w = World2(tmp_path)
    w.reach(WAR_W - 30 * H)
    a = w.open(key)
    _, player = w.enter(key, 1)
    a.leave(1)
    _away(a, 9)
    w.war()
    w.reach(WAR_W + 2 * H)
    b = w.open(key)
    b.enter(1, player)
    start = tmp_path / "start.json.gz"
    b.save()
    shutil.copy(area_path(tmp_path, key), start)
    g = _boat(b, owner(player))
    n = b.owners.index(owner(player))
    for i in range(24 * H):
        if g.over:
            break
        g.tick()
        if i == H:                                  # sparat och läst mitt i: samma hav
            b.save()
            c = Area(key, area_path(tmp_path, key), 8, now=0.0, world=w.ws.message(key))
            g2 = c.room.games[n]
            assert (g2.boat.id, g2.now, g2.boat.state.x) == (g.boat.id, g.now, g.boat.state.x)
            f, end = spela_upp.read_area(start), spela_upp.read_area(area_path(tmp_path, key))
            assert spela_upp.same_world(f, end)
            rows = [r for r in end.state["journal"] if r[0] > f.seq]
            rp = spela_upp.Replay(spela_upp.open_room(f), rows, [], quiet=True, out=lambda *_: None)
            rp.run(end.sea_s)
            assert rp.compare(end) == []
    assert g.now >= 24 * H or g.over


# ---------------------------------------------------------------------- epoken mitt i
@pytest.mark.parametrize("key", WORLD_AREAS)
def test_a_war_that_came_early_has_the_same_days_in_a_rebuilt_sea(key):
    """Kriget tippat den 23 och havet byggt den 25: slutet och händelsernas dagar är som i ett hav som var öppet hela tiden."""
    from server.omrade import build_area
    crisis, war = CRISIS_W, CRISIS_W + 20 * H + 1800
    steps = [{"lage": CRISIS, "w": crisis, "batar": [], "skott": 0, "sankt": 0},
             {"lage": WAR, "w": war, "batar": [["karibien", "B-59"]], "skott": 3, "sankt": 1}]

    def state(at, lage, steps):
        end = next((s["w"] + WAR_LASTS_S for s in steps if s["lage"] == WAR), END_W)
        return {"w": at, "lage": lage, "steg": steps, "slut_w": end, "slut_nara": False, "nyheter": [], "namn": []}
    old = build_area(key, random.Random(1), state(0, PEACE, []))[0]
    ep = old.world.epoch
    for at, lage, n in ((crisis, CRISIS, 1), (war, WAR, 2)):
        old.world.time = at
        ep.follow(old.world, old.theatre, state(at, lage, steps[:n]))
    days_open = {name: t for t, name, _ in ep.due}
    late = build_area(key, random.Random(2), state(war + 45 * H, WAR, steps))[0]
    ep2, base = late.world.epoch, late.world.epoch.base_s
    assert late.world.sea_end + base == war + WAR_LASTS_S == old.world.sea_end
    days_late = {name: t + base for t, name, _ in ep2.due}
    assert days_late == {n: t for n, t in days_open.items() if t > war + 45 * H}
    done = [n for _, n in late.theatre.crisis_log]
    assert set(days_open) - set(days_late) <= set(done) and CRISIS in done and WAR in done
    assert not late.theatre.assignment(late.world.all_boats[0]).queue       # inget telegram om det som redan skett


def test_the_seas_start_at_the_worlds_minute_in_local_time():
    for key in WORLD_AREAS:
        w = WAR_W + 3 * 86400 + 125
        ep = Epoch.begin(key, True, {"w": w, "lage": WAR, "steg": [{"lage": WAR, "w": WAR_W, "batar": [], "skott": 0, "sankt": 0}]})
        assert ep.base_s == w // 60 * 60 and local_time(key, ep.base_s) == (date_day(ep.start), ep.clock0)
        assert ep.phase_t == WAR_W - ep.base_s and "OKTOBER" in ep.start


# ---------------------------------------------------------------------- takten
def _world_with(tmp_path, seas, boats):
    ws = WorldState(tmp_path, WORLD_AREAS)
    ws.seas, ws.w = dict(seas), max(seas.values())
    ws.boats = {k: {h: [f"B-{h}", time.time() - ago * H] for h, ago in rows} for k, rows in boats.items()}
    return ws


def test_the_leading_sea_is_held_to_ten_when_someone_else_is_with_us(tmp_path):
    seas = {"karibien": 50 * H, "clyde": 20 * H}
    ws = _world_with(tmp_path, seas, {"karibien": [("a", 0)], "clyde": [("b", 5)]})
    assert ws.pace("karibien") == LEAD_CAP and ws.pace("clyde") is None
    assert _world_with(tmp_path / "2", seas, {"karibien": [("a", 0)], "clyde": [("b", 25)]}).pace("karibien") is None
    assert _world_with(tmp_path / "3", seas, {"karibien": [("a", 0)]}).pace("karibien") is None          # ensam
    ws = _world_with(tmp_path / "4", seas, {"karibien": [("a", 0)], "clyde": [("b", 5)]})
    ws.captains = {"a": "K1", "b": "K1"}                                     # samma kapten med två nycklar
    assert ws.pace("karibien") is None
    ws = _world_with(tmp_path / "5", seas, {"karibien": [("a", 0)]})
    ws.crossing = lambda: [("b", "B-9", time.time())]
    assert ws.pace("karibien") == LEAD_CAP                                   # på väg räknas också


def test_the_cap_does_not_flutter(tmp_path):
    ws = _world_with(tmp_path, {"karibien": 50 * H, "clyde": 50 * H}, {"karibien": [("a", 0)], "clyde": [("b", 0)]})
    seen = []
    for behind in (0, LEAD_S - 60, LEAD_S + 60, LEAD_OFF_S - 60, LEAD_OFF_S + 60, LEAD_S + 60, LEAD_S - 60):
        ws.seas["clyde"] = ws.w - behind
        seen.append(ws.pace("clyde"))
    assert seen == [10, 10, 10, 10, None, None, 10]


def test_the_cap_holds_the_room_and_reaches_the_client_but_not_the_journal(tmp_path):
    w = World2(tmp_path, "karibien")
    a = w.seas["karibien"]
    w.enter("karibien", 1)
    seat, g = a.conns[1], a.room.games[a.conns[1].n]
    g.time_scale = 60
    assert a.room.scale() == 60
    rows = len(a.room.journal)
    a.pace(LEAD_CAP)
    assert a.room.scale() == LEAD_CAP and len(a.room.journal) == rows
    g.tick()
    seat._views_t = -1e9
    assert json.loads(seat.push())["push"]["s"]["tak"] == LEAD_CAP
    a.pace(None)
    assert a.room.scale() == 60


# ---------------------------------------------------------------------- namnen
def test_the_names_are_forty_eight_and_twelve_per_sea():
    assert len(BOAT_NAMES) == len(set(BOAT_NAMES)) == 48 == len(NAMED_SEAS) * NAMES_PER_SEA
    assert set(NAMED_SEAS) == set(WORLD_AREAS)
    assert sorted(n for k in NAMED_SEAS for n in home_names(k)) == sorted(BOAT_NAMES)
    foe = {b for a in AREAS.values() for s in a.subs for b in (s.name,)}
    assert not foe & set(BOAT_NAMES) and all(boat_name(boat_id(n)) == n for n in BOAT_NAMES)


def test_every_name_is_used_once_in_the_world(tmp_path):
    """Fyra hav, och båtar som flyttar åt alla håll: aldrig två med samma namn, och ingen byter namn på vägen."""
    w = World2(tmp_path, *WORLD_AREAS)
    ways = [("karibien", "clyde"), ("clyde", "norska"), ("norska", "nord3"), ("nord3", "norska"), ("norska", "clyde"),
            ("clyde", "karibien")]
    for c, key in enumerate(WORLD_AREAS * 2):
        w.enter(key, c)
    w.sync()
    w.tell()
    rng = random.Random(4)

    def all_names():
        return [n for a in w.seas.values() for n in a.owners_live().values()]
    assert len(set(all_names())) == 8
    from sim.overfart import resolve
    for i, (frm, to) in enumerate(ways * 2):
        a, b = w.seas[frm], w.seas[to]
        n = next(n for n, o in enumerate(a.owners) if o is not None and not a.room.games[n].over)
        g, h = a.room.games[n], a.owners[n]
        c = next(c for c, s in a.conns.items() if s.n == n)
        g.world.end("transferred", boat=g.boat.id, trip=resolve(frm, to, "fort", False, rng))
        post, t = None, a.clock.last
        while post is None:
            t += 0.1
            post = next((json.loads(x) for _, k, x in a.frame(t) if k == "f"), None)
        a.leave(c)
        a.received(post["id"])
        w.ws.crossing = lambda: [(post["owner"], post["bag"]["name"], time.time())]
        w.sync(), w.tell()
        fresh = new_key()                           # en ny kapten går in i havet båten lämnade medan den är på väg
        a.enter(100 + i, fresh)
        assert _boat(a, owner(fresh)).scenario.boat_name != post["bag"]["name"]
        player = new_key()
        assert any(k == "k" for _, k, _ in b.enter(200 + i, player, crossing={"id": post["id"], "bag": post["bag"]}))
        assert _boat(b, owner(player)).scenario.boat_name == post["bag"]["name"]
        w.ws.crossing = list
        w.sync(), w.tell()
        names = all_names()
        assert len(names) == len(set(names)), names
        for area in (a, b):                         # platserna räcker: de nya lämnar igen
            if None not in area.owners and all(not g.over for g in area.room.games):
                area.give_up(next(o for o in area.owners if o == owner(fresh) or o != owner(player)))


# ---------------------------------------------------------------------- datumen
def test_the_dates_after_the_thirty_first_of_october():
    from server.omrade import sea_date
    from server.varldslaget import date_words
    assert [day_words(d) for d in range(31, 36)] == ["31 oktober", "1 november", "2 november", "3 november", "4 november"]
    assert order_day("DATUM: 2 NOVEMBER 1962") == 33 and order_day("DATUM: 24 OKTOBER 1962") == 24
    assert date_day("4 NOVEMBER 1962") == 35
    assert [date_words(d * 86400) for d in (10, 11, 14)] == ["31 oktober", "1 november", "4 november"]
    assert sea_date("karibien", 0, "2 NOVEMBER 1962", 3600) == "2 november"


@pytest.mark.slow
def test_the_calendar_in_the_cabin_in_november(tmp_path):
    w = World2(tmp_path)
    w.reach(WAR_W)
    w.war()
    w.reach(11 * 86400 + 12 * H)                    # 2 november i alla haven
    a = w.open("clyde")
    w.enter("clyde", 1)
    g = a.room.games[a.conns[1].n]
    assert "2 NOVEMBER 1962" in g.secret_order and g.world.env.date == (1962, 11, 2)
    g.world.time = 0
    assert g.status().date == "2 november"


def test_the_limits_are_the_plans():
    assert (REBUILD_BEHIND_S, REBUILD_AWAY_S) == (12 * H, 8 * H)
    assert (varldslaget.LEAD_S, varldslaget.LEAD_OFF_S, LEAD_CAP) == (H, 2 * H, 10)


# ---------------------------------------------------------------------- granskningen 2026-12-23
def _telegrams(g, seconds=ORDERS_S + 10):
    return [r.data["text"] for r in _reports(g, seconds) if r.type == "radio.message"]


@pytest.mark.parametrize("order", ["recall", "transfer"])
def test_the_order_that_stood_is_given_at_once_after_a_rebuilding_with_time_to_obey_it(tmp_path, order):
    w = World2(tmp_path, "karibien")
    a = w.seas["karibien"]
    _, player = w.enter("karibien", 1)
    g = _boat(a, owner(player))
    th = g.scenario.theatre
    if order == "recall":
        g.world.time += 58 * H                      # två timmar kvar av hans tid
        th.assignment(g.boat).recall_queued = True
        th.assignment(g.boat).queue.append("recall")
        th.deliver(g.world, g.boat)
        assert g.boat.id in g.world.mission["recalled_boats"]
    else:
        th._transfer(th.assignment(g.boat), "clyde", "clyde")
        th.deliver(g.world, g.boat)
    a.leave(1)
    _away(a, 9)
    w.reach(80 * H)
    b = w.open("karibien")
    assert b.rebuilt
    b.enter(1, player)
    g = _boat(b, owner(player))
    left = g.world.boat_patrol_end(g.boat.id) - g.now
    assert left >= 12 * H
    reports = _reports(g, ORDERS_S + 10)
    texts = [r.data["text"] for r in reports if r.type == "radio.message"]
    assert len(texts) == 1
    brief = next(r.text for r in reports if r.type == "brief.patrol")
    assert "tills staben kallar hem oss" not in brief                       # genomgången säger inte emot telegrammet
    assert ("har kallat hem oss" if order == "recall" else "vidare till Firth of Clyde") in brief
    if order == "recall":
        assert g.recalled() and g.boat.id in g.world.mission["recalled_boats"] and "ÅTERVÄND" in texts[0]
    else:
        assert g.knowledge.transfer == "clyde" and "GÅ TILL" in texts[0]
    assert not g.scenario.theatre.assignment(g.boat).queue


def test_a_boat_that_goes_in_when_the_world_is_ending_is_called_home_at_once(tmp_path):
    w = World2(tmp_path)
    w.reach(AGREEMENT_W + 12 * H)
    a = w.open("karibien")
    _, player = w.enter("karibien", 1)
    g = _boat(a, owner(player))
    assert any("ÅTERVÄND" in t for t in _telegrams(g)) and g.boat.id in g.world.mission["recalled_boats"]


@pytest.mark.parametrize("second", range(10))
def test_an_ordinary_crossing_gets_the_order_onward_at_the_window_whatever_the_second(tmp_path, second):
    """Staben lägger ordern vidare i kön var tionde sekund: det är ingen order som redan gällde vid inträdet."""
    w = World2(tmp_path, "norska")
    w.sea("norska").time = 3600 + second
    bag = {"from": "clyde", "to": "norska", "mode": "djupt", "hours": 36.0, "detected": False, "seed": 3, "name": "B-59",
           "hull": 1.0, "health": {}, "cap": {}, "eroded_db": 0.0, "sea_h": 38.0, "fired": 0, "bound": "karibien",
           "armament": None}
    _, player = w.enter("norska", 1, crossing={"id": "x1", "bag": bag})
    g = _boat(w.seas["norska"], owner(player))
    reports = _reports(g, ORDERS_S + 10)
    assert not [r for r in reports if r.type == "radio.message"]
    assert g.scenario.theatre.assignment(g.boat).transfer is not None       # den ligger i kön
    assert any("tills staben kallar hem oss" in r.text for r in reports if r.type == "brief.patrol")


def test_no_order_stood_only_the_first_task_is_sent_before_the_first_window(tmp_path):
    w = World2(tmp_path, "karibien")
    _, player = w.enter("karibien", 1)
    got = _telegrams(_boat(w.seas["karibien"], owner(player)))
    assert sum("UPPGIFT 1." in t for t in got) == 1                     # ordern åt den som går in (9.2)
    assert not any("ÅTERVÄND" in t or "GÅ TILL " in t and "POST" not in t for t in got)


@pytest.mark.parametrize("what", ["own_boat", "neutral", "enemy"])
def test_the_one_who_is_about_to_be_called_home_for_a_sinking_sees_it(tmp_path, what):
    w = World2(tmp_path, "karibien")
    a = w.seas["karibien"]
    _, player = w.enter("karibien", 1)
    g = _boat(a, owner(player))
    m = g.world.mission
    if what == "own_boat":
        m["boats_torpedoed"] = {"B-59": (g.boat.id, g.world.time)}
    elif what == "neutral":
        ship = g.world.neutral_ships[0]
        ship.sunk, m["sunk_by"] = True, {ship.id: g.boat.id}
    else:
        m["peace_broken_by"] = {g.boat.id: g.world.time}
    a.leave(1)
    _away(a, 9)
    w.reach(30 * H)
    assert not w.open("karibien").rebuilt


@pytest.mark.parametrize("seed", range(1, 5))
def test_the_soviet_ships_have_turned_in_a_sea_that_starts_after_the_order(tmp_path, seed):
    from sim.traffic import MerchantAI, TrafficGenerator
    w = World2(tmp_path)
    w.war()
    w.reach(WAR_W + 20 * H)                         # den 29 oktober: Moskvas order kom den 28 klockan 12
    world = w.open("karibien", seed=seed).room.games[0].world
    assert all(s.soviet_turned for s in world.spawners if isinstance(s, TrafficGenerator))
    assert not any(ai.soviet for ai in world.ais if isinstance(ai, MerchantAI))
