"""Norska havet i världen (7.4, `area.NORSKA`, `scenario/varld.py`, `campaign.WorldTheatre`).

Krig, 28 oktober 1962: NATO:s konvojer och styrkor går mot Nordnorge, jagarna kommer från Skottland och Norge, två
amerikanska jaktubåtar och den sovjetiska B-94 patrullerar efter kalendern, och krisens telegram handlar om Norge. Svansens
hav är mitten av samma kort."""
import json
import random
from itertools import combinations

import numpy as np
import pytest

from sim.area import AREAS, KARIBIEN, NORSKA, NORSKA_SVANSEN, Event
from sim.campaign import FriendlySub, HeldNews, WorldTheatre
from sim.enemy import DestroyerAI
from sim.foxtrot import FoxtrotAI
from sim.game import Game
from sim.geo import bearing_to, distance
from sim.scenario import SCENARIOS, build_scenario
from sim.scenario.varld import START_CLEAR_NM, WORLD_SCENARIOS, build_world, world_patrol_room
from sim.theatre import REMOVE_NM

DAY = 24 * 3600


def _game(seed: int = 1) -> Game:
    return Game(build_world("norska-varld", random.Random(seed)), seed=seed)


def test_the_norwegian_sea_world_is_the_area_at_war_and_not_in_the_menu():
    assert WORLD_SCENARIOS["norska-varld"] == "norska" and "norska-varld" not in SCENARIOS and AREAS["norska"] is NORSKA
    g = _game(1)
    w, th = g.world, g.scenario.theatre
    assert isinstance(th, WorldTheatre) and th.adef is NORSKA and th.at_war and g.scenario.at_war and w.open_ended
    assert w.size_nm == NORSKA.size_nm == 60.0 and (w.env.lat, w.env.lon) == NORSKA.place
    assert w.env.weather is not None and w.env.night_visibility_nm == NORSKA.night_visibility_nm
    assert th.air is not None and not th.under_ice
    assert not any(type(s).__name__ == "HeloPatrol" for s in w.spawners)


def test_nothing_the_captain_reads_speaks_of_cuba():
    g = _game(1)
    th, sc = g.scenario.theatre, g.scenario
    texts = [sc.secret_order, *sc.outcome_text.values()]
    for c in NORSKA.crisis:
        th._crisis(g.world, Event(g.now, "kris", c.name, 0.5), c)
    a = th.assignment(g.boat)
    news = [th._text(g.world, g.boat, a, i) for i in a.queue]
    texts += [m.text for m in news if m is not None]
    assert "NORDNORGE" in sc.secret_order and any("NORDNORGE" in t for t in texts[1:])
    assert any("HÖGSTA BEREDSKAP" in t for t in texts)
    for t in texts:
        assert "KUBA" not in t.upper() and "{" not in t, t
    # Karibiens telegram och sluttext är som förut
    k = Game(build_scenario("karibien", random.Random(1)), seed=1)
    kt = k.scenario.theatre
    c = next(c for c in KARIBIEN.crisis if c.kind == "styrka")
    kt._crisis(k.world, Event(k.now, "kris", c.name, 0.5), c)
    ka = kt.assignment(k.boat)
    assert "LANDSTIGNINGEN PÅ KUBA" in kt._text(k.world, k.boat, ka, ka.queue[-1]).text
    assert "norr om Kuba" in k.scenario.outcome_text["lost"]


def test_the_tail_plays_in_the_middle_of_the_worlds_chart():
    """Samma botten och kort i svansen som i världen på samma ställe, och ryggen går genom hela området."""
    w = build_world("norska-varld", random.Random(3))
    sc = build_scenario("svansen-kort", random.Random(3))
    key, x0, y0 = NORSKA.window
    x0, y0, n = -x0, -y0, NORSKA_SVANSEN.size_nm         # världens kort är svansens med origo utanför det
    assert key == NORSKA_SVANSEN.key and x0 + n / 2 == NORSKA.size_nm / 2 == y0 + n / 2 and NORSKA_SVANSEN.place == NORSKA.place
    xs, ys = np.meshgrid(np.linspace(0, n, 16), np.linspace(0, n, 16))
    for mine, big in ((sc.world.env.seabed, w.world.env.seabed), (sc.chart_seabed, w.chart_seabed)):
        assert np.allclose(mine.depths(xs, ys), big.depths(xs + x0, ys + y0))
    xs, ys = np.meshgrid(np.linspace(0, 60, 121), np.linspace(0, 60, 121))
    d = w.world.env.seabed.depths(xs, ys)
    assert d.min() > 600.0                       # djupt överallt: båten kan alltid gå under laddningarna
    assert d[:, :20].min() < 1500.0 and d[:, -20:].min() < 1500.0


