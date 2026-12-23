"""Båten i ytläge (kaptenens beslut 2026-12-22): ingen patrull slutar för att vi ligger uppe. Fienden handlar i stället:
med skarpa regler skjuter jagaren med sina kanoner, med signalregler följer den oss och signalerar."""
import json
import random

import pytest

from sim.enemy import (FOLLOW_NM, GUN_LOST_S, GUN_RANGING_S, SIGNAL_NM, DestroyerAI, gun_hit_probability)
from sim import damage
from sim.events import GameEnded, HuntSigns, ReportDelivered
from sim.game import Game
from sim.geo import distance
from sim.scenario import build_scenario
from sim.area import AREAS
from sim.scenario.varld import world_patrol_room
from sim.sea import Sea
from sim.stations.officer import OfficerStation


def _game(dist=3.0, roe="signal", seed=3, key="kuba", depth=0.0):
    """Vi och en jagare `dist` nm öster om oss, i dagsljus, utan trafik och flyg."""
    g = Game(build_scenario(key, random.Random(seed)), seed=seed)
    w = g.world
    w.spawners.clear()
    ai = next(a for a in w.ais if type(a) is DestroyerAI)
    w.ais, w.contacts = [ai], [ai.vessel]
    ai.roe, ai.partners = roe, []
    w.env.lat = None                        # utan plats: ljuset följer sunrise/sunset
    w.env.sunrise, w.env.sunset = 0, 24 * 3600
    o = w.own.state
    o.depth = o.ordered_depth = depth
    o.speed = o.ordered_speed = 5.0
    ai.vessel.state.x, ai.vessel.state.y = o.x + dist, o.y
    reports = []
    g.bus.subscribe(ReportDelivered, lambda e: reports.append(e.report))
    return g, ai, reports


def _run(g, secs):
    for _ in range(secs):
        g.tick()
        if g.over:
            break


def _range(g, ai):
    o, s = g.world.own.state, ai.vessel.state
    return distance(o.x, o.y, s.x, s.y)


def _types(reports):
    return [r.type for r in reports]


# ---------------------------------------------------------------------- långt bort, och inte upptäckta
@pytest.mark.parametrize("roe", ["signal", "lethal"])
def test_a_hunting_destroyer_forty_miles_away_ends_nothing(roe):
    g, ai, reports = _game(40.0, roe)
    o = g.world.own.state
    ai.start_hunt(o.x, o.y, 50.0, 1.5, t=0)             # pejlad sändning
    _run(g, 600)
    assert ai.aware() and g.world.outcome is None and not g.over
    assert g.world.own.sys.hull == 1.0 and "bridge.shells" not in _types(reports)


def test_five_miles_away_and_unseen_nothing_happens():
    g, ai, reports = _game(5.0, "lethal")
    ai._masts_of = lambda world, own: None              # den ser oss inte
    ai._ping = lambda *a, **k: None
    ai._passive = lambda *a, **k: None
    ai.quiet_patrol = True
    ai.vessel.state.order_speed(0)
    for _ in range(600):
        ai.datum = None
        g.tick()
    assert g.world.outcome is None and ai.sight_id is None and "bridge.shells" not in _types(reports)


# ---------------------------------------------------------------------- krig: kanonerna
def test_the_first_salvos_miss_and_the_chance_grows():
    p = gun_hit_probability
    assert p(0.5, GUN_RANGING_S - 1, 1.0, 1, 4.5) == 0.0
    assert 0 < p(2.0, 100, 1.0, 1, 4.5) < p(2.0, 400, 1.0, 1, 4.5) < 0.3
    assert p(3.0, 400, 1.0, 1, 4.5) < p(1.0, 400, 1.0, 1, 4.5)
    assert p(2.0, 400, 0.0, 1, 4.5) < p(2.0, 400, 1.0, 1, 4.5)
    assert p(2.0, 400, 1.0, 6, 4.5) < p(2.0, 400, 1.0, 2, 4.5)
    assert p(4.5, 400, 1.0, 1, 4.5) == 0.0


def test_the_lookout_warns_of_the_guns_and_suggests_diving():
    g, ai, reports = _game(4.0, "lethal")
    signs = []
    g.bus.subscribe(HuntSigns, signs.append)
    _run(g, 200)
    shells = [r for r in reports if r.type == "bridge.shells"]
    assert shells and shells[0].alarm and "skjuter mot oss" in shells[0].text and "meter från oss" in shells[0].text
    assert any(s.reason == "guns" for s in signs) and g.knowledge.hunted(g.now)
    dives = [r for r in reports if r.kind == "suggest" and "djup" in r.data.get("order", "")]
    assert dives
    for r in reports:
        if r.type.startswith("bridge."):
            assert ai.vessel.id not in r.text and r.speech and not any("a" <= c.lower() <= "z" for c in r.speech)


