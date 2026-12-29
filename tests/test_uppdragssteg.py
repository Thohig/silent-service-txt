"""Kaptenens fall: starpom dök ifrån fraktfartyget för skiktet. Ett steg i uppdraget som pågår skyddar det som det behöver
(`sim/stations/steps.py`), hur länge det än pågår; en verklig fara går före, och då säger starpom varför och tar upp det igen."""
import pytest

from test_karibiens_uppdrag import _beside, _run, _tell, _two

from sim.acoustics import cavitation_speed
from sim.advice import HOLD_S, Concern, Followed, Level, MastRisk, Step, danger, matches
from sim.events import HuntSigns, ReportDelivered, TasksOrdered
from sim.game import Game
from sim.geo import bearing_to
from sim.knowledge import ContactTrack, Waypoint
from sim.phrases import render
from sim.reports import Quality
from sim.sea import Sea
from sim.stations import FirstOfficer, SonarRoom
from sim.stations.navigation import NavigationStation, SetCourse
from sim.stations.officer import PHOTO_SAFE_NM, OfficerStation
from sim.stations.plot import PlotTeam
from sim.stations.radio import RadioStation
from sim.stations.sonar_room import SonarRoom
from sim.stations.steps import RADAR_NEAR_S, SEEN_S
from sim.stations.trim import ROUGH_LOOK_S, TrimStation
from sim.tma import BearingObs, Solution


def _freight(depth=17.0, xo=True, r=3.0):
    """En båt på periskopdjup r sjömil från fraktfartyget i ordern, utan andra fartyg, och starpom med befälet."""
    sea, games, th = _two()
    w, g = sea.world, games[0]
    w.contacts[:] = [c for c in w.contacts if not c.is_ship]
    w.ais[:] = []
    th.pickets.clear()
    a, _ = _tell(th, w, g, th._freight_task(w, g.boat, th.assignment(g.boat)))
    v = a.task.targets[0]
    _beside(g, v, r)
    v.state.speed = v.state.ordered_speed = 0.0
    st = g.boat.state
    st.depth = st.ordered_depth = depth
    seen: list = []
    g.bus.subscribe(ReportDelivered, lambda e: seen.append(e.report))
    _run(games, sea, 5)
    wp = next((p for n, p in g.knowledge.waypoints.items() if n == g.knowledge.task_place), None)
    assert wp is not None
    wp.x, wp.y, wp.motion = v.state.x, v.state.y, (90.0, 0.0)
    if xo:
        g.command("starpom har befälet")
    # en jagare långt borta som inte har oss: plottet har den, och det är skälet till rådet om skiktet
    g.followed = (Followed("depth", 17.0, g.now - 2 * HOLD_S, Level.MISSION, "off.suggest.freight_up"),)
    g.invalidate_views()
    return sea, games, g, seen


@pytest.mark.parametrize("xo", (True, False))
def test_the_layer_does_not_take_us_from_the_freighter(xo):
    """Titten är beslutad för mer än tio minuter sedan (`HOLD_S`): förut fick djup 120 fram. Också för en kapten med befälet."""
    sea, games, g, seen = _freight(xo=xo)
    step = g.step()
    assert step is not None and step.name == "fraktfartyget" and step.up
    assert g.danger_now() is None
    so = g.station(SonarRoom)
    assert so.precaution() == Level.LEARN
    assert not so.suggest("layer", "sonar.suggest.layer", {"layer": 60, "depth": 120}, order="djup 120", level=so.precaution())
    assert so.waits is not None and so.waits.rule == "step"
    _run(games, sea, 20)
    assert g.boat.state.ordered_depth <= 30


def test_a_real_danger_goes_first_and_the_mission_is_taken_up_again():
    sea, games, g, seen = _freight()
    k, so, xo = g.knowledge, g.station(SonarRoom), g.station(FirstOfficer)
    g.station(OfficerStation)._radar_since = g.now
    so._echo_t = so._echo_last = g.now                  # de har fått eko på oss
    g.invalidate_views()
    assert g.danger_now() == "echo" and so.precaution() == Level.ESCAPE
    assert so.suggest("layer", "sonar.suggest.layer", {"layer": 60, "depth": 120}, order="djup 120", level=Level.ESCAPE)
    _run(games, sea, 15)
    said = next(r for r in seen if r.type == "xo.accept")
    assert said.data["leaves"] == {"name": "fraktfartyget", "why": "echo"}
    assert "Vi lämnar fraktfartyget så länge, de har fått eko på oss." in said.text
    assert g.boat.state.ordered_depth == 120 and xo.left is not None
    so._echo_t = so._echo_last = -10**9
    g.followed = g.lately = ()                          # tio minuter senare
    asked = dict(g.station(OfficerStation)._suggested)
    _run(games, sea, 90)
    back = next(r for r in seen if r.type == "xo.resume")
    assert back.text == "Faran är över. Vi söker upp fraktfartyget igen."
    assert xo.left is None and g.resumed_t > max(asked.values(), default=0) - 1
    assert not k.hunted(g.now)


