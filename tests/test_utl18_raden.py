"""Råden som sade emot varandra (RK1, utläggning 18): lyssningen och fraktfartyget, plottets ben, masterna under isen, giren i Svansen."""
import pytest
from test_karibiens_uppdrag import _tell, _two
from test_norska_uppdrag import _tail
from test_rad_krockar import _types
from test_utl12_raden import _listened, _sea_game

from sim import en, phrases
from sim.advice import HOLD_S, Followed, Level
from sim.geo import angle_diff
from sim.icemap import IceSoundingObs
from sim.knowledge import ContactTrack
from sim.stations.baffles import APPROACH_KN as CALM_KN
from sim.stations.baffles import CLEAR_COOLDOWN_S, CLEAR_KN
from sim.stations.freighter import APPROACH_KN, LEG_S, SLOW_S
from sim.stations.navigation import NavigationStation
from sim.stations.navigation.ice import PASSING_S, UP_ASKED_S
from sim.stations.officer import OfficerStation
from sim.stations.radio import RadioStation
from sim.stations.radio.common import CLOSING_WARN_S
from sim.stations.sonar_room import SonarRoom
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


@pytest.mark.parametrize("out", [True, False])
def test_sonar_never_asks_for_the_old_speed_when_the_freighter_is_out_of_reach(monkeypatch, out):
    """"Föreslår fart 13 igen", och fem minuter senare vakthavandes "fart 5" (frakt fred frö 160)."""
    assert CALM_KN == APPROACH_KN[0]
    g = _sea_game()
    sonar, st, asked = _listened(monkeypatch, g)
    monkeypatch.setattr(g.station(OfficerStation), "freight_out", lambda: out)
    sonar._clear_listen(st)
    assert len(asked) == 1 and asked[0].endswith(f"fart {CALM_KN if out else 9}")


def test_the_freighter_is_out_of_reach_until_the_slow_speed_has_been_said(monkeypatch):
    _, games, th = _two()
    g = games[0]
    off = g.station(OfficerStation)
    assert not off.freight_out()                                # inget sådant uppdrag
    _tell(th, g.world, g, th._freight_task(g.world, g.boat, th.assignment(g.boat)))
    monkeypatch.setattr(off, "freight_open", lambda: False)
    assert off.freight_out()
    off._freight_told = g.now
    assert off.freight_out()
    g.world.time += SLOW_S + 1
    assert not off.freight_out()                                # rådet kommer inte längre
    off._freight_told = -1
    monkeypatch.setattr(off, "freight_open", lambda: True)
    assert not off.freight_out()


def test_a_lower_speed_is_never_called_the_old_one():
    for type_ in ("sonar.baffles.clear", "sonar.baffles.speed"):
        for d in ({"speed": 5}, *([{"course": 90.0, "speed": 5}] if type_.endswith("clear") else [])):
            for table, again in ((phrases.PHRASES, "fart 5 igen"), (en.fraser(), "speed 5 again")):
                assert again in table[type_](d) and again not in table[type_]({**d, "calm": True})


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


@pytest.mark.parametrize("then, breaks", [("sonar.suggest.clear_baffles", None), ("eng.suggest.creep", "eng.suggest.creep")])
def test_the_course_to_the_freighter_does_not_break_off_a_listening_that_sonar_has_finished(monkeypatch, then, breaks):
    """"Vi avbryter lyssnandet akterut", nio sekunder efter sonars "Akterut är tomt" (karibien fred stavfel frö 2): giren står kvar bland de
    följda råden i tio minuter, men lyssningen är gjord och kursen dit är nästa steg. Ett annat följt råd som bryts sägs som förut."""
    _, games, th = _two()
    g = games[0]
    _tell(th, g.world, g, th._freight_task(g.world, g.boat, th.assignment(g.boat)))
    off, st = g.station(OfficerStation), g.boat.state
    monkeypatch.setattr(off, "_freight_way", lambda place, again=False: (90, 8))
    st.depth = st.ordered_depth = 100.0
    g.suggestion, g.lately = None, ()
    g.followed = (Followed("course", 180.0, g.now - 200, Level.LEARN, "sonar.suggest.clear_baffles"),
                  Followed("speed", 4.0, g.now - 200, Level.LEARN, then))
    assert not off._sonar().listening_astern()                 # "Akterut är tomt" är sagt
    off._freighter_watch()
    r = next(r for r in g.queue.queued() if r.type == "off.suggest.freight_course")
    g._deliver(r)
    assert (r.data.get("change") or {}).get("what") == breaks
    assert ("avbryter" in r.text) is bool(breaks) and "lyssnandet" not in r.text


