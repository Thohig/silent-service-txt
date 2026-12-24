"""Spaningsuppgiften i världen: titten mot styrkan och rapporten är uppdraget, och risken sägs. Och farten efter botten."""
import dataclasses
import random

import pytest

from sim import phrases
from sim.advice import SIGN_NEEDED_S, Level
from sim.dispatch import report_text
from sim.events import ChargeHeard, HuntSigns
from sim.game import Game
from sim.knowledge import ContactTrack, Waypoint
from sim.reports import Quality, Report
from sim.scenario import build_scenario
from sim.stations import NavigationStation, SonarRoom
from sim.stations.navigation.bottom import HALTED_ASK_S, LIFT_CLEAR_S, LIFTED_ASK_S
from sim.stations.officer import OfficerStation
from sim.stations.radio import RadioStation
from sim.stations.radio.common import SCOUT_KEPT_S, SCOUT_NEAR_S, SCOUT_SAFE_NM
from sim.tma import BearingObs, Solution

TRANSPORT, DESTROYER = "stort fartyg, trolig trupptransport", "jagare, ångturbiner"


def _game(depth=100.0, tasks=("rapport",)):
    g = Game(build_scenario("krig", random.Random(3)), seed=3)
    g.world.ais.clear()
    g.world.contacts.clear()
    g.scenario.theatre = g.station(RadioStation).theatre = None
    st = g.boat.state
    st.depth = st.ordered_depth = depth
    st.speed = st.ordered_speed = 4.0
    for _ in range(5):
        g.tick()
    k = g.knowledge
    k.order_tasks, k.order_tasks_t, k.task_place = frozenset(tasks), g.now, None        # inget läge från staben (`_force_expected`)
    return g


def _track(g, name, what, nm, quality=Quality.GOD, held=True):
    """Ett spår plottet har rakt norrut på `nm` sjömil."""
    x, y = g.own_position_estimate()
    sol = Solution(g.now, g.now, (x, y + nm, 10.0, 0.0), x, y + nm, 90.0, 10.0, nm, 0.0, 0.1 * nm, 5, 1, quality, 40, 1200, True, 0.5)
    g.knowledge.tracks[name] = tr = ContactTrack(name, g.now, what, Quality.GOD, solution=sol, held=held)
    g.invalidate_views()
    return tr


def _asked(st, call):
    """Råden stationen ger när `call` körs: (typ, data)."""
    out = []
    say = st.say
    st.say = lambda type, data=None, **kw: out.append((type, data or {}))
    try:
        call()
    finally:
        st.say = say
    return out


def _pinged(g):
    g.station(SonarRoom)._near_ping_t = g.now
    g.invalidate_views()


def test_the_look_at_the_force_does_not_wait_for_the_escorts_pings():
    """Titten väntade en kvart efter varje nära ping, och eskorten pingar hela tiden: styrkan hann förbi (4 av 69 rapporterade)."""
    g = _game()
    off = g.station(OfficerStation)
    _track(g, "S-1", TRANSPORT, 7.0)
    _pinged(g)
    out = _asked(off, off._convoy_watch)
    assert [t for t, _ in out] == ["off.suggest.convoy_up"] and out[0][1]["scout"]
    assert g.mast_risk().why == "ping"                      # och risken sägs i samma råd (`Game._note_change`)


def test_without_the_scouting_task_the_look_waits_for_the_pings():
    g = _game(tasks=("patrull",))
    off = g.station(OfficerStation)
    _track(g, "S-1", TRANSPORT, 7.0)
    _pinged(g)
    assert not _asked(off, off._convoy_watch) and off.waits.why == "ping"


def test_no_look_at_the_force_near_a_destroyer_or_under_strong_radar_or_right_after_a_hunt():
    g = _game()
    off = g.station(OfficerStation)
    _track(g, "S-1", TRANSPORT, 7.0)
    _track(g, "S-2", DESTROYER, 4.5)
    assert not _asked(off, off._convoy_watch)
    del g.knowledge.tracks["S-2"]
    off._esm_last = {"r": ("mycket stark", g.now)}
    g.invalidate_views()
    assert not _asked(off, off._convoy_watch)
    off._esm_last = {}
    g.bus.publish(HuntSigns(g.now, "ping"))
    g.invalidate_views()
    assert not _asked(off, off._convoy_watch)