def test_after_a_danger_the_mission_advice_does_not_wait_for_its_cooldown():
    sea, games, g, _ = _freight()
    off = g.station(OfficerStation)
    ask = dict(order="kurs 200", cooldown=3600, level=Level.MISSION)
    off._suggested["prov"] = g.now - 10
    assert not off.suggest("prov", "off.suggest.freight_up", {"range": 2.0}, **ask)
    g.resumed_t = g.now
    assert not off.suggest("prov", "off.suggest.freight_up", {"range": 2.0}, **{**ask, "level": Level.LEARN})
    assert off.suggest("prov", "off.suggest.freight_up", {"range": 2.0}, **ask)


def test_starpom_says_no_for_the_mission_and_rings_for_the_bottom(monkeypatch):
    """Ett råd som gavs innan steget började: kort nej. Botten utan en fara är att ge upp uppdraget: han ringer."""
    sea, games, g, seen = _freight()
    xo = g.station(FirstOfficer)
    said: list = []
    monkeypatch.setattr(xo, "say", lambda type, data=None, **kw: said.append((type, data)))

    class R:
        alarm, role, speaker, type, text = False, "sonar", "Sonar (Ivanov)", "sonar.suggest.layer", ""
        data = {"order": "djup 120", "depth": 120, "layer": 60}
    g.suggestion_advice = {"level": int(Level.LEARN), "mark": "sonar.suggest.layer"}
    assert xo.on_suggestion(R)
    assert said == [("xo.decline", {"who": "Sonar", "proposed": "djup 120", "why": "step", "name": "fraktfartyget"})]
    R.type, R.data = "nav.suggest.settle", {"order": "botten"}
    g.suggestion_advice = {"level": int(Level.ESCAPE), "mark": "nav.suggest.settle"}
    assert not xo.on_suggestion(R)
    assert xo.pending[-1]["step"] == "fraktfartyget" and not g.boat.sys.settle


def test_hunted_there_is_no_step():
    _, _, g, _ = _freight()
    g.bus.publish(HuntSigns(g.now, "prov"))
    g.invalidate_views()
    assert g.step() is None and g.danger_now() == "hunted"


def test_the_captain_who_goes_elsewhere_has_no_step():
    """Vägen är ett steg bara när vi går den: kaptenens egen kurs bort ger inget som håller råden."""
    sea, games, g, _ = _freight(r=12.0, xo=False)
    b = g.step()
    nav = g.station(NavigationStation)
    way = nav.own.state.ordered_course if b is None else b.way
    g.command(f"kurs {round(way + 180) % 360:03d}")
    _run(games, sea, 2)
    assert g.step() is None


def test_what_starpom_left_is_saved():
    sea, _, g, _ = _freight()
    g.station(FirstOfficer).left = ("fraktfartyget", g.now)
    g.resumed_t = 77
    h: Game = Sea.from_state(sea.to_state()).games[0]
    assert h.station(FirstOfficer).left == ("fraktfartyget", g.now) and h.resumed_t == 77


# --- granskningen av steget: platsen hålls tills uppgiften där är gjord ------------------------------------------------------
def _placed(kind, r, course=0.0, motion=None, xo=True):
    """En båt på väg mot en plats rakt norrut, r sjömil bort, i ett tomt hav, och starpom med befälet."""
    sea, games, th = _two()
    g, k = games[0], games[0].knowledge
    sea.world.contacts[:], sea.world.ais[:] = [], []
    th.pickets.clear()
    st = g.boat.state
    st.depth = st.ordered_depth = 60.0
    st.course = st.ordered_course = course
    st.speed = st.ordered_speed = 5.0
    g.bus.publish(TasksOrdered(g.now, (kind,) if kind in ("anfall", "foto") else ("rapport", kind), "staben"))
    ex, ey = g.own_position_estimate()
    k.waypoints["platsen"] = Waypoint("platsen", ex, ey + r, 0.5, g.now, motion=motion)
    k.task_place = "platsen"
    seen: list = []
    g.bus.subscribe(ReportDelivered, lambda e: seen.append(e.report))
    if xo:
        g.command("starpom har befälet")
    g.invalidate_views()
    return sea, games, g, seen


