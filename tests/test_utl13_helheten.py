"""Slutgranskningen av utläggning 13: det som föll mellan delarna. Allt gäller bara världen; scenarierna är som de var."""
import pytest
from test_karibiens_uppdrag import _two
from test_skiktet import _set
from test_uppdrag import _judged, _sea
from test_utl12_raden import _at, _sea_game

from sim.campaign import OWN_KNOWN_NM, CrisisNews
from sim.epok import WAR
from sim.knowledge import ContactTrack, Waypoint
from sim.reports import Quality
from sim.scenario import build_scenario
from sim.stations.navigation import NavigationStation
from sim.stations.navigation.common import ATTACK_BLIND_BASE_S, ATTACK_BLIND_S
from sim.stations.navigation.tasks import Attack
from sim.stations.officer import CONVOY_GONE_S, CONVOY_LOOK_S, VAIN_LOOKS, OfficerStation
from sim.stations.periscope import PeriscopeWatch
from sim.stations.radio import RadioStation
from sim.stations.sonar_room import SonarRoom
from sim.tma import BearingObs
from sim.zigzag import ConvoyEstimate


# --- ned undan radarn och flyget: under skiktet som sonar mätt det ----------------------------------
@pytest.mark.parametrize("layer, bound, depth", [(54, False, 60), (57, False, 60), (60, False, 80), (66, False, 90), (70, False, 90), (63, True, 110)])
def test_down_from_the_radar_is_below_the_layer(monkeypatch, layer, bound, depth):
    g = _sea_game(depth=17.0)
    off, sonar, nav = g.station(OfficerStation), g.station(SonarRoom), g.station(NavigationStation)
    monkeypatch.setattr(nav, "depth_limit", lambda: None)
    _set(g, 40)                                  # sanningen är en annan: rådet går efter det sonar mätt
    sonar._layer_m, sonar._layer_bound = float(layer), bound
    assert off.down_depth(60) == depth
    assert off.down_depth(100) == 100
    assert off.down_depth(40) == 40              # inspelningen vill ha det djupet
    monkeypatch.setattr(nav, "depth_limit", lambda: 62)      # för grunt för att komma under: som förut
    assert off.down_depth(60) == (60 if layer < 60 else 62 if layer == 60 else 60)


def test_a_layer_that_rose_past_us_is_not_below_the_bound(monkeypatch):
    """Skiktet gick upp förbi oss: gränsen säger grundare än 59, och 20 meter till åt fel håll gav djup 100."""
    g = _sea_game(depth=62.0)
    off, sonar = g.station(OfficerStation), g.station(SonarRoom)
    monkeypatch.setattr(g.station(NavigationStation), "depth_limit", lambda: None)
    sonar._layer_m, sonar._layer_bound, sonar._layer_t = 66.0, False, g.now
    _set(g, 54)
    sonar._measure_layer()
    assert sonar._layer_bound and sonar._layer_m == 59.0
    assert sonar.layer_reach() == 59.0 and off.down_depth(60) == 80
    _set(g, 75)                                  # och ned förbi oss igen: då ligger det djupare än gränsen
    sonar._measure_layer()
    assert sonar._layer_m == 65.0 and sonar.layer_reach() == 85.0


def test_the_scenarios_go_down_to_the_same_depth_as_before():
    import random

    from sim.game import Game
    g = Game(build_scenario("konvoj-kort", random.Random(3)), seed=3, warm_up=False)
    g.station(SonarRoom)._layer_m = 66.0
    assert g.station(OfficerStation).down_depth(60) == 60


# --- konvojen som bara setts i periskopet -----------------------------------------------------------
def _seen_convoy(g, age=0):
    """Två transporter i en konvoj, sedda i periskopet för `age` sekunder sedan. Sonar har aldrig hört dem, så ingen släpper dem."""
    k, st = g.knowledge, g.boat.state
    x, y = g.own_position_estimate()
    for d in ("S-11", "S-12"):
        k.tracks[d] = ContactTrack(d, first_t=g.now, classification="transportfartyg", class_quality=Quality.GOD, observations=[
            BearingObs(g.now - age, 30.0, 1.0, x, y, st.course, designation=d, range_nm=6.0, range_sigma=0.5, source="periskop")])
    k.convoy = ConvoyEstimate(g.now, ("S-11", "S-12"), (), x + 5.0, y + 9.0, 180.0, 12.0, None, None, None)
    return k


def test_the_attack_ends_when_nobody_has_seen_the_convoy_for_half_an_hour():
    g = _sea_game(depth=17.0)
    nav = g.station(NavigationStation)
    _seen_convoy(g)
    nav.steer = Attack("S-11")
    assert nav._attack_target("S-11") is not None and nav.attack_pending()
    said = []
    nav.say = lambda type_, data=None, **kw: said.append(type_)
    g.world.time += ATTACK_BLIND_S + 1
    nav._attack_step(nav.steer)
    assert said == ["nav.attack.lost"] and nav.steer is None and not nav.attack_pending()       # och radion är fri