def test_driven_down_once_the_next_way_up_waits_like_the_necessary():
    """Tre minuter efter varje dykning upp igen gav 66 vändor av 99: en gång till är ingen kort chansning."""
    g = _game()
    off, radio = g.station(OfficerStation), g.station(RadioStation)
    _track(g, "S-1", TRANSPORT, 7.0)
    _pinged(g)
    g.drives, g.drives_at = (g.now,), g.own_position_estimate()
    assert g.driven_lately()
    assert not _asked(off, off._convoy_watch) and off.waits.why == "ping"
    assert not _asked(radio, radio._task_report_advice) and radio.waits.why == "ping"
    g.world.time += SIGN_NEEDED_S + 1
    assert _asked(radio, radio._task_report_advice)


def test_the_transports_are_no_reason_to_keep_the_report_on_the_depth_but_a_destroyer_is():
    g = _game(depth=17.0)
    radio = g.station(RadioStation)
    radio._look_first = lambda i, w0: False
    _track(g, "S-1", TRANSPORT, 2.5)
    assert [t for t, _ in _asked(radio, radio._task_report_advice)] == ["radio.suggest.task_report"]
    g = _game(depth=17.0)
    radio = g.station(RadioStation)
    _track(g, "S-1", TRANSPORT, 6.0)
    _track(g, "S-2", DESTROYER, SCOUT_SAFE_NM - 0.5)
    assert not _asked(radio, radio._task_report_advice)


def test_the_report_with_the_escort_some_miles_off_says_the_risk():
    g = _game(depth=17.0)
    radio = g.station(RadioStation)
    _track(g, "S-1", TRANSPORT, 6.0)
    _track(g, "S-2", DESTROYER, 4.0)
    (type, data), = _asked(radio, radio._task_report_advice)
    assert data["escort"] == "S-2"
    text = phrases.PHRASES[type](data)
    assert "Obs, S-2 på 4,0 sjömil" in text


def _restarted(g, name, nm, sigma):
    """Plottet har börjat om lösningen: långt bort, dålig, σ nästan lika stor som avståndet."""
    tr = g.knowledge.tracks[name]
    tr.solution = dataclasses.replace(tr.solution, quality=Quality.DALIG, range_nm=nm, range_sigma=sigma)
    g.invalidate_views()


@pytest.mark.parametrize("what", ["omstart", "tappad"])
def test_a_destroyer_that_was_close_is_still_close_when_the_plot_starts_over_or_loses_it(what):
    """Norska krig frö 938: S-1 på 1,9 sjömil, lösningen började om på 7,0 ± 6,5 och rådet sade "Obs, S-1 på 7,0 sjömil"."""
    g = _game()
    radio, off = g.station(RadioStation), g.station(OfficerStation)
    _track(g, "S-1", TRANSPORT, 6.0)
    _track(g, "S-2", DESTROYER, 2.0)
    assert not _asked(radio, radio._task_report_advice)
    g.world.time += 5
    if what == "omstart":
        _restarted(g, "S-2", 7.5, 5.0)
    else:
        tr = g.knowledge.tracks["S-2"]
        tr.held = False
        tr.observations.append(BearingObs(g.now, 0.0, 1.0, *g.own_position_estimate(), 0.0))
        tr.solution = dataclasses.replace(tr.solution, quality=Quality.DALIG)
        g.invalidate_views()
    assert not _asked(radio, radio._task_report_advice) and not _asked(off, off._convoy_watch)
    g.world.time += SCOUT_NEAR_S
    (type, data), = _asked(radio, radio._task_report_advice)        # sedan tas risken, men den sägs
    text = phrases.PHRASES[type](data)
    assert ("vi vet inte var den är" if what == "tappad" else "") in text and "på 7,5 sjömil" not in text


def test_a_new_usable_solution_replaces_the_close_one():
    g = _game()
    radio = g.station(RadioStation)
    _track(g, "S-2", DESTROYER, 2.0)
    radio._keep_ranges()
    assert radio.warship_near(SCOUT_SAFE_NM)
    _track(g, "S-2", DESTROYER, 8.0)
    radio._keep_ranges()
    assert not radio.warship_near()


