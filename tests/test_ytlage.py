"""Båten i ytläge (kaptenens beslut 2026-12-22): ingen patrull slutar för att vi ligger uppe. Fienden handlar i stället:
med skarpa regler skjuter jagaren med sina kanoner, med signalregler följer den oss och signalerar."""
import json
import random

import pytest

from sim.enemy import (FOLLOW_NM, GUN_RANGING_S, SIGNAL_NM, DestroyerAI, gun_hit_probability)
from sim.events import GameEnded, HuntSigns, ReportDelivered
from sim.game import Game
from sim.geo import distance
from sim.scenario import build_scenario
from sim.area import AREAS
from sim.scenario.varld import world_patrol_room
from sim.sea import Sea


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
    assert "bridge.suggest.dive" not in types[said:]            # den följer oss redan: inget tjat
    g.command("djup 100")                                       # dyker vi jagas vi som förut
    _run(g, 900)
    assert not w.own.surfaced and w.outcome is None and ai.surfaced_boat(w) is None and ai.aware()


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
