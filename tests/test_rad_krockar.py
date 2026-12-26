"""Råd som drog åt var sitt håll eller kom om och om igen (provkörarens fynd, 2026-12-24): fixen strax före Polarisbåten, sökbenet
före lastens kurs, ned för radarn och upp för bandet, sonars två girar, farten tillbaka, radion under is, grundet, vraket."""
from dataclasses import replace

import pytest
from test_baffles_everywhere import _lost_astern
from test_clydes_uppdrag import _record
from test_clydes_uppdrag import _two as _two_clyde
from test_karibiens_uppdrag import _tell, _two
from test_spaning import _asked
from test_spaning import _game as _task_game
from test_uppdrag import _run

from sim.acoustics import cavitation_speed
from sim.advice import Followed, Level
from sim.icemap import Opening
from sim.knowledge import Waypoint
from sim.seabed import Wreck
from sim.stations.baffles import CLEAR_COOLDOWN_S, CLEAR_KN, ONE_TURN_S
from sim.stations.freighter import COURSE_EVERY_S
from sim.stations.navigation import NavigationStation
from sim.stations.navigation.staff_tasks import RECORD_FIX_S, RECORD_READY_S
from sim.stations.officer import OfficerStation
from sim.stations.plot import LAND_FIRST_S, PlotTeam
from sim.stations.radio import RadioStation
from sim.stations.radio.common import CLOSING_WARN_S
from sim.stations.recording import RECORD_CLASS
from sim.stations.sonar_room import SonarRoom


def _types(st, call):
    return [t for t, _ in _asked(st, call)]


# --- sonars girar och farten --------------------------------------------------------------------
def _astern():
    g = _task_game(depth=60.0)
    _lost_astern(g)
    return g, g.station(SonarRoom)


def test_one_turn_at_a_time_for_the_dead_sector():
    g, sonar = _astern()
    sonar._clear_plan = (60.0, 0.0, 8)                  # lyssningsgiren är föreslagen: ingen gir åt andra hållet
    assert not _types(sonar, sonar._astern_lost_watch)
    sonar._clear_plan = None
    assert _types(sonar, sonar._astern_lost_watch) == ["sonar.suggest.astern_lost"] and sonar._astern_t == g.now


@pytest.mark.parametrize("wait,asks", [(ONE_TURN_S - 5, False), (ONE_TURN_S + 5, True)])
def test_the_listening_turn_waits_after_the_other(wait, asks):
    g = _task_game(depth=60.0)
    g.suggestion = None                                 # navigatörens "kurs mot konvoj 1": då väntar sonar också
    sonar, st = g.station(SonarRoom), g.boat.state
    st.speed = st.ordered_speed = 8.0
    st.course = st.ordered_course = 0.0
    g.world.time += 5 - g.now % 5 + 25                  # på ett femte steg, inte på det trettionde
    g.world.time += 5 if g.now % 30 == 0 else 0
    sonar._straight_course, sonar._straight_since = 0.0, g.now - 7200
    sonar._astern_t = g.now - wait
    assert ("sonar.suggest.clear_baffles" in _types(sonar, sonar._baffles_watch)) == asks


def test_the_speed_back_never_cavitates_and_gives_way_to_newer_advice():
    g = _task_game(depth=30.0)
    sonar, st = g.station(SonarRoom), g.boat.state
    st.speed = st.ordered_speed = CLEAR_KN
    sonar._clear_asked_t = g.now - 300
    assert sonar._back_speed(6) == 6
    fast = sonar._back_speed(18)
    assert CLEAR_KN < fast < cavitation_speed(30.0)     # maskin bad om 7 knop en halv minut efter "fart 18"
    g.followed = (*g.followed, Followed("speed", 5.0, g.now - 60, Level.MISSION, "off.suggest.duel_go"),)
    assert sonar._back_speed(6) is None


@pytest.mark.parametrize("answer, again", [(None, 1), ("nej", 0), ("fart 6", 0)])
def test_the_speed_back_is_asked_for_once_more_when_the_captain_never_answered(answer, again):
    """Han svarade inte på "kurs 210 och fart 8 igen" och gav en egen kurs: båten blev kvar i 4 knop (provköraren, nord3 frö 1)."""
    g = _task_game(depth=100.0)
    sonar, st = g.station(SonarRoom), g.boat.state
    st.speed = st.ordered_speed = CLEAR_KN
    order = []

    def suggest(key, type, data, **kw):
        if type == "sonar.baffles.speed":
            order.append(kw["order"])
        return True
    sonar.suggest = suggest
    sonar._back_asked = (g.now, 8)
    if answer == "nej":
        g.declined = (("sonar.baffles.clear", "kurs 210, fart 8", g.now + 20),)
    elif answer:
        st.ordered_speed = 6.0
    g.world.time += CLEAR_COOLDOWN_S - 5
    sonar._back_asked and sonar._back_again(st)
    assert not order
    for _ in range(3):
        g.world.time += CLEAR_COOLDOWN_S
        sonar._back_asked and sonar._back_again(st)
    assert order == ["fart 8"] * again and sonar._back_asked is None