@pytest.mark.parametrize("kind, r", (("foto", 1.8), ("fyrar", 1.8), ("bevakning", 2.8), ("rapport", 20.0), ("anfall", 11.0)))
def test_the_place_is_held_until_the_task_is_done(kind, r):
    """Vägen gäller också nära platsen, och när vi redan är på väg bort: förut bröt ett ben den, och sedan skyddade inget."""
    motion = (270.0, 3.0) if kind in ("rapport", "anfall") else None
    _, _, g, _ = _placed(kind, r, motion=motion)
    off, nav = g.station(OfficerStation), g.station(NavigationStation)
    for course in (0.0, 90.0, 180.0):
        g.boat.state.ordered_course = course
        g.invalidate_views()
        step = g.step()
        assert step is not None and step.way is not None
        assert step.breaks(g._parts("kurs 180"), 60.0) and step.breaks(g._parts("kurs mot vrak 1"), 60.0)
        assert not step.breaks(g._parts("kurs 350"), 60.0) and not step.breaks(g._parts("kurs mot platsen"), 60.0)
        assert g.advice_wait("kurs 180", Level.LEARN).rule == "step"
    nav.course_set_t = g.now - 10_000
    assert off.task_waits() is not None and not any(p.type == "nav.suggest.search" for p in nav.idle_proposals())


def test_without_a_task_the_search_leg_comes_as_before():
    _, _, g, _ = _placed("foto", 1.8)
    nav = g.station(NavigationStation)
    nav.course_set_t = g.now - 10_000
    g.knowledge.order_tasks = frozenset({"patrull"})
    g.invalidate_views()
    assert any(p.type == "nav.suggest.search" for p in nav.idle_proposals())


def test_a_place_that_moved_too_long_ago_is_let_go():
    _, _, g, _ = _placed("rapport", 20.0, motion=(270.0, 3.0))
    off, wp = g.station(OfficerStation), g.knowledge.waypoints["platsen"]
    assert off.task_waits() is not None
    wp.t -= 4 * 3600
    g.invalidate_views()
    assert off.task_waits() is None and g.step() is None


def test_the_captains_own_course_away_is_his():
    """Kaptenen styr själv bort: ingen väg att skydda. Besättningens kurs bort är inget sådant beslut."""
    sea, games, g, _ = _placed("foto", 12.0, xo=False)
    g.command("kurs 180")
    assert g.step() is None
    g.command("kurs 170", by="starpom")
    assert g.step() is not None and g.step().way is not None
    g.command("kurs 180")
    g.bus.publish(TasksOrdered(g.now + 1, ("foto",), "staben"))      # en ny order: hans kurs gällde den gamla
    g.invalidate_views()
    assert g.step() is not None


@pytest.mark.parametrize("how", ["on_bottom", "settle"])
def test_on_the_bottom_plot_asks_for_no_leg(how):
    """Clyde, frö 52: "ett nytt ben, kurs 254" och "Jest" medan båten låg på botten."""
    _, _, g, _ = _placed("patrull", 4.0)
    plot = g.station(PlotTeam)
    tr = ContactTrack("S-9", g.now, "jagare, amerikansk", Quality.GOD)
    assert not plot._leg_blocked(tr)
    setattr(g.boat.sys, how, True)
    assert plot._leg_blocked(tr)


def test_the_ships_at_the_anchorage_get_no_leg():
    _, _, g, _ = _placed("foto", 4.0)
    plot = g.station(PlotTeam)
    tr = g.knowledge.tracks["S-9"] = ContactTrack("S-9", g.now, "fartyg till ankars", Quality.GOD)
    assert plot._leg_blocked(tr)
    g.knowledge.order_tasks = frozenset({"patrull"})
    assert not g.station(OfficerStation).photo_waits(tr)


def test_a_far_ship_does_not_stop_the_way_back():
    """Ett ytfartyg någonstans i plottet: förut sade navigatören inget om vägen tillbaka, och båten gick från fyrarna."""
    _, _, g, _ = _placed("fyrar", 4.0, course=180.0)
    g.knowledge.tracks["S-9"] = ContactTrack("S-9", g.now, "ytfartyg", Quality.OSAKER)
    g.invalidate_views()
    nav = g.station(NavigationStation)
    nav._task_watch()
    assert "task_platsen" in nav._suggested


@pytest.mark.parametrize("xo", (True, False))
def test_only_starpom_is_told_the_way_back_to_a_moving_target(xo):
    _, _, g, _ = _placed("rapport", 20.0, course=180.0, motion=(270.0, 3.0), xo=xo)
    nav = g.station(NavigationStation)
    nav._task_watch()
    assert ("task_platsen" in nav._suggested) == xo


