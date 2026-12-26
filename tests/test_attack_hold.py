"""Råden ända fram till skottet (AN1, `stations/attack_hold.py`): skjut först, vik undan sedan, men båten går före."""
import math
import random
import sys
from pathlib import Path

import pytest

from sim import phrases
from sim.events import ChargeHeard, HuntSigns
from sim.game import Game
from sim.knowledge import ContactTrack, Waypoint
from sim.orders import Order, split_orders
from sim.reports import Quality
from sim.scenario import build_scenario
from sim.stations.attack_hold import HOLD_MAX_S, PINGS, Shot
from sim.stations.officer import OfficerStation
from sim.stations.radio import RadioStation
from sim.stations.starpom import FirstOfficer
from sim.stations.torpedo_room import MAX_LAUNCH_DEPTH, MAX_LAUNCH_SPEED
from sim.tma import Solution

TRANSPORT, DESTROYER = "stort fartyg, trolig trupptransport", "jagare, ångturbiner"
MINE = ("off.suggest.attack_hold", "off.attack.hold", "off.suggest.attack_ping")


def _game(monkeypatch, depth=80.0, speed=4.0, tasks=("anfall",), world=True):
    monkeypatch.setattr(OfficerStation, "in_world", property(lambda self: world))
    g = Game(build_scenario("krig", random.Random(3)), seed=3)
    g.world.ais.clear()
    g.world.contacts.clear()
    g.scenario.theatre = g.station(RadioStation).theatre = None
    st = g.boat.state
    st.depth = st.ordered_depth = depth
    st.speed = st.ordered_speed = speed
    st.course = st.ordered_course = 0.0
    for _ in range(5):
        g.tick()
    k = g.knowledge
    k.order_tasks, k.order_tasks_t, k.task_place = frozenset(tasks), g.now, None
    return g


def _track(g, name, what, dx, dy, course=90.0, speed=10.0, quality=Quality.GOD):
    x, y = g.own_position_estimate()
    a, r = math.radians(course), math.hypot(dx, dy)
    sol = Solution(g.now, g.now, (x + dx, y + dy, speed * math.sin(a), speed * math.cos(a)), x + dx, y + dy, course, speed, r,
                   math.degrees(math.atan2(dx, dy)) % 360, 0.1 * r, 5, 1, quality, 40, 1200, True, 0.5)
    g.knowledge.tracks[name] = tr = ContactTrack(name, g.now, what, Quality.GOD, solution=sol, held=True)
    g.invalidate_views()
    return tr


def _watch(g):
    """Vad vakthavande säger när jaktens råd ses över."""
    off, out = g.station(OfficerStation), []
    say = off.say
    off.say = lambda type, data=None, **kw: out.append((type, data or {}))
    try:
        off._evasion_watch()
    finally:
        off.say = say
    return out


def _hunted(g):
    g.bus.publish(HuntSigns(g.now, "ping"))
    assert g.knowledge.hunted(g.now)


def test_the_shot_is_near_and_the_escort_pings_we_stay_where_we_can_fire(monkeypatch):
    g = _game(monkeypatch)
    _track(g, "S-1", TRANSPORT, -2.0, 3.0)
    _track(g, "S-2", DESTROYER, 0.0, 2.0)
    _hunted(g)
    (type, data), = _watch(g)
    assert type == "off.attack.hold" and "Skjut först, vik undan sedan" in phrases.PHRASES[type](data) and "S-1" in phrases.PHRASES[type](data)
    assert not any(t == "off.suggest.shake" for t, _ in _watch(g))


def test_without_the_attack_the_advice_is_to_evade_as_before(monkeypatch):
    for change in ("inget anfall", "scenario", "inga torpeder", "starpom", "långt bort"):
        g = _game(monkeypatch, tasks=() if change == "inget anfall" else ("anfall",), world=change != "scenario")
        far = 4.0 if change == "långt bort" else 1.0
        _track(g, "S-1", TRANSPORT, -2.0 * far, 3.0 * far)
        if change == "inga torpeder":
            for t in g.station(OfficerStation)._torpedo_room().tubes:
                t.load = None
        if change == "starpom":
            g.station(FirstOfficer).in_command = True
        _hunted(g)
        assert [t for t, _ in _watch(g)] == ["off.suggest.shake"], change