def _lost_astern(g, heard_ago: int) -> ContactTrack:
    """En kontakt sonar tappat akterut, senast hörd för `heard_ago` s sedan."""
    tr = ContactTrack("S-5", g.now - heard_ago - 600, classification="ytfartyg", held=False)
    tr.observations.append(BearingObs(g.now - heard_ago, 146.0, 2.0, 0.0, 0.0, 0.0))
    g.knowledge.tracks["S-5"] = tr
    return tr


def test_the_course_to_the_freighter_waits_for_the_turn_towards_a_contact_lost_astern(monkeypatch):
    """"S-5 ligger akterut nu … Föreslår kurs 056, så hör vi den igen", och två och en halv minut in på den kursen "Vi avbryter lyssnandet
    akterut … Föreslår kurs 344" (frakt karibien kris råd vila 363, båt 2). Kursen mot fraktfartyget väntar tills kontakten hörs igen, högst
    så länge som ett följt råd står fast, och säger då inte att lyssnandet avbryts: det är gjort."""
    _, games, th = _two()
    g = games[0]
    _tell(th, g.world, g, th._freight_task(g.world, g.boat, th.assignment(g.boat)))
    off, st = g.station(OfficerStation), g.boat.state
    monkeypatch.setattr(off, "_freight_way", lambda place, again=False: (344, 5))
    st.depth = st.ordered_depth = 100.0
    g.suggestion, g.lately = None, ()
    tr = _lost_astern(g, 600)
    g.followed = (Followed("course", 56.0, g.now - 220, Level.LEARN, "sonar.suggest.astern_lost:S-5"),)
    assert "off.suggest.freight_course" not in _types(off, off._freighter_watch)       # sonar lyssnar ännu
    tr.observations.append(BearingObs(g.now - 5, 150.0, 2.0, 0.0, 0.0, 0.0))
    tr.held = True                                                                      # "S-5 hörs igen"
    off._freighter_watch()
    r = next(r for r in g.queue.queued() if r.type == "off.suggest.freight_course")
    g._deliver(r)
    assert r.data.get("change") is None and "avbryter" not in r.text


def test_the_course_to_the_freighter_does_not_wait_longer_than_the_turn_stands(monkeypatch):
    """Hörs den tappade kontakten aldrig igen kommer kursen när giren inte står fast längre (`advice.HOLD_S`)."""
    _, games, th = _two()
    g = games[0]
    _tell(th, g.world, g, th._freight_task(g.world, g.boat, th.assignment(g.boat)))
    off, st = g.station(OfficerStation), g.boat.state
    monkeypatch.setattr(off, "_freight_way", lambda place, again=False: (344, 5))
    st.depth = st.ordered_depth = 100.0
    g.suggestion, g.lately = None, ()
    _lost_astern(g, 1200)
    g.followed = (Followed("course", 56.0, g.now - HOLD_S + 30, Level.LEARN, "sonar.suggest.astern_lost:S-5"),)
    assert "off.suggest.freight_course" not in _types(off, off._freighter_watch)
    g.followed = (Followed("course", 56.0, g.now - HOLD_S + 30, Level.LEARN, "sonar.suggest.astern_lost:S-4"),)
    assert "off.suggest.freight_course" in _types(off, off._freighter_watch)           # en kontakt plottet strukit väntar ingen på
    off._suggested.clear()
    g.followed = (Followed("course", 56.0, g.now - HOLD_S + 30, Level.LEARN, "sonar.suggest.astern_lost:S-5"),)
    assert "off.suggest.freight_course" not in _types(off, off._freighter_watch)
    g.world.time += 30
    assert "off.suggest.freight_course" in _types(off, off._freighter_watch)