def test_the_boats_come_in_from_the_northeast_clear_of_the_enemy():
    for seed in range(8):
        w = world_patrol_room(random.Random(seed), NORSKA, boats=3)[0].world
        x0, y0, x1, y1 = NORSKA.start_box
        for b in w.boats:
            s = b.state
            assert x0 <= s.x <= x1 and y0 <= s.y <= y1 and s.course == NORSKA.start_course
            assert all(distance(s.x, s.y, v.state.x, v.state.y) >= START_CLEAR_NM
                       for v in w.enemy_ships if v.kind != "submarine"), f"frö {seed}"


def test_boats_sharing_the_sea_do_not_start_on_top_of_each_other():
    """Startrutan är liten för 15 nm mellan tre båtar: då den bästa av de prövade platserna, inte den sista."""
    for seed in range(20):
        boats = world_patrol_room(random.Random(seed), NORSKA, boats=3)[0].world.boats
        apart = [distance(a.state.x, a.state.y, b.state.x, b.state.y) for a, b in combinations(boats, 2)]
        assert min(apart) >= 7.0, f"frö {seed}"         # förut 1–3 nm i vart sjätte spel


def test_the_convoys_go_towards_norway():
    for r in NORSKA.routes:
        assert 20.0 < bearing_to(*r.start, *r.end) < 120.0
        side = {"väster": 270.0, "sydväst": 225.0, "söder": 180.0}[r.name]     # namnet: varifrån, sett från mitten
        off = bearing_to(30.0, 30.0, *r.start) - side
        assert abs((off + 180.0) % 360.0 - 180.0) < 25.0, r.name
    for seed in range(4):
        kinds = {e.kind for e in NORSKA.calendar(random.Random(seed), 2 * DAY).events}
        assert {"anfall", "spaning", "fiske", "ubåt", "kris"} <= kinds and "foto" not in kinds


def test_destroyers_come_from_scotland_and_norway_and_go_home_there():
    g = _game(1)
    th, w = g.scenario.theatre, g.world
    pd = NORSKA.patrol
    th.readiness.rise(g.now, "sänkt", 5)
    for _ in range(pd.max + 1):
        th._patrol(w, th.readiness.at(g.now))
    assert len(th.patrols) == pd.max
    for p in th.patrols:
        ai, v = p.ais[0], p.vessels[0]
        assert type(ai) is DestroyerAI and v.kind == "destroyer" and ai.roe == "lethal"
        assert ai.leash_nm is None and ai.box in pd.boxes and (v.state.x, v.state.y) in pd.bases
    b = g.boat.state                             # ute i området, i närheten av båten: annars tas de bort direkt
    for k, p in enumerate(th.patrols):
        p.vessels[0].state.x, p.vessels[0].state.y = b.x - 6.0 - k, b.y - 6.0
    th._patrol(w, 0.0)
    gone = [p for p in th.patrols if p.leaving]
    assert gone
    for p in gone:                               # hem åt söder eller öster, långt förbi basen, aldrig nordost mot Kola
        bx, by = p.ais[0].box[0] + 0.3, p.ais[0].box[1] + 0.3
        assert any(distance(bx, by, *b) < 0.01 for b in ((12.0, -34.0), (44.0, -34.0), (94.0, 20.0)))


@pytest.mark.parametrize("kind", ["patrol", "hunters"])
def test_a_destroyer_going_home_stays_in_the_world_while_a_boat_is_near(kind):
    """Basen är en punkt utanför kartkanten, ingen hamn: jagaren försvinner inte där mitt för sonarn, utan går vidare
    ut och tas bort först när ingen båt är inom `REMOVE_NM`."""
    g = _game(1)
    th, w = g.scenario.theatre, g.world
    th._send_patrol(w)
    p = th.patrols[0]
    if kind == "hunters":
        th.patrols.remove(p)
        th.hunters.append(p)
    v, ai = p.vessels[0], p.ais[0]
    bx, by = NORSKA.patrol.bases[0]
    v.state.x, v.state.y = bx, by                # framme vid basen, båten 6 nm bort
    p.leaving, ai.box = True, th._home_box(ai)
    g.boat.state.x, g.boat.state.y = bx, by + 6.0

    def clean() -> None:
        th._cleanup(w) if kind == "hunters" else th._patrol(w, 0.0)
    clean()
    assert v in w.contacts and ai in w.ais
    s, near, there = v.state, 0.0, True
    for _ in range(2 * 3600):                    # den går vidare ut, inte i ring vid kanten
        ai.step(w)
        s.step(1.0)
        near = distance(s.x, s.y, g.boat.state.x, g.boat.state.y)
        clean()
        there = v in w.contacts
        assert there == (near < REMOVE_NM), near
        if not there:
            break
    assert not there and REMOVE_NM <= near < REMOVE_NM + 0.1


