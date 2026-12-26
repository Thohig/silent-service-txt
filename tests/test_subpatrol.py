"""Andra ubåtar i världen (M3b 3.12, `sim/subpatrol.py`): B-36 och den amerikanska jaktubåten efter kalendern."""
import random

import pytest

from sim.area import KARIBIEN
from sim.arctic import EnemySub
from sim.campaign import FRIENDLY_TEXT, FriendlySub
from sim.enemy import DestroyerAI
from sim.foxtrot import Foxtrot, FoxtrotAI
from sim.game import Game
from sim.geo import distance
from sim.scenario import build_scenario
from sim.subpatrol import DEAF_S, HELD_NEWS_S, HOLD_S, TRAIL_MAX_S, PatrolSSN
from sim.weapons import Torpedo


def _game(seed: int = 1) -> Game:
    return Game(build_scenario("karibien", random.Random(seed)), seed=seed)


def _subs(g: Game) -> list:
    return g.scenario.theatre.subs.ais


def _tick(g: Game, n: int) -> None:
    for _ in range(n):
        if g.over:
            break
        g.tick()


def test_the_calendar_brings_both_submarines_and_only_one_of_each_at_a_time():
    for seed in range(6):
        cal = KARIBIEN.calendar(random.Random(seed), 48 * 3600)
        for name in ("B-36", "jaktubåten"):
            visits = [e for e in cal.events if e.kind == "ubåt" and e.where == name]
            assert len(visits) >= 2, f"frö {seed}, {name}"
            for a, b in zip(visits, visits[1:]):
                assert a.t + a.stay_s < b.t, f"frö {seed}, {name}: två samtidigt"


def test_the_submarines_move_nothing_else_in_the_calendar():
    import dataclasses
    bare = dataclasses.replace(KARIBIEN, subs=())
    for seed in range(4):
        cal = KARIBIEN.calendar(random.Random(seed), 48 * 3600)
        assert [e for e in cal.events if e.kind not in ("ubåt", "kris")] == \
               [e for e in bare.calendar(random.Random(seed), 48 * 3600).events if e.kind != "kris"]


def test_the_submarines_follow_the_calendar_not_the_boat():
    """Samma frö med båten i ett annat hörn: samma ubåtar in vid samma tider (tills någon av dem hör båten)."""
    a, b = _game(3), _game(3)
    b.boat.state.x, b.boat.state.y = 3.0, 3.0
    assert [(ai.vessel.id, round(ai.vessel.state.x, 6)) for ai in _subs(a)] == \
           [(ai.vessel.id, round(ai.vessel.state.x, 6)) for ai in _subs(b)]
    assert {type(ai) for ai in _subs(a)} <= {FoxtrotAI, PatrolSSN}
    assert a.world.mission["world_subs"] == b.world.mission["world_subs"]


def test_the_submarines_are_classed_as_in_the_duel():
    g = _game(1)
    kinds = {ai.vessel.kind for ai in _subs(g)}
    assert kinds <= {"foxtrot", "submarine"}
    for ai in _subs(g):
        if isinstance(ai, PatrolSSN):
            assert isinstance(ai.vessel, EnemySub) and ai.vessel.side == "enemy" and ai.roe == "observe"
        else:
            assert isinstance(ai.vessel, Foxtrot) and ai.vessel.side == "neutral"


def test_b36_snorts_in_from_the_edge_and_out_again_and_is_taken_away():
    g = _game(1)
    w, fleet = g.world, g.scenario.theatre.subs
    sp = next(p for p in KARIBIEN.subs if p.kind == "foxtrot")

    class Ev:
        t, seed, stay_s = w.time, 0.5, 3 * 3600
    ai = fleet.enter(w, Ev, sp)
    s = ai.vessel.state
    assert distance(s.x, s.y, *sp.entry) < 0.5
    _tick(g, 120)
    assert ai.vessel.snorting and s.depth < 15         # på väg in: snorklar
    x0, y0, x1, y1 = sp.box
    _tick(g, 3 * 3600 - 120)
    assert x0 - 1 <= s.x <= x1 + 1 and y0 - 1 <= s.y <= y1 + 1
    g.boat.state.x, g.boat.state.y = 5.0, 55.0          # långt från utgången
    _tick(g, 5 * 3600)
    assert ai not in fleet.ais and ai.vessel not in w.contacts


def test_the_staff_tells_every_boat_where_b36_patrols_without_truth():
    from sim.stations.radio.station import RadioStation
    g = _game(1)
    th = g.scenario.theatre
    assert any(isinstance(ai, FoxtrotAI) for ai in _subs(g)), "frö 1 har B-36 i området från början"
    _tick(g, 20)
    a = th.assignment(g.boat)
    items = [i for i in a.queue if isinstance(i, FriendlySub)]
    assert len(items) == 1
    msgs = th.pending(g.world, g.boat)
    m = next(m for m in msgs if "B-36 (PROJEKT 641)" in m.text)
    assert m.waypoint[0] == "B-36" and m.waypoint[3] >= 5.0
    assert "B36-" not in m.text and FRIENDLY_TEXT.split("{")[0] in m.text
    g.command("antenndjup")
    _tick(g, 90 * 60)
    assert any("B-36 (PROJEKT 641)" in t for t in g.station(RadioStation).delivered)


