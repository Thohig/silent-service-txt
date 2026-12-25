"""Nattens larm i provköraren (utläggning 12): faror utan råd, råd åt var sitt håll tätt inpå varandra och samma råd om och om igen.
Allt gäller bara världen (`World.epoch`); scenarierna är som de var."""
from test_karibiens_uppdrag import _tell, _two
from test_rad_krockar import _types
from test_spaning import _game as _task_game

from sim.advice import ANY, APART_S, DECLINED_S, HOLD_S, Concern, Followed, Level, Step, apart
from sim.stations.baffles import CLEAR_COOLDOWN_S, CLEAR_KN
from sim.stations.navigation import NavigationStation, SetSpeed
from sim.stations.officer import OfficerStation
from sim.stations.officer import PHOTO_AGAIN_S
from sim.stations.plot import PlotTeam
from sim.stations.sonar_room import NEAR_LAYER_EVERY_S, SonarRoom
from sim.subpatrol import HELD_AGAIN_S, HELD_NEWS_S, HoldDown


def _sea_game(depth=100.0, speed=4.0):
    _, games, _ = _two()
    g = games[0]
    g.world.ais.clear()
    g.world.contacts.clear()
    st = g.boat.state
    st.depth = st.ordered_depth = depth
    st.speed = st.ordered_speed = speed
    g.followed, g.lately, g.suggestion = (), (), None
    g.invalidate_views()
    return g


# --- två råd åt var sitt håll (regel g) -----------------------------------------------------------
def _gave(new, t=1000, axis="course", mark="plot.suggest:S-2", level=Level.LEARN):
    return Followed(axis, new, t, level, mark)


def test_an_opposite_advice_waits_a_moment_whatever_its_place_in_the_plan():
    g = _task_game()
    north, south = g._parts("kurs 010"), g._parts("kurs 200")
    w = apart(Level.MISSION, south, [_gave(10.0)], [], 1004, "plot.suggest", mark="off.suggest.duel_search")
    assert w.rule == "apart" and w.why == "plot.suggest" and w.until == 1000 + APART_S
    assert apart(Level.MISSION, north, [_gave(10.0)], [], 1004, mark="off.suggest.duel_search") is None       # samma håll
    assert apart(Level.MISSION, south, [_gave(10.0)], [], 1000 + APART_S, mark="off.suggest.duel_search") is None
    assert apart(Level.LEARN, south, [_gave(10.0)], [], 1004, mark="plot.suggest:S-3") is None                # nästa ben
    for level in (Level.ORDER, Level.SAVE, Level.ESCAPE):
        assert apart(level, south, [_gave(10.0)], [], 1004, mark="nav.suggest.land") is None
    assert apart(Level.LEARN, south, [_gave(10.0)], [], 1004, ANY, mark="sonar.baffles.clear") is None        # tillbaka efter lyssningen
    assert apart(Level.MISSION, south, [_gave(10.0)], [], 1004, deadline=2000, mark="radio.prewarn") is None  # sambandstiden stänger
    news = Concern(Level.MISSION, "order", 1002)                                                              # staben har ändrat sig
    assert apart(Level.MISSION, south, [_gave(10.0)], [news], 1004, mark="nav.suggest.task") is None
    step = Concern(Level.MISSION, "step", 1002, step=Step("posten"))                                          # ett steg är ingen nyhet
    assert apart(Level.MISSION, south, [_gave(10.0)], [step], 1004, mark="nav.suggest.task") is not None


def test_the_edge_of_the_sea_does_not_wait_when_a_danger_is_near(monkeypatch):
    """Sonar bad om en lyssningsgir mot kanten, och navigatören teg i 106 s med ett örlogsfartyg nära (norska krig frö 1)."""
    g = _sea_game()
    g.lately = (_gave(180.0, g.now - 5, mark="sonar.suggest.clear_baffles"),)
    for why, waits in ((None, True), ("ship", False), ("hunted", False)):
        monkeypatch.setattr(g, "danger_now", lambda deep=False, why=why: why)
        assert (g.advice_wait("kurs 000", Level.MISSION, mark="nav.suggest.area") is not None) == waits
        assert g.advice_wait("kurs 000", Level.MISSION, mark="off.suggest.duel_search").rule == "apart"