@pytest.mark.parametrize("motion", ((270.0, 3.0), (200.0, 14.0), (270.0, 14.0)))
def test_the_step_keeps_the_navigators_course_to_a_moving_target(motion):
    """Steget räknade mötet för sig, i en annan fart än navigatören: hans rätta kurs kunde dömas som en omväg, och rådet upprepas."""
    _, _, g, _ = _placed("rapport", 20.0, motion=motion)
    nav, st = g.station(NavigationStation), g.boat.state
    c = nav.course_to("platsen")
    st.course = st.ordered_course = float(c)
    g.invalidate_views()
    assert g.step() is not None and g.step().way == c and not g.step().breaks([SetCourse(c)], st.ordered_depth)
    nav._task_watch()
    assert "task_platsen" not in nav._suggested
    nav.captains_course = (g.now, nav.est_x, nav.est_y)         # kaptenen gav den själv (`kurs mot platsen`): inte ett annat håll
    assert g.station(OfficerStation)._elsewhere(*g.knowledge.waypoints["platsen"].at(g.now), c) is False


@pytest.mark.slow
@pytest.mark.parametrize("why", ("hunted", "torpedo"))
def test_the_hunt_and_the_torpedo_leave_the_mission_and_it_is_resumed(why):
    sea, games, g, seen = _freight()
    k, xo = g.knowledge, g.station(FirstOfficer)
    xo.logged_out = True
    if why == "hunted":
        g.bus.publish(HuntSigns(g.now, "prov"))
    else:
        k.torpedo_t = g.now
    g.invalidate_views()
    assert g.step() is None and g.mission_step() is not None and g.danger_now() == why
    off = g.station(OfficerStation)
    ask = dict(order="djup 220", level=Level.SAVE if why == "torpedo" else Level.ESCAPE, alarm=True)
    assert off.suggest("prov", "off.suggest.down", {"depth": 220, "reason": "Provet."}, **ask)
    _run(games, sea, 15)
    said = [r for r in seen if r.type == "xo.accept" and "leaves" in r.data]
    assert [r.data["leaves"] for r in said] == [{"name": "fraktfartyget", "why": why}]
    assert xo.left[0] == "fraktfartyget"
    k.hunt_t = k.torpedo_t = -10**9
    g.followed = ()
    for st in g.stations:
        if hasattr(st, "_echo_t"):
            st._echo_t = st._echo_last = -10**9
    _run(games, sea, 45 * 60)
    assert any(r.type == "xo.resume" for r in seen) and xo.left is None


def test_he_says_when_we_can_go_up_again():
    sea, games, g, seen = _freight(depth=120.0)
    xo, off = g.station(FirstOfficer), g.station(OfficerStation)
    xo.left = ("fraktfartyget", g.now)
    off.mast_risks = lambda: [MastRisk("hunted", g.now)]
    g.followed = ()
    _run(games, sea, 90)
    back = next(r for r in seen if r.type == "xo.resume")
    assert back.data["minutes"] >= 8 and f"Upp till masterna går vi tidigast om {back.data['minutes']} minuter." in back.text


def test_what_he_left_is_forgotten_with_the_captain_and_when_it_is_done(monkeypatch):
    sea, games, g, seen = _freight()
    xo = g.station(FirstOfficer)
    xo.left = ("fraktfartyget", g.now)
    g.command("jag har befälet")
    _run(games, sea, 60)
    assert not xo.in_command and xo.left is None
    g.command("starpom har befälet")
    xo.left = ("fraktfartyget", g.now)
    monkeypatch.setattr(OfficerStation, "task_left", lambda self: False)
    g.followed = ()
    _run(games, sea, 90)
    assert xo.left is None and not any(r.type == "xo.resume" for r in seen)


def test_a_patrol_boat_seen_without_a_solution_is_a_danger():
    """Periskopet såg henne på 2,7 sjömil, plottet har inget avstånd: förut ingen fara, och vi låg kvar uppe. Okänt avstånd: också."""
    _, _, g, _ = _placed("foto", 3.0)
    k, off = g.knowledge, g.station(OfficerStation)
    ex, ey = g.own_position_estimate()

    def track(label, nm, age=0):
        obs = [BearingObs(g.now - age, 90.0, 1.0, ex, ey, 0.0, range_nm=nm, source="periskop")] if nm else []
        k.tracks["S-9"] = ContactTrack("S-9", g.now - age, label, Quality.GOD, obs)
        g.invalidate_views()
        return g.danger_now()
    assert track("patrullbåt, amerikansk", 2.7) == "ship" and off.precaution() == Level.ESCAPE
    assert off.warship_close(PHOTO_SAFE_NM) == "S-9"
    assert track("patrullbåt, amerikansk", 9.0) is None and off.precaution() == Level.LEARN
    assert track("patrullbåt, amerikansk", 9.0, age=900) is None
    assert track("patrullbåt, amerikansk", 9.0, age=3600) is None       # sedd en gång för en timme sedan: förut en fara resten av patrullen
    assert track("jagare, amerikansk", None) == "ship"
    assert track("fartyg till ankars", 2.0) is None and track("ytfartyg", None) is None