def _ssn_near(g: Game, r_nm: float = 1.5) -> PatrolSSN:
    """Jaktubåten i ett eget prov: nära båten, med lång tid kvar i området."""
    w, o = g.world, g.boat.state
    v = EnemySub("SSN-X", type(o)(x=o.x + r_nm, y=o.y, course=270, speed=5, depth=150, max_depth=300))
    ai = PatrolSSN(v, random.Random(5), (o.x - 10, o.y - 10, o.x + 10, o.y + 10), w.time + 10 * 3600, (o.x, 70.0))
    w.contacts.append(v)
    w.ais.append(ai)
    g.scenario.theatre.subs.ais.append(ai)
    return ai


def test_the_hunter_submarine_follows_documents_and_breaks_off_without_firing_in_calm():
    g = _game(2)
    g.command("fart 8, djup 100")
    ai = _ssn_near(g)
    _tick(g, 20 * 60)
    assert ai.state == "trail"
    _tick(g, TRAIL_MAX_S)
    assert g.world.mission.get("us_sub_broke_off", 0) >= 1
    assert not g.world.mission.get("us_fired") and ai.torpedoes == 3
    assert not any(isinstance(c, Torpedo) and c.side != "own" for c in g.world.contacts)
    assert ai.deaf_until > g.now - DEAF_S


def test_the_hunter_submarine_fires_only_with_a_reason():
    g = _game(2)
    th = g.scenario.theatre
    ai = _ssn_near(g)
    _tick(g, 20)
    assert ai.roe == "observe"
    th.readiness.rise(g.now, "pejlad", 4)                 # stark beredskap räcker inte
    _tick(g, 20)
    assert ai.roe == "observe"
    th._sunk_seen.add("X1")                               # vi har sänkt ett fartyg i området: fria vapen i krig
    _tick(g, 20)
    assert ai.roe == "attack"
    th.at_war = False                                    # i fred: bara om vi skjutit
    _tick(g, 20)
    assert ai.roe == "observe"
    ai.roe = "evade"                                     # den hörde oss skjuta
    _tick(g, 20)
    assert ai.provoked and ai.roe == "attack"


