"""Felen bakom nattens larm 2026-12-26 (LA1, `docs/historik/uppdrag/utl15-larm.md`): radion medan navigatören mäter öppningen i isen, fristen för en order
som hörs sent, det första uppdragets påminnelse, kvittona från före vilan, och kaptenens djup medan djuproden sitter fast."""

import pytest
from test_forsta_uppdraget import _run, _started, _types, _xo
from test_norska_uppdrag import _duel
from test_report import _far, _warship
from test_report import _game as _report_game
from test_samband_botten import _both, _log, _two

from sim import damage
from sim.advice import Followed, Level
from sim.epok import CRISIS
from sim.icemap import IceSoundingObs
from sim.norska import DUEL_MAX_S
from sim.ownship import PERISCOPE_DEPTH
from sim.reports import Quality
from sim.samarbete import DECOY, DECOY_MAX_S
from sim.stations.navigation import NavigationStation
from sim.stations.officer import OfficerStation
from sim.stations.radio import RadioStation
from sim.stations.radio.common import CLOSING_WARN_S
from sim.theatre import STEP_S


# ------------------------------------------------------------------ radion och isen
def _ice(monkeypatch, g, thick: float | None):
    """Isekolodet visar `thick` meter is rakt ovanför (None: ingen lodning)."""
    nav = g.station(NavigationStation)
    seen = None if thick is None else IceSoundingObs(g.now, 0.0, 0.0, thick, 0.8 * thick)
    monkeypatch.setattr(nav.icemap, "latest", lambda now: seen)
    return nav


def _reminded(g) -> list[str]:
    radio = g.station(RadioStation)
    radio._prewarned.add(0)
    return [p.order for p in radio.idle_proposals() if p.type.startswith("radio.prewarn")]


def test_the_reminder_waits_while_the_navigator_measures_the_opening(monkeypatch):
    """"Lägger oss mitt i den först", 16 sekunder senare radions "periskopdjup", och navigatörens "för trång, djup 60"."""
    g, _ = _report_game(window_at=400)
    _far(g)
    nav = g.station(NavigationStation)
    assert _reminded(g) == ["periskopdjup"]
    nav.vak = object()
    assert _reminded(g) == []
    g.world.time = 400 + 300 - CLOSING_WARN_S               # tiden stänger: då säger radion till ändå
    assert _reminded(g) == ["periskopdjup"]


@pytest.mark.parametrize("thick, speed, said", [(0.7, 0.0, []), (0.7, 5.0, ["periskopdjup"]), (0.0, 0.0, ["periskopdjup"]), (None, 0.0, ["periskopdjup"])])
def test_the_reminder_does_not_ask_for_the_masts_through_new_ice(monkeypatch, thick, speed, said):
    g, _ = _report_game(window_at=400)
    _far(g)
    _ice(monkeypatch, g, thick)
    g.boat.state.speed = speed
    assert _reminded(g) == said


@pytest.mark.parametrize("thick, speed, up", [(0.7, 0.0, False), (0.7, 5.0, True), (0.0, 0.0, True)])
def test_the_first_warning_does_not_ask_for_the_masts_through_new_ice_either(monkeypatch, thick, speed, up):
    """Bara påminnelsen teg under nyis: den första förvarningen bad ändå om periskopdjup (slutgranskningen av utläggning 15)."""
    g, _ = _report_game(window_at=2000)
    _far(g)
    _ice(monkeypatch, g, thick)
    radio, given = g.station(RadioStation), []
    monkeypatch.setattr(radio, "suggest", lambda key, typ, data, order, **k: given.append((typ, order)) or True)
    monkeypatch.setattr(radio, "say", lambda typ, data=None, **k: given.append((typ, None)))
    for t in range(0, 2000, 10):
        g.world.time, g.boat.state.speed = t, speed
        radio.update()
    assert [o for typ, o in given if typ.startswith("radio.prewarn")] == ["periskopdjup" if up else None]


