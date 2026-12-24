"""Ett spelat pass mellan haven (V4, `sim/passteatern.py`, `sim/scenario/passen.py`)."""
import math
import random
import re
import statistics
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kalibrering"))

from passet import WAYS, pass_game  # noqa: E402

from sim.advice import Level  # noqa: E402
from sim.area import AREAS  # noqa: E402
from sim.enemy import DestroyerAI  # noqa: E402
from sim.events import ChargeHeard, HuntSigns, ReportDelivered  # noqa: E402
from sim.harbor import PatrolBoatAI  # noqa: E402
from sim.overfart import AREA_WORDS, LEGS, ONWARD, PASS_AREAS, PASS_LEGS, leg, next_step  # noqa: E402
from sim.passteatern import ECHO_ERR_NM, FAST_KN, KEEP_TRACK_S, LINES, REACT_S, Heard, PassTheatre  # noqa: E402
from sim.sea import Sea  # noqa: E402
from sim.stations.engineering import EngineeringStation  # noqa: E402
from sim.reports import Quality  # noqa: E402
from sim.stations.navigation import NavigationStation  # noqa: E402
from sim.stations.officer import OfficerStation  # noqa: E402
from sim.stations.passage import LOUD_KN, LOUD_S, PASS_RUN_KN, PassageStation  # noqa: E402
from sim.stations.sonar_room import SonarRoom  # noqa: E402

KEYS = [(k, w) for k in WAYS for w in WAYS[k]]


def heard(g):
    out = []
    g.bus.subscribe(ReportDelivered, lambda e: out.append(e.report))
    return out


def test_the_passes_are_steps_on_the_way_and_never_a_destination():
    assert not set(PASS_AREAS) & ({a for way in LEGS for a in way} | set(ONWARD) | set(ONWARD.values()) | set(AREA_WORDS.values()))
    assert next_step("nord3", "karibien") == "norska" and next_step("norska", "nord3") == "nord3"
    assert all(next_step("nord3", p) is None for p in PASS_AREAS)
    for (a, b), half in PASS_LEGS.items():
        if b in PASS_AREAS:             # in vid samma kant som hela resan går ut vid
            to = next(y for (x, y) in PASS_LEGS if x == b and y != a)
            whole = leg(a, to)
            assert (half.sides, half.edge) == (whole.sides, whole.edge) and half.days * 2 == whole.days


@pytest.mark.parametrize("key,way", KEYS)
def test_the_order_and_the_map_from_the_first_second(key, way):
    g = pass_game(key, 1, way)
    to = WAYS[key][way][1]
    said = heard(g)
    for _ in range(60):
        g.tick()
    assert g.knowledge.transfer == to and "överfart" in g.knowledge.order_tasks
    assert "hydrofonlinjen" in g.knowledge.waypoints
    assert "HYDROFONER" in g.secret_order and leg(key, to).edge.upper() in g.secret_order
    assert "passage.pass_in" in [r.type for r in said] and "passage.suggest.quiet" in [r.type for r in said]
    assert all(r.speech for r in said if r.type.startswith("passage."))
    assert not g.scenario.radio_windows and g.world.boat_patrol_end(g.boat.id) is None


@pytest.mark.parametrize("phase,ships", [("fred", 1), ("kris", 1), ("krig", 2)])
def test_never_more_than_two_ships_and_one_plane(phase, ships):
    g = pass_game("bjorno", 2, phase=phase)
    th = g.scenario.theatre
    assert isinstance(th, PassTheatre) and len(th.pickets) == ships
    assert all(ai.roe == ("lethal" if phase == "krig" else "signal") for p in th.pickets for ai in p.ais)
    for k in range(3 * 360):
        g.tick()
        if k % 60 == 0:
            th.alarm(g.world, g.boat.state.x, g.boat.state.y, 80.0, 0.5, "hydrofon", boat=g.boat)
            assert len([v for v in g.world.contacts if v.side == "enemy" and v.is_ship and v.kind != "sonobuoy"]) <= 2
            assert len([v for v in g.world.contacts if v.kind == "aircraft"]) <= 1
    a = th.assignment(g.boat)
    assert a.task is None and not a.done and not th.tasks and not th.hunters and not th.patrols