@pytest.mark.slow
def test_diving_on_the_warning_usually_saves_the_boat():
    alive = 0
    for seed in range(8):
        g, ai, reports = _game(3.0, "lethal", seed)
        dived = False
        for _ in range(420):
            g.tick()
            if not dived and "bridge.shells" in _types(reports):
                dived = True
                g.command("djup 60")
            if g.over:
                break
        assert dived
        alive += not g.over and g.world.own.sys.hull > 0.5 and not g.world.own.surfaced
    assert alive >= 7


@pytest.mark.slow
def test_staying_up_near_a_destroyer_in_war_can_lose_the_boat():
    ends = []
    for seed in range(4):
        g, _, reports = _game(2.0, "lethal", seed)
        _run(g, 1800)
        ends.append((g.world.outcome or {}).get("outcome"))
        assert "damage" in _types(reports)
        if ends[-1] == "lost":
            assert g.world.outcome["cause"] in ("sänkt av jagarens kanoner", "rammad")
    assert ends.count("lost") >= 3


@pytest.mark.parametrize("speed", [5.0, 12.0])
def test_every_hit_is_reported_as_a_hit_also_at_speed(speed, monkeypatch):
    hits, real = [], damage.shell_hit
    monkeypatch.setattr(damage, "shell_hit", lambda own, rng, now, weight: (hits.append(now), real(own, rng, now, 0.0)))
    g, _, reports = _game(2.0, "lethal", 1)
    g.world.own.state.order_speed(speed)
    _run(g, 400)
    said = [r for r in reports if r.type == "bridge.shells" and r.data["off"] is None]
    assert len(hits) >= 3 and len(hits) - 1 <= len(said) <= len(hits)        # den sista kan vara på väg


def test_a_boat_that_dives_and_comes_up_again_gets_a_new_ranging():
    g, ai, _ = _game(2.0, "lethal")
    w, o = g.world, g.world.own.state
    _run(g, 60)
    first = ai.guns_from
    assert first > 0
    o.depth = o.ordered_depth = 40.0
    _run(g, 30)
    o.depth = o.ordered_depth = 0.0
    up = g.now
    _run(g, 60)
    assert up - first < GUN_LOST_S and ai.guns_from >= up and ai.salvo_t >= ai.guns_from


def test_a_new_target_gets_a_new_ranging():
    sea, games = _sea()
    w, (a, b) = sea.world, (games[0].boat, games[1].boat)
    ai = _beside(w, a, "lethal")
    b.state.x, b.state.y, b.state.depth = a.state.x + 1.0, a.state.y + 1.0, 0.0
    for boat, t in ((a, 0), (a, 100), (b, 200)):
        w.time = 5000 + t
        ai._shoot(w, boat, 1.0)
    assert ai.guns_from == 5200 and ai.guns_at == b.id


def test_the_guns_draw_from_their_own_stream():
    """Salvorna flyttar inga andra dragningar: jagarens egen ström är densamma med och utan träffar."""
    g, ai, _ = _game(3.0, "lethal")
    w = g.world
    ai.sight_id, ai.sight_t = w.own.id, w.time
    before = ai.rng.getstate(), w.rng.getstate() if hasattr(w, "rng") else None
    for t in range(0, 300, 10):
        w.time += 10
        ai._shoot(w, w.own, 2.0)
    assert (ai.rng.getstate(), w.rng.getstate() if hasattr(w, "rng") else None) == before
    assert ai.guns_rng is not None and w.own.sys.hull < 1.0


# ---------------------------------------------------------------------- fred och kris: följer och signalerar
def test_in_peace_it_follows_and_signals_without_shooting():
    g, ai, reports = _game(4.0, "signal")
    ai.escalate_after = 2
    _run(g, 2400)
    w = g.world
    assert w.outcome is None and w.own.sys.hull == 1.0 and ai.roe == "signal" and ai.attacks == 0
    assert _range(g, ai) < 2 * FOLLOW_NM < SIGNAL_NM
    types = _types(reports)
    assert "bridge.closing" in types and types.count("bridge.lamp") == 1 and "bridge.shells" not in types
    said = types.index("bridge.lamp")
    down = [r.type for r in reports[said:] if r.kind == "suggest" and
            ("djup" in r.data.get("order", "") or "skenmål" in r.data.get("order", ""))]
    assert not down                                             # den följer oss redan: inget tjat från någon station
    g.command("djup 100")                                       # dyker vi jagas vi som förut
    _run(g, 900)
    assert not w.own.surfaced and w.outcome is None and ai.surfaced_boat(w) is None and ai.aware()