def test_the_plot_waits_with_its_leg_while_the_navigator_wants_us_off_the_land():
    """"Bara 20 meter vatten framåt, kurs 330", och 21 s senare plottets "kurs 210" (provköraren, Clyde frö 1)."""
    g = _task_game()
    plot, nav = g.station(PlotTeam), g.station(NavigationStation)
    for key in ("land", "shoal_turn", "chart_land", "area"):
        nav._suggested = {}
        assert not plot._land_ahead()
        nav._suggested[key] = g.now - 20
        assert plot._land_ahead()
        nav._suggested[key] = g.now - LAND_FIRST_S
        assert not plot._land_ahead()


def test_the_plot_waits_with_its_leg_while_sonars_turn_is_unanswered():
    """Sonars "kurs 065, fart 4", och 17 s senare plottets "kurs 185" (provköraren, Norska havet slump frö 1)."""
    g = _task_game()
    plot, sonar = g.station(PlotTeam), g.station(SonarRoom)
    g.suggestion = None
    assert not plot._sonar_turns()
    sonar._clear_plan, sonar._clear_asked_t = (65, 5.0, 8), g.now
    g.suggestion = (f"kurs 065, fart {CLEAR_KN}", "", g.now)
    assert plot._sonar_turns()
    g.world.time += ONE_TURN_S                          # inget svar: plottet väntar inte längre
    assert not plot._sonar_turns()
    sonar._clear_asked_t, g.suggestion = g.now, None    # nej, eller ja: då skyddar rådens ordning giren
    assert not plot._sonar_turns()


# --- Polarisbåten -------------------------------------------------------------------------------
def _recording():
    sea, games, th = _two_clyde()
    g = games[0]
    t = _record(sea, g, th)
    _tell(th, sea.world, g, t)
    _run(games, sea, 5)
    return g, g.station(NavigationStation), t


def test_no_fix_just_before_the_polaris_boat():
    g, nav, _ = _recording()
    wp = nav._record_place()
    g.world.time = int(wp.t - RECORD_READY_S - RECORD_FIX_S - 60)
    assert not nav._record_near()
    g.world.time += 120
    assert nav._record_near()


def test_for_the_radar_only_as_deep_as_sonar_can_record(monkeypatch):
    g, _, _ = _recording()
    off, k = g.station(OfficerStation), g.knowledge
    assert off._radar_depth() == 60
    k.on_detection("S-1", g.now)
    tr = k.tracks["S-1"]
    tr.held, tr.classification = True, RECORD_CLASS
    assert off._radar_depth() == 40
    monkeypatch.setattr(k, "hunted", lambda now: True)
    assert off._radar_depth() == 60


# --- fraktfartyget ------------------------------------------------------------------------------
def test_no_other_turn_just_before_the_course_to_the_freighter():
    sea, games, th = _two()
    g = games[0]
    off = g.station(OfficerStation)
    assert not off.freight_course_due()
    _tell(th, sea.world, g, th._freight_task(sea.world, g.boat, th.assignment(g.boat)))
    place = off._freighter_place()
    assert off.freight_course_due() == (off._freight_way(place) is not None)
    way = off._freight_way(place, again=True)
    assert off.freight_course_due(on_way=True) == (way is not None)
    if way is not None:                                 # på väg dit: ett sökben tog oss av kursen, och rådet kom genast igen
        g.boat.state.ordered_course, g.boat.state.ordered_speed = way
        assert not off.freight_course_due() and off.freight_course_due(on_way=True)
    off._suggested["freight_course"] = g.now            # nyss sagt: de andra får be om sina ben
    assert not off.freight_course_due() and not off.freight_course_due(on_way=True)
    g.world.time += COURSE_EVERY_S
    assert off.freight_course_due() == (off._freight_way(off._freighter_place()) is not None)