@pytest.mark.parametrize("thick, why", [(0.73, "ice"), (3.0, "ice"), (0.0, "poor"), (None, "poor")])
def test_the_closing_warning_leaves_the_way_up_through_new_ice_to_the_navigator(monkeypatch, thick, why):
    """Navigatören föreslog ytläge, och 18 sekunder senare tog radions "Tiden går ut: föreslår periskopdjup" kaptenens ja."""
    from sim import phrases
    g, _ = _report_game()
    _far(g)
    g.boat.state.depth = g.boat.state.ordered_depth = 60.0
    g.boat.state.speed = 0.0
    radio = g.station(RadioStation)
    _warship(g, 5.0, 4.0, Quality.DALIG)
    monkeypatch.setattr(radio, "_only_poor_holds", lambda: ("S-9", 5.0))
    monkeypatch.setattr(radio, "_too_late", lambda end, up: False)
    _ice(monkeypatch, g, thick)
    g.world.time = 60 + 300 - 120
    radio._closing_said.clear()
    radio._closing_warning(0, 60)
    r = [r for r in g.queue.queued() if r.type == "radio.closing"][-1]
    assert r.data["why"] == why and ("order" in r.data) is (why == "poor") and (r.kind == "suggest") is (why == "poor")
    text = phrases.render(r, g.clock_str).text
    assert ("nyis" in text) is (thick == 0.73) and ("öppet vatten" in text) is (thick == 3.0)


def test_the_way_up_is_asked_for_when_the_new_ice_is_gone(monkeypatch):
    """Rådet uteblev under nyisen och kom aldrig mer, fast båten sedan låg i öppet vatten (slutgranskningen av utläggning 15)."""
    g, _ = _report_game(window_at=2000)
    _far(g)
    radio, given = g.station(RadioStation), []
    monkeypatch.setattr(radio, "suggest", lambda key, typ, data, order, **k: given.append((g.now, typ, order)) or True)
    monkeypatch.setattr(radio, "say", lambda typ, data=None, **k: given.append((g.now, typ, None)))
    for t in range(0, 2000, 10):
        _ice(monkeypatch, g, 0.7 if t < 1600 else 0.0)
        g.world.time, g.boat.state.speed = t, 0.0
        radio.update()
    warned = [(t, o) for t, typ, o in given if typ.startswith("radio.prewarn")]
    assert [o for _, o in warned] == [None, "periskopdjup"] and warned[0][0] < 1600 <= warned[1][0] <= 1610


def test_the_warning_is_not_said_again_when_the_captain_goes_up_by_himself(monkeypatch):
    g, _ = _report_game(window_at=2000)
    _far(g)
    _ice(monkeypatch, g, 0.7)
    radio, given = g.station(RadioStation), []
    monkeypatch.setattr(radio, "say", lambda typ, data=None, **k: given.append(typ))
    for t in range(0, 2000, 10):
        if t == 1500:
            g.boat.state.ordered_depth = PERISCOPE_DEPTH
            g.boat.state.depth = PERISCOPE_DEPTH
        g.world.time, g.boat.state.speed = t, 0.0
        radio.update()
    assert len([t for t in given if t.startswith("radio.prewarn")]) == 1


def test_new_ice_that_never_ends_does_not_eat_the_closing_warning(monkeypatch):
    from sim.stations.radio.station import THIN_WAIT_S
    g, _ = _report_game()
    _far(g)
    st, radio = g.boat.state, g.station(RadioStation)
    st.depth = st.ordered_depth = 60.0
    st.speed = 5.0
    monkeypatch.setattr(radio, "window_len", 1200)
    _ice(monkeypatch, g, 0.4)
    radio._closing_said.clear()
    left = []
    for t in range(60 + 1200 - 310, 60 + 1200, 5):
        g.world.time = t
        radio._closing_warning(0, 60)
        if radio._closing_said and not left:
            left.append(1260 - t)
    assert left == [CLOSING_WARN_S - THIN_WAIT_S]


def test_under_way_the_closing_warning_waits_for_the_patch_of_new_ice_to_pass(monkeypatch):
    """Varningen kommer bara en gång: en bit nyis i den sekunden tog förslaget om periskopdjup (granskningen av LA1)."""
    for thick_later, left, why in ((0.0, 100, "poor"), (0.4, 60, "ice")):
        g, _ = _report_game()
        _far(g)
        st = g.boat.state
        st.depth = st.ordered_depth = 60.0
        st.speed = 5.0
        radio = g.station(RadioStation)
        monkeypatch.setattr(radio, "_only_poor_holds", lambda: ("S-9", 5.0))
        monkeypatch.setattr(radio, "_too_late", lambda end, up: False)
        _warship(g, 5.0, 4.0, Quality.DALIG)
        radio._closing_said.clear()
        said = lambda: [r.data["why"] for r in g.queue.queued() if r.type == "radio.closing"]      # noqa: E731, B023
        _ice(monkeypatch, g, 0.4)
        g.world.time = 60 + 300 - 120
        radio._closing_warning(0, 60)
        assert said() == []
        _ice(monkeypatch, g, thick_later)
        g.world.time = 60 + 300 - left
        radio._closing_warning(0, 60)
        assert said() == [why]