def test_the_photos_wait_for_the_patrol_boat():
    _, _, g, _ = _placed("foto", 3.0)
    off = g.station(OfficerStation)
    off._photo_task_watch()
    assert "photo_up" in off._suggested
    off._suggested.clear()
    ex, ey = g.own_position_estimate()
    g.knowledge.tracks["S-9"] = ContactTrack("S-9", g.now, "patrullbåt, amerikansk", Quality.GOD,
                                             [BearingObs(g.now, 90.0, 1.0, ex, ey, 0.0, range_nm=2.0, source="periskop")])
    g.invalidate_views()
    off._photo_task_watch()
    assert "photo_up" not in off._suggested and "photo_down" not in off._suggested
    g.boat.state.depth = g.boat.state.ordered_depth = 17.0
    off._photo_task_watch()
    assert "photo_down" in off._suggested


def test_a_designation_is_matched_whole():
    step = Step("prov", way=90.0, speed=5.0, serves=("plot.suggest:S-2", "sonar.suggest.clear_baffles"))
    c = [Concern(Level.MISSION, "step", 0, step=step)]
    assert danger(Level.LEARN, [SetCourse(270)], 17.0, c, mark="plot.suggest:S-2") is None
    assert danger(Level.LEARN, [SetCourse(270)], 17.0, c, mark="plot.suggest:S-21").rule == "step"
    assert matches("sonar.suggest.clear_baffles", step.serves) and not matches("", step.serves)


def test_nothing_but_danger_stops_the_report_while_it_is_sent():
    """Provköraren: fraktfartyget var fotograferat och rapporten på väg ut, och sonars djup 120 avbröt sändningen."""
    _, _, g, _ = _freight()
    off, radio = g.station(OfficerStation), g.station(RadioStation)
    g.knowledge.waypoints.clear()
    g.knowledge.tracks.clear()
    g.invalidate_views()
    assert g.step() is None or not g.step().up
    radio.tx_done_t = g.now + 50
    g.invalidate_views()
    assert off.step_now().name == "rapporten"
    assert g.advice_wait("djup 120", Level.LEARN).rule == "step" and g.advice_wait("djup 120", Level.ESCAPE) is None


def test_the_speed_comes_back_after_listening_when_the_old_course_leads_away():
    """Lyssnat akterut, och den gamla kursen går bort från platsen: rådet väntade på steget, och båten blev kvar i 4 knop."""
    _, _, g, _ = _placed("foto", 12.0, course=90.0)
    sonar, st = g.station(SonarRoom), g.boat.state
    st.speed = st.ordered_speed = 4.0
    sonar._clear_plan, sonar._clear_t, sonar._clear_asked_t = (90, 180.0, 8), g.now - 10_000, g.now - 10_000
    sonar._clear_known = set(g.knowledge.tracks)
    sonar._clear_listen(st)
    assert "baffles_back" in sonar._suggested
    said = [r for r in g.queue.queued() if r.type == "sonar.baffles.clear"]
    assert [r.data["order"] for r in said] == ["fart 8"]


# --- den andra granskningen: vad som är nära, hur länge, och vad starpom säger -------------------------------------------------
def _ship(g, label, nm, age=0, held=True, quality=Quality.GOD):
    """Ett örlogsfartyg i plottet med en lösning rakt österut, stilla, senast hört för `age` sekunder sedan."""
    ex, ey = g.own_position_estimate()
    t = g.now - age
    sol = Solution(t, t, (ex + nm, ey, 0.0, 0.0), ex + nm, ey, 0.0, 0.0, nm, 90.0, 0.2, 5.0, 1.0, quality, 20, 1200, True, 0.5)
    g.knowledge.tracks["S-9"] = tr = ContactTrack("S-9", t, label, Quality.GOD, [BearingObs(t, 90.0, 1.0, ex, ey, 0.0)], solution=sol, held=held)
    g.invalidate_views()
    return tr


def test_a_warship_sonar_lost_is_still_there_for_a_while():
    """Sonar tappade patrullbåten på 1,1 sjömil, och samma sekund var hon ingen fara: starpom gick upp en minut senare."""
    _, _, g, _ = _placed("foto", 3.0)
    off = g.station(OfficerStation)
    _ship(g, "patrullbåt, amerikansk", 1.1, age=60, held=False)
    assert off.warship_close(PHOTO_SAFE_NM) == "S-9" and g.danger_now() == "ship"
    off._photo_task_watch()
    assert "photo_up" not in off._suggested
    _ship(g, "patrullbåt, amerikansk", 8.0, age=60, held=False)
    assert g.danger_now() is None
    _ship(g, "patrullbåt, amerikansk", 1.1, age=SEEN_S + 60, held=False)
    assert g.danger_now() is None
    tr = _ship(g, "jagare, amerikansk", 1.1, age=60, held=False)
    tr.sunk_t = g.now
    assert g.danger_now() is None