@pytest.mark.slow
@pytest.mark.parametrize("seed", range(8))
def test_the_following_destroyer_keeps_clear_of_a_turning_boat(seed):
    g, ai, _ = _game(0.6, "signal", seed)
    o, r, near = g.world.own.state, random.Random(seed), 9.0
    for t in range(3600):
        if t % 120 == 0:
            o.order_course(r.uniform(0, 360))
            o.order_speed(r.uniform(0, 14))
        g.world.tick()
        near = min(near, _range(g, ai))
    assert near > FOLLOW_NM / 2 and g.world.own.sys.hull == 1.0 and _range(g, ai) < 2 * FOLLOW_NM


def test_no_shallower_dive_is_suggested_on_the_way_down():
    """Fynd 5: följda i ytläge sade vakthavande "djup 60" först när kaptenen redan beordrat 120, och ja stannade
    båten i skiktet."""
    g, _, reports = _game(2.5, "signal")
    _run(g, 900)
    assert g.knowledge.followed(g.now)
    g.command("under skiktet")
    ordered = g.boat.state.ordered_depth
    assert ordered > 60
    said = len(reports)
    _run(g, 300)
    orders = [r.data["order"] for r in reports[said:] if r.kind == "suggest" and r.data.get("order")]
    assert not {"djup 60", "djup 50"} & set(orders)
    assert g.boat.state.ordered_depth == ordered


def test_the_down_suggestion_stands_when_it_goes_deeper_than_the_order():
    g, _, _ = _game(30.0)
    officer, st = g.station(OfficerStation), g.boat.state
    for depth, ordered, want in ((14.0, 120.0, None), (14.0, 40.0, 60), (14.0, 14.0, 60), (0.0, 0.0, 60), (0.0, 120.0, None),
                                 (14.0, 0.0, 60)):
        st.depth, st.ordered_depth = depth, ordered
        assert officer.down_depth(60) == want, (depth, ordered)


def test_a_boat_that_cannot_dive_keeps_its_patrol_until_time_is_up():
    g, ai, _ = _game(2.0, "signal")
    w = g.world
    w.patrol_end = 1200
    for _ in range(1300):
        w.own.state.ordered_depth = 0.0                         # ligger på grund: kommer inte ned
        g.tick()
        if g.over:
            break
    assert g.over and w.outcome["outcome"] == "patrol_end"
    g, ai, _ = _game(2.0, "signal")
    _run(g, 300)
    g.command("avsluta")
    g.command("ja")
    _run(g, 5)
    assert g.over and g.world.outcome["outcome"] == "quit"


# ---------------------------------------------------------------------- sparat mitt i
@pytest.mark.parametrize("roe", ["signal", "lethal"])
def test_saved_in_the_middle_it_goes_on_the_same(roe):
    g, _, _ = _game(3.0, roe)
    _run(g, 200)
    g2 = Game.from_state(json.loads(json.dumps(g.to_state())))
    out = []
    for game in (g, g2):
        reps = []
        game.bus.subscribe(ReportDelivered, lambda e, reps=reps: reps.append((e.report.type, e.report.text)))
        _run(game, 200)
        out.append((reps, game.world.own.sys.hull, game.now, game.world.outcome))
    assert out[0] == out[1] and out[0][0]


def test_an_old_ending_can_still_be_read():
    g, _, _ = _game(30.0)
    ended = []
    g.bus.subscribe(GameEnded, ended.append)
    g.world.end("forced")
    g.tick()
    assert g.over and "tvingats till ytan" in ended[0].summary["text"]


# ---------------------------------------------------------------------- världens hav
def _sea(key="karibien", boats=3, seed=3):
    scs = world_patrol_room(random.Random(seed), AREAS[key], boats=boats, epoch=True)
    sea = Sea(scs[0].world)
    games = [Game(sc, seed=seed, sea=sea) for sc in scs]
    return sea, games


def _beside(w, boat, roe="signal"):
    """En av havets jagare 1 nm från båten, som ligger i ytläge."""
    ai = next(a for a in w.ais if type(a) is DestroyerAI)
    ai.roe, ai.partners = roe, []
    o = boat.state
    o.depth = o.ordered_depth = 0.0
    ai.vessel.state.x, ai.vessel.state.y = o.x + 1.0, o.y
    ai.box = (o.x - 5, o.y - 5, o.x + 5, o.y + 5)
    return ai


def test_going_up_on_the_signals_counts_once_per_surfacing_and_the_patrol_goes_on():
    sea, games = _sea()
    w, boat = sea.world, games[0].boat
    ep = w.epoch
    _beside(w, boat)
    ep.signalled[boat.id] = w.time
    assert not ep.calms
    for _ in range(300):
        w.tick()
    assert [c["boat"] for c in ep.calms] == [boat.id]
    assert not w.boat_outcomes and w.outcome is None
    for depth in (60.0, 0.0):                                   # ned och upp igen, utan nya laddningar: inget nytt
        boat.state.depth = boat.state.ordered_depth = depth
        for _ in range(30):
            w.tick()
    assert len(ep.calms) == 1
    for depth in (60.0, 0.0):                                   # nya signaler: en ny uppstigning räknas
        boat.state.depth = boat.state.ordered_depth = depth
        ep.signalled[boat.id] = w.time
        for _ in range(300):
            w.tick()
    assert len(ep.calms) == 2 and not w.boat_outcomes