def test_no_look_when_the_periscope_just_saw_how_thick_it_is():
    g = _task_game()
    off = g.station(OfficerStation)
    off._periscope().seen_visibility = (g.now, 0.3)
    assert off._too_thick(1.0) and not off._too_thick(0.5)
    g.world.time += 1801
    assert not off._too_thick(1.0)


# --- isen, grundet, vraket, jakten ----------------------------------------------------------------
def test_the_radio_never_asks_for_the_masts_under_ice(monkeypatch):
    g = _task_game()
    radio, nav = g.station(RadioStation), g.station(NavigationStation)
    assert not radio._iced_over()
    ice = Opening.__new__(Opening)
    monkeypatch.setattr(type(ice), "usable", property(lambda self: False), raising=False)
    monkeypatch.setattr(nav.icemap, "latest", lambda now: ice)
    assert radio._iced_over()
    nav.vak = object()                                  # navigatören mäter öppningen: han säger om vi får plats
    assert radio._measuring_lead(g.now + CLOSING_WARN_S + 60) and not radio._measuring_lead(g.now + CLOSING_WARN_S)
    nav.vak = None
    assert not radio._measuring_lead(g.now + 3600)


def test_no_report_is_suggested_with_ice_on_the_masts(monkeypatch):
    g = _task_game(depth=17.0)
    radio, sent = g.station(RadioStation), []
    monkeypatch.setattr(radio, "_report_due", lambda i: True)
    monkeypatch.setattr(radio, "_threat_near", lambda: None)
    monkeypatch.setattr(radio, "_look_first", lambda i, w0: False)
    monkeypatch.setattr(radio, "_advise", lambda *a, **k: sent.append(a[2]))
    monkeypatch.setattr(type(radio), "masts_free", property(lambda self: False))
    radio._report_advice(0, g.now)
    assert not sent
    monkeypatch.setattr(type(radio), "masts_free", property(lambda self: True))
    radio._report_advice(0, g.now)
    assert sent == ["radio.suggest.report"]


def test_not_the_course_to_the_wreck_when_we_are_on_it(monkeypatch):
    g = _task_game()
    nav, k = g.station(NavigationStation), g.knowledge
    w = Wreck(nav.est_x + 1.0, nav.est_y, 10.0, "tankfartyg, sänkt 1942")
    k.bathymetry = replace(k.bathymetry, wrecks=(w,))
    k.waypoints["vraket"] = Waypoint("vraket", w.x, w.y, 0.1, 0, source="kortet")
    for name, value in (("threat_held", True), ("hunted", True), ("charged_close", False)):
        monkeypatch.setattr(k, name, lambda *a, value=value, **kw: value)
    monkeypatch.setattr(type(k.bathymetry), "depth_at", lambda self, x, y: 120.0)
    monkeypatch.setattr(type(k.bathymetry), "bottom_type", lambda self, x, y: "sand")
    monkeypatch.setattr(type(nav), "path_clear", lambda self, x, y: True)
    g.boat.state.ordered_speed = 5.0
    assert nav._wreck_proposal().order == "kurs mot vraket"
    nav.heading_for = ("vraket", 90.0)
    g.boat.state.ordered_course = 90.0
    assert nav._wreck_proposal() is None
    g.boat.state.ordered_course = 180.0                 # kaptenen girade undan: då säger vi det igen
    assert nav._wreck_proposal() is not None


def test_the_same_way_out_waits_after_a_no_but_not_when_charges_fall(monkeypatch):
    """Fyra gånger på tio minuter till kaptenen som säger nej (norska i krig, frö 81)."""
    g = _task_game(depth=60.0)
    off, sonar, k = g.station(OfficerStation), g.station(SonarRoom), g.knowledge
    monkeypatch.setattr(k, "hunted", lambda now: True)
    monkeypatch.setattr(off, "_decoy", lambda: False)
    plan = ["djup 200, turbin, fart 13", {"depth": 200, "speed": 13}]
    monkeypatch.setattr(off, "_shake_plan", lambda cause, fired=False: tuple(plan))

    def call(cause, wait):
        g.world.time += wait
        sonar.evade_call = (g.now, cause)
        return bool(_asked(off, off._evasion_watch))
    assert call("ping", 10)
    assert not call("ping", 330)                        # samma råd: kaptenen har hört det
    assert call("charges", 5)                           # laddningar i vattnet: igen, genast
    plan[0] = "djup 250, turbin, fart 13"
    assert call("ping", 330)                            # ett annat råd
    assert call("ping", 700)