def test_the_sprint_towards_a_known_base_course_is_not_cut_short():
    from types import SimpleNamespace
    g = _sea_game()
    k, nav = _seen_convoy(g), g.station(NavigationStation)
    from dataclasses import replace
    k.convoy = replace(k.convoy, base=SimpleNamespace(quality=Quality.GOD, course=180.0, speed=12.0))
    g.world.time += ATTACK_BLIND_S + 60
    assert nav._attack_target("S-11") is not None
    g.world.time += ATTACK_BLIND_BASE_S
    assert nav._attack_target("S-11") is None


def _looks(g, n):
    """Vakthavande ber om en titt var fjärde minut, och kaptenen tar den: inget i sikte."""
    off, scope, asked = g.station(OfficerStation), g.station(PeriscopeWatch), []
    off.suggest = lambda key, type_, data=None, **kw: asked.append(type_) or True
    for _ in range(n):
        g.world.time += CONVOY_LOOK_S
        before = len(asked)
        off._convoy_watch()
        if len(asked) > before:
            scope.last_look_t = g.now
            g.world.time += 30
    return asked


def test_the_same_empty_look_is_not_asked_for_again_and_again(monkeypatch):
    g = _sea_game(depth=17.0)
    k = _seen_convoy(g)
    monkeypatch.setattr(g.station(OfficerStation), "_escort_close", lambda: None)
    assert _looks(g, 10) == ["off.suggest.convoy_look"] * VAIN_LOOKS
    k.tracks["S-12"].observations.append(BearingObs(g.now, 40.0, 1.0, *g.own_position_estimate(), 0.0, designation="S-12", source="sonar"))
    assert _looks(g, 1) == ["off.suggest.convoy_look"]           # hörd: då är det värt en titt till


def test_not_up_to_look_for_a_convoy_long_gone(monkeypatch):
    for age, asked in ((600, ["off.suggest.convoy_up"]), (CONVOY_GONE_S + 60, [])):
        g = _sea_game(depth=100.0)
        _seen_convoy(g, age)
        off, got = g.station(OfficerStation), []
        monkeypatch.setattr(off, "suggest", lambda key, type_, data=None, **kw: got.append(type_) or True)
        off._convoy_watch()
        assert got == asked, age


# --- havets kant ------------------------------------------------------------------------------------
def test_outside_the_edge_only_the_way_in_is_a_leg(monkeypatch):
    """Karibien i kris: sonar bad om 310 tolv sjömil söder om havet, och en minut senare ville navigatören ha 010."""
    g = _sea_game()
    size = g.station(NavigationStation).area_nm
    nav = _at(g, size / 2, -15.0, 0)
    assert nav.inside(0.0) and nav.inside(40.0) and not nav.inside(300.0) and not nav.inside(180.0)
    for course, speed, asks in ((20, 8.0, False), (20, 0.0, True), (300, 8.0, True), (180, 8.0, True)):
        g.boat.state.ordered_course, g.boat.state.ordered_speed = float(course), speed
        assert nav._out_of_area() is asks, (course, speed)
    nav = _at(g, size / 2, size / 2, 180)
    assert not nav._out_of_area()


def test_no_course_out_of_the_sea_after_a_target_we_cannot_reach():
    """Norska havet i kris frö 504: "vi är på väg ut", tio minuter senare kursen ut igen mot en styrka som gick ifrån oss, och sedan vänd igen."""
    g = _sea_game()
    size, k = g.station(NavigationStation).area_nm, g.knowledge
    for x, kn, motion, asks in ((size - 1.0, 4.0, (90.0, 20.0), False),      # nära kanten, och den går ifrån oss
                                (size - 5.0, 13.0, (90.0, 20.0), False),     # tio minuter inåt, i 13 knop: kanten är 20 minuter bort
                                (size / 2, 4.0, (90.0, 20.0), True),         # mitt i havet: rådet säger hur det går
                                (size - 1.0, 4.0, (270.0, 20.0), True)):     # den kommer emot oss
        nav, got = _at(g, x, size / 2, 270), []
        nav.suggest = lambda key, type_, *a, **kw: got.append(type_) or True
        nav._meet_speed = lambda kn=kn: (kn, False)
        k.waypoints["styrkan 5"] = Waypoint("styrkan 5", x + 5.0, size / 2, 0.5, g.now, motion=motion)
        nav._suggest_task_course("styrkan 5", cooldown=0)
        assert got == ["nav.suggest.task"] * asks, (x, kn, motion)


