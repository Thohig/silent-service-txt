"""Råden ända fram till skottet (AN1, `stations/attack_hold.py`): skjut först, vik undan sedan, men båten går före."""
import math
import random
import sys
from pathlib import Path

import pytest

from sim import phrases
from sim.advice import Level
from sim.events import ChargeHeard, HuntSigns, ReportDelivered
from sim.game import Game
from sim.knowledge import ContactTrack, Waypoint
from sim.orders import Order, split_orders
from sim.reports import Quality
from sim.scenario import build_scenario
from sim.stations.attack_hold import HOLD_MAX_S, PINGS, Shot
from sim.stations.officer import OfficerStation
from sim.stations.radio import RadioStation
from sim.stations.starpom import FirstOfficer
from sim.stations.torpedo_room import MAX_LAUNCH_DEPTH, MAX_LAUNCH_SPEED, TorpedoRoom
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


# --- granskarens fynd (2026-12-26) ---------------------------------------------------------------------
def _again(g):
    """Målet och jakten fortfarande där: plottet uppdaterar, och de pingar än."""
    _track(g, "S-1", TRANSPORT, -2.0, 3.0)
    g.bus.publish(HuntSigns(g.now, "ping"))


@pytest.mark.parametrize("sign", ["ping", "eko", "ytfartyg", "stilla"])
def test_an_escort_on_top_of_us_ends_the_hold_also_without_a_solution_on_a_destroyer(monkeypatch, sign):
    """Norska 325 och 309: plottet började om lösningen när jagaren girade in, och vakthavande sade "skjut först" ned till 0,25 sjömil."""
    from types import SimpleNamespace
    g = _game(monkeypatch)
    _track(g, "S-1", TRANSPORT, -2.0, 3.0)
    _hunted(g)
    off = g.station(OfficerStation)
    assert off.attack_first() is not None
    if sign == "ping":
        off._sonar()._note_ping(166.0)
    elif sign == "eko":
        tr = g.knowledge.tracks["S-9"] = ContactTrack("S-9", g.now, "okänd kontakt", Quality.DALIG, held=True)
        tr.observations.append(SimpleNamespace(t=g.now, range_nm=0.7))
    else:
        _track(g, "S-2", "ytfartyg" if sign == "ytfartyg" else DESTROYER, 0.0, 0.5, course=180.0, speed=0.0 if sign == "stilla" else 20.0)
    assert off.attack_first() is None and [t for t, _ in _watch(g)] == ["off.suggest.shake"]


@pytest.mark.parametrize("what", ["ytfartyg", "okänd kontakt"])
def test_an_unclassified_ship_is_never_the_target(monkeypatch, what):
    g = _game(monkeypatch)
    _track(g, "S-7", what, 1.0, 1.5)
    assert g.station(OfficerStation).shot_near() is None


@pytest.mark.parametrize("danger", ["luckor", "torped", "laddningar längre bort"])
def test_the_hold_does_not_come_back_minutes_after_a_danger(monkeypatch, danger):
    g = _game(monkeypatch)
    off, k = g.station(OfficerStation), g.knowledge
    _again(g)
    if danger == "luckor":
        k.doors_t = g.now
    elif danger == "torped":
        k.torpedo_t = g.now
    else:
        g.bus.publish(ChargeHeard(g.now, True, Quality.GOD, False, "sonar", 90.0))
    for back in (False, False, False, True):
        assert (off.attack_first() is not None) is back
        g.world.time += 101
        _again(g)
        off._sonar()._call_evade("ping")            # en ny ping skriver över skälet


def test_the_advice_to_evade_is_not_turned_within_two_minutes_and_a_no_to_the_hold_means_evade(monkeypatch):
    from sim.stations.attack_hold import SHAKEN_S
    g = _game(monkeypatch)
    _hunted(g)
    off = g.station(OfficerStation)
    assert [t for t, _ in _watch(g)] == ["off.suggest.shake"]
    _again(g)                                       # plottet fick ett bättre mål
    assert not {t for t, _ in _watch(g)} & set(MINE)
    g.world.time += SHAKEN_S + 1
    _again(g)
    assert off.attack_first() is not None
    g.suggestion, g.suggestion_advice = ("djup 90", "", g.now), {"mark": "off.suggest.attack_hold:S-1", "level": 2}
    g.command("nej")
    assert off.attack_first() is None and not {t for t, _ in _watch(g)} & set(MINE)