def test_a_ship_that_is_near_is_still_the_reason_under_the_ice(monkeypatch):
    g, _ = _report_game()
    _far(g)
    g.boat.state.depth = g.boat.state.ordered_depth = 60.0
    radio = g.station(RadioStation)
    monkeypatch.setattr(radio, "_only_poor_holds", lambda: None)
    monkeypatch.setattr(radio, "_threat_near", lambda *a: ("S-9", 3.0))
    _ice(monkeypatch, g, 0.7)
    g.world.time = 60 + 300 - 120
    radio._closing_said.clear()
    radio._closing_warning(0, 60)
    assert [r for r in g.queue.queued() if r.type == "radio.closing"][-1].data["why"] == "threat"


# ------------------------------------------------------------------ fristen när ordern hörs sent
def test_the_duel_has_its_three_hours_also_when_the_order_was_heard_late():
    """Norska fred slump 2: "SENAST KL 03.53", och uppgiften räknades som missad 01.33."""
    sea, games, th, t = _duel()
    w, a = sea.world, th.assignment(games[0].boat)
    th._give(a, t)
    w.time += 7200
    text = th.deliver(w, games[0].boat)[0]
    assert text.flags["task_until"] == a.told_t + DUEL_MAX_S <= t.t_done
    assert all(ai.until >= t.t_done for ai in th._tail_ais(w, t)) and th._tail_ais(w, t)       # ubåten går inte hem före klockslaget
    w.time = a.told_t + DUEL_MAX_S - STEP_S
    th._moves_on(w)
    assert t.result is None                                 # före rättningen "borta" två timmar tidigare
    w.time = t.t_done
    th._moves_on(w)
    assert t.result == "borta"


def test_the_decoy_has_its_three_hours_also_when_the_order_was_heard_late():
    sea, games, th, _ = _duel(CRISIS)
    w, boat = sea.world, games[0].boat
    a = th.assignment(boat)
    t = th._own(w, boat, DECOY, [], w.time + DECOY_MAX_S + 3600, (boat.state.x + 5.0, boat.state.y))
    th._give(a, t)
    w.time += 7200
    th.deliver(w, boat)
    assert a.told_t == w.time
    w.time = a.told_t + DECOY_MAX_S - STEP_S
    th._moves_on(w)
    assert t.result is None and t.t_done == a.told_t + DECOY_MAX_S + 3600


# ------------------------------------------------------------------ det första uppdraget
def _followed_up(g):
    g.followed = (*g.followed, Followed("depth", 17.0, g.now, Level.MISSION, "radio.prewarn"))
    g.boat.state.ordered_depth = 17.0


@pytest.mark.slow
@pytest.mark.parametrize("seed", [2, 3, 4])
def test_the_reminder_of_the_first_mission_does_not_turn_the_way_up_to_the_radio(seed):
    """Radions periskopdjup, ja, och 27 sekunder senare "Jag säger det igen. Först lyssnar vi", djup 60."""
    g, out = _started(seed=seed)
    xo = _xo(g)
    _run(g, 600, until=lambda: xo.part != "")
    _run(g, 40)
    g.suggestion = None
    _followed_up(g)
    part = xo.part
    given = []
    real = xo.suggest
    xo.suggest = lambda *a, **k: given.append(a[1]) or real(*a, **k)
    xo.asked_t, xo.asked_n = g.now - 10**5, 1
    xo._ask(part, "djup 60", {"bearing": 90.0, "layer": True, "speed": 4})
    assert given == [] and xo.asked_n == 1                  # påminnelsen väntar …
    xo._ask(part, "periskop S-1", {"bearing": 90.0})
    assert given == ["first.step"]                          # … men bara den som vänder rådet
    xo._ask("nytt", "djup 60", {"bearing": 90.0})
    assert given == ["first.step"] * 2                      # … och nästa steg i planen gör det inte