# --- botten i samma sekund som kursen mot målet ------------------------------------------------------
def test_not_to_the_bottom_while_the_order_is_to_follow_a_ship(monkeypatch):
    g = _sea_game(depth=50.0)
    nav, k = g.station(NavigationStation), g.knowledge
    k.tracks["S-1"] = ContactTrack("S-1", first_t=g.now)
    monkeypatch.setattr(nav, "bottom_here", lambda: (80.0, "sand"))
    monkeypatch.setattr(nav, "_dive_forbidden_here", lambda: False)
    monkeypatch.setattr(nav, "_radio_window_pending", lambda: False)
    monkeypatch.setattr(nav, "_mast_errand", lambda: "")
    k.order_tasks = frozenset({"patrull"})
    assert nav._settle_proposal() is not None
    for kind in ("följ", "duell", "linjen"):     # linjen: starpom låg på botten två timmar med jagarna ohittade (karibien krig frö 507)
        k.order_tasks = frozenset({kind, "rapport"})
        assert nav._settle_proposal() is None, kind
    k.order_tasks = frozenset({"spaning"})
    nav._suggested["task_målet 4"] = g.now       # kursen dit är nyss föreslagen
    assert nav._settle_proposal() is None


# --- under isen --------------------------------------------------------------------------------------
@pytest.mark.parametrize("free, why", [(True, "ready"), (False, "ice")])
def test_radio_does_not_say_that_the_report_goes_when_the_ice_is_overhead(monkeypatch, free, why):
    g = _sea_game(depth=17.0)
    radio, said = g.station(RadioStation), []
    monkeypatch.setattr(RadioStation, "masts_free", property(lambda self: free))
    monkeypatch.setattr(radio, "_report_due", lambda i: True)
    monkeypatch.setattr(radio, "say", lambda type_, data=None, **kw: said.append((type_, data)))
    radio._closing_said.discard(0)
    radio._closing_warning(0, g.now + 60 - radio.window_len)
    assert [(t, d["why"]) for t, d in said] == [("radio.closing", why)]


def test_the_words_about_the_ice():
    from sim.en.fras_radio import _closing_why as en
    from sim.stations.radio.phrases import _closing_why as sv
    assert "öppet vatten" in sv({"why": "ice"}) and "open water" in en({"why": "ice"})


def test_no_fix_through_the_ice(monkeypatch):
    for free in (True, False):
        g = _sea_game(depth=17.0)
        nav, got = g.station(NavigationStation), []
        monkeypatch.setattr(NavigationStation, "masts_free", property(lambda self, free=free: free))
        monkeypatch.setattr(nav, "uncertainty", lambda: 1.5)
        monkeypatch.setattr(nav, "lights_expected", lambda: None)
        monkeypatch.setattr(nav, "suggest", lambda key, type_, *a, **kw: got.append(type_) or False)
        nav.update()
        assert ("nav.suggest.fix_now" in got) is free


# --- den missade sambandstiden ----------------------------------------------------------------------
def test_after_a_missed_window_the_attack_is_laid_out_around_the_boat():
    """Staben vet inte var båten är: ingen konvoj ur kalendern (den kan vara förbi), men en ny runt båten går att nå. Förut fick hon inget anfall
    alls förrän hon hört staben, och två av sex försvann på 20 spel."""
    sea, games, th = _sea(phase=WAR)
    w, g = sea.world, games[0]
    b, a = g.boat, th.assignment(g.boat)
    _judged(th, a)
    a.known = (b.state.x, b.state.y, OWN_KNOWN_NM + 0.5, w.time)
    g.station(RadioStation)._missed_window(w.time)
    assert not a.unheard and th._astray(w, b, a)
    t = th._pick(w, b, a)
    assert t.kind == "anfall" and t.setup and t.boat == b.id


def test_the_telegram_about_the_war_counts_as_hearing_the_staff():
    """Den som missat en order i krisen och sedan hört krigsutbrottet på långvåg räknades ännu som ohörd: inget anfall som första val."""
    sea, games, th = _sea(phase=WAR)
    w, b = sea.world, games[0].boat
    a = th.assignment(b)
    a.unheard, a.queue = True, []
    assert th.urgent(w, b) == [] and a.unheard           # inget sänt: ingenting hört
    a.queue = [CrisisNews(WAR, text="KRIG.")]
    assert th.urgent(w, b, reach=False) == [] and a.unheard
    assert th.urgent(w, b) and not a.unheard


def test_a_missed_window_in_peace_says_nothing_about_attacks():
    _, games, th = _two()
    games[0].station(RadioStation)._missed_window(games[0].now)
    assert not th.assignment(games[0].boat).unheard
