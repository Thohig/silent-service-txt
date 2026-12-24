"""Krisens kalender i världspatrullen (M3b 3.13, `area.Crisis`, `campaign.WorldTheatre._crisis`): historiska
händelser på fasta dagar, som märks genom staben, havet och Radio Moskva."""
import dataclasses
import random

import pytest

from sim.area import KARIBIEN, KARIBIEN_KRIG, Event, Readiness
from sim.broadcasts import BROADCASTS, broadcasts_for, day_now
from sim.campaign import AIR_GAP_S, NOTICE_AT, NOTICES, PATROL_STEP, CrisisNews
from sim.enemy import DestroyerAI
from sim.game import Game
from sim.geo import distance
from sim.scenario import build_scenario
from sim.traffic import MerchantAI, TrafficGenerator


def _game(seed: int = 1) -> Game:
    return Game(build_scenario("karibien", random.Random(seed)), seed=seed)


def _tick(g: Game, n: int) -> None:
    for _ in range(n):
        if g.over:
            break
        g.tick()


def _crisis(g: Game, name: str) -> None:
    """Händelsen `name` nu (i stället för att vänta på dagen)."""
    th = g.scenario.theatre
    ev = next(e for e in th.calendar.events if e.kind == "kris" and e.where == name)
    th._crisis(g.world, ev, next(c for c in KARIBIEN.crisis if c.name == name))


def test_the_crisis_is_on_fixed_days_whatever_the_seed_and_moves_nothing_else():
    bare = dataclasses.replace(KARIBIEN, crisis=())
    times = None
    for seed in range(5):
        cal = KARIBIEN.calendar(random.Random(seed), 60 * 3600)
        kris = [(e.t, e.where) for e in cal.events if e.kind == "kris"]
        times = times or kris
        assert kris == times, "samma dagar och klockslag i alla frön"
        assert [e for e in cal.events if e.kind != "kris"] == bare.calendar(random.Random(seed), 60 * 3600).events
    start = KARIBIEN.start_clock                    # 28 oktober 06.30
    assert dict((w, t) for t, w in times) == {
        "blockadlinjen": 8 * 3600 - start, "fartygen vänder": 12 * 3600 - start,
        "beredskapen": 18 * 3600 - start, "huvudstyrkan": 86400 + 30 * 60 - start,
        "linjen flyttas": 86400 + 12 * 3600 - start}
    assert KARIBIEN_KRIG.crisis == ()               # krigspatrullen är som den var


def test_the_blockade_line_is_drawn_and_moved_with_destroyers_on_it():
    g = _game(1)
    th, w = g.scenario.theatre, g.world
    _crisis(g, "blockadlinjen")
    x0, y0, x1, y1 = th.line
    assert len(th.pickets) >= 2
    for grp in th.pickets:
        ai = grp.ais[0]
        assert isinstance(ai, DestroyerAI) and ai.vessel in w.contacts and ai.roe == "lethal"
        bx0, by0, bx1, by1 = ai.box
        assert by0 <= y0 <= by1 and x0 - 2.5 <= bx0 and bx1 <= x1 + 2.5
        assert ai.vessel.state.y > w.size_nm            # kommer in från norr
    ids = [grp.vessels[0].id for grp in th.pickets]
    _crisis(g, "linjen flyttas")
    assert [grp.vessels[0].id for grp in th.pickets] == ids   # samma jagare, nya rutor
    assert all(grp.ais[0].box[1] <= th.line[1] <= grp.ais[0].box[3] for grp in th.pickets)
    news = [i for i in th.assignment(g.boat).queue if isinstance(i, CrisisNews)]
    assert [n.moved for n in news] == [False, True]


def test_the_staff_tells_where_the_line_runs_from_its_picture_without_truth():
    g = _game(2)
    th = g.scenario.theatre
    _crisis(g, "blockadlinjen")
    m = next(m for m in th.pending(g.world, g.boat) if "BLOCKADLINJEN" in m.text)
    assert "SJÖMIL" in m.text and "BL1" not in m.text and "OM ER" in m.text
    name, mx, my, sig, _ = m.waypoint
    assert name == "blockadlinjen" and sig > 10 and abs(my - th.line[1]) < 1e-9
    g.boat.state.x += 20.0                          # staben räknar från sin bild, inte sanningen
    m2 = next(m for m in th.pending(g.world, g.boat) if "BLOCKADLINJEN" in m.text)
    assert m2.text == m.text


def test_moscow_turns_the_soviet_ships_home_and_sends_no_more():
    g = _game(3)
    w = g.world
    gen = next(s for s in w.spawners if isinstance(s, TrafficGenerator))
    lane = next(lane for lane in KARIBIEN.traffic.lanes if lane.soviet > 0)
    ships = [gen._spawn(w, lane, 0.3) for _ in range(12)]
    soviet = [ai for ai in w.ais if isinstance(ai, MerchantAI) and ai.vessel in ships and ai.soviet]
    assert soviet, "hälften är sovjetiska"
    _crisis(g, "fartygen vänder")
    assert all(ai.state == "homeward" and ai.target == ai.home for ai in soviet)
    assert w.mission["crisis_turned"] >= len(soviet)
    assert gen.soviet_turned
    later = [gen._spawn(w, lane, 0.0) for _ in range(20)]
    assert not any(ai.soviet for ai in w.ais if isinstance(ai, MerchantAI) and ai.vessel in later)
    _tick(g, 300)
    for ai in soviet:                               # på väg hem: bort från Kuba (söderut)
        assert ai.vessel.state.course < 90 or ai.vessel.state.course > 270 or ai.vessel.state.speed < 1