def test_the_opening_overhead_does_not_wait_for_the_way_just_advised():
    """"Stanna här, öppet vatten ovanför" väntade på navigatörens egen fart, och öppningen var förbi (nord3 krig frö 2)."""
    g = _sea_game()
    g.lately = (_gave(5.0, g.now - 31, "speed", "nav.suggest.still"), _gave("råkplatsen 1", g.now - 31, mark="nav.suggest.still"))
    for mark, level in (("nav.suggest.stop_here", Level.LEARN), ("nav.suggest.station_stop", Level.MISSION)):
        assert g.advice_wait("vak", level, mark=mark) is None
    assert g.advice_wait("vak", Level.LEARN, mark="nav.suggest.fix_vak").rule == "apart"


def test_the_game_remembers_the_advice_just_given_only_in_the_world():
    from sim.reports import Report
    for g, kept in ((_sea_game(), True), (_task_game(), False)):
        g.lately = ()
        g._deliver(Report(g.now, "plottet", "plot.suggest", {
            "designation": "S-2", "course": 10, "turn": 60, "side": "styrbord", "quality": 1, "first": True, "order": "kurs 010", "made_t": g.now,
            "advice": {"by": "PlotTeam", "key": "leg", "level": 4, "follows": "", "deadline": None, "needed": False, "about": "",
                       "mark": "plot.suggest:S-2", "before": [None, None]}}, role="plot", kind="suggest"))
        assert bool(g.lately) == kept
        w = g.advice_wait("kurs 190", Level.MISSION, mark="off.suggest.duel_search")
        assert (w is not None and w.rule == "apart") == kept


# --- faror utan råd -------------------------------------------------------------------------------
def test_the_layer_is_advised_when_known_destroyers_ping_close_by():
    """Rådet kom bara för en ny pingare: på 25 meter mitt bland kända jagare sade ingen något (duell krig frö 6 och 13)."""
    g = _sea_game(depth=25.0)
    sonar, layer = g.station(SonarRoom), g.world.env.layer_depth
    assert layer is not None and layer > 30
    g.world.time += 10 - g.now % 10
    assert not _types(sonar, sonar._near_pinger_watch)
    sonar._ping_levels = [(g.now - 5, 160.0)]
    sonar._suggested["layer"] = g.now - 1000                        # rådet gavs, vi gick ned och är uppe igen
    sonar._under_layer_t = g.now - 2000
    assert not _types(sonar, sonar._near_pinger_watch)              # inte uppe igen sedan dess: som förut
    sonar._under_layer_t = g.now - 300
    assert g.now - sonar._suggested["layer"] >= NEAR_LAYER_EVERY_S
    assert _types(sonar, sonar._near_pinger_watch) == ["sonar.suggest.layer"]


def test_not_down_under_the_layer_while_the_errand_at_the_masts_is_going_on(monkeypatch):
    g = _sea_game(depth=17.0)
    sonar = g.station(SonarRoom)
    g.world.time += 10 - g.now % 10
    sonar._ping_levels = [(g.now - 5, 160.0)]
    monkeypatch.setattr(sonar, "mast_errand", lambda: True)
    assert not _types(sonar, sonar._near_pinger_watch)


# --- samma råd om och om igen -----------------------------------------------------------------------
def test_no_new_look_at_the_anchorage_when_the_last_one_saw_it_is_too_far(monkeypatch):
    """Fyra titter på en kvart i mörkret, 5 sjömil från ankarplatsen (karibien fred, frö 1 och 2)."""
    from sim.knowledge import Waypoint
    g = _sea_game(depth=17.0)
    off, k = g.station(OfficerStation), g.knowledge
    x, y = g.own_position_estimate()
    k.order_tasks, k.order_tasks_t, k.task_place = frozenset({"foto"}), g.now - 100, "ankarplats 1"
    k.waypoints["ankarplats 1"] = Waypoint("ankarplats 1", x, y + 3.0, 0.1, g.now)
    monkeypatch.setattr(off, "_ship_at_the_anchorage", lambda r: False)
    off._periscope().last_look_t = g.now - 1000
    off._periscope().seen_visibility = (g.now - 1000, 1.2)
    assert not _types(off, off._photo_task_watch)
    off._periscope().seen_visibility = (g.now - 1000, 3.0)
    assert _types(off, off._photo_task_watch) == ["off.suggest.photo_look"]