def test_a_solution_that_starts_over_does_not_move_her_away():
    """I krig, frö 3: jagaren på 0,8 sjömil enligt en god lösning girade, plottet började om med en gissning på 7, och starpom gick upp."""
    _, _, g, _ = _placed("foto", 3.0)
    off = g.station(OfficerStation)
    _ship(g, "jagare, amerikansk", 0.8)
    off._keep_near()
    _ship(g, "jagare, amerikansk", 7.0, quality=Quality.DALIG)
    off._keep_near()
    assert off.warship_close(PHOTO_SAFE_NM) == "S-9"
    _ship(g, "jagare, amerikansk", 7.0)             # en lösning som duger säger något annat
    off._keep_near()
    assert off.warship_close(PHOTO_SAFE_NM) is None


def test_the_way_down_also_from_twenty_five_meters():
    """Trimmaren tog oss till 25 meter för sjöns skull, och där föreslog ingen vägen ned för patrullbåten."""
    _, _, g, _ = _placed("foto", 3.0)
    off, st = g.station(OfficerStation), g.boat.state
    st.depth = st.ordered_depth = 25.0
    _ship(g, "patrullbåt, amerikansk", 1.0)
    off._photo_task_watch()
    assert "photo_down" in off._suggested


def test_near_a_warship_the_masts_are_not_the_step():
    """Steget "fotograferingen" höll sonars djup 120 medan patrullbåten var en sjömil bort. Uppdraget väntar ändå kvar (`mission_step`)."""
    _, _, g, _ = _placed("foto", 3.0)
    g.boat.state.depth = g.boat.state.ordered_depth = 17.0
    g.invalidate_views()
    assert g.step().up and g.advice_wait("djup 120", Level.LEARN).rule == "step"
    _ship(g, "patrullbåt, amerikansk", 2.0)
    assert not g.step().up and g.mission_step().up and g.advice_wait("djup 120", Level.LEARN) is None


def _layer_advice(g, cause):
    """Sonars råd om skiktet för `cause`, med skiktet på 50 meter: (givet eller släppt, sagt)."""
    so = g.station(SonarRoom)
    so.layer_depth = lambda: 50.0
    so._layer_told = None
    done = so._suggest_layer(cause)
    return done, "layer" in so._suggested


def test_the_layer_for_a_merchant_waits_while_the_photo_is_taken():
    """Karibien i fred, frö 362: under svepet mot ankarplatsen såg periskopet en patrullbåt på 4,4 sjömil, steget släppte masterna, och
    sonars råd som väntat kom: "S-1 är ny … djup 110", om fraktfartyget under sovjetisk flagg. Åtta minuter senare bad vakthavande om
    periskopdjup igen. Det som inte är ett hot väntar på steget (`_layer_waits`); patrullbåten är vakthavandes sak."""
    _, _, g, _ = _placed("foto", 3.0, xo=False)
    st = g.boat.state
    st.depth = st.ordered_depth = 17.0
    _ship(g, "patrullbåt, amerikansk", 4.4)
    t = g.now
    g.knowledge.tracks["S-1"] = ContactTrack("S-1", t, "handelsfartyg, sovjetiskt", Quality.GOD, [BearingObs(t, 216.0, 1.0, 0.0, 0.0, 0.0)])
    g.invalidate_views()
    assert not g.step().up and g.mission_step().up and g.danger_now() == "ship"
    so = g.station(SonarRoom)
    done, said = _layer_advice(g, "S-1")
    assert not done and not said and so._layer_waits()
    st.ordered_depth = 60.0                         # vakthavandes väg ned är följd: då väntar inget på masterna
    assert not so._layer_waits()


@pytest.mark.parametrize("cause", ("S-9", "ping"))
def test_a_threat_or_a_near_pinger_takes_us_under_the_layer_also_then(cause):
    """Det verkliga hotet går före som förut: patrullbåten själv som ny kontakt, eller någon som pingar nära."""
    _, _, g, _ = _placed("foto", 3.0, xo=False)
    st = g.boat.state
    st.depth = st.ordered_depth = 17.0
    _ship(g, "patrullbåt, amerikansk", 4.4)
    done, said = _layer_advice(g, cause)
    assert done and said