def test_being_heard_sends_the_ships_and_is_remembered():
    g = pass_game("bjorno", 3, phase="fred")
    th = g.scenario.theatre
    assert not th.detected(g.world, g.boat)
    o = g.boat.state
    o.x, o.y = 12.0, 8.0                    # på linjen, i hög fart
    g.command("turbin, fart 16")
    for _ in range(REACT_S + 120):
        g.tick()
    assert g.boat.id in th.heard and th.detected(g.world, g.boat)
    assert any(ai.datum is not None for p in th.pickets for ai in p.ais)
    assert g.world.mission["pass_heard"] == 1


def test_war_breaks_out_and_the_captain_is_told_without_the_mast():
    g = pass_game("bjorno", 4, phase="kris")
    th, said = g.scenario.theatre, heard(g)
    for _ in range(30):
        g.tick()
    th.world_state(g.world, {"rev": 2, "nummer": 1, "w": 0, "lage": "krig", "steg": [], "nyheter": [], "slut_w": 10**7,
                             "slut_nara": False, "namn": []}) if g.world.epoch.led else \
        g.world.epoch._begin(g.world, th, "krig", [])
    assert all(ai.roe == "lethal" for p in th.pickets for ai in p.ais) and len(th.pickets) == 2
    assert not any(r.type == "radio.message" for r in said)
    for _ in range(100):                    # kaptenen läser först sin order (`passage.ORDERS_S`)
        g.tick()
    assert g.boat.state.depth > 30
    told = next(r for r in said if r.type == "radio.message")
    assert told.data["via"] == "vlf" and "KRIG" in told.data["text"] and g.knowledge.at_war()[0]


def test_saved_in_the_middle_it_goes_on_the_same():
    g = pass_game("bjorno", 5, phase="krig")
    g.command("turbin, fart 14")
    for _ in range(1500):
        g.tick()
    back = Sea.from_state(g.sea.to_state()).games[0]
    a, b = heard(g), heard(back)
    for _ in range(1200):
        g.tick()
        back.tick()
    assert [r.text for r in a] == [r.text for r in b]
    assert (g.boat.state.x, g.boat.state.y) == (back.boat.state.x, back.boat.state.y)
    assert g.scenario.theatre.heard == back.scenario.theatre.heard


@pytest.mark.parametrize("key", list(LINES))
def test_the_water_is_deep_enough_where_the_boats_go(key):
    adef = AREAS[key]
    sb = adef.make_seabed(random.Random(1))[0]
    assert (key, "in") in KEYS
    for (a, b), half in PASS_LEGS.items():
        if b == key:
            assert all(sb.depth_at(e.x, e.y) > 100 for e in half.entries) and len(half.entries) == 4
    x0, y0, x1, y1 = LINES[key].line
    deep = [sb.depth_at(x0 + (x1 - x0) * i / 20, y0 + (y1 - y0) * i / 20) for i in range(21)]
    assert sum(d > 260 for d in deep) >= 7         # rännan: 200 meter med marginal


@pytest.mark.parametrize("west", [True, False])
def test_the_navigator_finds_the_gap_whichever_way_the_ship_goes(west):
    """Ett handelsfartyg som är över linjen när vi är där i 7 knop: farten föreslås. Är det där i vår fart: håll den."""
    from sim.knowledge import ContactTrack
    from sim.reports import Quality
    from sim.stations.passage import PassageStation
    from sim.tma import Solution
    g = pass_game("bjorno", 1)                  # på väg västerut
    for _ in range(60):
        g.tick()
    g.command("nej")
    g.command("kurs 270, fart 3")
    for _ in range(120):
        g.tick()
    said, st = heard(g), g.station(PassageStation)
    x, y = st._nav().position_estimate()
    left = x - g.knowledge.waypoints["hydrofonlinjen"].x

    def ship(name: str, kn: float) -> None:
        """Över linjen, mitt för oss, när vi går dit i `kn`."""
        t, v = left / kn, -10.0 if west else 10.0
        sx = x - left - v * t
        g.knowledge.tracks.clear()
        g.knowledge.tracks[name] = ContactTrack(name, g.now, "ytfartyg, enskruv, troligt handelsfartyg", solution=Solution(
            g.now, g.now, (sx, y, v, 0.0), sx, y, 270.0 if west else 90.0, 10.0, abs(sx - x), 270.0, 0.5, 5, 1, Quality.OSAKER, 40, 1200, True, 0.5))
    ship("S-7", 7.0)
    st._gap()
    for _ in range(45):                 # maskins "smygmotor" (att undkomma) kan stå före den första halvminuten
        g.tick()
    assert g.active_suggestion()[0] == "fart 7"
    x, y = st._nav().position_estimate()
    left = x - g.knowledge.waypoints["hydrofonlinjen"].x
    ship("S-8", 3.0)
    st._gap()
    for _ in range(90):
        g.tick()
    got = {r.type: r for r in said}
    assert "osäker" in got["passage.suggest.gap"].text and "S-7" in got["passage.suggest.gap"].text
    assert got["passage.gap"].data["contact"] == "S-8" and got["passage.gap"].speech