# ------------------------------------------------------------------ kvittona från före vilan
@pytest.mark.parametrize("word, data, kind, said", [
    ("eng.propulsion", {"mode": "electric"}, "ack", False), ("radio.window_open", None, "info", True), ("torp.loaded", {"tube": 3, "type": "53-61"}, "info", True)])
def test_a_receipt_from_before_the_rest_is_not_said_two_hours_later(word, data, kind, said):
    """"Jest, smygmotor" när kaptenen kom tillbaka efter två timmar. Det som inte är ett kvitto väntar kvar."""
    sea, games, _ = _two()
    g, w = games[0], sea.world
    radio = g.station(RadioStation)
    radio.windows, radio.report_windows = [w.time + 7200 - 60], ()
    _both(games[:2], 5)
    g.queue.drop(lambda r: True)
    radio.say(word, data, kind=kind, extra_delay=5)
    sea.rest(0)
    w.time += 7200
    log = _log(g)
    sea.wake(0)
    _both(games[:2], 20)
    assert (word in [r.type for r in log]) is said


# ------------------------------------------------------------------ djuproden sitter fast och båten är för tung
@pytest.mark.parametrize("before, during", [(110.0, None), (100.0, 60.0), (100.0, 160.0)])
def test_the_captains_depth_is_kept_while_the_planes_are_stuck_and_the_boat_is_heavy(before, during):
    """Clyde krig: "djup 110", ja, medan rodren satt fast i dykläge. Den tunga båtens drift skrev över ordern, och hon låg kvar på 130 m."""
    from test_damage import _game
    g, _ = _game()
    w, own = g.world, g.world.own
    st, sys = own.state, own.sys
    st.depth = st.ordered_depth = before
    st.speed = st.ordered_speed = 4.0
    own._trim_step(w, 1, True)                              # tanken är i trim
    heavy = sys.flooding
    sys.dmg.planes_jam, sys.dmg.jam_left = 1, 60.0
    sys.dmg.jam_order = sys.dmg._jam_set = st.ordered_depth
    for i in range(40):
        sys.flooding = 60.0                                 # … och nu är båten för tung
        if i == 20 and during is not None:                  # ordern ges MEDAN hon är för tung
            st.ordered_depth = during
        own._trim_step(w, 1, True)
        damage.jam_step(own, 1)
    assert st.depth > before + 5 and sys.dmg.jam_order == (during or before)
    sys.flooding = heavy
    sys.dmg.jam_left = 0.5
    own._trim_step(w, 1, True)
    damage.jam_step(own, 1)
    assert sys.dmg.planes_jam == 0 and st.ordered_depth == (during or before)


def test_a_heavy_boat_with_working_planes_still_sinks_with_her_order():
    from test_damage import _game
    g, _ = _game()
    own, st = g.world.own, g.world.own.state
    st.depth = st.ordered_depth = 60.0
    st.speed = st.ordered_speed = 1.0
    own._trim_step(g.world, 1, True)
    for _ in range(30):
        own.sys.flooding = 60.0
        own._trim_step(g.world, 1, True)
    assert st.ordered_depth == pytest.approx(st.depth) and st.depth > 62


# ------------------------------------------------------------------ fraktfartyget
@pytest.mark.parametrize("depth, range_nm, up", [(17.0, 5.7, True), (17.0, 7.5, False), (60.0, 5.7, False), (60.0, 4.5, True)])
def test_the_freighter_keeps_us_up_when_the_plot_moves_it_a_little(monkeypatch, depth, range_nm, up):
    """Plottets läge hoppade från 2,3 till 5,7 sjömil när fartyget bytte beteckning, och sonar tog båten till 130 meter i tre minuter."""
    g, _ = _report_game()
    off = g.station(OfficerStation)
    x, y = g.own_position_estimate()
    monkeypatch.setattr(off, "_freighter_place", lambda: (None, x, y + range_nm, 90.0, 10.0))
    monkeypatch.setattr(off, "_photographed", lambda: False)
    g.boat.state.depth = g.boat.state.ordered_depth = depth
    step = off._freight_step()
    assert (step is not None and step.up) == up