@pytest.mark.parametrize("roe", ["signal", "lethal"])
def test_a_destroyer_that_broke_off_still_sees_a_boat_that_comes_up_beside_it(roe):
    sea, games = _sea()
    w, boat = sea.world, games[0].boat
    ai = _beside(w, boat, roe)
    w.spawners.clear()
    ai.gave_up_t, ai.datum = w.time, None
    w.epoch.signalled[boat.id] = w.time
    for _ in range(60):
        w.tick()
    if roe == "lethal":
        assert ai.salvo_t > 0
    else:
        assert [c["boat"] for c in w.epoch.calms] == [boat.id] and ai.salvo_t < 0
    boat.state.depth = boat.state.ordered_depth = 60.0          # dyker den går jagaren hem igen
    for _ in range(120):
        w.tick()
    assert ai.state == "patrol" and ai.datum is None and ai.gave_up_t is not None


def test_the_lamp_is_only_for_the_boat_it_is_aimed_at():
    sea, games = _sea(boats=2)
    w, (a, b) = sea.world, (g.boat for g in games)
    for _ in range(31):                                     # patrullerna går in (i fred finns ingen vakt vid karantänlinjen)
        for g in games:
            g.tick()
    w.env.lat = None
    w.env.sunrise, w.env.sunset = 0, 24 * 3600 * 60
    ai = _beside(w, a)
    w.ais, w.contacts = [ai], [ai.vessel]
    w.spawners.clear()
    b.state.x, b.state.y, b.state.depth, b.state.ordered_depth = a.state.x + 2.5, a.state.y + 2.0, 0.0, 0.0
    said = {boat.id: [] for boat in (a, b)}
    for g in games:
        g.bus.subscribe(ReportDelivered, lambda e, out=said[g.boat.id]: out.append(e.report.type))
    ai.sight_id, ai.sight_t = a.id, w.time
    for _ in range(400):
        for g in games:
            g.tick()
    assert ai.sight_id == a.id
    assert "bridge.lamp" in said[a.id] and "bridge.lamp" not in said[b.id]
    assert games[0].knowledge.followed(w.time) and not games[1].knowledge.followed(w.time)


def test_an_aware_destroyer_far_away_calms_nothing():
    sea, games = _sea()
    w, boat = sea.world, games[0].boat
    ai = _beside(w, boat)
    ai.vessel.state.x += 39.0
    ai.start_hunt(boat.state.x, boat.state.y, 50.0, 1.0, t=w.time)
    w.epoch.signalled[boat.id] = w.time
    for _ in range(120):
        w.tick()
    assert not w.epoch.calms and not w.boat_outcomes


def test_in_a_world_at_war_only_the_boat_on_the_surface_is_shot_at():
    sea, games = _sea()
    w, boat = sea.world, games[0].boat
    ai = _beside(w, boat, "lethal")
    ai.vessel.state.x += 1.0
    ai.start_hunt(boat.state.x, boat.state.y, 0.0, 0.1, t=w.time)      # utan datum går den i kris åter till signalreglerna
    others = [b for b in w.boats if b is not boat]
    for _ in range(600):
        w.tick()
        if boat.id in w.boat_outcomes:
            break
    assert boat.sys.dmg.last_shell_t > 0 and all(b.sys.dmg.last_shell_t < 0 for b in others)
    assert w.boat_outcomes.get(boat.id, {}).get("outcome") in (None, "lost")
    assert w.outcome is None and all(b.id not in w.boat_outcomes for b in others)
    assert w.epoch.attacked[boat.id] > 0                        # självförsvar


def test_a_boat_left_on_the_surface_reaches_the_end_of_its_patrol():
    """En övergiven båt i ytläge med en jagare bredvid: patrullens tid tar slut som för alla andra, och den kan vila."""
    sea, games = _sea()
    w, boat = sea.world, games[0].boat
    _beside(w, boat)
    for _ in range(200):
        w.tick()
    assert boat.id not in w.boat_outcomes
    sea.rest(0)
    assert boat not in w.boats and w.outcome is None
    for _ in range(60):
        w.tick()
    sea.wake(0)
    w.time = w.boat_patrol_end(boat.id)
    w.tick()
    assert w.boat_outcomes[boat.id]["outcome"] == "patrol_end"