def test_the_gap_never_asks_for_more_than_the_boat_can_do_and_gives_the_speed_back():
    """På smygmotorn (högst 5 knop) föreslås aldrig 7, och förbi linjen i 3 knop föreslår navigatören 5 igen."""
    from sim.knowledge import ContactTrack
    from sim.reports import Quality
    from sim.stations.passage import PassageStation
    from sim.tma import Solution
    g = pass_game("bjorno", 1)
    for _ in range(60):
        g.tick()
    g.command("nej")
    g.command("smygmotor, kurs 270, fart 3")
    for _ in range(60):
        g.tick()
    said, st = heard(g), g.station(PassageStation)
    x, y = st._nav().position_estimate()
    mark = g.knowledge.waypoints["hydrofonlinjen"]
    left = x - mark.x
    sx = x - left - 10.0 * left / 7.0               # över linjen när vi är där i 7 knop
    g.knowledge.tracks.clear()
    g.knowledge.tracks["S-7"] = ContactTrack("S-7", g.now, "troligt handelsfartyg", solution=Solution(
        g.now, g.now, (sx, y, 10.0, 0.0), sx, y, 90.0, 10.0, abs(sx - x), 270.0, 0.5, 5, 1, Quality.OSAKER, 40, 1200, True, 0.5))
    st._gap()
    for _ in range(30):
        g.tick()
    assert not any(r.type == "passage.suggest.gap" and r.data["speed"] > 5 for r in said)
    g.knowledge.tracks.clear()
    mark.x = st._nav().position_estimate()[0] + 2.5
    st._gap()
    for _ in range(30):
        g.tick()
    on = next(r for r in said if r.type == "passage.suggest.on")
    assert g.active_suggestion()[0] == "fart 5" and on.speech


@pytest.mark.parametrize("key", ["bjorno", "giuk"])
def test_the_guards_break_off_after_three_patterns_also_after_a_rest(key):
    """Att bli hörd kostar en jakt, inte båten: fartygen har tre fällningar med skarpa, också när de vilat och börjar om."""
    from sim.campaign import PATTERNS, PICKET_REST_S
    from sim.passteatern import GUARD_PATTERNS, GUARD_REST_S
    g = pass_game(key, 2, "ut", "krig")
    w = g.world
    th = g.scenario.theatre
    ais = [ai for p in th.pickets for ai in p.ais]
    assert len(ais) == 2 and GUARD_PATTERNS < PATTERNS and all(ai.patterns == GUARD_PATTERNS for ai in ais)
    ais[0].gave_up_t, ais[0].patterns = w.time - PICKET_REST_S, 0
    th._broken_off(w)
    assert ais[0].patterns == 0                     # efter havens timme anfaller det inte samma båt igen
    ais[0].gave_up_t = w.time - GUARD_REST_S
    th._broken_off(w)
    assert ais[0].gave_up_t is None and ais[0].patterns == GUARD_PATTERNS


def test_the_guards_do_not_deafen_their_own_line():
    """Bara fartyg nära en hydrofon höjer dess brus i ett pass; sundet och Clyde har kvar sina 5 sjömil."""
    from sim.harbor import SHIP_NOISE_NM, HydrophoneLine
    assert HydrophoneLine([], random.Random(1)).noise_nm == SHIP_NOISE_NM == 5.0
    th = pass_game("bjorno", 1).scenario.theatre
    assert th.phones.noise_nm == LINES["bjorno"].noise_nm == 2.0


# ---------------------------------------------------------------------- besättningens råd i passet (granskningen 2026-12-23)
def _yes(key, way, seed, hours=9.0):
    """Ja-botens väg i fred: förslagen (tiden, typen, ordern), spelet."""
    from passet import Bot
    g, bot, out = pass_game(key, seed, way), Bot("ja"), []

    def on(e):
        bot.feed(g, e.report)
        if e.report.kind == "suggest":
            out.append((g.now, e.report.type, e.report.data.get("order"), {**e.report.data, "at_x": g.boat.state.x}))
    g.bus.subscribe(ReportDelivered, on)
    hunted = False
    while g.now < hours * 3600 and not g.over:
        g.tick()
        bot.step(g)
        hunted = hunted or g.knowledge.hunted(g.now)
    return g, out, hunted