def test_a_very_strong_radar_is_a_warship_near():
    """Radarn var mycket stark, ned, och efter tio minuter "Faran är över" med fartyget på 1,2 sjömil."""
    _, _, g, _ = _placed("foto", 3.0)
    off = g.station(OfficerStation)
    off._note_radar(True)
    assert off.warship_close(PHOTO_SAFE_NM) == "" and g.danger_now() == "ship"
    off._photo_task_watch()
    assert "photo_up" not in off._suggested
    t, x, y = off._radar_at
    off._radar_at = (g.now - RADAR_NEAR_S - 1, x, y)
    assert not off.radar_near()
    off._radar_heard_t = g.now - 3000               # samma radar en gång till: dubbelt så länge
    off._note_radar(True)
    off._radar_at = (g.now - RADAR_NEAR_S - 1, x, y)
    assert len(off._radar_times) == 2 and off.radar_near()
    off._radar_at = (g.now - 60, x + 6.0, y)        # vi har gått därifrån
    assert not off.radar_near()
    off._radar_at = (g.now - 60, x, y)
    off._note_radar(False)                          # uppe igen, och den är svagare
    assert not off.radar_near() and g.danger_now() is None


def test_the_way_back_waits_for_the_ship_but_not_as_long_as_the_masts():
    """Hon var nära nyss: vägen tillbaka väntar (i krig gick starpom tillbaka fem minuter efter radarn, och patrullbåten sänkte oss). Har ingen
    sett eller hört henne på tjugo minuter går vi tillbaka på djupet, medan masterna väntar längre på radarn."""
    _, _, g, _ = _placed("foto", 4.0, course=180.0)
    nav, off = g.station(NavigationStation), g.station(OfficerStation)
    tr = _ship(g, "patrullbåt, amerikansk", 2.0, age=60, held=False)
    nav._task_watch()
    assert "task_platsen" not in nav._suggested
    g.knowledge.tracks.pop(tr.designation)
    off._note_radar(True)
    x, y = off._radar_at[1:]
    off._radar_at = (g.now - 600, x, y)
    nav._task_watch()
    assert "task_platsen" not in nav._suggested
    off._radar_at = (g.now - SEEN_S - 1, x, y)
    assert g.danger_now() == "ship"
    nav._task_watch()
    assert "task_platsen" in nav._suggested


def test_the_bottom_waits_when_a_ship_is_only_near():
    """Ett örlogsfartyg inom fem sjömil som inte har oss: djupet räcker, botten är att ge upp uppdraget. Ekot är något annat."""
    _, _, g, _ = _placed("foto", 3.0)
    nav, so = g.station(NavigationStation), g.station(SonarRoom)
    _ship(g, "patrullbåt, amerikansk", 2.8)
    assert g.danger_now() == "ship" and nav._hide_level() == Level.LEARN
    assert g.advice_wait("botten", nav._hide_level()).rule == "step"
    so._echo_t = so._echo_last = g.now
    g.invalidate_views()
    assert g.danger_now() == "echo" and nav._hide_level() == Level.ESCAPE and g.advice_wait("botten", Level.ESCAPE) is None


def test_the_way_round_a_shoal_is_not_stopped_by_the_step(monkeypatch):
    """Stilla före ett grund: kursen runt det går mer än 60 grader från vägen, och båten blev liggande."""
    _, _, g, _ = _placed("foto", 12.0)
    nav, st = g.station(NavigationStation), g.boat.state
    st.speed = st.ordered_speed = 0.0
    nav._lifted_t, nav._halted_t, nav._own_stop = -1, 0, False
    monkeypatch.setattr("sim.stations.navigation.bottom.HALTED_ASK_S", -1)
    monkeypatch.setattr(nav, "keeps_depth", lambda *a, **kw: False)
    monkeypatch.setattr(nav, "_deep_turn", lambda: 170)
    g.invalidate_views()
    assert g.step().breaks(g._parts("kurs 170, fart 4"), 60.0)
    nav._lifted_watch()
    assert "lifted" in nav._suggested


def test_he_does_not_say_he_takes_up_a_freighter_that_is_gone():
    """"Vi tar upp fraktfartyget igen", och det gick ifrån oss: inget råd kom, och båten gick bort i 13 knop."""
    sea, games, g, seen = _freight(depth=220.0, r=9.0)
    xo, off, wp = g.station(FirstOfficer), g.station(OfficerStation), g.knowledge.waypoints[g.knowledge.task_place]
    wp.motion = (bearing_to(*g.own_position_estimate(), wp.x, wp.y), 14.0)     # rakt bort, fortare än vi når
    g.boat.state.ordered_speed = 13.0
    g.invalidate_views()
    assert not off.freight_open()
    xo.left = ("fraktfartyget", g.now)
    g.followed = ()
    _run(games, sea, 120)
    back = next(r for r in seen if r.type == "xo.resume")
    assert back.data["gone"] and "Vi hinner inte ikapp det." in back.text
    assert any(r.type == "off.suggest.freight_slow" for r in seen) and g.boat.state.ordered_speed == 5.0
    assert not any(r.type == "off.freight.gone" for r in seen)