def test_the_hunters_after_a_fix_are_already_at_sea():
    """Öppet hav (`PatrolDef.hunt_from_base` falskt): jaktgruppen kommer från en bäring på jaktgruppens avstånd från
    platsen, inte från basen (Clyde, `tests/test_clyde_varld.py`)."""
    g = _game(2)
    th = g.scenario.theatre
    starts = [th._hunt_start(30.0, 50.0, (12.0, 16.0)) for _ in range(20)]
    assert all(12.0 <= distance(30.0, 50.0, *p) <= 16.0 for p in starts)
    assert not any(p in NORSKA.patrol.bases for p in starts)


def test_the_soviet_boat_here_is_b94_and_b36_is_off_cuba():
    g = _game(1)
    th, w = g.scenario.theatre, g.world
    sp = next(s for s in NORSKA.subs if s.kind == "foxtrot")
    ai = th.subs.enter(w, Event(g.now, "ubåt", sp.name, 0.5, stay_s=12 * 3600), sp)
    assert isinstance(ai, FoxtrotAI) and ai.name == "B-94"
    a = th.assignment(g.boat)
    m = th._text(w, g.boat, a, FriendlySub(ai.vessel.id))
    assert "B-94 (PROJEKT 641)" in m.text and "B-36" not in m.text and m.waypoint[0] == "B-94"
    h = th._text(w, g.boat, a, HeldNews(ai.vessel.id, 20.0, 20.0, g.now, ai.name))
    assert "B-94 RAPPORTERAR" in h.text and h.waypoint[0] == "B-94"
    # två jaktubåtar, var och en i sin ruta; de kan vara där samtidigt
    assert [s.kind for s in NORSKA.subs].count("ssn") == 2
    k = next(s for s in KARIBIEN.subs if s.kind == "foxtrot")
    assert k.name == "B-36"


def test_an_older_save_without_the_boats_name_still_says_b36():
    """Världens områden sparas på servern: en Foxtrot ur en fil från före 7.4 har inget eget namn."""
    g = Game(build_scenario("karibien", random.Random(1)), seed=1)
    fox = g.scenario.theatre.subs.friendly()
    assert fox and all(f.name == "B-36" for f in fox)
    for f in fox:
        del f.__dict__["name"]
    b = Game.from_state(json.loads(json.dumps(g.to_state())))
    assert [f.name for f in b.scenario.theatre.subs.friendly()] == ["B-36"] * len(fox)


@pytest.mark.slow
def test_the_norwegian_sea_saves_and_goes_on_the_same():
    a = _game(3)
    for _ in range(3 * 3600):
        a.tick()
    b = Game.from_state(json.loads(json.dumps(a.to_state())))
    for _ in range(1800):
        a.tick()
        b.tick()
    assert a.to_state() == b.to_state()


@pytest.mark.slow
def test_the_passive_boat_hears_the_sea_and_lives_the_first_watch():
    """Fyra frön, 6 h utan order: båten lever, hör fartyg, och havet lägger ut det kalendern säger."""
    heard = 0
    for seed in range(1, 5):
        g = _game(seed)
        for _ in range(6 * 3600):
            if g.over:
                break
            g.tick()
        assert not g.boat.sunk, f"frö {seed}"
        assert g.scenario.theatre.tasks
        heard += len(g.knowledge.tracks)
    assert heard >= 8


def test_the_measurement_takes_the_norwegian_sea():
    from kalibrering import matning_ci, varld
    p = matning_ci.plan({"läge": "varld", "timmar": 24, "botar": ["ja"], "frön": [1], "scenario": "norska-varld"})
    assert p["args"] == "timmar=24 botar=ja scenario=norska-varld"
    assert varld.parse_args(["timmar=2", "scenario=norska-varld"])["key"] == "norska-varld"
