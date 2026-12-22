"""Flygets bojfält i världen (D1, sim/buoys.py): när det läggs, plasken sonar hör, bojarnas lyssnande och sparfilen."""
import json
import math
import random

from sim import state
from sim.air import Aircraft, AircraftAI, Sonobuoy
from sim.buoys import CONTACT_GAP_S, FIELD_BUOYS, HITS, BuoySearch
from sim.campaign import WorldTheatre
from sim.enemy import Datum, DestroyerAI
from sim.events import ReportDelivered, SoundHeard
from sim.game import Game
from sim.geo import distance
from sim.scenario import build_scenario
from sim.scenario.varld import world_patrol_room


def _game(seed=3, plane_at=(3.0, 3.0)):
    """Världen med bara ett flygplan som söker, båten på 40 m i 4 kn mitt i området."""
    g = Game(world_patrol_room(random.Random(seed), boats=1)[0], seed=seed)
    w = g.world
    th = g.scenario.theatre
    w.spawners[:] = [th.air]
    w.ais.clear()
    w.contacts.clear()
    s = g.boat.state
    s.x, s.y = 30.0, 45.0
    s.depth = s.ordered_depth = 40.0
    s.speed = s.ordered_speed = 4.0
    p = Aircraft("P9", s.x + plane_at[0], s.y + plane_at[1], 0.0)
    ai = AircraftAI(p, random.Random(seed), w.size_nm, w.time + 3 * 3600, (-14.0, 40.0))
    w.contacts.append(p)
    w.ais.append(ai)
    th.air.current = ai
    out = []
    g.bus.subscribe(ReportDelivered, lambda e: out.append(e.report))
    return g, th, ai, out


def _fly(g, th, seconds, until=None):
    for _ in range(seconds):
        g.tick()
        if g.world.time % 10 == 0:
            th.buoys.step(g.world, th)
        if until is not None and until():
            return


def test_a_sign_gives_a_ring_around_the_enemys_picture():
    g, th, ai, _ = _game()
    th.buoys.note(g.world.time, 30.0, 46.0, 1.0)
    _fly(g, th, 1800, lambda: len(th.buoys.buoys) == FIELD_BUOYS)
    assert len(th.buoys.buoys) == FIELD_BUOYS
    assert all(1.5 <= distance(30.0, 46.0, b.state.x, b.state.y) <= 3.0 for b in th.buoys.buoys)
    _fly(g, th, 900)
    assert len(th.buoys.buoys) == FIELD_BUOYS              # ett fält per flygning
    th.buoys.plane_id = None                                # nästa flygning
    _fly(g, th, 10)
    assert th.buoys.points == []                            # och ett per tecken


def test_no_field_in_calm_without_a_sign_and_a_line_when_the_readiness_is_up():
    g, th, ai, _ = _game()
    _fly(g, th, 60)
    assert th.buoys.points == [] and not th.buoys.buoys
    g, th, ai, _ = _game()
    th.readiness.raise_floor(g.world.time, 1.5)
    _fly(g, th, 20)
    pts = th.buoys.points
    assert 2 <= len(pts) <= FIELD_BUOYS
    assert all(abs(distance(*a, *b) - 2.0) < 1e-6 for a, b in zip(pts, pts[1:]))


def test_no_field_while_a_destroyer_has_a_position_on_a_submarine():
    g, th, ai, _ = _game()
    dd = next(a for a in build_scenario("kuba", random.Random(1)).world.ais if isinstance(a, DestroyerAI))
    dd.datum = Datum(30.0, 46.0, 60.0, 1.0, g.world.time)
    th.buoys.note(g.world.time, 30.0, 46.0, 1.0)
    g.world.ais.append(dd)
    th.buoys.step(g.world, th)
    assert th.buoys.points is None and not th.buoys.buoys
    dd.datum = None
    th.buoys.step(g.world, th)
    assert th.buoys.points


def test_an_old_sign_is_forgotten():
    g, th, ai, _ = _game()
    th.buoys.sign = (g.world.time - 4 * 3600, 30.0, 46.0, 1.0)
    _fly(g, th, 60)
    assert th.buoys.points == []


def test_sonar_hears_the_splashes_and_the_pattern_without_the_truths_ids():
    g, th, ai, out = _game()
    th.buoys.note(g.world.time, 30.0, 46.0, 1.0)
    _fly(g, th, 1800, lambda: len(th.buoys.buoys) == FIELD_BUOYS)
    _fly(g, th, 60)
    first = next(r for r in out if r.type == "sonar.buoy")
    assert "sonoboj" in first.text and "hög höjd" in first.text
    b = th.buoys.buoys[0].state
    s = g.boat.state
    assert first.data["bearing"] is not None and distance(s.x, s.y, b.x, b.y) < 5
    field = [r for r in out if r.type == "sonar.buoy.field"]
    assert len(field) == 1 and "mönster" in field[0].text and "буёв" in field[0].speech
    assert not any("P9" in r.text for r in out)