def test_the_queued_hold_is_dropped_when_the_boat_evades(monkeypatch):
    g = _game(monkeypatch, depth=110.0)
    _again(g)
    off = g.station(OfficerStation)
    off._evasion_watch()
    assert any(r.type == "off.suggest.attack_hold" for r in g.queue.queued())
    g.bus.publish(ChargeHeard(g.now, True, Quality.GOD, True, "sonar", 90.0))
    off._sonar()._call_evade("charges")
    off._evasion_watch()
    types = {r.type for r in g.queue.queued()}
    assert "off.suggest.shake" in types and not types & set(MINE)


def test_while_the_shot_is_held_nobody_asks_for_a_depth_we_cannot_fire_from_nor_lets_us_up_to_the_masts(monkeypatch):
    g = _game(monkeypatch)
    off = g.station(OfficerStation)
    assert not off.vetoes("djup 120")
    _again(g)
    _watch(g)
    assert off.vetoes("djup 120") and not off.vetoes("djup 90") and not off.vetoes("fart 4")
    st = g.boat.state
    st.ordered_depth = 17.0                         # på väg upp på radions råd när eskorten pingar
    (type, data), = _watch(g)
    assert type == "off.suggest.attack_hold" and data["depth"] > 30


@pytest.mark.parametrize("what", ["torped", "luckor"])
def test_the_advice_away_from_a_torpedo_gets_through_the_second_after_we_held(monkeypatch, what):
    """Sonar går före vakthavande i samma sekund, och rådet undan ges bara en gång: vetot mot djup får aldrig ta det."""
    from sim.sonar import IncomingTorpedo
    g = _game(monkeypatch)
    off = g.station(OfficerStation)
    _again(g)
    off._evasion_watch()
    assert off.vetoes("djup 180")
    g.world.time += 1
    sonar = off._sonar()
    if what == "torped":
        sonar._on_incoming(IncomingTorpedo(1, "new", 90.0, 12.0, 120.0))
    else:
        sonar._on_doors(90.0)
    given = [r for r in g.queue.queued() if r.type.startswith("sonar.suggest") and r.data.get("order")]
    assert given and any("djup" in r.data["order"] for r in given)


def test_the_words_name_the_turbine_the_order_starts(monkeypatch):
    from sim.en.fras_befal import _attack_hold
    d = {"designation": "S-1", "range": 4.0, "within": 4, "sol": int(Quality.GOD), "hunted": True, "speed": 8, "course": 63, "turbine": True}
    assert "turbin" in phrases.PHRASES["off.suggest.attack_hold"](d) and "turbine" in _attack_hold(d)


def test_a_practice_torpedo_is_no_reason_to_run(monkeypatch):
    """Övningsduellen: "Torpederna är ute, djup 220" en minut efter övningsskottet, när radion ville upp och rapportera (slutgranskningen)."""
    from types import SimpleNamespace

    from sim.stations.torpedo_room.drill import DRILL
    for kind, away in ((DRILL, False), ("53-61", True)):
        g = _game(monkeypatch)
        off = g.station(OfficerStation)
        monkeypatch.setattr(off, "_torpedo_room", lambda: SimpleNamespace(in_water=[SimpleNamespace(launch_t=g.now, type=kind)], tubes=[]))
        off._attack_hold_watch()
        g.world.time += 90
        assert off.fired_lately() is away


def _play(g, seconds, answers=(), quality=Quality.GOD, before=None):
    """Riktiga tick med målet S-1 färskt i plottet och en ping var 15:e sekund. answers: {sekund: order}. Svarar det som levererats."""
    heard = []
    g.bus.subscribe(ReportDelivered, lambda e: heard.append((i, e.report.type)))
    for i in range(seconds):
        _track(g, "S-1", TRANSPORT, -2.0, 3.0, quality=quality)
        if i % 15 == 0:
            g.bus.publish(HuntSigns(g.now, "ping"))
            if quality < Quality.GOD:
                g.knowledge.pinged_t = g.now
        if before is not None:
            before(i)
        if i in dict(answers):
            g.command(dict(answers)[i])
        g.tick()
    return heard


