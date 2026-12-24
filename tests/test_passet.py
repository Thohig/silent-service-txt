"""Ett spelat pass mellan haven (V4, `sim/passteatern.py`, `sim/scenario/passen.py`)."""
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kalibrering"))

from passet import WAYS, pass_game  # noqa: E402

from sim.area import AREAS  # noqa: E402
from sim.events import ReportDelivered  # noqa: E402
from sim.overfart import AREA_WORDS, LEGS, ONWARD, PASS_AREAS, PASS_LEGS, leg, next_step  # noqa: E402
from sim.passteatern import FAST_KN, LINES, REACT_S, PassTheatre  # noqa: E402
from sim.sea import Sea  # noqa: E402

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
    for _ in range(40):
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
def _tracked(speed, seed=1):
    """Linjen hör en båt i `speed` knop på väg rakt mot ett bevakningsfartyg: bevakningsfartygens datum, båten."""
    g = pass_game("bjorno", seed, phase="krig")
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