# --- sonars lyssning och kursen till lasten ---------------------------------------------------------
def test_the_course_to_the_freighter_waits_while_sonar_listens_astern(monkeypatch):
    """Rådet om kursen kom 34 s in i lyssningen akterut (karibien fred frö 2): sonar tar oss själv tillbaka."""
    _, games, th = _two()
    g = games[0]
    _tell(th, g.world, g, th._freight_task(g.world, g.boat, th.assignment(g.boat)))
    off, st = g.station(OfficerStation), g.boat.state
    way = off._freight_way(off._freighter_place(), again=True)
    monkeypatch.setattr(off, "_freight_way", lambda place, again=False: way or (90, 5))
    monkeypatch.setattr(off._sonar(), "listening_astern", lambda: True)
    st.depth = st.ordered_depth = 100.0
    g.followed = (Followed("course", 180.0, g.now - 30, Level.LEARN, "sonar.suggest.clear_baffles:S-1"),)
    assert "off.suggest.freight_course" not in _types(off, off._freighter_watch)
    g.followed = ()
    off._suggested = {}
    assert "off.suggest.freight_course" in _types(off, off._freighter_watch)


# --- B-36 hålls nere ------------------------------------------------------------------------------
def test_the_staff_tells_of_a_boat_held_down_once_in_six_hours():
    from test_epoken import _sea

    from sim.area import AREAS, Event
    from sim.enemy import DestroyerAI
    sea, games, th = _sea()
    w = sea.world
    for _ in range(30):
        for g in games:
            g.tick()
    dd = next(ai for g in th.patrols for ai in g.ais if isinstance(ai, DestroyerAI))
    sp = next(p for p in AREAS["karibien"].subs if p.kind == "foxtrot")
    b36 = th.subs.enter(w, Event(w.time, "ubåt", sp.name, 0.5, stay_s=20 * 3600), sp)
    subs, told = th.subs, []
    subs.news, subs.holds = [], []

    def held(t):
        w.time = t
        subs.holds = [HoldDown(b36, dd, dd.roe, t + 3600, (30.0, 30.0), t - HELD_NEWS_S, (30.0, 30.0))]
        subs._holds(w, [], None)
        told.append(len(subs.news))
        subs.news, subs.holds = [], []
    first = w.time + 1000
    for t in (first, first + 3600, first + HELD_AGAIN_S - 60, first + HELD_AGAIN_S):
        held(t)
    assert told == [1, 0, 0, 1]
    assert w.mission["b36_held"] == 4


# --- plottets ben ----------------------------------------------------------------------------------
def test_the_same_leg_is_not_asked_for_again_for_the_next_contact():
    """"Kurs 165" fyra gånger på 16 minuter för S-1, S-2, S-3 och S-4, fast kaptenen sagt nej (norska frö 1)."""
    g = _sea_game()
    plot, st = g.station(PlotTeam), g.boat.state
    st.ordered_course = 105.0
    assert not plot._leg_worn(165.0)
    plot._legs_given = ((g.now - 300, 165.0, 105.0),)
    assert plot._leg_worn(165.0) and not plot._leg_worn(45.0)       # inte följt: ett annat ben får komma
    g.world.time += DECLINED_S
    assert not plot._leg_worn(165.0)
    plot._legs_given = ((g.now - 900, 165.0, 45.0),)                # följt, och vi gick vidare
    assert not plot._leg_worn(165.0)
    plot._legs_given = tuple((g.now - t, 165.0, 45.0) for t in (2400, 1500, 600))
    assert plot._leg_worn(165.0)                                    # tre gånger på en timme räcker
    plot._legs_given = ()
    st.ordered_speed = 0.0
    assert plot._leg_worn(165.0)                                    # stilla: ett ben ger inget


