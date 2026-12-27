"""Råden som sade emot varandra (RK1, utläggning 18): lyssningen och fraktfartyget, plottets ben, masterna under isen, giren i Svansen."""
import pytest
from test_karibiens_uppdrag import _tell, _two
from test_norska_uppdrag import _tail
from test_rad_krockar import _types
from test_utl12_raden import _listened, _sea_game

from sim import en, phrases
from sim.advice import Followed, Level
from sim.geo import angle_diff
from sim.icemap import IceSoundingObs
from sim.knowledge import ContactTrack
from sim.stations.baffles import CLEAR_COOLDOWN_S, CLEAR_KN
from sim.stations.freighter import LEG_S
from sim.stations.navigation import NavigationStation
from sim.stations.navigation.ice import PASSING_S, UP_ASKED_S
from sim.stations.officer import OfficerStation
from sim.stations.radio import RadioStation
from sim.stations.radio.common import CLOSING_WARN_S
from sim.stations.tail import AWAY_DEG, SECOND_S
from sim.tma import BearingObs


# --- fraktfartyget ------------------------------------------------------------------------------
@pytest.mark.parametrize("due", [True, False])
def test_sonar_leaves_the_course_and_speed_to_the_way_to_the_freighter(monkeypatch, due):
    """"Föreslår fart 13 igen", och två minuter senare "kurs 118, fart 5" mot fraktfartyget (karibien fred frö 2 och 3, kris frö 2)."""
    g = _sea_game()
    sonar, st, asked = _listened(monkeypatch, g)
    said = []
    monkeypatch.setattr(sonar, "say", lambda type, data=None, **kw: said.append((type, data)))
    monkeypatch.setattr(g.station(OfficerStation), "freight_course_due", lambda on_way=False: due)
    sonar._clear_listen(st)
    assert (asked == []) is due and (said == [("sonar.baffles.clear", None)]) is due
    if due:                                     # uteblir vakthavandes råd påminner sonar om farten
        assert not sonar.listening_astern()     # … som annars väntade en minut till på sonar
        monkeypatch.setattr(g.knowledge, "threat_held", lambda: False)
        g.boat.sys.propulsion = "turbine"
        g.world.time += CLEAR_COOLDOWN_S
        assert st.ordered_speed == CLEAR_KN and sonar._back_again(st) and asked == ["fart 9"]


def test_empty_astern_without_an_advice_has_its_own_words():
    for d in ({}, {"speed": 8}, {"course": 90.0, "speed": 8}):
        sv = phrases.PHRASES["sonar.baffles.clear"](d)
        eng = en.fraser()["sonar.baffles.clear"](d)
        assert ("Föreslår" in sv) == ("Recommend" in eng) == bool(d) and sv.endswith(".") and "  " not in sv + eng


def test_the_course_to_the_freighter_lets_the_plots_leg_give_something(monkeypatch):
    """Benet avbröts efter en och en halv minut, innan det gett någon lösning (karibien kris frö 1 och 3)."""
    _, games, th = _two()
    g = games[0]
    _tell(th, g.world, g, th._freight_task(g.world, g.boat, th.assignment(g.boat)))
    off, st = g.station(OfficerStation), g.boat.state
    monkeypatch.setattr(off, "_freight_way", lambda place, again=False: (90, 5))
    st.depth = st.ordered_depth = 100.0
    g.followed = (Followed("course", 180.0, g.now, Level.LEARN, "plot.suggest:S-2"),)
    assert "off.suggest.freight_course" not in _types(off, off._freighter_watch)
    g.world.time += LEG_S
    assert "off.suggest.freight_course" in _types(off, off._freighter_watch)


# --- isen ---------------------------------------------------------------------------------------
def _field(g, thick_ago=60):
    """Ett isfält med en öppning rakt ovanför: tjock is för en stund sedan, öppet vatten nu."""
    nav, st = g.station(NavigationStation), g.boat.state
    nav.icemap.soundings.clear()
    for t, h in ((g.now - thick_ago, 3.0), (g.now, 0.0)):
        nav.icemap.on_sounding(IceSoundingObs(t, nav.est_x, nav.est_y, h, 0.9 * h))
    return nav, st