def _ring(seed, field=0, more=0):
    """Flygets riktiga ring (`_drop_pattern`) kring ett läge 0,3–0,7 nm fel, efter `field` av fältets plask på 3 nm och före
    `more`. Båten på 40 m på turbinen i 5 kn, sjögång 4. (Hörda plask ur ringen, rapporterna före, rapporterna efter.)"""
    g, th, ai, out = _game()
    w, s, rng = g.world, g.boat.state, random.Random(seed)
    th.air.current = None
    w.ais.clear()
    w.contacts.clear()
    w.env.sea_state = 4
    s.speed = s.ordered_speed = 5.0
    g.boat.sys.propulsion = "turbine"
    ai.rng = random.Random(seed)
    heard = []
    g.bus.subscribe(SoundHeard, lambda e: heard.append(e) if e.kind == "buoy" else None)
    laid = [5 + 40 * i for i in range(field)] + [200 + 40 * i for i in range(more)]
    n = before = 0
    for t in range(220 + 40 * more):
        if t in laid:
            th.buoys._drop(w, ai, s.x + 3.0, s.y)
        if t == 150:
            n, before = len(heard), len(out)
            a, r = rng.uniform(0, 2 * math.pi), rng.uniform(0.3, 0.7)
            ai.datum = Datum(s.x + r * math.sin(a), s.y + r * math.cos(a), 50.0, 0.5, w.time)
            ai._drop_pattern(w)
        if t == 160:
            n = len(heard) - n
        g.tick()
    types = [[r.type for r in part if r.type.startswith(("sonar.buoy", "sonar.suggest.quiet"))]
             for part in (out[:before], out[before:])]
    assert all(r.alarm for r in out if r.type == "sonar.buoy.ring")
    return n, *types


def test_the_ring_gives_the_alarm_though_one_splash_is_heard_and_whatever_field_came_before():
    single = 0
    for seed in range(12):
        for field, first in ((0, []), (2, ["sonar.buoy", "sonar.suggest.quiet"]),
                             (3, ["sonar.buoy", "sonar.suggest.quiet", "sonar.buoy.field"])):
            n, before, after = _ring(seed, field)
            assert before == first
            assert after == (["sonar.buoy.ring", "sonar.suggest.quiet"] if n else []), (seed, field, n)
            single += n == 1
    assert single >= 12                                      # det vanliga: bara en av ringens bojar hörs


def test_the_rest_of_a_field_is_silent_after_the_pattern_is_said():
    n, before, after = _ring(1, field=3, more=9)            # plask ända till nio minuter efter det första
    assert before[-1] == "sonar.buoy.field"
    assert after == (["sonar.buoy.ring", "sonar.suggest.quiet"] if n else [])


def _one_buoy(noisy):
    g, th, ai, out = _game(plane_at=(-20.0, 0.0))
    w, s = g.world, g.boat.state
    s.speed = s.ordered_speed = 14.0 if noisy else 3.0
    if not noisy:
        g.boat.sys.propulsion = "electric"
    th.buoys.rng = random.Random(1)
    b = Sonobuoy("P9F1", s.x + 1.0, s.y, False, w.time + 7200)
    w.contacts.append(b)
    th.buoys.buoys.append(b)
    return g, th, ai


def test_a_buoy_hears_a_noisy_boat_only_after_some_listening_and_calls_the_destroyers():
    g, th, ai = _one_buoy(noisy=True)
    w = g.world
    dd = next(a for a in build_scenario("kuba", random.Random(1)).world.ais if isinstance(a, DestroyerAI))
    dd.datum = None
    w.ais.append(dd)
    th.buoys.plane_id = ai.vessel.id
    for _ in range(HITS - 1):
        th.buoys._listen(w, ai)
    assert ai.datum is None and dd.datum is None
    th.buoys._listen(w, ai)
    assert ai.datum is not None and dd.datum is not None
    assert ai.datum.sigma >= 0.8                             # ett grovt läge vid bojen, inte vårt
    assert (ai.datum.x, ai.datum.y) == (th.buoys.buoys[0].state.x, th.buoys.buoys[0].state.y)
    ai.datum = None
    th.buoys._listen(w, ai)
    assert ai.datum is None and CONTACT_GAP_S > 0            # inte en ny kontakt genast


def test_a_quiet_boat_slips_past_a_buoy():
    g, th, ai = _one_buoy(noisy=False)
    for _ in range(60):
        th.buoys._listen(g.world, ai)
    assert ai.datum is None


def test_the_buoys_sink_after_their_time_and_leave_the_world():
    g, th, ai = _one_buoy(noisy=False)
    b = th.buoys.buoys[0]
    b.expire_t = g.world.time
    th.buoys.step(g.world, th)
    assert not th.buoys.buoys and b not in g.world.contacts and b.sunk


def test_the_field_is_saved_midway_and_an_older_save_gets_an_empty_one():
    g, th, ai, _ = _game()
    th.buoys.note(g.world.time, 30.0, 46.0, 1.0)
    _fly(g, th, 1800, lambda: len(th.buoys.buoys) == 2)
    saved = json.loads(json.dumps(state.save(th.buoys)))
    back = state.load(saved)
    assert back.points == th.buoys.points and [b.id for b in back.buoys] == [b.id for b in th.buoys.buoys]
    assert back.rng.getstate() == th.buoys.rng.getstate()
    old = json.loads(json.dumps(state.save(th)))
    for o in old["objects"]:
        for part in (o, *[v for v in o.values() if isinstance(v, dict)]):
            if "buoys" in part and "readiness" in part:
                del part["buoys"]
    loaded = state.load(old)
    assert isinstance(loaded, WorldTheatre) and loaded.buoys == BuoySearch()


def test_the_scenarios_have_no_field():
    for key in ("kuba", "krig"):
        g = Game(build_scenario(key, random.Random(1)), seed=1)
        assert not isinstance(getattr(g.scenario, "theatre", None), WorldTheatre)