# --- sonars lyssning akterut -------------------------------------------------------------------------
def _listened(monkeypatch, g):
    sonar, st = g.station(SonarRoom), g.boat.state
    st.course = st.ordered_course = 60.0
    st.speed = st.ordered_speed = CLEAR_KN
    sonar._clear_plan, sonar._clear_asked_t = (60.0, 0.0, 9), g.now - 300
    sonar._clear_t, sonar._clear_known = g.now - 200, set()
    g.knowledge.tracks.clear()
    asked = []
    monkeypatch.setattr(sonar, "suggest", lambda key, type, data, **kw: asked.append(kw["order"]) or True)
    return sonar, st, asked


def test_the_old_speed_is_remembered_when_sonar_heard_something_new(monkeypatch):
    """Något nytt hördes under lyssningen, och ingen bad om farten igen: 4 knop i en halvtimme (karibien fred frö 2)."""
    g = _sea_game()
    sonar, st, asked = _listened(monkeypatch, g)
    monkeypatch.setattr(g.knowledge, "hunted", lambda now, *a: True)
    sonar._clear_listen(st)
    assert not asked and sonar._back_asked == (g.now, 9)
    g.world.time += CLEAR_COOLDOWN_S
    assert not sonar._back_again(st)                                # inte medan de har oss
    monkeypatch.setattr(g.knowledge, "hunted", lambda now, *a: False)
    monkeypatch.setattr(g.knowledge, "threat_held", lambda: False)
    g.boat.sys.propulsion = "turbine"
    assert sonar._back_again(st) and asked == ["fart 9"]


def test_not_back_to_the_course_the_navigator_just_turned_us_from(monkeypatch):
    for area in (False, True):
        g = _sea_game()
        sonar, st, asked = _listened(monkeypatch, g)
        nav = g.station(NavigationStation)
        monkeypatch.setattr(nav, "course_safe", lambda c, *a, **k: True)
        nav._suggested["area"] = g.now - (60 if area else 5000)
        sonar._clear_listen(st)
        assert len(asked) == 1 and ("kurs" in asked[0]) is not area and "fart 9" in asked[0]


# --- farten till rutan, passets rygg, fixen i isen -----------------------------------------------------
def test_the_way_to_the_duel_is_never_asked_for_in_a_speed_that_cavitates(monkeypatch):
    """Åtta knop på 17 meter, maskins "fart 6" 20 s senare, och rådet igen var tionde minut (duellen frö 12)."""
    for depth, kn in ((17.0, 6), (120.0, 8)):
        g = _sea_game(depth=depth, speed=3.0)
        off = g.station(OfficerStation)
        g.knowledge.order_tasks_t = g.now - 5000
        asked = []
        monkeypatch.setattr(off, "_suggest_task", lambda key, type, data, **kw: asked.append((data["speed"], kw["order"])))
        off._duel_go("rutan", 12.0, 90.0, False)
        assert asked == [(kn, f"kurs mot rutan, turbin, fart {kn}")]


def test_not_down_again_right_after_the_ridge(monkeypatch):
    from test_passet import pass_game

    from sim.stations.passage import PassageStation
    for since, down in ((60, False), (HOLD_S, True)):
        g = pass_game("bjorno", 1, "ut")
        ps, st, asked = g.station(PassageStation), g.boat.state, []
        st.depth = st.ordered_depth = 60.0
        ps.deep_m = 200.0
        monkeypatch.setattr(g.knowledge.bathymetry.__class__, "depth_at", lambda self, x, y: 1000.0)
        monkeypatch.setattr(ps, "_off_way", lambda: False)
        ps._suggested["pass_ridge"] = g.now - since
        ps.suggest = lambda key, *a, **kw: asked.append(key) or True
        ps._ridge()
        assert asked == ["pass_deep"] * down


def test_the_way_to_the_next_post_waits_until_the_fix_is_taken():
    """Ned under isen en halv minut in i fixen (nord3 fred frö 2)."""
    from sim.knowledge import Waypoint
    g = _sea_game(depth=17.0)
    nav, k = g.station(NavigationStation), g.knowledge
    x, y = nav.position_estimate()
    k.waypoints["posten 3"] = Waypoint("posten 3", x, y + 5.0, 0.1, g.now)
    nav.tasks["fix"] = object()
    assert not _types(nav, lambda: nav._suggest_task_course("posten 3", 0))
    nav.tasks.clear()
    assert _types(nav, lambda: nav._suggest_task_course("posten 3", 0))