@pytest.mark.parametrize("war", [True, False])
def test_the_captains_own_target_counts_as_the_order_does_but_only_in_war(monkeypatch, war):
    g = _game(monkeypatch, tasks=())
    monkeypatch.setattr(type(g.knowledge), "at_war", lambda self: (war, g.now, "order"))
    _track(g, "S-1", TRANSPORT, -2.0, 3.0)
    nav = g.station(OfficerStation)._nav()
    monkeypatch.setattr(type(nav), "attack_pending", lambda self: True)
    nav._attack_own = True
    _hunted(g)
    assert [t for t, _ in _watch(g)] == ["off.attack.hold" if war else "off.suggest.shake"]


@pytest.mark.parametrize("danger", ["laddningar", "jagaren nära", "luckor", "läcka", "för länge"])
def test_the_boat_comes_first(monkeypatch, danger):
    g = _game(monkeypatch)
    _track(g, "S-1", TRANSPORT, -2.0, 3.0)
    _hunted(g)
    assert g.station(OfficerStation).attack_first() is not None
    if danger == "laddningar":
        g.bus.publish(ChargeHeard(g.now, True, Quality.GOD, True, "sonar", 90.0))
    elif danger == "jagaren nära":
        _track(g, "S-2", DESTROYER, 0.0, 0.6, course=180.0, speed=18.0)
    elif danger == "luckor":
        g.knowledge.doors_t = g.now
    elif danger == "läcka":
        monkeypatch.setattr(type(g.boat.sys), "flooding", property(lambda self: 0.2))
    else:
        g.knowledge.hunts[-1].t0 = g.now - HOLD_MAX_S - 1
    assert g.station(OfficerStation).attack_first() is None
    said = [t for t, _ in _watch(g)]
    assert not set(said) & set(MINE)
    if danger in ("laddningar", "jagaren nära", "för länge"):
        assert said == ["off.suggest.shake"]


def test_a_destroyer_that_passes_is_no_attack_run(monkeypatch):
    g = _game(monkeypatch)
    _track(g, "S-1", TRANSPORT, -2.0, 3.0)
    _track(g, "S-2", DESTROYER, 0.0, 0.6, course=0.0, speed=18.0)
    assert g.station(OfficerStation).attack_first() is not None


def test_the_shot_needs_a_depth_and_a_speed_and_the_advice_can_be_ordered(monkeypatch):
    g = _game(monkeypatch, depth=115.0, speed=14.0)
    _track(g, "S-1", TRANSPORT, -2.0, 3.0)
    _hunted(g)
    (type, data), = _watch(g)
    assert type == "off.suggest.attack_hold"
    assert data["depth"] <= MAX_LAUNCH_DEPTH and data["speed"] <= MAX_LAUNCH_SPEED
    for part in split_orders(data["order"]):
        assert g.registry.parse(part) is not None
    for text in (phrases.PHRASES[type](data), phrases.RU_PHRASES[type](data)):
        assert str(data["depth"]) in text or "девяносто" in text


@pytest.mark.parametrize("seed", range(6))
def test_no_advice_ever_fires_a_weapon(monkeypatch, seed):
    """Princip 5, och att varje ord blir en order: slumpade lägen."""
    rng = random.Random(seed)
    g = _game(monkeypatch)
    off = g.station(OfficerStation)
    for _ in range(60):
        st = g.boat.state
        st.ordered_depth, st.ordered_speed = rng.uniform(20, 300), rng.uniform(0, 20)
        st.ordered_course = rng.uniform(0, 359)
        dx, dy = rng.uniform(-6, 6), rng.uniform(-6, 6)
        shot = Shot("S-1", (dx * dx + dy * dy) ** 0.5, dx, dy, (rng.uniform(0, 360), rng.uniform(4, 16)), rng.choice([None, Quality.OSAKER, Quality.GOD]), 2.0)
        parts, data = off._shot_needs(shot, rng.random() < 0.5)
        for part in parts:
            order = g.registry.parse(part)
            assert isinstance(order, Order) and not order.WEAPON
        if parts:
            assert phrases.PHRASES["off.suggest.attack_hold"](data) and phrases.RU_PHRASES["off.suggest.attack_hold"](data)