def test_a_poor_solution_is_said_as_a_guess():
    g = _game(depth=17.0)
    radio = g.station(RadioStation)
    radio._look_first = lambda i, w0: False
    _track(g, "S-1", TRANSPORT, 6.0)
    _track(g, "S-2", DESTROYER, 5.1)
    _restarted(g, "S-2", 5.1, 5.0)
    (type, data), = _asked(radio, radio._task_report_advice)
    assert "Obs, S-2 på kanske 5,1 sjömil, lösningen är dålig och den kan vara närmare" in phrases.PHRASES[type](data)
    assert "может быть ближе" in phrases.RU_PHRASES[type](data)


def test_a_very_strong_ping_is_a_destroyer_close_by_whatever_the_plot_says():
    """Under skiktet är 142 dB fyra sjömil och 148 dB drygt två: titten väntar på båda, rapporten bara på den senare."""
    g = _game()
    sonar, radio = g.station(SonarRoom), g.station(RadioStation)
    assert sonar.layer_depth() is None or g.boat.state.depth > sonar.layer_depth()
    sonar._note_ping(154.0 - sonar._ping_level(0.0) - 5)
    assert radio.warship_near() and not radio.warship_near(SCOUT_SAFE_NM)
    sonar._note_ping(154.0 - sonar._ping_level(0.0))
    assert radio.warship_near(SCOUT_SAFE_NM)
    g.world.time += SCOUT_NEAR_S
    assert not radio.warship_near()


def test_the_look_does_not_say_a_warship_is_close_when_its_condition_is_that_none_is():
    """Norska krig frö 920: titten kom i samma sekund som lösningen började om, med orden "Plottet har ett örlogsfartyg nära"."""
    g = _game()
    off = g.station(OfficerStation)
    _track(g, "S-1", TRANSPORT, 7.0)
    _track(g, "S-2", DESTROYER, 5.5)
    assert g.mast_risk().why == "ship" and not _asked(off, off._convoy_watch)
    _track(g, "S-2", DESTROYER, 8.0)
    assert g.mast_risk() is None and _asked(off, off._convoy_watch)


def test_the_solution_is_kept_until_it_is_calm_enough_to_send():
    g = _game(depth=17.0)
    radio, k = g.station(RadioStation), g.knowledge
    _track(g, "S-1", TRANSPORT, 6.0)
    _track(g, "S-2", DESTROYER, 1.5)
    assert not _asked(radio, radio._task_report_advice)     # för nära: men lösningen antecknas
    seen = g.now
    for name in ("S-1", "S-2"):                             # de har gått, och plottets lösning duger inte längre
        k.tracks[name].held = False
        k.tracks[name].solution = dataclasses.replace(k.tracks[name].solution, quality=Quality.DALIG)
    g.world.time = seen + 20 * 60
    (type, data), = _asked(radio, radio._task_report_advice)
    assert data["age"] == 20 and "20 minuter gammal" in phrases.PHRASES[type](data)
    assert "S-1" in [c.designation for c in radio.draft("full").contacts]
    assert "N FÖR 20 MINUTER SEDAN, KURS 090" in report_text(radio.draft("full"))      # staben får veta hur gammalt läget är
    assert not radio.draft("short").contacts
    g.world.time = seen + SCOUT_KEPT_S + 60                 # för gammal: ingen rapport om det
    radio._suggested.clear()
    assert not _asked(radio, radio._task_report_advice) and not radio.draft("full").contacts


def test_the_attack_waits_for_the_report_the_order_puts_first():
    """Ordern: ANFALL FÅR SKE FÖRST NÄR RAPPORTEN ÄR SÄND. Rådet om anfall trängde undan rapporten (karibien frö 605)."""
    g = _game(depth=17.0)
    nav, radio = g.station(NavigationStation), g.station(RadioStation)
    _track(g, "S-1", TRANSPORT, 6.0)
    nav._attack_target = lambda d: (*g.own_position_estimate()[:1], g.own_position_estimate()[1] + 6.0, 0.0, -10.0, "målet", "", Quality.GOD)
    assert not _asked(nav, nav._convoy_watch)
    radio._task_reported_t = g.now
    assert [t for t, _ in _asked(nav, nav._convoy_watch)] == ["nav.suggest.attack"]