def test_the_course_to_the_freighter_waits_until_sonar_has_said_that_the_contact_is_heard_again(monkeypatch):
    """Sonar samlar "hörs igen" i tjugo sekunder (`LOST_BATCH_S`), och vakthavandes vakt går var trettionde: kursen kom före "S-5 hörs igen"
    två gånger av tre, och då är den en vändning utan besked (motgranskningen 2026-12-29)."""
    _, games, th = _two()
    g = games[0]
    _tell(th, g.world, g, th._freight_task(g.world, g.boat, th.assignment(g.boat)))
    off, sonar, st = g.station(OfficerStation), g.station(SonarRoom), g.boat.state
    monkeypatch.setattr(off, "_freight_way", lambda place, again=False: (344, 5))
    st.depth = st.ordered_depth = 100.0
    g.suggestion, g.lately = None, ()
    tr = _lost_astern(g, 600)
    g.followed = (Followed("course", 56.0, g.now - 220, Level.LEARN, "sonar.suggest.astern_lost:S-5"),)
    tr.observations.append(BearingObs(g.now, 150.0, 2.0, 0.0, 0.0, 0.0))
    tr.held = True                                                                      # hörd, men inte sagd
    sonar._regained_batch.append(("S-5", 150.0))
    assert "off.suggest.freight_course" not in _types(off, off._freighter_watch)
    sonar._regained_batch.clear()                                                       # "S-5 hörs igen"
    assert "off.suggest.freight_course" in _types(off, off._freighter_watch)


def test_the_course_to_a_freighter_that_draws_away_does_not_wait_for_the_turn_towards_a_lost_contact(monkeypatch):
    """Uppdraget går före att veta mer: "Fraktfartyget är S-1 cirka 2,3 sjömil bort … Föreslår kurs 059, fart 12, så hinner vi ikapp det" höll
    giren mot S-10 tillbaka i tio minuter, och fraktfartyget missades (frakt karibien kris, frö 443). En upphinnare väntar inte, och rådet
    säger varför giren bryts; mötet i tyst fart väntar som förut."""
    _, games, th = _two()
    g = games[0]
    _tell(th, g.world, g, th._freight_task(g.world, g.boat, th.assignment(g.boat)))
    off, st = g.station(OfficerStation), g.boat.state
    way = [(344, 5)]
    monkeypatch.setattr(off, "_freight_way", lambda place, again=False: way[0])
    st.depth = st.ordered_depth = 100.0
    st.course = st.ordered_course = 56.0
    g.suggestion, g.lately = None, ()
    _lost_astern(g, 600)
    g.followed = (Followed("course", 56.0, g.now - 220, Level.LEARN, "sonar.suggest.astern_lost:S-5"),)
    assert "off.suggest.freight_course" not in _types(off, off._freighter_watch)
    way[0] = (344, 12)
    off._freighter_watch()
    r = next(r for r in g.queue.queued() if r.type == "off.suggest.freight_course")
    g._deliver(r)
    assert r.data["change"]["why"] == "away" and "Fraktfartyget går ifrån oss. " in r.text and "avbryter" not in r.text
    # utan giren mot en tappad kontakt har upphinnaren inget att säga
    off._suggested.clear()
    g.followed, g.suggestion, g.lately = (), None, ()
    off._freighter_watch()
    r = [r for r in g.queue.queued() if r.type == "off.suggest.freight_course"][-1]
    assert "news" not in r.data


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


def test_the_listening_waits_for_the_navigators_way_up_too(monkeypatch):
    """"Föreslår ytläge", och i nästa sekund radions "antenndjup" efter den missade sambandstiden: båten lyssnade, gick ned till 60 m och tappade
    råken (nord3 kris frö 132, 136, 137, 144 och 152)."""
    g = _sea_game(depth=60.0, speed=0.0)
    nav, radio = g.station(NavigationStation), g.station(RadioStation)
    _field(g)
    radio.windows = []
    monkeypatch.setattr(type(radio), "masts_free", property(lambda self: True))
    radio._need_to_listen("missed", g.now)
    assert radio._listen_calm()
    nav._suggested["vak_up"] = g.now
    assert not _types(radio, radio._listen_advice)
    g.world.time += UP_ASKED_S
    _field(g)
    assert _types(radio, radio._listen_advice) == ["radio.suggest.listen"]        # inget svar: skälet står kvar


def _window_soon(g, monkeypatch):
    """En sambandstid om nio minuter, i fart under en öppning i isfältet. Ger radion och det den säger."""
    nav, st = _field(g)
    radio = g.station(RadioStation)
    radio.windows = [g.now + 540]
    for name in ("_prewarned", "_handled", "_opened", "_closed"):
        getattr(radio, name).clear()
    monkeypatch.setattr(nav, "opening_now", lambda: nav.icemap.current)
    seen = []
    monkeypatch.setattr(radio, "say", lambda type, data=None, **kw: seen.append((type, data or {})))
    return radio, seen