def test_the_ping_is_asked_for_only_when_they_have_us_and_only_a_few_times(monkeypatch):
    g = _game(monkeypatch)
    _track(g, "S-1", TRANSPORT, -2.0, 3.0, quality=Quality.OSAKER)
    _hunted(g)
    g.knowledge.pinged_t = g.now
    n = 0
    for _ in range(12):
        for t, d in _watch(g):
            if t == "off.suggest.attack_ping":
                n += 1
                assert d["order"] == "aktiv sonar"
        g.world.time += 70
        _track(g, "S-1", TRANSPORT, -2.0, 3.0, quality=Quality.OSAKER)
        g.knowledge.hunt_t = g.knowledge.pinged_t = g.now
    assert 1 <= n <= PINGS
    g = _game(monkeypatch)
    _track(g, "S-1", TRANSPORT, -2.0, 3.0, quality=Quality.OSAKER)
    assert not any(t == "off.suggest.attack_ping" for t, _ in _watch(g))        # ingen har oss: inte ett ljud


def test_after_the_shot_the_advice_is_to_leave(monkeypatch):
    g = _game(monkeypatch)
    off = g.station(OfficerStation)
    _track(g, "S-1", TRANSPORT, -2.0, 3.0)
    off._fired_t = g.now
    assert off.attack_first() is None
    g.world.time += 90
    said = _watch(g)
    assert [t for t, _ in said] == ["off.suggest.shake"] and said[0][1]["fired"]
    assert "Torpederna är ute" in phrases.PHRASES["off.suggest.shake"](said[0][1])
    assert not _watch(g)                                    # en gång per skott


def test_the_staffs_convoy_is_enough_when_we_hear_ships_there(monkeypatch):
    g = _game(monkeypatch)
    k = g.knowledge
    x, y = g.own_position_estimate()
    k.waypoints["konvoj 1"] = Waypoint("konvoj 1", x, y + 5.0, 2.0, g.now, motion=(180.0, 10.0))
    k.task_place = "konvoj 1"
    off = g.station(OfficerStation)
    assert off.shot_near() is None                          # inget vi hör, och ingen har oss
    tr = _track(g, "S-3", "ytfartyg", 0.5, 5.0)
    tr.solution = None
    monkeypatch.setattr(ContactTrack, "last_bearing", property(lambda self: 5.0))
    shot = off.shot_near()
    assert shot.designation == "S-3" and shot.quality is None
    _hunted(g)
    (type, data), = _watch(g)
    text = phrases.PHRASES[type](data)
    assert type == "off.attack.hold" and "enligt staben" in text and "inom 8 sjömil" in text       # 5 och osäkerheten


def test_an_older_save_has_the_fields(monkeypatch):
    g = _game(monkeypatch)
    off = g.station(OfficerStation)
    for name in ("_fired_t", "_shot_t", "_fired_told", "_hold_said", "_hold_pings"):
        off.__dict__.pop(name, None)
        assert isinstance(getattr(off, name), int)
    _watch(g)


@pytest.mark.slow
def test_a_captain_who_follows_the_advice_gets_his_shots():
    """Hela anfall i krig (`kalibrering/anfallsrad.py`): förut blev det skott i 12 av 60 på frön 101–130, nu i 22."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kalibrering"))
    from anfallsrad import run
    rows = [run((hav, seed, 1.6, False)) for hav, seed in (("norska", 105), ("karibien", 106), ("norska", 114), ("karibien", 120), ("norska", 127))]
    assert sum(r["shot_t"] is not None for r in rows) >= 3
    assert any(o[1] in MINE for r in rows for o in r["orders"])