# --- rätt fartyg -------------------------------------------------------------------------------
def _force_expected(g, nm, course=90.0, speed=10.0):
    """Staben har sagt att styrkan är rakt norrut på `nm` sjömil."""
    x, y = g.own_position_estimate()
    g.knowledge.waypoints["styrkan"] = Waypoint("styrkan", x, y + nm, 2.5, g.now, motion=(course, speed))
    g.knowledge.task_place = "styrkan"


def _heading(g, name, course):
    tr = g.knowledge.tracks[name]
    tr.solution = dataclasses.replace(tr.solution, course=course)


def test_the_report_is_about_the_ship_where_the_staff_said_the_force_is():
    """Omprovet 2026-12-23: 4–6 av ~70 spaningar sände en annan jagares läge, och uppgiften blev "missad"."""
    g = _game(depth=17.0)
    radio = g.station(RadioStation)
    _force_expected(g, 26.0)
    _track(g, "S-1", DESTROYER, 6.0, quality=Quality.SAKER)             # en ensam jagare på vägen dit
    assert radio._task_target() is None and not _asked(radio, radio._task_report_advice)
    assert radio.scouting() and not radio._reports_force(radio.draft("full"))       # sänder kaptenen ändå väntar staben ännu på styrkan
    _track(g, "S-2", TRANSPORT, 24.0, quality=Quality.OSAKER)
    assert radio._task_target() == ("S-2", Quality.OSAKER)
    r = radio.draft("full")
    assert [c.designation for c in r.contacts] == ["S-2", "S-1"] and radio._reports_force(r)      # styrkan först, om alla inte får plats


def test_a_destroyer_going_the_other_way_is_not_the_escort():
    g = _game(depth=17.0)
    radio = g.station(RadioStation)
    _force_expected(g, 8.0)
    _track(g, "S-1", DESTROYER, 6.0)
    assert radio._task_target() == ("S-1", Quality.GOD)
    _heading(g, "S-1", 270.0)
    assert radio._task_target() is None
    _track(g, "S-2", TRANSPORT, 7.0)
    _heading(g, "S-2", 270.0)                                           # transporterna finns bara i styrkan
    assert radio._task_target() == ("S-2", Quality.GOD)


# --- från botten ----------------------------------------------------------------------------------
def _lifted(order):
    g = _game()
    nav, s = g.station(NavigationStation), g.boat.state
    g.knowledge.order_tasks = frozenset({"patrull"})
    s.halt()
    g.boat.sys.on_bottom = g.boat.sys.bottom_contact = True
    nav._settle_watch()
    g.command(order)
    assert not g.boat.sys.on_bottom
    return g, nav


def test_the_navigator_asks_for_speed_when_we_lie_still_after_the_bottom():
    """Clyde i krig, frö 70: periskopdjup från botten på besättningens råd, och sedan 85 minuter i fart 0."""
    g, nav = _lifted("djup 60")
    assert not _asked(nav, nav._lifted_watch)               # kaptenen får en stund på sig
    g.world.time += LIFTED_ASK_S
    (type, data), = _asked(nav, nav._lifted_watch)
    assert type == "nav.suggest.way" and data["order"] == "fart 4"
    g.command("fart 4")
    nav._suggested.clear()
    assert not _asked(nav, nav._lifted_watch) and nav._lifted_t < 0


@pytest.mark.parametrize("order", ["djup 60, fart 6", "djup 60, fart 0", "fart 0, djup 60"])
def test_no_question_about_speed_the_captain_has_given(order):
    g, nav = _lifted(order)
    g.world.time += LIFTED_ASK_S
    assert not _asked(nav, nav._lifted_watch)