def test_under_an_opening_the_radio_says_stop_here_and_not_go_there(monkeypatch):
    """"Det är is ovanför oss. Navigatören har öppning 6 i bäring 099, cirka 0 meter. Föreslår att vi går dit" (nord3 krig sänder 204)."""
    g = _sea_game(depth=55.0, speed=5.0)
    radio, seen = _window_soon(g, monkeypatch)
    assert g.station(NavigationStation).icemap.current is not None
    for _ in range(3):
        radio.update()
        g.world.time += 1
    assert [t for t, _ in seen if "ice" in t or "opening" in t] == ["radio.opening_now"] and radio._prewarned == {0}


def test_the_opening_at_zero_metres_is_the_one_we_are_under(monkeypatch):
    """Nyis för kort för navigatören (`opening_now` tom), men öppningen han har loggad är just den: då också "stoppa här"."""
    g = _sea_game(depth=55.0, speed=1.0)
    radio, seen = _window_soon(g, monkeypatch)
    nav = g.station(NavigationStation)
    monkeypatch.setattr(nav, "opening_now", lambda: None)
    monkeypatch.setattr(nav, "best_opening", lambda: nav.icemap.current)
    for near, type_ in ((0, "radio.opening_now"), (400, "radio.prewarn_ice")):
        monkeypatch.setattr(nav, "opening_data", lambda o, near=near: {"no": 6, "bearing": 99.0, "range": near})
        radio._prewarned.clear()
        radio._suggested.clear()
        seen.clear()
        radio.update()
        assert [t for t, _ in seen if "ice" in t or "opening" in t] == [type_]


@pytest.mark.parametrize("under", [True, False])
def test_no_way_down_after_the_listening_when_we_lie_under_the_lead_in_the_order(monkeypatch, under):
    """"Djup 60 igen", och en minut senare navigatörens "ytläge" i råken vid platsen (nord3 kris slump frö 105)."""
    g = _sea_game(depth=28.0, speed=0.0)
    radio, seen = g.station(RadioStation), []
    radio.windows = []
    monkeypatch.setattr(g.station(NavigationStation), "_under_lead", lambda: under)
    monkeypatch.setattr(radio, "say", lambda type, data=None, **kw: seen.append((type, data or {})))
    assert radio._listened(60.0)
    assert seen[0][0] == "radio.listened" and (seen[0][1].get("depth") is None) is under


def test_up_with_the_masts_free_the_ice_nearby_is_no_question(monkeypatch):
    """På periskopdjup i tre knop i öppet vatten sade radion "is ovanför oss", om tjock is lodats de senaste fem minuterna."""
    g = _sea_game(depth=16.0, speed=3.0)
    nav, st = _field(g)
    radio = g.station(RadioStation)
    monkeypatch.setattr(type(nav), "masts_free", property(lambda self: True))
    assert not nav.ice_passing() and not radio._ice_route()[0]
    st.depth = 60.0
    assert nav.ice_passing()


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
    d = _shadowed(SECOND_S + 60)[0]
    assert d["minutes"] == (SECOND_S + 60) // 60 and d["heard"]


def test_the_minutes_are_since_we_heard_it_and_not_on_the_course():
    """"10 minuter på den här kursen" sades när båten gått den i 22 (norska krig frö 107)."""
    d = {"minutes": 11, "course": 90.0}
    for table, on_course, since in ((phrases.PHRASES, "11 minuter på den här kursen", "11 minuter sedan vi hörde"),
                                    (en.fraser(), "11 minutes on this course", "11 minutes since we heard")):
        text = table["off.suggest.tail_turn"]
        assert on_course in text(d) and since not in text(d)
        assert since in text({**d, "heard": True}) and on_course not in text({**d, "heard": True})
    assert "heard" not in _shadowed(None)[0]


@pytest.mark.parametrize("bearing", [10.0, 170.0])
def test_the_next_turn_never_goes_where_the_shadower_was_heard(bearing):
    """17 av 68 girar gick dit vi senast hört den (20 frön, norska krig)."""
    turn = _shadowed(SECOND_S + 60, bearing)
    assert turn and abs(angle_diff(turn[0]["course"], bearing)) >= AWAY_DEG