def test_a_no_to_the_delivered_advice_to_hold_means_evade(monkeypatch):
    """Märket bär kontakten ("off.suggest.attack_hold:S-1"): nejet gjorde ingenting (sista granskningen av utläggning 15)."""
    g = _game(monkeypatch, depth=110.0)
    g.boat.state.ordered_depth = 110.0
    off = g.station(OfficerStation)
    for _ in range(40):                             # svaret kommer medan rådet står (torpedrummets skenmål kommer strax efter)
        if "off.suggest.attack_hold" in [t for _, t in _play(g, 1)]:
            break
    assert g.active_suggestion() is not None and g.suggestion_advice["mark"] == "off.suggest.attack_hold:S-1"
    g.command("nej")
    assert off.attack_first() is None
    assert not {t for _, t in _play(g, 300)} & set(MINE)


def test_a_no_when_we_only_said_that_we_stay_means_evade_too(monkeypatch):
    g = _game(monkeypatch)
    off = g.station(OfficerStation)
    for _ in range(20):
        if "off.attack.hold" in [t for _, t in _play(g, 1)]:
            break
    assert g.active_suggestion() is None
    g.command("nej")
    assert off.attack_first() is None


def test_a_no_before_we_have_said_anything_does_not_break_the_hold(monkeypatch):
    """Jakten börjar och rådet som stod dras tillbaka: kaptenens nej till det kom medan "vi ligger kvar" ännu låg i kön."""
    g = _game(monkeypatch)
    off = g.station(OfficerStation)
    _track(g, "S-1", TRANSPORT, -2.0, 3.0)
    _hunted(g)
    off._attack_hold_watch()
    assert any(r.type == "off.attack.hold" for r in g.queue.queued())
    g.command("nej")
    assert off.attack_first() is not None


def test_a_no_to_other_advice_after_the_hold_is_no_to_that(monkeypatch):
    g = _game(monkeypatch)
    off = g.station(OfficerStation)
    _play(g, 20)
    off.suggest("prov", "off.suggest.down", {"reason": "Flygradar.", "why": "air", "depth": 60}, order="djup 60", cooldown=0, level=Level.SAVE, alarm=True)
    _play(g, 10)
    g.suggestion = g.suggestion_advice = None       # rådet drogs tillbaka
    g.command("nej")
    assert off.attack_first() is not None


def test_a_no_to_the_ping_is_remembered_for_the_hunt(monkeypatch):
    for answer, more in (("nej", False), (None, True)):
        g = _game(monkeypatch)
        off = g.station(OfficerStation)
        _track(g, "S-1", TRANSPORT, -2.0, 3.0, quality=Quality.OSAKER)
        for _ in range(12):
            _play(g, 10, quality=Quality.OSAKER)
            if g.active_suggestion() is not None and g.active_suggestion()[0] == "aktiv sonar":
                break
        assert g.suggestion_advice["mark"] == "off.suggest.attack_ping:S-1"
        if answer:
            g.command(answer)
        again = [t for _, t in _play(g, 160, quality=Quality.OSAKER)]
        assert ("off.suggest.attack_ping" in again) is more
        assert off.attack_first() is not None


def test_the_echo_of_a_ship_sonar_lost_counts_against_the_staffs_place(monkeypatch):
    """Ekot gav 7,7 sjömil, och vakthavande höll ändå kvar båten på stabens "inom 6" och bad om två pingar till (Karibien frö 1131)."""
    from types import SimpleNamespace
    g = _game(monkeypatch)
    k, off = g.knowledge, g.station(OfficerStation)
    x, y = g.own_position_estimate()
    k.waypoints["konvoj 1"] = Waypoint("konvoj 1", x, y + 1.0, 4.0, g.now, motion=(180.0, 10.0))
    k.task_place = "konvoj 1"
    _hunted(g)
    assert off.shot_near() is not None
    tr = _track(g, "S-1", TRANSPORT, 0.0, 7.7)
    tr.held, tr.solution = False, None
    for miles, near in ((7.7, False), (3.0, True)):
        tr.observations = [SimpleNamespace(range_nm=miles, t=g.now, bearing=0.0, kind="ping")]
        assert (off.shot_near() is not None) is near


def test_damaged_tubes_with_nothing_aft_hold_nothing(monkeypatch):
    g = _game(monkeypatch)
    off, room = g.station(OfficerStation), g.station(TorpedoRoom)
    _track(g, "S-1", TRANSPORT, -2.0, 3.0)
    g.boat.sys.health["tubes"] = 0.2
    assert off.shot_near() is not None              # tub 5–8 går att använda
    for t in room.tubes:
        if t.n > 4:
            t.load = None
    assert off.shot_near() is None
