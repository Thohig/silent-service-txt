"""Kaptenens beslut 2026-12-25: är han utloggad i ett anfall håller starpom cirka fem sjömil till eskorten (`sim/stations/keep_off.py`)."""
import math
from types import SimpleNamespace

from test_karibiens_uppdrag import _run
from test_uppdragssteg import _placed

from sim.advice import Level
from sim.en.fras_befal import _why_not as why_not_en
from sim.en.fras_befal import reason_text as reason_en
from sim.events import BY_ROOM
from sim.geo import angle_diff, distance
from sim.knowledge import ContactTrack
from sim.reports import Quality
from sim.stations import FirstOfficer
from sim.stations.keep_off import KEEP_NM
from sim.stations.starpom import _why_not
from sim.tma import BearingObs, Solution

DESTROYER = "jagare, amerikansk"


def _attack(kind="anfall", out=True, place=12.0):
    """På väg norrut mot konvojen i ordern, som ligger still `place` sjömil bort."""
    sea, games, g, seen = _placed(kind, place, xo=False)
    g.command("starpom har befälet", **({"by": BY_ROOM} if out else {}))
    return sea, games, g, seen, g.station(FirstOfficer)


def _escort(g, at, label=DESTROYER, v=(0.0, 0.0)):
    """Plottet har ett örlogsfartyg på platsen `at` med farten `v` (knop, öster och norr), med en god lösning nu."""
    ex, ey = g.own_position_estimate()
    r = distance(ex, ey, *at)
    b = math.degrees(math.atan2(at[0] - ex, at[1] - ey)) % 360
    sol = Solution(g.now, g.now, (*at, *v), *at, math.degrees(math.atan2(*v)) % 360, math.hypot(*v), r, b, 0.2, 5.0, 1.0, Quality.GOD, 20, 1200, True, 0.5)
    g.knowledge.tracks["S-9"] = ContactTrack("S-9", g.now, label, Quality.GOD, [BearingObs(g.now, b, 1.0, ex, ey, 0.0)], solution=sol, held=True)
    g.invalidate_views()


def _sail(sea, games, g, at, minutes, **kw):
    """Så nära eskorten kom vi, medan plottet hade den hela tiden."""
    near = 99.0
    for _ in range(minutes * 2):
        _escort(g, at, **kw)
        _run(games, sea, 30)
        near = min(near, distance(*g.own_position_estimate(), *at))
    return near


def test_logged_out_he_keeps_five_miles_and_stays_near_the_target():
    sea, games, g, seen, xo = _attack()
    ex, ey = g.own_position_estimate()
    at = (ex, ey + 7.0)                         # eskorten står mellan oss och konvojen
    assert _sail(sea, games, g, at, 60) >= KEEP_NM - 0.6
    x, y = g.own_position_estimate()
    assert distance(x, y, ex, ey + 12.0) < 11.0 and g.boat.state.ordered_speed >= 5     # han vände inte hem: vi är närmare målet än förut
    g.command("jag har befälet")
    _run(games, sea, 5)
    back = next(r for r in seen if r.type == "xo.handback")
    assert "försökt hålla cirka 5 sjömil till eskorten" in back.text
    assert any("about 5 miles from the escort" in reason_en(r) for r in back.data["reasons"])


def test_in_the_cabin_and_in_other_tasks_it_is_as_before():
    for kind, out in (("anfall", False), ("rapport", True)):
        sea, games, g, seen, xo = _attack(kind, out)
        ex, ey = g.own_position_estimate()
        _escort(g, (ex, ey + 6.0))
        assert not xo._keep_off() and not xo.pending
        assert g.boat.state.ordered_course == 0


def test_a_merchant_or_a_free_way_changes_nothing():
    sea, games, g, seen, xo = _attack()
    ex, ey = g.own_position_estimate()
    for at, label in (((ex, ey + 6.0), "handelsfartyg"), ((ex + 9.0, ey), DESTROYER)):
        _escort(g, at, label)
        assert not xo._keep_off()
        assert g.boat.state.ordered_course == 0 and not xo.pending


def test_an_escort_that_comes_at_us_turns_the_boat_away():
    sea, games, g, seen, xo = _attack()
    ex, ey = g.own_position_estimate()
    _escort(g, (ex, ey + 4.0), v=(0.0, -10.0))
    assert xo._keep_off()
    assert abs(angle_diff(g.boat.state.ordered_course, 0.0)) >= 60