def test_the_cable_waits_when_a_destroyer_pings_within_three_miles(monkeypatch):
    """På 40 meter för långvågen, och jagaren hördes genom skrovet: ingen sade något (linjen frö 11). Med masterna uppe går ärendet klart."""
    for depth, near, asks in ((40.0, True, True), (40.0, False, False), (17.0, True, False)):
        g = _sea_game(depth=depth)
        sonar = g.station(SonarRoom)
        monkeypatch.setattr(sonar, "_up_for_radio", lambda: True)
        sonar._ping_levels = [(g.now - 5, 160.0)] if near else []
        assert _types(sonar, lambda: sonar._suggest_layer("ping")) == ["sonar.suggest.layer"] * asks


def test_a_damaged_boat_goes_as_fast_as_she_can_on_the_crews_advice(monkeypatch):
    """Högst 3,7 knop: ja till "kurs 180, fart 4" gav bara "högsta fart just nu", och rådet kom igen var tjugonde minut (fyrarna frö 12)."""
    g = _sea_game(speed=2.0)
    nav, st = g.station(NavigationStation), g.boat.state
    monkeypatch.setattr(g.boat, "max_speed", lambda: 3.7)
    monkeypatch.setattr(g.scenario, "escape_task", "hem", raising=False)
    assert nav.exit_order(180.0, 2.0) == ("kurs 180, fart 3", 3)
    g.accepting = True                              # kaptenen har sagt ja till rådet
    nav.on_order(SetSpeed(4.0))
    assert st.ordered_speed == 3
    st.ordered_speed = 3.0
    assert nav.exit_order(180.0, 2.0) == ("kurs 180", None)
    st.ordered_speed, g.accepting = 2.0, False
    g.command("fart 5")
    assert st.ordered_speed == 2                    # kaptenens egen order: han får veta gränsen och väljer själv


def test_the_old_speed_waits_while_the_cable_is_out(monkeypatch):
    """Sonar bad om 7 knop, och en minut senare bad radion om 3 för flytkabeln (clyde krig frö 1, norska kris frö 2)."""
    g = _sea_game(depth=40.0)
    sonar, st, asked = _listened(monkeypatch, g)
    monkeypatch.setattr(sonar, "_navigator", lambda: None)
    monkeypatch.setattr(sonar, "_up_for_radio", lambda: True)
    sonar._clear_listen(st)
    assert asked == ["kurs 000, fart 4"] and sonar._back_asked == (g.now, 9)
    g.world.time += CLEAR_COOLDOWN_S
    assert not sonar._back_again(st)
    monkeypatch.setattr(sonar, "_up_for_radio", lambda: False)      # radion är klar
    monkeypatch.setattr(g.knowledge, "threat_held", lambda: False)
    assert sonar._back_again(st) and asked[-1].startswith("fart ")


def test_the_old_speed_is_remembered_with_the_cable_out_and_no_course_back(monkeypatch):
    """Kabeln ute, och navigatören hade bett om en gir medan sonar lyssnade: inget råd, farten glömd och båten kvar i 4 knop."""
    g = _sea_game(depth=40.0)
    sonar, st, asked = _listened(monkeypatch, g)
    monkeypatch.setattr(sonar, "_up_for_radio", lambda: True)
    g.station(NavigationStation)._suggested["area"] = g.now - 60
    sonar._clear_listen(st)
    assert not asked and sonar._back_asked == (g.now, 9)
    g.world.time += CLEAR_COOLDOWN_S
    assert not sonar._back_again(st)
    monkeypatch.setattr(sonar, "_up_for_radio", lambda: False)      # radion är klar
    monkeypatch.setattr(g.knowledge, "threat_held", lambda: False)
    assert sonar._back_again(st) and asked[-1].startswith("fart ")


def test_the_turbine_is_not_asked_for_right_after_the_creeping_motor(monkeypatch):
    for ago, order in ((130, "kurs mot rutan"), (HOLD_S, "kurs mot rutan, turbin, fart 8")):
        g = _sea_game(depth=120.0, speed=3.0)
        off, asked = g.station(OfficerStation), []
        g.knowledge.order_tasks_t = g.now - 5000
        g.followed = [Followed("propulsion", "electric", g.now - ago, Level.LEARN, "eng.suggest.creep")]
        monkeypatch.setattr(off, "_suggest_task", lambda key, type, data, **kw: asked.append(kw["order"]))
        off._duel_go("rutan", 12.0, 90.0, False)
        assert asked == [order]


