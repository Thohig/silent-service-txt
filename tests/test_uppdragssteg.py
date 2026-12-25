"""Kaptenens fall: starpom dök ifrån fraktfartyget för skiktet. Ett steg i uppdraget som pågår skyddar det som det behöver
(`sim/stations/steps.py`), hur länge det än pågår; en verklig fara går före, och då säger starpom varför och tar upp det igen."""
import pytest

from test_karibiens_uppdrag import _beside, _run, _tell, _two

from sim.advice import HOLD_S, Concern, Followed, Level, MastRisk, Step, danger, matches
from sim.events import HuntSigns, ReportDelivered, TasksOrdered
from sim.game import Game
from sim.knowledge import ContactTrack, Waypoint
from sim.reports import Quality
from sim.sea import Sea
from sim.stations import FirstOfficer, SonarRoom
from sim.stations.navigation import NavigationStation, SetCourse
from sim.stations.officer import PHOTO_SAFE_NM, OfficerStation
from sim.stations.plot import PlotTeam
from sim.stations.radio import RadioStation
from sim.stations.sonar_room import SonarRoom
from sim.tma import BearingObs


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
    g.followed = ()                                     # tio minuter senare
    asked = dict(g.station(OfficerStation)._suggested)
    _run(games, sea, 90)
    back = next(r for r in seen if r.type == "xo.resume")
    assert back.text == "Faran är över. Vi tar upp fraktfartyget igen."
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
        k.tracks["S-9"] = ContactTrack("S-9", g.now, label, Quality.GOD, obs)
        g.invalidate_views()
        return g.danger_now()
    assert track("patrullbåt, amerikansk", 2.7) == "ship" and off.precaution() == Level.ESCAPE
    assert off.warship_close(PHOTO_SAFE_NM) == "S-9"
    assert track("patrullbåt, amerikansk", 9.0) is None and off.precaution() == Level.LEARN
    assert track("patrullbåt, amerikansk", 9.0, age=3600) == "ship"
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