def test_he_says_no_to_the_attack_and_to_a_course_in():
    sea, games, g, seen, xo = _attack()
    ex, ey = g.own_position_estimate()
    g.boat.state.ordered_course = 180.0
    _escort(g, (ex, ey + 6.0))
    for order, type, no in (("anfall S-9", "nav.suggest.attack", True), ("kurs 000", "nav.suggest.search", True),
                            ("kurs 180", "nav.suggest.search", False), ("kurs 000", "nav.suggest.area", False)):
        g.suggestion_advice = {"level": int(Level.MISSION), "mark": type}
        why = xo._objection(SimpleNamespace(type=type, alarm=False, role="navigator", data={"advice": g.suggestion_advice}), order)
        assert (why is not None) == no, order
        if why:
            sv, en = ("cirka 5 sjömil till eskorten", "about 5 miles") if "attack" in type else ("närmare eskorten än 5 sjömil", "closer to the escort")
            assert sv in _why_not(why) and en in why_not_en(why)


def _follow(g, order, mark):
    """Starpom har sagt ja till rådet."""
    g.follow(order, {"level": int(Level.LEARN), "mark": mark})
    g.command(order, by="starpom")


def test_a_leg_he_said_yes_to_is_run_unless_it_takes_us_too_near():
    """"Verkställ" till sonars lyssning, och en annan kurs några sekunder senare: lyssningen blev aldrig av."""
    for nm, order, kept in ((10.0, "kurs 000, fart 4", True), (5.5, "kurs 000, fart 4", False)):
        sea, games, g, seen, xo = _attack()
        ex, ey = g.own_position_estimate()
        _escort(g, (ex, ey + nm))
        xo._kept_off = (g.now - 400, 90)
        _follow(g, order, "sonar.suggest.clear_baffles")
        course = g.boat.state.ordered_course
        xo._keep_off()
        assert (g.boat.state.ordered_course == course) == kept, nm


def test_a_short_leg_far_away_gets_no_no():
    sea, games, g, seen, xo = _attack()
    ex, ey = g.own_position_estimate()
    g.boat.state.ordered_course = 180.0
    _escort(g, (ex, ey + 12.0), v=(0.0, -4.0))
    for type, no in (("sonar.suggest.clear_baffles", False), ("plot.suggest", False), ("nav.suggest.search", True)):
        g.suggestion_advice = {"level": int(Level.MISSION if no else Level.LEARN), "mark": type}
        why = xo._against_escort(SimpleNamespace(type=type), g._parts("kurs 000, fart 4"))
        assert (why is not None) == no, type


def test_he_does_not_turn_to_and_fro():
    """En ny lösning i plottet vände båten tvärt om var femte minut, med styrkan långt borta."""
    sea, games, g, seen, xo = _attack()
    ex, ey = g.own_position_estimate()
    g.boat.state.ordered_course = 180.0
    xo._off_turn_t, xo._kept_off = g.now - 400, (g.now - 400, 180)
    _escort(g, (ex, ey - 12.0))                 # nu söderut, men långt bort: kursen håller en halvtimme till
    xo._keep_off()
    assert g.boat.state.ordered_course == 180
    _escort(g, (ex, ey - 6.0))                  # för nära: då girar han
    xo._keep_off()
    assert abs(angle_diff(g.boat.state.ordered_course, 180.0)) > 30


def test_inside_the_distance_he_does_not_change_his_own_course_for_nothing():
    """065, 020, 065 med en halv minut emellan: varje ny lösning i plottet flyttade den bästa kursen några grader."""
    sea, games, g, seen, xo = _attack()
    ex, ey = g.own_position_estimate()
    _escort(g, (ex, ey + 3.0))
    assert xo._keep_off()
    first = g.boat.state.ordered_course
    assert abs(angle_diff(first, 180.0)) <= 15
    _escort(g, (ex + 1.5, ey + 2.6))            # bäringen flyttade sig 30 grader: några tiondelars sjömil
    xo._keep_off()
    assert g.boat.state.ordered_course == first
    _escort(g, (ex, ey - 3.0))                  # men rakt mot en jagare går han inte
    xo._keep_off()
    assert abs(angle_diff(g.boat.state.ordered_course, first)) > 90
    held = g.boat.state.ordered_course
    xo._off_turn_t -= 330                       # och efter fem minuter väljer han fritt
    _escort(g, (ex + 1.5, ey + 2.6))
    xo._keep_off()
    assert g.boat.state.ordered_course != held