def test_the_freighter_that_drew_away_is_caught_on_the_turbine():
    """I tyst fart finns ingen väg, på djupet i 12 knop finns det en."""
    _, _, g, _ = _freight(depth=17.0, r=3.0, xo=False)
    off, st, wp = g.station(OfficerStation), g.boat.state, g.knowledge.waypoints[g.knowledge.task_place]
    wp.motion = (bearing_to(*g.own_position_estimate(), wp.x, wp.y), 8.0)
    place = off._freighter_place()
    assert off._freight_way(place) is None
    st.depth = st.ordered_depth = 220.0
    course, speed = off._freight_way(place)
    assert 9 < speed <= 14 and speed < cavitation_speed(220.0)
    assert not off._chase(0.0, 20.0, 0.0, 8.0, 14), "för långt bort"


def test_the_watch_says_when_the_freighters_place_is_too_old():
    _, _, g, _ = _freight(r=9.0, xo=False)
    off, k = g.station(OfficerStation), g.knowledge
    k.waypoints[k.task_place].t -= 4 * 3600
    said = lambda: [r.type for r in g.queue.queued() if r.type == "off.freight.lost"]      # noqa: E731
    off._freighter_watch()
    off._freighter_watch()
    assert off._freighter_place() is None and said() == ["off.freight.lost"]


def test_the_watch_says_why_the_look_waits():
    """Fraktfartyget passerade på 0,4 sjömil medan vi låg på 120 meter för en ping, och ingen sade varför."""
    _, _, g, _ = _freight(depth=120.0, xo=False)
    off = g.station(OfficerStation)
    off.mast_risks = lambda: [MastRisk("ping", g.now)]
    g.followed = ()
    g.queue.clear() if hasattr(g.queue, "clear") else None
    off._freighter_watch()
    off._freighter_watch()
    said = [r for r in g.queue.queued() if r.type == "off.mast.waits"]
    assert [r.data for r in said] == [{"what": "freight", "why": "ping"}]
    assert "Fraktfartyget är nära, men någon pingar. Vi väntar på djupet." in render(said[0], g.clock_str).text


def test_the_trimmer_lets_us_take_a_short_look_in_a_rough_sea(monkeypatch):
    """Upp till periskopdjup för bilderna, och sex sekunder senare trimmarens djup 25, var tionde minut. En kort titt först, om ingen fara är nära."""
    _, _, g, _ = _placed("foto", 3.0)
    trim, st = g.station(TrimStation), g.boat.state
    st.depth = st.ordered_depth = 17.0
    g.boat.heave_amp_m = 4.5
    monkeypatch.setattr("sim.stations.trim.HEAVE_MAX_KN", 0)            # ingen fart räcker
    g.invalidate_views()
    trim._heave_advice()
    trim._heave_advice()
    assert "heave" not in trim._suggested and [r.type for r in g.queue.queued()].count("trim.rough") == 1
    trim._look_t = g.now - ROUGH_LOOK_S
    trim._heave_advice()
    assert "heave" in trim._suggested                                   # titten är över: ned till 25
    trim._suggested.clear()
    trim._look_t = -10**9
    _ship(g, "patrullbåt, amerikansk", 2.0)
    trim._heave_advice()
    assert "heave" in trim._suggested                                   # hon är nära: tornet får inte synas


def test_no_look_at_the_transports_with_a_warship_by_the_anchorage():
    """Bilderna väntade på djupet för patrullbåten, men titten efter stora fartyg tog oss upp till henne."""
    _, _, g, _ = _placed("foto", 3.0)
    off = g.station(OfficerStation)
    g.boat.state.depth = g.boat.state.ordered_depth = 60.0
    g.knowledge.tracks["S-8"] = _ship(g, "stort fartyg, ångturbiner, två axlar, trolig trupptransport", 5.0)
    del g.knowledge.tracks["S-9"]
    off._convoy_watch()
    assert "convoy_up" in off._suggested
    off._suggested.clear()
    _ship(g, "patrullbåt, diesel, två axlar", 2.0).held = False      # nyss tappad: `_escort_close` ser bara de som hörs
    off._convoy_watch()
    assert "convoy_up" not in off._suggested


def test_every_step_has_its_words_in_both_languages():
    from sim.en import fras_befal as en
    from sim.stations import starpom as sv
    names = {"fraktfartyget", "fotograferingen", "rapporten", "fyrarna", "posten", "väntläget", "råken", "vägen till uppgiften"}
    assert names == set(sv.STEP_LEAVES) == set(sv.STEP_RESUMES) == set(en.STEP_LEAVES) == set(en.STEP_RESUMES) == set(en.STEPS)