def test_a_stop_before_the_bottom_does_not_count_after_it():
    g = _game()
    nav = g.station(NavigationStation)
    g.command("fart 0")
    assert nav._own_stop
    g.boat.sys.on_bottom = True
    nav._settle_watch()
    g.command("djup 60")
    g.boat.state.speed = 0.0
    g.world.time += LIFTED_ASK_S
    assert [t for t, _ in _asked(nav, nav._lifted_watch)] == ["nav.suggest.way"]


def _pressed(g):
    """Kölen har kontakt och loggen visar ingen fart."""
    g.boat.sys.on_bottom, g.boat.sys.bottom_contact = False, True
    g.boat.state.speed = 0.0
    g.world.time += 5 - g.now % 5


def test_no_backing_when_we_have_just_left_the_bottom():
    """"Fören ligger an, föreslår back 2" några sekunder efter att vi lättat (karibien, frö 413)."""
    g, nav = _lifted("djup 60, fart 6")
    _pressed(g)
    assert not _asked(nav, nav._unstick_watch)
    g.world.time += LIFT_CLEAR_S                    # fast på riktigt: rådet kommer
    assert [t for t, _ in _asked(nav, nav._unstick_watch)] == ["nav.suggest.unstick"]


def test_no_backing_while_they_hunt_us():
    g = _game()
    nav = g.station(NavigationStation)
    _pressed(g)
    g.bus.publish(HuntSigns(g.now, "charges"))
    assert g.knowledge.hunted(g.now) and not _asked(nav, nav._unstick_watch)


def _halted(g):
    """Utan fart i sjön, och tiden navigatören väntar har gått."""
    g.boat.state.speed = 0.0
    g.station(NavigationStation)._lifted_watch()
    g.world.time += HALTED_ASK_S


def _advised(g, order, type="dc.suggest.jam", level=Level.SAVE):
    """Kaptenen säger ja till besättningens råd."""
    g._deliver(Report(g.now, "", type, {"order": order, "made_t": g.now, "down": False, "astern": False, "speed": 2, "advice": {
        "by": "DamageControlStation", "key": "jam", "level": int(level), "follows": "", "deadline": None, "needed": False, "about": "",
        "before": [None, None]}}, kind="suggest"))
    g.command("ja")


def test_way_again_after_the_crews_own_stop():
    """Maskins stopp för de fastnade djuprodren låg kvar i 78 minuter (clyde i krig, frö 88)."""
    g = _game()
    nav, dmg = g.station(NavigationStation), g.boat.sys.dmg
    dmg.planes_jam = -1
    _advised(g, "stopp")
    assert g.boat.state.ordered_speed == 0 and not nav._own_stop
    _halted(g)
    assert not _asked(nav, nav._lifted_watch)       # rodren sitter fast än
    dmg.planes_jam = 0
    g.world.time += HALTED_ASK_S
    (type, data), = _asked(nav, nav._lifted_watch)
    assert type == "nav.suggest.way" and data["order"].endswith("fart 4") and "lättat" not in phrases.PHRASES[type](data)


def test_the_captains_own_stop_and_his_no_are_respected():
    g = _game()
    nav = g.station(NavigationStation)
    g.command("fart 0")
    _halted(g)
    assert not _asked(nav, nav._lifted_watch)
    g = _game()
    nav = g.station(NavigationStation)
    g.boat.state.halt()
    _halted(g)
    assert nav._lifted_watch() is None and nav._suggested.get("lifted") == g.now
    for r in g.queue.queued():
        if r.type == "nav.suggest.way":
            g._deliver(r)
    g.command("nej")
    nav._suggested.clear()
    assert nav._own_stop and not _asked(nav, nav._lifted_watch)


def test_a_course_to_the_task_from_standstill_has_a_speed():
    """`kurs mot fyrplatsen` med fart 0: båten låg still på 40 m i en kvart (clyde i krig, frö 91)."""
    g = _game(tasks=("fyrar",))
    nav, k = g.station(NavigationStation), g.knowledge
    x, y = g.own_position_estimate()
    k.waypoints["fyrplatsen"] = Waypoint("fyrplatsen", x + 4.0, y, 0.2, g.now, "staben")
    g.boat.state.halt()
    (_, data), = _asked(nav, lambda: nav._suggest_task_course("fyrplatsen", 0))
    assert data["order"] == "kurs mot fyrplatsen, fart 5"