def test_the_same_look_is_not_asked_for_again_from_the_same_place():
    """Fyra svep på en kvart mot en ankarplats som inte syntes (karibien fred frö 1)."""
    g = _sea_game(depth=17.0)
    off = g.station(OfficerStation)
    assert not off._looked_here(2.1)
    off._photo_look = (g.now, 2.1)
    assert off._looked_here(2.0) and not off._looked_here(1.5)
    g.world.time += PHOTO_AGAIN_S
    assert not off._looked_here(2.1)


def test_the_next_search_leg_waits_after_the_course_to_the_lost_boat():
    """Mot den tappade ubåten på 353, och 2,5 minuter senare sökbenet 070 (norska fred frö 2)."""
    from sim.duellen import DUEL
    from sim.knowledge import Waypoint
    g = _sea_game(depth=120.0, speed=4.0)
    off, k, asked = g.station(OfficerStation), g.knowledge, []
    k.tracks.clear()
    k.order_tasks, k.task_place = frozenset({DUEL}), "rutan"
    k.waypoints["rutan"] = Waypoint("rutan", *g.own_position_estimate(), 0.1, g.now)
    off.suggest = lambda key, *a, **kw: asked.append(key) or True
    g.followed = (Followed("course", 353.0, g.now - 130, Level.MISSION, "off.suggest.duel_chase:S-4"),)
    off._duel_watch()
    assert not asked
    g.followed = (Followed("course", 353.0, g.now - HOLD_S, Level.MISSION, "off.suggest.duel_chase:S-4"),)
    off._duel_watch()
    assert asked == ["duel_search"]


def test_the_search_for_another_opening_stays_at_the_cables_depth(monkeypatch):
    """Radion bad om 40 meter för flytkabeln, och navigatören om 60 en halv minut senare (nord3 krig frö 2)."""
    from sim.stations.radio import RadioStation
    for depth, needs, search in ((40.0, True, 40), (40.0, False, 60), (17.0, True, 60), (60.0, True, 60)):
        g = _sea_game(depth=depth)
        monkeypatch.setattr(g.station(RadioStation), "needs_mast", lambda n=needs: n)
        assert g.station(NavigationStation)._search_depth() == search


def test_among_the_keels_the_search_goes_slowly_and_down_when_the_radio_is_done(monkeypatch):
    """"Fart 5, djup 40" under isen med kölar ned till 45 meter: navigatören tog själv tillbaka rådet 24 sekunder senare (nord3 krig)."""
    from types import SimpleNamespace

    from sim.icemap import IceSoundingObs, Opening
    from sim.stations.navigation.common import SAFE_ICE_DEPTH, VAK_SPEED
    from sim.stations.radio import RadioStation
    g = _sea_game(depth=40.0, speed=0.0)
    nav, st, asked = g.station(NavigationStation), g.boat.state, []
    radio = {"needs": True}
    monkeypatch.setattr(g.station(RadioStation), "needs_mast", lambda: radio["needs"])
    for name, value in (("under_ice", True), ("_keels_below", True), ("best_opening", None), ("near_station", False), ("opening_now", None)):
        monkeypatch.setattr(nav, name, lambda value=value: value)
    monkeypatch.setattr(nav.icemap, "latest", lambda now: SimpleNamespace(usable=False, open=False, thickness=3.0))
    seen = IceSoundingObs(g.now, *nav.position_estimate(), 0.0, 0.1)
    monkeypatch.setattr(nav, "suggest", lambda key, type, data, **kw: asked.append((type, kw["order"])) or True)
    nav.vak, nav._vak_t = Opening(1, seen, seen), g.now
    nav._vak_phase, nav._vak_stopping = "", True
    nav._steer_to_opening()                                         # stilla, och ingen öppning här
    assert asked == [("nav.vak.search", "fart 3, djup 40")]
    st.speed = st.ordered_speed = VAK_SPEED
    nav._ice_advice()
    assert len(asked) == 1 and not nav._search_deeper()              # inget kölråd i den farten, och radion är inte klar
    radio["needs"] = False
    assert nav._search_deeper() and asked[-1] == ("nav.vak.search", f"fart 5, djup {SAFE_ICE_DEPTH}")
    st.ordered_depth = 100.0
    assert nav._search_deeper() and len(asked) == 2                  # redan på väg ned