@pytest.mark.slow
@pytest.mark.parametrize("key,way,seed", [("giuk", "ut", 3), ("giuk", "in", 5), ("bjorno", "ut", 3), ("bjorno", "in", 5)])
def test_the_advice_holds_together_all_the_way(key, way, seed):
    """Ingen fix i passet, och ett ben får gå klart innan kursen tillbaka föreslås; inget nytt ben på en stund."""
    g, said, hunted = _yes(key, way, seed)
    assert (g.world.boat_outcomes.get(g.boat.id) or {}).get("outcome") == "transferred"
    types = [t for _, t, _, _ in said]
    assert not [t for t in types if t.startswith("nav.suggest.fix") or t in ("nav.suggest.bfix", "nav.suggest.starfix")]
    legs = [t for t, typ, _, _ in said if typ == "plot.suggest"]
    back = [t for t, typ, _, d in said if typ == "passage.suggest.course" and d.get("back")]
    assert len(legs) <= 9 and all(b - a >= 34 * 60 for a, b in zip(legs, legs[1:]))
    assert not [(a, b) for a in legs for b in back if 0 <= b - a < 9 * 60]


@pytest.mark.slow
@pytest.mark.parametrize("way,seed", [("ut", 3), ("in", 3), ("ut", 12)])
def test_over_the_ridge_in_few_steps_and_down_again(way, seed):
    g, said, hunted = _yes("giuk", way, seed)
    up = [o for _, t, o, _ in said if t in ("passage.suggest.ridge", "nav.suggest.shoal")]
    assert 1 <= len(up) <= 2, up
    if not hunted:
        down = [o for _, t, o, _ in said if t == "passage.suggest.deep"]
        assert len(down) == 1 and int(down[0].split()[1]) >= 180