# --- bombade i smygfart --------------------------------------------------------------------------
def _shallow_and_bombed(g, monkeypatch, speed):
    """Femtio meter vatten på sin höjd, jagade, och en skarp laddning nära."""
    off, sonar, nav, st = g.station(OfficerStation), g.station(SonarRoom), g.station(NavigationStation), g.boat.state
    monkeypatch.setattr(type(sonar), "_depth_limit", lambda self: 60.0)
    monkeypatch.setattr(type(nav), "depth_limit", lambda self: 60.0)
    g.bus.publish(HuntSigns(g.now, "ping"))
    st.ordered_speed = st.speed = speed
    g.bus.publish(ChargeHeard(g.now, True, Quality.GOD, True, "sonar", 90.0))
    assert g.knowledge.hunted(g.now) and g.knowledge.charged_close(g.now)
    return off


@pytest.mark.parametrize("speed", [0.0, 3.0, 5.0])
def test_bombed_at_creeping_speed_in_shallow_water_we_leave_the_place(monkeypatch, speed):
    """Clyde i krig, frö 1: fem minuter i smygfart under laddningarna utan ett råd. Språnget kräver hundra meter vatten."""
    g = _game(depth=60.0)
    off = _shallow_and_bombed(g, monkeypatch, speed)
    (type, data), = _asked(off, off._evasion_watch)
    assert type == "off.suggest.shake" and data["order"] == "turbin, fart 7, skenmål" and "turbin och fart 7" in phrases.PHRASES[type](data)
    assert not _asked(off, off._evasion_watch)              # en gång, inte varje sekund
    g.command(data["order"])
    g.world.time += 400
    g.bus.publish(ChargeHeard(g.now, True, Quality.GOD, True, "sonar", 90.0))
    assert not _asked(off, off._evasion_watch)              # vi går redan


def test_bombed_in_six_knots_we_leave_the_place_although_the_last_advice_is_fresh():
    """Provköraren, giuk i krig, stavfel frö 801: laddningarna nära i 6 knop, sju minuter efter det förra rådet, och inget råd."""
    g = _game(depth=220.0)
    off, st = g.station(OfficerStation), g.boat.state
    g.bus.publish(HuntSigns(g.now, "ping"))
    st.ordered_speed = st.speed = 6.0
    off._suggested["shake_charges"] = g.now - 420
    assert not _asked(off, off._evasion_watch)              # bara jagad: rådet är färskt
    g.bus.publish(ChargeHeard(g.now, True, Quality.GOD, True, "sonar", 90.0))
    (type, data), = _asked(off, off._evasion_watch)
    assert type == "off.suggest.shake" and "turbin, fart" in data["order"]


def test_no_way_out_is_proposed_from_the_bottom_or_with_jammed_planes(monkeypatch):
    g = _game(depth=60.0)
    off = _shallow_and_bombed(g, monkeypatch, 0.0)
    g.boat.sys.dmg.planes_jam = True
    assert not _asked(off, off._evasion_watch)              # maskin har stoppat, rodren sitter fast
    g.boat.sys.dmg.planes_jam = False
    g.boat.sys.on_bottom = True                             # där är det maskin som säger att vi ska lätta (`eng.suggest.lift`)
    assert not _asked(off, off._evasion_watch)


def test_hunted_and_left_without_speed_after_the_crews_own_stop():
    """Clyde i krig, frö 88: 78 minuter i fart 0 efter maskins stopp för de fastnade djuprodren, hårt jagad."""
    g = _game(depth=60.0)
    off, nav = g.station(OfficerStation), g.station(NavigationStation)
    g.boat.state.halt()
    _halted(g)
    g.bus.publish(HuntSigns(g.now, "ping"))
    nav._lifted_watch()
    off._suggested["shake"] = g.now                         # rådet undan gavs när jakten började
    g.world.time += HALTED_ASK_S
    g.bus.publish(HuntSigns(g.now, "ping"))
    assert not _asked(nav, nav._lifted_watch)               # vakthavandes sak under jakt
    (type, data), = _asked(off, off._evasion_watch)
    assert type == "off.suggest.shake" and data["speed"] >= 5
