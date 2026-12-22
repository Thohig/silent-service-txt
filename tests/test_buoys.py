"""Flygets bojfält i världen (D1, sim/buoys.py): när det läggs, plasken sonar hör, bojarnas lyssnande och sparfilen."""
import json
import random

from sim import state
from sim.air import Aircraft, AircraftAI, Sonobuoy
from sim.acoustics import BUOY_SPLASH_LEVEL
from sim.buoys import CONTACT_GAP_S, FIELD_BUOYS, FIELD_SPLASH_LEVEL, HITS, BuoySearch
from sim.campaign import WorldTheatre
from sim.enemy import Datum, DestroyerAI
from sim.entities import Transient
from sim.events import ReportDelivered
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
    assert "sonobojar" in first.text
    b = th.buoys.buoys[0].state
    s = g.boat.state
    assert first.data["bearing"] is not None and distance(s.x, s.y, b.x, b.y) < 5
    field = [r for r in out if r.type == "sonar.buoy.field"]
    assert len(field) == 1 and "mönster" in field[0].text and "буёв" in field[0].speech
    assert not any("P9" in r.text for r in out)


def _splashes(plan):
    """Plask i världen, (sekund, sjömil bort, nivå); båten på turbinen i 5 kn och sjögång 4. Sonars rapporter."""
    g, th, ai, out = _game()
    w, s = g.world, g.boat.state
    th.air.current = None
    w.ais.clear()
    w.contacts.clear()
    w.env.sea_state = 4
    s.speed = s.ordered_speed = 5.0
    g.boat.sys.propulsion = "turbine"
    for t in range(200):
        for at, nm, level in plan:
            if at == t:
                w.emit(Transient("buoy", s.x + nm, s.y, 1.0, level, "P9F1", w.time))
        g.tick()
    return [r for r in out if r.type.startswith(("sonar.buoy", "sonar.suggest.quiet"))]


def test_a_ring_close_by_is_never_called_distant_and_gives_the_alarm():
    for nm in (0.3, 0.5, 0.7):
        out = _splashes([(5, nm, BUOY_SPLASH_LEVEL)] * 3)
        assert [r.type for r in out] == ["sonar.buoy", "sonar.suggest.quiet"], nm
        assert out[0].alarm and "sjömil" not in out[0].text and "svagt" not in out[0].text.lower()


def test_a_distant_field_does_not_silence_the_alarm_for_a_ring():
    field = [(5, 3.0, FIELD_SPLASH_LEVEL), (45, 3.0, FIELD_SPLASH_LEVEL)]
    out = _splashes(field + [(105, 0.3, BUOY_SPLASH_LEVEL)] * 3)
    ring = next(r for r in out if r.type == "sonar.buoy.ring")
    assert ring.alarm and "ring" in ring.text and "кольцо" in ring.speech
    assert [r.type for r in out[out.index(ring):]].count("sonar.suggest.quiet") == 1
    out = _splashes(field + [(85, 3.0, FIELD_SPLASH_LEVEL)] + [(145, 0.3, BUOY_SPLASH_LEVEL)] * 3)
    assert [r.type for r in out if "suggest" not in r.type] == ["sonar.buoy", "sonar.buoy.field", "sonar.buoy.ring"]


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