@pytest.mark.slow
@pytest.mark.parametrize("way,seed", [("ut", 1), ("ut", 9), ("in", 7), ("in", 8)])
def test_nobody_turns_the_boat_at_the_line(way, seed):
    """I de fröna låg ja-boten på ett ben snett över eller längs linjen när den hördes: vid linjen går vi rakt över."""
    g, said, hunted = _yes("bjorno", way, seed)
    turns = ("plot.suggest", "sonar.suggest.astern_lost", "sonar.suggest.clear_baffles")
    ahead = 1 if way == "in" else -1                 # linjen ligger på x = 12, besticket är säkert på någon tiondel
    at = [(t // 60, typ) for t, typ, _, d in said if typ in turns and -1.7 < (12.0 - d["at_x"]) * ahead < 2.7]
    assert hunted or not at, at
    assert not g.scenario.theatre.heard


def test_no_fix_is_suggested_in_a_pass_but_the_captain_may_order_one():
    from sim.stations.passage import FIXES, LEG_EVERY_S, PassageStation
    g = pass_game("bjorno", 1)
    p = g.station(PassageStation)
    assert all(p.vetoes(o) for o in FIXES) and not p.vetoes("djup 120") and p.leg_gap() == LEG_EVERY_S
    g.boat.sys.smoke = 0.9                      # röken måste ut
    assert not p.vetoes("periskopdjup")


# ---------------------------------------------------------------------- full fart (kaptenens beslut 2026-12-23)
def _tracked(speed, seed=1, phase="krig"):
    """Linjen hör en båt i `speed` knop på väg rakt mot ett bevakningsfartyg: bevakningsfartygens datum, båten."""
    g = pass_game("bjorno", seed, phase=phase)
    th, st = g.scenario.theatre, g.boat.state
    for k in range(30):
        g.world.time += 10
        st.x -= speed * 10 / 3600
        th.alarm(g.world, st.x, st.y, 100.0, 1.0, "hydrofon", boat=g.boat)
        th._pass_on(g.world)
    return g, th


def test_a_fast_boat_is_met_further_on_and_a_slow_one_is_sought_where_it_was():
    g, th = _tracked(28.0)
    ais = [ai for p in th.pickets for ai in p.ais]
    assert all(ai._fast() for ai in ais)
    for ai in ais:
        assert ai.datum.vx < -20 and abs(ai.datum.vy) < 12
        x, _ = ai._aim(g.world.time)
        assert x < ai.datum.predict(g.world.time)[0] - 0.1            # framför båten
    g, th = _tracked(8.0)
    for ai in (ai for p in th.pickets for ai in p.ais):
        assert not ai._fast() and not (ai.datum.vx or ai.datum.vy) and ai._aim(g.world.time) == (ai.datum.x, ai.datum.y)
    assert 8 < FAST_KN < 16


def test_the_boat_that_slows_down_is_no_longer_met():
    g, th = _tracked(28.0)
    st = g.boat.state
    for k in range(60):
        g.world.time += 10
        st.x -= 5 * 10 / 3600
        th.alarm(g.world, st.x, st.y, 200.0, 1.0, "hydrofon", boat=g.boat)
        th._pass_on(g.world)
    assert not th.heard[g.boat.id].fast
    assert not any(ai._fast() for p in th.pickets for ai in p.ais)


def test_starpom_says_what_speed_costs():
    g = pass_game("bjorno", 1)
    said = heard(g)
    for _ in range(60):
        g.tick()
    text = next(r.text for r in said if r.type == "passage.pass_in")
    assert "Går vi fort hörs vi på flera sjömil" in text and "lägga sig framför oss" in text


# ---------------------------------------------------------------------- granskningens sex fynd (PR 18)
def _guard(phase="krig", seed=1):
    g = pass_game("bjorno", seed, phase=phase)
    ai = g.scenario.theatre.pickets[0].ais[0]
    ai.fixes = []
    return g, ai


def _echo(g, ai, dt, kn, noise=0.0):
    """Ett eko `dt` sekunder senare på en båt som gått `kn` knop söderut."""
    g.world.time += dt
    x, y = (ai.fixes[-1][1:] if ai.fixes else (ai.vessel.state.x, ai.vessel.state.y - 1))
    ai._set_datum(g.world, x, y - kn * dt / 3600 - noise, 100.0, 0.1, fix=True)


@pytest.mark.parametrize("key", list(WAYS))
@pytest.mark.parametrize("before", ["smygmotor, fart 5, djup 200", "turbin, fart 28, djup 100", "turbin, fart 16, djup 60"])
def test_no_advice_in_a_pass_is_faster_than_the_rule_allows(key, before):
    """Fynd 1: maskin föreslog fart 13 under jakt, över gränsen. Nu högst 10, och den som går fortare får rådet att sakta."""
    g = pass_game(key, 1, phase="krig")
    g.command(before)
    for _ in range(240):
        g.tick()
    eng = g.station(EngineeringStation)
    speeds = [d["speed"] for depth in (None, 120, 200, 280) if (d := eng.sprint(depth=depth)) is not None]
    assert speeds and max(speeds) <= PASS_RUN_KN < LOUD_KN <= FAST_KN
    said = heard(g)
    for k in range(600):
        if k % 60 == 0:
            g.bus.publish(HuntSigns(g.now, "ping"))
        g.tick()
    orders = [r.data["order"] for r in said if r.kind == "suggest" and r.data.get("order")]
    assert any("turbin" in o for o in orders)
    assert all(int(m) < FAST_KN for o in orders for m in re.findall(r"fart (\d+)", o))


def test_a_directive_for_speed_is_quiet_in_a_pass():
    g = pass_game("bjorno", 1, phase="krig")
    for order in ("starpom har befälet", "direktiv snabb"):
        g.command(order)
    top = 0
    for _ in range(900):
        g.tick()
        top = max(top, g.boat.state.ordered_speed)
    assert 5 < top <= PASS_RUN_KN


def test_outside_the_passes_the_sprint_is_as_before():
    from sim.scenario import build_scenario
    from sim.game import Game
    g = Game(build_scenario("jagad", random.Random(1)), seed=1)
    assert g.station(EngineeringStation).sprint(depth=220)["speed"] == 13


def test_the_speed_holds_only_so_long_after_it_was_measured():
    """Fynd 2: varje ny kontakt utan fart förlängde den gamla farten, i nästan en timme."""
    g, ai = _guard()
    ai._set_datum(g.world, 12.0, 8.0, 100.0, 1.0)
    ai.track(g.world.time, 0.0, -26.0)
    t0, last = g.world.time, 0
    for _ in range(40):
        g.world.time += 125
        ai._set_datum(g.world, 12.0, 8.0, 100.0, 1.0)
        if ai._fast():
            last = g.world.time - t0
    assert 0 < last <= KEEP_TRACK_S and ai.measured_t is None


def test_two_echoes_close_together_are_no_speed():
    """Fynd 3: 5 knop sågs som 16 ur två ekon med 30 sekunder emellan."""
    g, ai = _guard()
    _echo(g, ai, 1, 0.0)
    _echo(g, ai, 30, 5.0, noise=ECHO_ERR_NM)
    assert math.hypot(ai.datum.vx, ai.datum.vy) > FAST_KN and not ai._fast()
    for _ in range(3):
        _echo(g, ai, 30, 5.0)
    assert not ai._fast()
    g, ai = _guard()
    _echo(g, ai, 1, 0.0)
    for _ in range(4):
        _echo(g, ai, 30, 28.0)
    assert ai._fast()                               # den som går fort följs, också på egna ekon
    for _ in range(8):
        _echo(g, ai, 30, 5.0)
    assert not ai._fast()                           # och tappas när den saktat


@pytest.mark.parametrize("phase", ["fred", "kris"])
def test_the_rule_is_only_for_war(phase):
    """Fynd 4."""
    g, th = _tracked(28.0, phase=phase)
    assert not th.heard[g.boat.id].fast
    ais = [ai for p in th.pickets for ai in p.ais]
    for ai in ais:
        ai.fixes = []
        for _ in range(6):
            _echo(g, ai, 30, 28.0)
        assert not ai._fast() and ai.CHARGES == type(ai).__mro__[2].CHARGES


def test_the_guards_learn_that_the_war_has_come():
    g = pass_game("bjorno", 1, phase="fred")
    th = g.scenario.theatre
    assert not any(ai.war for p in th.pickets for ai in p.ais)
    th.at_war = True
    for _ in range(20):
        g.tick()
    assert all(ai.war for p in th.pickets for ai in p.ais)


def _guess(kn, sigma, n, seeds=400):
    """Linjens skattade fart (0: inte snabb) för en båt i `kn` knop som hörts `n` gånger tio sekunder."""
    g = pass_game("bjorno", 1, phase="krig")
    th, out = g.scenario.theatre, []
    for s in range(seeds):
        th.rng = random.Random(s)
        h = Heard(0, 0, 12.0, 12.0, 100.0, sigma, track=[(k * 10, 12.0, 12.0 - kn * k * 10 / 3600) for k in range(n)])
        out.append(math.hypot(*th._velocity(h)))
    return out


def test_the_line_is_surer_near_and_after_a_while():
    """Fynd 5: felet var detsamma på alla avstånd, och gränsen prövades mot den sanna farten."""
    near, far, soon = (statistics.pstdev(v for v in _guess(28.0, s, n) if v) for s, n in ((1.0, 30), (2.5, 30), (1.0, 8)))
    assert near * 1.3 < far and near * 1.3 < soon
    assert all(_guess(28.0, 1.0, 30))
    some = _guess(14.0, 1.0, 30)                    # nära gränsen avgör deras skattning, inte sanningen
    assert 0 < sum(v > 0 for v in some) < len(some)


def test_the_boat_that_follows_the_advice_is_never_taken_for_fast():
    for sigma in (0.4, 1.0, 2.5):
        for n in (8, 15, 30):
            fast = sum(v > 0 for v in _guess(float(PASS_RUN_KN), sigma, n))
            assert fast <= 4, (sigma, n, fast)      # högst 1 %
    assert not any(_guess(5.0, 1.0, 30))


def test_starpom_says_once_that_it_was_the_speed():
    """Fynd 6: bara ur vår egen fart och jakttecknen, en gång, och i rapporten efter passet."""
    def play(order):
        g = pass_game("bjorno", 1, phase="fred")
        said = heard(g)
        g.command(order)
        for _ in range(300):
            g.tick()
        for _ in range(3):
            g.bus.publish(HuntSigns(g.now, "ping"))
            for _ in range(700):
                g.tick()
        return g, [r.text for r in said if r.type == "passage.speed_heard"]
    g, told = play("turbin, djup 100, fart 20")
    assert len(told) == 1 and "farten de hörde" in told[0] and "20 knop" in told[0]
    assert g.station(PassageStation).loud_told
    assert play("smygmotor, djup 200, fart 5")[1] == []
    from sim import phrases
    d = {"gate": "bjorno", "from": "nord3", "to": "norska", "heard": True, "boat": "B-59", "renamed": None, "bound": None,
         "waited": False}
    text = {loud: phrases.PHRASES["passage.passed"]({**d, "loud": loud}) for loud in (True, False)}
    assert "hörde farten" in text[True] and "hörde farten" not in text[False]


@pytest.mark.parametrize("after, faster", [(60, False), (LOUD_S + 60, True)])
def test_the_captain_who_has_slowed_is_not_told_to_go_faster_again(after, faster):
    """Starpom: "sakta, det var farten de hörde", och sekunder senare vakthavande: "turbin, fart 10", fast vi redan saktat till 5."""
    g = pass_game("giuk", 1, phase="krig")
    off, passage = g.station(OfficerStation), g.station(PassageStation)
    st = g.boat.state
    st.depth = st.ordered_depth = 100.0
    st.speed = st.ordered_speed = 5.0
    passage.loud = (g.now, 18)
    g.world.time += after
    g.bus.publish(HuntSigns(g.now, "ping"))
    said = heard(g)
    passage._speed_heard(True)
    order, data = off._shake_plan(None)
    assert ("fart" in order) is faster and "djup" in order
    g.bus.publish(ChargeHeard(g.now, True, Quality.GOD, True, "sonar", 90.0))
    assert "fart 10" in off._shake_plan(None)[0]            # laddningarna nära: då är det bort från platsen som gäller
    for _ in range(5):
        g.tick()
    told = [r.text for r in said if r.type == "passage.speed_heard"]
    assert faster and not told or "Håll farten nere" in told[0]


def test_a_speed_kept_after_starpom_has_said_it_still_counts():
    """Starpom säger det en gång, men farten räknas från när vi senast gick fort: den som saktar en halvtimme senare får inte "fart 10"."""
    g = pass_game("giuk", 1, phase="krig")
    off, passage = g.station(OfficerStation), g.station(PassageStation)
    st = g.boat.state
    st.depth = st.ordered_depth = 100.0
    st.speed = st.ordered_speed = 18.0
    passage.loud, passage.loud_told = (g.now, 18), True
    g.world.time += 2 * LOUD_S
    passage._speed_heard(True)
    st.speed = st.ordered_speed = 5.0
    g.bus.publish(HuntSigns(g.now, "ping"))
    assert passage.was_loud() and "fart" not in off._shake_plan(None)[0]


@pytest.mark.parametrize("slowed", [False, True])
def test_starpom_asks_the_captain_who_has_slowed_to_keep_it_down_in_every_language(slowed):
    import sim.en.fras_overfart as en
    from sim import phrases
    d = {"speed": 18, **({"slowed": True} if slowed else {})}
    sv, eng, ru = (t["passage.speed_heard"](d) for t in (phrases.PHRASES, en.PASSAGE, phrases.RU_PHRASES))
    assert ("Håll farten nere" in sv, "Keep the speed down" in eng, "Не прибавлять ход" in ru) == (slowed,) * 3
    assert ("Sakta, gå djupt" in sv, "Slow down" in eng, "Сбавить ход" in ru) == (not slowed,) * 3


def test_bombed_in_shallow_water_in_a_pass_we_never_leave_faster_than_the_line_allows(monkeypatch):
    g = pass_game("giuk", 1, phase="krig")
    eng = g.station(EngineeringStation)
    g.boat.state.ordered_speed = 3.0
    g.boat.sys.propulsion = "turbine"
    assert eng.slip_away(220.0)["speed"] == PASS_RUN_KN


def test_a_save_in_the_middle_of_the_chase():
    """Sparat mitt i jakten: samma datum, samma väg och samma rapporter framåt."""
    g, th = _tracked(28.0)
    for _ in range(30):
        g.tick()
    back = Sea.from_state(g.sea.to_state()).games[0]
    a, b = heard(g), heard(back)
    for _ in range(900):
        g.tick()
        back.tick()
    assert [(r.type, r.text) for r in a] == [(r.type, r.text) for r in b]
    for p, q in zip(th.pickets, back.scenario.theatre.pickets):
        for ai, bi in zip(p.ais, q.ais):
            assert (ai.measured_t, ai.datum, ai.free, ai.vessel.state.x) == (bi.measured_t, bi.datum, bi.free, bi.vessel.state.x)


def test_a_pass_saved_before_the_rule_goes_on():
    """Fartygen är då av de gamla klasserna, och linjens spår saknas: de jagar som förut."""
    g = pass_game("bjorno", 1, phase="krig")
    th = g.scenario.theatre
    for p in th.pickets:
        for ai in p.ais:
            ai.__class__ = PatrolBoatAI if isinstance(ai, PatrolBoatAI) else DestroyerAI
    g.command("turbin, djup 100, fart 28")
    th.heard[g.boat.id] = Heard(g.now - REACT_S, g.now, 12.0, 12.0, 100.0, 1.0)
    for _ in range(1200):
        g.tick()
    assert th.heard[g.boat.id].told_t is not None


def _slowed_hunt(ordered_depth=100.0, course=180.0, ping=0.0):
    """De har oss i passet, och vi har nyss gått 22 knop. Sonar hör pingen i bäringen `ping`."""
    g = pass_game("giuk", 1, phase="krig")
    st = g.boat.state
    st.depth = st.ordered_depth = ordered_depth
    st.course = st.ordered_course = course
    st.speed = st.ordered_speed = 22.0
    g.station(PassageStation).loud = (g.now, 22)
    g.station(SonarRoom)._pings["S-1"] = {"last": g.now, "bearing": ping, "rl": 150.0}
    g.bus.publish(HuntSigns(g.now, "ping"))
    return g, g.station(OfficerStation), st


@pytest.mark.parametrize("where", ["kön", "obesvarat"])
def test_an_advice_to_run_is_not_given_when_the_captain_slows_before_he_hears_it(where):
    """Giuk frö 1–6: rådet räknades ut när jakten började, kaptenen sade "fart 5", och 4–13 s senare kom "turbin, fart 10"."""
    g, off, st = _slowed_hunt()
    said, order = heard(g), "djup 220, turbin, fart 10"
    assert not off.vetoes(order)
    assert off.suggest("shake", "off.suggest.shake", {"depth": 220.0, "speed": 10}, order=order, cooldown=600, level=Level.ESCAPE)
    r = next(r for r in g.queue.queued() if r.type == "off.suggest.shake")
    if where == "obesvarat":
        g.queue.drop(lambda q: q is r)
        g._deliver(r)
        assert g.active_suggestion()[0] == order
    said.clear()
    g.command("fart 5")
    assert off.vetoes(order) and not off.vetoes("djup 220, skenmål") and not off.vetoes("fart 6")
    for _ in range(40):
        g.bus.publish(HuntSigns(g.now, "ping"))
        g.tick()
    orders = [r.data["order"] for r in said if r.type == "off.suggest.shake"]
    assert orders and not any("fart" in o for o in orders)
    assert any("djup" in o or "kurs" in o for o in orders)
    g.bus.publish(ChargeHeard(g.now, True, Quality.GOD, True, "sonar", 90.0))
    assert not off.vetoes(order)                            # laddningarna nära: bort från platsen


def test_deep_enough_and_slow_the_advice_is_a_course_away_from_the_pinger(monkeypatch):
    """Giuk frö 4: djupare gick inte och farten ströks, och de hade oss i tolv minuter utan ett råd."""
    import sim.en.fras_befal as en
    from sim import phrases
    g, off, st = _slowed_hunt(course=20.0)
    st.ordered_speed = 5.0
    eng, nav = g.station(EngineeringStation), g.station(NavigationStation)
    monkeypatch.setattr(eng, "sprint", lambda **_: {"speed": 9, "depth": 100.0, "depth_ok": True})
    monkeypatch.setattr(nav, "course_safe", lambda c: True)
    monkeypatch.setattr(nav, "chart_ahead", lambda c: (1000.0, 1.0))
    order, data = off._shake_plan(None)
    assert order == "kurs 180" and data["course"] == 180 and data["depth"] is None
    assert "kurs 180" in phrases.PHRASES["off.suggest.shake"](data) and "course 180" in en._shake(data)
    assert "курс" in phrases.RU_PHRASES["off.suggest.shake"](data)
    monkeypatch.setattr(nav, "chart_ahead", lambda c: (60.0 if c == 180 else 1000.0, 1.0))
    assert off._shake_plan(None)[0] == "kurs 210"           # för grunt rakt bort
    st.ordered_course = 200.0
    assert off._shake_plan(None) is None                    # redan på väg bort, djupt och sakta
    st.ordered_course = 20.0
    g.station(SonarRoom)._pings.clear()
    assert off._shake_plan(None) is None                    # ingen ping att gå bort från