# --- havets kant (utläggning 13, UT5) ----------------------------------------------------------------
def test_the_edge_still_waits_on_the_advice_that_saves_us(monkeypatch):
    """Undantaget i regel g gällde alla nivåer: navigatören vände tillbaka från kanten sekunderna efter "bara 20 meter vatten framåt"."""
    g = _sea_game()
    monkeypatch.setattr(g, "danger_now", lambda deep=False: "hunted")
    for level, waits in ((Level.SAVE, True), (Level.ESCAPE, True), (Level.MISSION, False), (Level.LEARN, False), (Level.ROUTINE, False)):
        g.lately = (_gave(180.0, g.now - 5, mark="nav.suggest.land", level=level),)
        assert (g.advice_wait("kurs 000", Level.MISSION, mark="nav.suggest.area") is not None) == waits, level


def _at(g, x, y, course):
    nav, st = g.station(NavigationStation), g.boat.state
    nav.est_x, nav.est_y = st.x, st.y = x, y
    st.course = st.ordered_course = float(course)
    return nav


def test_sonars_listening_turn_and_the_plots_leg_stay_inside_the_sea(monkeypatch):
    """Vid östra kanten på väg norrut: giren åt väster, vilken sida sonar och plottet än börjar med, och mitt i havet båda sidorna."""
    from types import SimpleNamespace
    g = _sea_game(speed=8.0)
    size = g.station(NavigationStation).area_nm
    monkeypatch.setattr(NavigationStation, "course_safe", lambda self, c: True)
    sonar, plot, asked = g.station(SonarRoom), g.station(PlotTeam), []
    monkeypatch.setattr(sonar, "suggest", lambda key, type, data, **kw: asked.append(data["course"]) or True)

    def turns(x):
        _at(g, x, size / 2, 0)
        asked.clear()
        t0 = g.world.time
        for i in range(2):                          # sonar börjar med var sin sida
            g.world.time = (t0 // CLEAR_COOLDOWN_S + 4 + i) * CLEAR_COOLDOWN_S
            sonar._clear_plan, sonar._straight_course, sonar._straight_since = None, 0.0, 0
            sonar._baffles_watch()
        legs = [plot._suggest_course(SimpleNamespace(own_maneuvered=False, bearing=b), SimpleNamespace(observations=[])) for b in (90.0, 270.0)]
        return asked[:], legs
    sides, legs = turns(size / 2)
    assert set(sides) == {60, 300} == {round(c) for c in legs}
    sides, legs = turns(size - 1.0)
    assert set(sides) == {300} == {round(c) for c in legs}
    nav = _at(g, 0.2, 0.2, 0)                       # redan ute i hörnet: bara inåt
    assert nav.inside(45.0) and not nav.inside(135.0) and not nav.inside(270.0)
    monkeypatch.setattr(type(g), "escape_nm", property(lambda self: 2.0))      # hemkallade: ut är rätt väg
    assert nav.inside(270.0)


def test_the_way_back_after_listening_does_not_lead_out(monkeypatch):
    g = _sea_game()
    size = g.station(NavigationStation).area_nm
    monkeypatch.setattr(NavigationStation, "course_safe", lambda self, c: True)
    sonar, asked = g.station(SonarRoom), []
    monkeypatch.setattr(sonar, "suggest", lambda key, type, data, **kw: asked.append(data) or True)
    nav = _at(g, size - 1.0, size / 2, 30)
    sonar._clear_plan, sonar._clear_asked_t, sonar._clear_t = (30.0, 90.0, 8), g.now - 200, g.now - 130
    sonar._clear_known = set(g.knowledge.tracks)
    sonar._clear_listen(g.boat.state)
    assert len(asked) == 1 and nav.inside(asked[0].get("course", 0))