def test_no_way_up_to_the_masts_through_an_opening_we_only_pass():
    """Radion bad om periskopdjup när lodet visade en öppning, och tjugo sekunder senare var den förbi: "masterna kommer inte upp här" (nord3, 17 av 24
    råd på 40 frön)."""
    g = _sea_game(depth=80.0, speed=5.0)
    radio = g.station(RadioStation)
    nav, st = _field(g)
    assert nav.opening_now() is not None and not radio._iced_over()
    assert radio._masts_shut() and radio._ice_route()[0]
    st.speed = 0.0                                          # stilla under den: då går det
    assert not radio._masts_shut() and not radio._ice_route()[0]
    st.speed = 5.0
    _field(g, thick_ago=PASSING_S + 1)                      # ute ur isen
    assert not radio._masts_shut() and not radio._ice_route()[0]


def test_the_ice_rule_is_only_for_the_world(monkeypatch):
    g = _sea_game(depth=80.0, speed=5.0)
    _field(g)
    monkeypatch.setattr(type(g.station(NavigationStation)), "in_world", property(lambda self: False))
    assert not g.station(RadioStation)._masts_shut()


def test_the_radio_waits_while_the_navigators_way_up_is_unanswered():
    """"Föreslår ytläge", och i nästa sekund radions "djup 40" för flytkabeln: kaptenens ja tog båten ned från råken i ordern (nord3, 14 gånger på 80 frön)."""
    g = _sea_game(depth=60.0, speed=0.0)
    nav, radio = g.station(NavigationStation), g.station(RadioStation)
    end = g.now + 1200
    assert not radio._measuring_lead(end)
    nav._suggested["vak_up"] = g.now
    assert radio._measuring_lead(end) and not radio._measuring_lead(g.now + CLOSING_WARN_S)
    g.world.time += UP_ASKED_S
    assert not radio._measuring_lead(end)                   # han svarade inte, eller nej: då säger radion sitt


# --- Svansen ------------------------------------------------------------------------------------
def _shadowed(ago, bearing=0.0, course=270.0):
    """På smygmotorn sedan en halvtimme, med skuggaren hörd för `ago` sekunder sedan (None: aldrig)."""
    sea, games, th, t = _tail()
    g = games[0]
    _tell(th, sea.world, g, t)
    off, st = g.station(OfficerStation), g.boat.state
    g.boat.sys.propulsion = "electric"
    st.speed = st.ordered_speed = 3.0
    st.course = st.ordered_course = course
    g.knowledge.tracks.clear()
    g.world.time += 1800
    off._tail_leg, off._tail_noisy_t = (g.now - 1800, course), g.now
    if ago is not None:
        tr = ContactTrack("S-9", g.now - ago, classification="ubåt, atomdriven")
        tr.observations.append(BearingObs(g.now - ago, bearing, 1.0, 0.0, 0.0, 0.0))
        tr.held = False
        g.knowledge.tracks["S-9"] = tr
    g.followed, g.lately, g.suggestion = (), (), None
    asked = []
    off._suggest_task = lambda key, type_, data, **kw: asked.append((type_, data))
    off._tail_watch()
    return [d for t, d in asked if t == "off.suggest.tail_turn"]


def test_no_turn_back_when_the_shadower_was_just_heard():
    """"35 minuter på den här kursen, och ingen ubåt hörd" fem minuter efter kursen undan den (norska krig frö 4)."""
    assert _shadowed(None)[0]["minutes"] == 30
    assert not _shadowed(SECOND_S - 60)
    assert _shadowed(SECOND_S + 60)[0]["minutes"] == (SECOND_S + 60) // 60


@pytest.mark.parametrize("bearing", [10.0, 170.0])
def test_the_next_turn_never_goes_where_the_shadower_was_heard(bearing):
    """17 av 68 girar gick dit vi senast hört den (20 frön, norska krig)."""
    turn = _shadowed(SECOND_S + 60, bearing)
    assert turn and abs(angle_diff(turn[0]["course"], bearing)) >= AWAY_DEG