def test_readiness_is_raised_and_stays_raised():
    r = Readiness()
    r.rise(0, "sedd")
    r.raise_floor(100, 1.5)
    assert r.at(100) == pytest.approx(1.5)
    assert r.at(100 + 48 * 3600) == pytest.approx(1.5)        # sjunker inte under golvet
    r.rise(200, "pejlad")
    assert r.at(200) == pytest.approx(2.5)
    assert r.at(200 + 48 * 3600) == pytest.approx(1.5)
    g = _game(4)
    th = g.scenario.theatre
    floor = next(c.level for c in KARIBIEN.crisis if c.kind == "beredskap")
    air_before = th.air.next_t
    _crisis(g, "beredskapen")
    assert th.readiness.at(g.now + 24 * 3600) >= floor
    assert th.notice == sum(floor >= x for x in NOTICE_AT)   # krisens telegram säger det, ingen `Notice` till
    _tick(g, 20 * 60)
    q = th.assignment(g.boat).queue
    texts = [m.text for m in th.pending(g.world, g.boat)]
    assert any("HÖGSTA BEREDSKAP" in t for t in texts)
    assert not any(t in [n.format(area=th.area_name.upper()) for n in NOTICES] for t in texts)
    assert sum(isinstance(i, CrisisNews) for i in q) == 1
    assert th.air.current is not None or th.air.next_t <= max(air_before, g.now + AIR_GAP_S / (1 + floor))
    assert len([p for p in th.patrols if not p.leaving]) >= 1 + int(floor / PATROL_STEP)


def test_the_main_force_sails_as_a_movement_the_staff_can_give():
    g = _game(5)
    th = g.scenario.theatre
    n = len(th.tasks)
    _crisis(g, "huvudstyrkan")
    assert len(th.tasks) == n + 1 and th.tasks[-1].kind == "spaning"
    assert any("HUVUDSTYRKAN" in m.text for m in th.pending(g.world, g.boat))


def test_every_boat_hears_the_crisis():
    from sim.sea import Sea  # noqa: F401  (flera båtar i samma värld)
    from sim.scenario.varld import world_patrol_room
    scs = world_patrol_room(random.Random(1), boats=2)
    th = scs[0].theatre
    w = scs[0].world
    ev = next(e for e in th.calendar.events if e.where == "fartygen vänder")
    th._crisis(w, ev, next(c for c in KARIBIEN.crisis if c.name == ev.where))
    for b in w.boats:
        assert any(isinstance(i, CrisisNews) and i.kind == "vänd" for i in th.assignment(b).queue)


def test_moscow_speaks_again_from_the_29th():
    assert day_now(28, KARIBIEN.start_clock, 0) == 28
    assert day_now(28, KARIBIEN.start_clock, 86400 - KARIBIEN.start_clock) == 29
    assert day_now(None, 0, 10**6) is None
    for day in (29, 30, 31):
        bl = broadcasts_for(day)
        assert bl and all(b.ru for b in bl)
    assert broadcasts_for(28)[0].ru == ""
    assert all(not any("a" <= c.lower() <= "z" for c in b.ru) for b in BROADCASTS)


# i tre delar (tests/tider.py): fartyg vänder i spel 1, i spel 2 och i minst ett av 3 och 4, alltså i minst tre av fyra
@pytest.mark.slow
@pytest.mark.parametrize("seeds, least", (((1,), 1), ((2,), 1), ((3, 4), 1)), ids=("1", "2", "3-4"))
def test_the_crisis_shows_on_the_sea_over_seeds(seeds, least):
    """Över flera frön (8 h, passiv): linjen och vändningen sker, jagarna når linjen, och fraktfartygen mot Kuba vänder
    (stoppade av linjen eller på Moskvas order) i de flesta spelen."""
    turned_games = 0
    for seed in seeds:
        g = _game(seed)
        th, w = g.scenario.theatre, g.world
        soviet_seen = set()
        _tick(g, 8 * 3600)
        names = [n for _, n in th.crisis_log]
        assert names[:2] == ["blockadlinjen", "fartygen vänder"], f"frö {seed}"
        on_line = [grp for grp in th.pickets if abs(grp.vessels[0].state.y - th.line[1]) < 6]
        assert len(on_line) >= len(th.pickets) - 1, f"frö {seed}: jagarna på linjen"
        for ai in w.ais:
            if isinstance(ai, MerchantAI) and ai.state == "homeward":
                soviet_seen.add(ai.vessel.id)
        if soviet_seen or w.mission.get("crisis_turned", 0):
            turned_games += 1
    assert turned_games >= least