def test_a_destroyer_holds_b36_down_with_practice_charges_and_lets_go():
    g = _game(2)
    w, th = g.world, g.scenario.theatre
    _tick(g, 20)                                          # patrullen har gått in
    b = next((ai for ai in _subs(g) if isinstance(ai, FoxtrotAI)), None)
    if b is None:
        sp = next(p for p in KARIBIEN.subs if p.kind == "foxtrot")

        class Ev:
            t, seed, stay_s = w.time, 0.5, 20 * 3600
        b = th.subs.enter(w, Ev, sp)
    bs = b.vessel.state
    bs.x, bs.y, b.vessel.snorting, bs.depth = 40.0, 20.0, True, 10.0
    b.snort_until, b.until = w.time + 3600, w.time + 20 * 3600
    g.boat.state.x, g.boat.state.y = 10.0, 50.0           # långt bort
    dd = next(ai for g_ in th.patrols for ai in g_.ais)
    dd.vessel.state.x, dd.vessel.state.y = 43.0, 20.0
    dd.datum, dd.state = None, "patrol"
    _tick(g, 10 * 60)
    assert th.subs.holds and dd.roe == "signal" and b.hide_until > w.time
    _tick(g, 50 * 60)
    assert w.mission.get("charges_exploded", 0) > 0 and not w.mission.get("real_charges")
    assert not b.vessel.sunk and bs.depth > 100 and not b.vessel.snorting
    for _ in range(HOLD_S // 60):                         # släpper efter sin tid (kan hitta den igen senare)
        if not th.subs.holds:
            break
        _tick(g, 60)
    assert not th.subs.holds and dd.roe == "lethal"
    assert any("HÅLLS NERE AV JAGARE" in m.text for m in th.pending(w, g.boat))


def test_both_submarines_are_in_the_area_most_of_the_time():
    """Ur kalendern (frön 0–7, 48 h): B-36 och jaktubåten är i området större delen av tiden, med uppehåll."""
    for name in ("B-36", "jaktubåten"):
        inside = 0
        for seed in range(8):
            cal = KARIBIEN.calendar(random.Random(seed), 48 * 3600)
            visits = [e for e in cal.events if e.kind == "ubåt" and e.where == name]
            inside += sum(min(e.t + e.stay_s, 48 * 3600) - max(e.t, 0) for e in visits)
        assert 0.6 < inside / (8 * 48 * 3600) < 0.95, name


def _held(g: Game):
    """B-36 snorklar 3 nm från en patrulljagare, båten långt bort: tick tills jagaren håller den nere."""
    w, th = g.world, g.scenario.theatre
    _tick(g, 20)
    b = next((ai for ai in _subs(g) if isinstance(ai, FoxtrotAI)), None)
    if b is None:
        sp = next(p for p in KARIBIEN.subs if p.kind == "foxtrot")

        class Ev:
            t, seed, stay_s = w.time, 0.5, 20 * 3600
        b = th.subs.enter(w, Ev, sp)
    bs = b.vessel.state
    bs.x, bs.y, b.vessel.snorting, bs.depth = 40.0, 20.0, True, 10.0
    b.snort_until, b.until = w.time + 3600, w.time + 20 * 3600
    g.boat.state.x, g.boat.state.y = 10.0, 50.0
    dd = next(ai for g_ in th.patrols for ai in g_.ais)
    dd.vessel.state.x, dd.vessel.state.y = 43.0, 20.0
    dd.datum, dd.state = None, "patrol"
    for _ in range(10 * 60):
        if th.subs.holds:
            break
        _tick(g, 1)
    assert th.subs.holds and th.subs.holds[0].dd is dd
    return b, dd


def test_a_destroyer_holding_b36_has_not_got_us_however_near_b36_we_are():
    """Granskningen av 3.12: datumet på B-36 (σ 1 nm, 3σ = 3 nm) räknades som att jagaren hade oss när båten var
    nära B-36. Då släpptes nedhållningen med skarpa regler på B-36:s plats och beredskapen steg ("sedd")."""
    g = _game(3)
    w, th = g.world, g.scenario.theatre
    b, dd = _held(g)
    bs = b.vessel.state
    g.boat.state.x, g.boat.state.y = bs.x + 0.5, bs.y           # mitt på jagarens datum
    assert dd.datum == dd.held_datum and not w._hunting_us(dd, boat=g.boat)
    level = th.readiness.at(w.time)
    th.subs._holds(w, [], None)
    th._seen(w)
    assert th.subs.holds and dd.roe == "signal" and dd.state == "prosecute"
    assert th.readiness.at(w.time) == level and not any(why == "sedd" for _, why, _ in th.readiness.log)
    # jagaren får själv kontakt med båten: släpper B-36 och jagar oss
    dd._set_datum(w, g.boat.state.x, g.boat.state.y, 100.0, 0.1, fix=True)
    th.subs._holds(w, [], None)
    assert not th.subs.holds and dd.roe == "lethal" and dd.held_datum is None
    assert w._hunting_us(dd, boat=g.boat) and distance(dd.datum.x, dd.datum.y, bs.x, bs.y) > 0.3


def test_the_staff_hears_of_a_hold_only_when_it_has_lasted():
    """Granskningen av 3.12: HeldNews och b36_held kom genast, också för en nedhållning som släpptes efter 10 s."""
    g = _game(3)
    w, th = g.world, g.scenario.theatre
    b, dd = _held(g)
    th.subs._holds(w, [], None)
    assert not th.subs.news and not w.mission.get("b36_held")
    th.subs.holds[0].until = w.time                             # släpps genast
    th.subs._holds(w, [], None)
    assert not th.subs.holds and not th.subs.news and not w.mission.get("b36_held")
    g2 = _game(3)
    _held(g2)
    _tick(g2, HELD_NEWS_S - 30)
    assert not g2.world.mission.get("b36_held")
    _tick(g2, 60)
    assert g2.scenario.theatre.subs.holds and g2.world.mission.get("b36_held") == 1


def test_the_world_theatre_is_at_war_as_the_scenario_says(monkeypatch):
    """Granskningen av 3.12: skådeplatsens `at_war` (jaktubåtens fria vapen) sattes aldrig ur scenariot."""
    from sim.scenario import varld
    sc = build_scenario("karibien", random.Random(1))
    assert sc.theatre.at_war is sc.at_war is True
    monkeypatch.setattr(varld, "AT_WAR", False)
    sc = build_scenario("karibien", random.Random(1))
    assert sc.theatre.at_war is sc.at_war is False


@pytest.mark.slow
@pytest.mark.parametrize("seeds", ((1, 2, 3), (4, 5, 6)), ids=("1-3", "4-6"))   # i två delar: 4 min i ett (tests/tider.py)
def test_b36_is_held_down_now_and_then(seeds):
    """Över sex frön (passiv båt, 6 h): B-36 hålls nere av en jagare i några av spelen (minst två, en i var del)."""
    held = 0
    for seed in seeds:
        g = _game(seed)
        _tick(g, 6 * 3600)
        held += g.world.mission.get("b36_held", 0)
    assert held >= 1


@pytest.mark.slow
def test_a_world_saved_while_b36_is_held_down_goes_on_the_same():
    from tests.test_state import same_forward
    same_forward("karibien", 7, 13000, 2400, when=lambda g: bool(g.scenario.theatre.subs.holds))
