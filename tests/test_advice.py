"""Rådens ordning (`sim/advice.py`): bevara båten, undkomma, uppdraget, veta mer, rutin; stå fast; säg varför."""
import ast
import json
import random
from pathlib import Path

import pytest

from sim import phrases
from sim.advice import ANY, ASKED, EVERYTHING, HOLD_S, SHALLOW, Concern, Followed, Level, Step, changed, danger, reason, steady
from sim.events import HuntSigns, PositionReported, ReportDelivered, TasksOrdered
from sim.game import Game
from sim.scenario import build_scenario
from sim.stations import NavigationStation, SonarRoom
from sim.stations.engineering import EngineeringStation
from sim.stations.officer import OfficerStation
from sim.stations.plot import PlotTeam
from sim.stations.radio import RadioStation

STATIONS = Path(__file__).resolve().parents[1] / "sim" / "stations"


def _game(key="kuba", seed=2, depth=100.0):
    g = Game(build_scenario(key, random.Random(seed)), seed=seed)
    g.world.ais.clear()
    g.world.contacts.clear()
    st = g.boat.state
    st.depth = st.ordered_depth = depth
    reports: list = []
    g.bus.subscribe(ReportDelivered, lambda e: reports.append(e.report))
    return g, reports


def _run(g, n):
    for _ in range(n):
        g.tick()


def _parse(g, order):
    return g._parts(order)


def _suggest(st, order, level, key="prov", type="nav.suggest.fix", data=None, **kw):
    return st.suggest(key, type, data if data is not None else {"sigma": 0.8}, order=order, level=level, **kw)


# --- nivån står vid varje förslag ------------------------------------------------------------
def _calls():
    for p in sorted(STATIONS.rglob("*.py")):
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Call):
                f = n.func
                name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
                if name in ("suggest", "Proposal", "_advise"):
                    yield p.relative_to(STATIONS), n, name


def test_every_suggestion_says_its_level_where_it_is_made():
    missing = [f"{p}:{n.lineno}" for p, n, name in _calls()
               if name != "_advise" and not any(k.arg == "level" for k in n.keywords)]
    assert not missing, "förslag utan nivå (sim/advice.py): " + ", ".join(missing)


def test_the_grounding_and_torpedo_advice_saves_the_boat():
    """Grund, is, torped och läcka är alltid nivå 1, fixen aldrig viktigare än jakten."""
    level = {}
    for _, n, _ in _calls():
        for a in n.args:
            if isinstance(a, ast.Constant) and isinstance(a.value, str) and "." in a.value:
                level[a.value] = next((ast.unparse(k.value) for k in n.keywords if k.arg == "level"), None)
    for t in ("nav.suggest.shoal", "nav.suggest.land", "nav.suggest.ice_closing", "sonar.suggest.evade", "dc.suggest.leak_up"):
        assert level[t] == "Level.SAVE", t
    assert level["off.suggest.shake"] == "Level.ESCAPE" and level["nav.suggest.fix"] == "Level.LEARN"
    assert level["off.suggest.convoy_up"] == "Level.MISSION" and level["trim.suggest"] == "Level.ROUTINE"


# --- reglerna, var för sig ----------------------------------------------------------------------
def test_a_lower_level_waits_for_a_danger_that_blocks_it():
    g, _ = _game()
    hunted = [Concern(Level.ESCAPE, "hunted", 10, EVERYTHING)]
    radar = [Concern(Level.ESCAPE, "radar", 10, SHALLOW)]
    up, course, bottom = _parse(g, "periskopdjup"), _parse(g, "kurs 090"), _parse(g, "bottenfix")
    for level in (Level.MISSION, Level.LEARN, Level.ROUTINE):
        assert danger(level, up, 100, hunted).why == "hunted"
        assert danger(level, course, 100, hunted) and danger(level, up, 100, radar)
        assert danger(level, course, 100, radar) is None        # radarn rör bara vägen upp till masterna
        assert danger(level, _parse(g, "djup 40"), 100, radar) is None and danger(level, _parse(g, "djup 40"), 100, hunted)
        assert danger(level, bottom, 100, hunted) is None       # bottenfixen ändrar inget
    for level in (Level.ORDER, Level.SAVE, Level.ESCAPE, Level.LESSON):
        assert danger(level, up, 100, hunted) is None
    assert danger(Level.MISSION, up, 100, hunted, ANY) is None  # nästa steg i en plan som börjat


def test_the_masts_depth_is_the_boats():
    from sim.advice import MASTS_M
    from sim.ownship import ANTENNA_DEPTH
    assert MASTS_M == ANTENNA_DEPTH


def test_a_followed_advice_stands_for_ten_minutes():
    g, _ = _game()
    f = [Followed("depth", 60.0, 1000, Level.ESCAPE, "off.suggest.down")]
    up, deep, near = _parse(g, "periskopdjup"), _parse(g, "djup 220"), _parse(g, "djup 80")
    assert steady(Level.MISSION, up, f, [], 1100).rule == "steady"
    assert steady(Level.MISSION, up, f, [], 1000 + HOLD_S) is None
    assert steady(Level.ESCAPE, deep, f, [], 1100) and steady(Level.ESCAPE, near, f, [], 1100) is None
    assert steady(Level.SAVE, up, f, [], 1100) is None and steady(Level.ORDER, up, f, [], 1100) is None
    assert steady(Level.MISSION, up, f, [], 1100, ASKED) is None
    # en högre nivå vänder ett lägre råd
    fix = [Followed("depth", 17.0, 1000, Level.LEARN, "nav.suggest.fix")]
    assert steady(Level.ESCAPE, deep, fix, [], 1100) is None


def test_news_of_the_right_kind_breaks_a_standing_advice():
    g, _ = _game()
    f = [Followed("depth", 60.0, 1000, Level.ESCAPE, "off.suggest.down")]
    deep = _parse(g, "djup 220")
    old, new = Concern(Level.ESCAPE, "hunted", 900), Concern(Level.ESCAPE, "charges", 1050)
    task = Concern(Level.MISSION, "task", 1050)
    assert steady(Level.ESCAPE, deep, f, [old], 1100) and steady(Level.ESCAPE, deep, f, [old, new], 1100) is None
    assert reason(f[0], Level.ESCAPE, [old, new]) == "charges"
    m = [Followed("course", 90.0, 1000, Level.MISSION, "nav.suggest.area")]
    assert steady(Level.MISSION, _parse(g, "kurs 270"), m, [task], 1100) is None
    assert steady(Level.LEARN, _parse(g, "kurs 270"), m, [task, new], 1100)       # inget skäl för ett ben


def test_the_next_step_of_a_plan_and_a_closing_window_are_not_held():
    g, _ = _game()
    f = [Followed("course", 90.0, 1000, Level.LEARN, "plot.suggest:S-1")]
    turn = _parse(g, "kurs 270")
    assert changed(turn, f, 1100, "plot.suggest:S-1") == [] and changed(turn, f, 1100, "plot.suggest:S-2")
    down = [Followed("depth", 60.0, 1000, Level.ESCAPE, "off.suggest.down")]
    up = _parse(g, "periskopdjup")
    assert steady(Level.MISSION, up, down, [], 1100, deadline=1800) is None     # stänger strax efter att spärren släpper
    assert steady(Level.MISSION, up, down, [], 1100, deadline=4000)


# --- i spelet ----------------------------------------------------------------------------------
def test_the_fix_waits_while_they_hunt_us_and_comes_when_it_is_over():
    g, _ = _game()
    nav = g.station(NavigationStation)
    g.bus.publish(HuntSigns(g.now, "ping"))
    assert not _suggest(nav, "kurs 090", Level.LEARN) and nav.waits.why == "hunted"
    assert "prov" not in nav._suggested                         # ingen cooldown förbrukad
    g.knowledge.hunt_t = -10**9
    g.invalidate_views()
    assert _suggest(nav, "kurs 090", Level.LEARN) and nav.waits is None


def test_an_advice_the_captain_followed_is_not_turned_by_another_station():
    g, _ = _game()
    nav, plot = g.station(NavigationStation), g.station(PlotTeam)
    _suggest(nav, "kurs 090", Level.MISSION, type="nav.suggest.area", data={"course": 90, "area": "X"}, cooldown=0)
    _run(g, 5)
    g.command("ja")
    assert [(f.axis, f.new) for f in g.followed] == [("course", 90.0)]
    _run(g, 1)
    leg = dict(type="plot.suggest", data={"designation": "S-1", "quality": 1, "course": 270, "first": True})
    assert not _suggest(plot, "kurs 270", Level.LEARN, **leg) and plot.waits.rule == "steady"
    g.command("kurs 180")                                       # kaptenens egen order: råden är fria igen
    assert g.followed == ()
    _run(g, 1)
    assert _suggest(plot, "kurs 270", Level.LEARN, **leg)


def test_a_no_binds_nobody():
    g, _ = _game()
    _suggest(g.station(NavigationStation), "kurs 090", Level.MISSION, type="nav.suggest.area",
             data={"course": 90, "area": "X"})
    _run(g, 5)
    g.command("nej")
    assert g.followed == ()


def test_the_report_says_what_it_breaks_off_and_why():
    g, reports = _game()
    nav, off = g.station(NavigationStation), g.station(OfficerStation)
    _suggest(nav, "periskopdjup", Level.LEARN)
    _run(g, 5)
    g.command("ja")
    _run(g, 1)
    _suggest(off, "djup 60", Level.ESCAPE, key="ned", type="off.suggest.down",
             data={"reason": "Radarn är mycket stark.", "why": "esm", "depth": 60})
    g.boat.state.depth = 17.0
    _run(g, 5)
    r = next(r for r in reports if r.type == "off.suggest.down")
    assert r.text.startswith("Kapten, vakthavande. Vi avbryter fixen. ") and r.data["change"]["what"] == "nav.suggest.fix"
    assert "Прекращаем обсервацию." in r.speech
    assert "advice" not in r.data                               # nivån är besättningens, inte rapportens


@pytest.mark.parametrize("why", sorted(phrases.WHY))
def test_the_reasons_are_said_in_both_languages(why):
    for ru, start in ((False, "Kapten, plottet. "), (True, "Товарищ командир, планшет. ")):
        text = phrases._changed(start + "X.", {"what": "sonar.suggest.slow", "axis": "speed", "why": why}, ru)
        assert text.startswith(start + phrases.WHY[why][ru]) and text.endswith(" X.")
        assert not ru or not any("a" <= c.lower() <= "z" for c in text.replace("X", ""))


def test_a_higher_advice_is_heard_before_a_lower_one_and_the_lower_keeps_its_turn():
    g, reports = _game()
    nav, off = g.station(NavigationStation), g.station(OfficerStation)
    _suggest(off, "djup 60", Level.ESCAPE, key="ned", type="off.suggest.down", data={"reason": "Prov.", "depth": 60})
    _run(g, 5)
    _suggest(nav, "kurs 090", Level.LEARN, key="a")
    _suggest(nav, "kurs 100", Level.MISSION, key="b")
    _run(g, 5)
    assert g.held is not None and g.held.data["order"] == "kurs 100"     # det viktigaste av de två väntar
    assert "a" not in nav._suggested and "b" in nav._suggested           # det andra förbrukade ingen cooldown
    g.command("nej")
    _run(g, 2)
    assert g.active_suggestion()[0] == "kurs 100"


def test_a_saving_advice_is_not_held_by_an_alarm_to_escape():
    g, _ = _game()
    off, nav = g.station(OfficerStation), g.station(NavigationStation)
    _suggest(off, "djup 220", Level.ESCAPE, key="ned", type="off.suggest.down", data={"reason": "Prov.", "depth": 220},
             alarm=True)
    _run(g, 5)
    _suggest(nav, "kurs 090", Level.SAVE, type="nav.suggest.area", data={"course": 90, "area": "X"})
    _run(g, 5)
    assert g.active_suggestion()[0] == "kurs 090"


def test_a_standing_advice_is_withdrawn_when_a_danger_begins():
    g, _ = _game()
    _suggest(g.station(NavigationStation), "kurs 090", Level.LEARN)
    _run(g, 5)
    assert g.active_suggestion()[0] == "kurs 090"
    g.bus.publish(HuntSigns(g.now, "ping"))
    _run(g, 2)
    assert (g.active_suggestion() or ("",))[0] != "kurs 090"


# --- jaktens samlade råd -----------------------------------------------------------------------------
def test_the_hunt_gives_one_advice_with_depth_speed_and_motor():
    g, reports = _game(depth=60.0)
    g.boat.sys.propulsion = "electric"
    g.station(SonarRoom)._call_evade("ping")
    for _ in range(120):
        if g.now % 20 == 0:
            g.bus.publish(HuntSigns(g.now, "ping"))
        g.tick()
    said = [r for r in reports if r.type in ("off.suggest.shake", "sonar.suggest.depth_change", "eng.suggest.sprint")]
    assert [r.type for r in said] == ["off.suggest.shake"] and said[0].alarm
    order = said[0].data["order"]
    assert order.startswith("djup 220, turbin, fart ") and "Sonar och maskin är överens" in said[0].text


def test_more_pings_do_not_change_the_advice_but_charges_do():
    g, reports = _game(depth=60.0)
    sonar = g.station(SonarRoom)
    sonar._call_evade("ping")
    g.bus.publish(HuntSigns(g.now, "ping"))
    _run(g, 12)
    g.command("ja")
    for _ in range(330):
        if g.now % 30 == 0:
            sonar._call_evade("ping")
            g.bus.publish(HuntSigns(g.now, "ping"))
        g.tick()
    assert [r.type for r in reports].count("off.suggest.shake") == 1
    sonar._call_evade("charges")
    _run(g, 5)
    r = [r for r in reports if r.type == "off.suggest.shake"][-1]
    assert r.data["cause"] == "charges" and r.data["depth"] != 220 and "Laddningar i vattnet" in r.text


def test_the_speed_is_counted_for_the_depth_chosen():
    g, _ = _game(depth=60.0)
    eng = g.station(EngineeringStation)
    assert eng.sprint(depth=120)["speed"] < eng.sprint(depth=280)["speed"]


# --- kaptenens egen order, och sambandet ----------------------------------------------------------
def test_the_advice_on_the_captains_own_attack_does_not_wait():
    g, _ = _game()
    nav = g.station(NavigationStation)
    nav._start_attack("S-1")
    assert nav._attack_own and nav._attack_level() == Level.ORDER
    g.accepting = True                                          # besättningens förslag, som kaptenen sagt ja till
    nav._start_attack("S-1")
    assert not nav._attack_own and nav._attack_level() == Level.MISSION


def test_a_radio_window_that_waits_is_said_once_with_the_reason():
    g, reports = _game("kuba")
    radio = g.station(RadioStation)
    radio.windows[0] = g.now + 300
    g.bus.publish(HuntSigns(g.now, "ping"))
    for _ in range(3):
        assert not radio._advise(0, "prov", "radio.clear", {"what": "periskopdjup"}, order="periskopdjup", cooldown=0)
    _run(g, 8)
    said = [r for r in reports if r.type == "radio.wait_advice"]
    assert len(said) == 1 and "de jagar oss" in said[0].text and "stänger" in said[0].text


def test_a_new_task_course_comes_when_the_hunt_is_over():
    g, _ = _game("krig")
    nav = g.station(NavigationStation)
    nav._task_name = "prov"
    g.bus.publish(HuntSigns(g.now, "ping"))
    assert nav._task_course_again() is False                    # väntar
    g.knowledge.hunt_t = -10**9
    assert nav._task_course_again() is True                     # platsen finns inte längre: släpps


def _task_given(g, name="fyrplatsen 1"):
    """Staben ger en uppgift med en plats, som telegrammet gör: först ordern, sedan platsen."""
    nav = g.station(NavigationStation)
    g.bus.publish(TasksOrdered(g.now, ("rapport", "fyrar"), "telegram 1"))
    g.bus.publish(PositionReported(g.now, name, nav.est_x + 6.0, nav.est_y, 0.3, g.now, task=True))
    return nav


def test_the_waiting_task_course_is_dropped_when_the_task_is_solved():
    """Övergången fyrar clyde fred råd vila 362: "Uppgiften är löst", och 21 s senare "Staben har gett en ny uppgift … kurs mot fyrplatsen 1"."""
    g, reports = _game()
    g.bus.publish(HuntSigns(g.now, "ping"))                     # jakten: kursen mot uppgiften får vänta
    nav = _task_given(g)
    assert nav._task_name == "fyrplatsen 1" and nav._later
    g.knowledge.hunt_t = -10**9
    assert not nav._task_over("fyrplatsen 1")
    _run(g, 3)
    g.bus.publish(TasksOrdered(g.now, ("patrull",), "rapporten"))      # radion: uppgiften är löst (platsen står kvar på kortet)
    assert "fyrplatsen 1" in g.knowledge.waypoints and nav._task_over("fyrplatsen 1")
    assert nav._task_course_again() is True                     # släpps
    _run(g, 60)
    assert not [r for r in reports if r.type == "nav.suggest.task"]


def test_the_waiting_task_course_still_comes_while_the_task_stands():
    g, reports = _game()
    g.bus.publish(HuntSigns(g.now, "ping"))
    nav = _task_given(g)
    g.knowledge.hunt_t = -10**9
    _run(g, 60)
    assert [r.data["order"] for r in reports if r.type == "nav.suggest.task"][0].startswith("kurs mot fyrplatsen 1")
    assert not nav._later


def test_a_task_course_made_before_the_task_was_solved_is_not_said_after():
    """Rådet gjordes medan uppgiften stod, och låg i kön (eller bakom ett annat råd) när radion sa att den var löst: det dras tillbaka,
    också om det redan står. En ny uppgift på samma plats får sitt råd."""
    g, reports = _game()
    nav = _task_given(g)                                        # rådet görs genast, och sägs om några sekunder
    assert any(q.type == "nav.suggest.task" for q in g.queue.queued())
    _run(g, 1)
    g.bus.publish(TasksOrdered(g.now, ("patrull",), "rapporten"))
    assert nav.vetoes("kurs mot fyrplatsen 1") and nav.vetoes("kurs mot fyrplatsen 1, turbin, fart 8")
    assert not nav.vetoes("kurs mot fyrplatsen 12") and not nav.vetoes("kurs 090")
    _run(g, 60)
    assert not [r for r in reports if r.type == "nav.suggest.task"]
    _run(g, 1)
    _task_given(g)
    assert not nav.vetoes("kurs mot fyrplatsen 1")
    _run(g, 60)
    assert [r for r in reports if r.type == "nav.suggest.task"]
    assert g.active_suggestion() is not None and g.active_suggestion()[0].startswith("kurs mot fyrplatsen 1")
    g.bus.publish(TasksOrdered(g.now, ("patrull",), "rapporten"))
    _run(g, 2)
    assert g.active_suggestion() is None                        # det som står dras tillbaka


def test_the_captains_own_misspelt_course_to_the_place_is_still_asked_about():
    """Vetot gäller navigatörens råd, inte frågan om kaptenens egen order: "Menade ni kurs mot fyrplatsen 1?" kom inte alls när
    uppgiften var löst, och inte heller "okänd order" (granskningen 2026-12-29)."""
    g, reports = _game()
    nav = _task_given(g)
    _run(g, 3)
    g.bus.publish(TasksOrdered(g.now, ("patrull",), "rapporten"))
    _run(g, 30)
    assert nav.vetoes("kurs mot fyrplatsen 1")
    n = len(reports)
    g.command("kusr mot fyrplatsen 1")
    assert not nav.vetoes("kurs mot fyrplatsen 1")
    assert nav.vetoes("kurs mot fyrplatsen 1, turbin, fart 8")      # navigatörens eget råd, om det ännu låg i kön: fortfarande nej
    _run(g, 15)
    assert [r.data["order"] for r in reports if r.type == "order.did_you_mean"] == ["kurs mot fyrplatsen 1"]
    assert g.active_suggestion() is not None and g.active_suggestion()[0] == "kurs mot fyrplatsen 1"    # och den dras inte tillbaka
    g.command("ja")
    _run(g, 10)
    assert any(r.type == "nav.steer" for r in reports)
    assert not [r for r in reports[n:] if r.type in ("nav.suggest.task", "order.suggestion_dropped")]
    _run(g, 300)
    assert nav.vetoes("kurs mot fyrplatsen 1")                      # frågan har stått ut: regeln gäller igen
    g.command("kusr 090")                                           # en annan felskrivning: bara kursen ensam släpps, och bara medan frågan kan stå
    assert nav.vetoes("kurs mot fyrplatsen 1, turbin, fart 8") and not nav.vetoes("kurs mot fyrplatsen 1")
    g.command("kurs 400")                                           # en order med fel värde frågas det inte om
    _run(g, 301)
    assert nav.vetoes("kurs mot fyrplatsen 1")


# --- sparfiler -----------------------------------------------------------------------------------------
def test_an_older_save_without_the_new_fields_is_read():
    g, _ = _game()
    _suggest(g.station(NavigationStation), "kurs 090", Level.LEARN)
    _run(g, 5)
    g.command("ja")
    assert Game.from_state(json.loads(json.dumps(g.to_state()))).followed == g.followed
    for name in ("followed", "suggestion_advice", "_order_by", "declined"):
        g.__dict__.pop(name, None)
    for st in g.stations:
        for name in ("waits", "_put_back", "_later", "evade_call", "_call_seen", "_shake_depth", "_wait_said",
                     "_attack_own", "_task_name", "_task_order", "_unknown_t", "_air_since", "_radar_since", "_must_up_t", "_shake_ran", "_back_t"):
            st.__dict__.pop(name, None)
    old = Game.from_state(json.loads(json.dumps(g.to_state())))
    assert old.followed == ()
    _run(old, 30)


# --- det mätningen hittade ------------------------------------------------------------------------------
def test_the_leg_comes_at_once_when_the_listening_turn_gave_the_contact():
    """Svansen-kort: lyssningsgiren hörde skuggaren, benet väntade i tio minuter, och den hann skjuta."""
    g, _ = _game()
    g.world.time = 600
    g.followed = (Followed("course", 159.0, 500, Level.LEARN, "sonar.suggest.clear_baffles"),)
    plot = g.station(PlotTeam)
    g.knowledge.on_detection("S-8", 550)
    g.knowledge.on_detection("S-9", 100)
    new, old = plot._leg_follows(g.knowledge.track("S-8")), plot._leg_follows(g.knowledge.track("S-9"))
    turn = _parse(g, "kurs 219")
    assert steady(Level.LEARN, turn, g.followed, [], g.now, new) is None
    assert steady(Level.LEARN, turn, g.followed, [], g.now, old).rule == "steady"


def test_the_recording_course_does_not_wait_for_a_ground_we_have_rounded():
    from sim.stations.recording import NEXT
    g, _ = _game()
    f = [Followed("course", 334.0, 1000, Level.SAVE, "nav.suggest.shoal_turn")]
    turn = _parse(g, "kurs 231, fart 6")
    assert steady(Level.MISSION, turn, f, [], 1100, NEXT) is None and steady(Level.MISSION, turn, f, [], 1100)


def test_an_advice_dropped_behind_another_the_captain_took_keeps_its_cooldown():
    g, _ = _game()
    nav, sonar = g.station(NavigationStation), g.station(SonarRoom)
    _suggest(nav, "kurs 334", Level.SAVE, type="nav.suggest.area", data={"course": 334, "area": "X"})
    for _ in range(30):
        g.tick()
        if g.active_suggestion():
            break
    _suggest(sonar, "kurs 231", Level.MISSION, type="nav.suggest.area", data={"course": 231, "area": "X"}, follows=ANY)
    for _ in range(20):
        g.tick()
        if g.held is not None:
            break
    assert g.active_suggestion()[0] == "kurs 334" and g.held.data["order"] == "kurs 231"
    g.command("ja")
    _run(g, 2)
    assert g.held is None and "prov" not in sonar._suggested     # kommer igen, prövat mot det nya läget


def test_down_from_the_radar_does_not_contradict_the_unanswered_evasion():
    """Den passiva kaptenen fick "djup 220" och strax "djup 60" (konvoj-kort)."""
    g, _ = _game(depth=15.0)
    off = g.station(OfficerStation)
    assert off.down_depth(60) == 60
    off._shake_depth = (g.now, 220.0)
    assert off.down_depth(60) == 220
    g.boat.state.ordered_depth = 220.0
    assert off.down_depth(60) != 220                  # vi är redan på väg dit
    g.boat.state.ordered_depth = 15.0
    off._shake_depth = (g.now - HOLD_S - 1, 220.0)
    assert off.down_depth(60) == 60


def test_the_leg_and_the_turn_that_finds_the_contact_again_are_one_plan():
    """Benet lägger kontakten akterut och sonars gir hämtar den: övningens skott fick lösning i 6 av 32 när den ena väntade."""
    from sim.advice import hearing
    g, _ = _game()
    f = [Followed("course", 215.0, 900, Level.LEARN, "plot.suggest:S-1")]
    turn = _parse(g, "kurs 152")
    assert steady(Level.LEARN, turn, f, [], 1020, hearing("S-1")) is None
    assert steady(Level.LEARN, turn, f, [], 1020, hearing("S-2")).rule == "steady"


# --- granskningen 2026-12-23: ett test per fel ----------------------------------------------------------
def _hunt(g, n, every=20, yes=False):
    for _ in range(n):
        if g.now % every == 0:
            g.bus.publish(HuntSigns(g.now, "ping"))
        g.tick()
        if yes and g.active_suggestion():
            g.command("ja")


def _shakes(reports):
    return [r for r in reports if r.type == "off.suggest.shake"]


def _shoal(g, depth, cooldown=0):
    """Navigatörens grundråd, följt."""
    _suggest(g.station(NavigationStation), f"djup {depth}", Level.SAVE, key="shoal", type="nav.suggest.shoal",
             data={"shoal": 80, "dist": 1.0, "depth": depth, "sounded": False}, cooldown=cooldown, alarm=True)
    for _ in range(12):
        g.tick()
        if (s := g.active_suggestion()) and s[0] == f"djup {depth}":
            g.command("ja")
            return
    raise AssertionError("grundrådet kom inte")


def test_a_hunt_that_takes_up_again_is_news_to_the_advice_about_the_radar():
    """krig-kort frö 1: "djup 60" för radarn, "de har troligen kontakt med oss", och inget råd på tio minuter."""
    g, reports = _game(depth=17.0)
    g.bus.publish(HuntSigns(g.now, "ping"))
    _run(g, 8)
    g.command("nej")
    _run(g, 350)
    _suggest(g.station(OfficerStation), "djup 60", Level.ESCAPE, key="down_esm", type="off.suggest.down",
             data={"reason": "Radarn är mycket stark.", "why": "esm", "depth": 60}, cooldown=0, alarm=True)
    _run(g, 5)
    g.command("ja")
    _run(g, 55)
    n, t = len(_shakes(reports)), g.now
    g.station(SonarRoom)._call_evade("ping")
    _hunt(g, 30)
    assert len(_shakes(reports)) == n + 1 and g.active_suggestion()[2] - t < 15
    # och svaret på jakten står fast för fortsatta pingar
    f = [Followed("depth", 220.0, 1000, Level.ESCAPE, "off.suggest.shake")]
    hunt = Concern(Level.ESCAPE, "hunted", 900, EVERYTHING, last=1090, answers=("off.suggest.shake",))
    assert steady(Level.ESCAPE, _parse(g, "djup 140"), f, [hunt], 1100).rule == "steady"


def test_a_scram_leaves_the_depth_of_the_evasion():
    g, reports = _game(depth=60.0)
    g.station(SonarRoom)._call_evade("charges")
    g.bus.publish(HuntSigns(g.now, "splash"))
    _hunt(g, 12)
    assert "turbin" in g.active_suggestion()[0]
    g.boat.sys.reactor = "scram"
    _hunt(g, 60)
    assert "order.suggestion_dropped" in [r.type for r in reports]
    last = _shakes(reports)[-1].data
    assert last["depth"] == _shakes(reports)[0].data["depth"] and "turbin" not in last["order"]


@pytest.mark.parametrize("kind", ["air", "close"])
def test_what_the_periscope_sees_turns_the_advice_from_the_ground(kind):
    from types import SimpleNamespace
    from sim.stations.periscope import PeriscopeWatch
    g, reports = _game(depth=60.0)
    _shoal(g, 18)
    _run(g, 120)
    s, p, t = g.boat.state, g.station(PeriscopeWatch), g.now
    if kind == "air":
        v = SimpleNamespace(id="P1", altitude=300, helo=False, kind="aircraft",
                            state=SimpleNamespace(x=s.x + 2, y=s.y, course=0, speed=180, depth=0))
        p._aircraft(v, 2.0)
    else:
        p.note("close")
        _suggest(p, "djup 100", Level.ESCAPE, key="down_close", type="off.suggest.down",
                 data={"reason": "S-1 är nära.", "why": "close", "designation": "S-1", "depth": 100})
    _run(g, 6)
    down = [r for r in reports if r.type == "off.suggest.down"]
    assert down and g.active_suggestion()[0].startswith("djup ") and g.active_suggestion()[2] - t < 6


def test_the_bridge_says_what_it_sees_too():
    from sim.stations.bridge import BridgeWatch
    g, _ = _game(depth=18.0)
    b = g.station(BridgeWatch)
    b._suggest_dive("bridge_dive", "S-1 är nära.")
    assert ("close", g.now) in [(c.why, c.since) for c in g.concerns()]
    _run(g, 301)
    assert not [c for c in g.concerns() if c.why == "close"]


@pytest.mark.parametrize("own", [False, True])
def test_the_speed_of_the_evasion_does_not_stand_when_we_have_gone_up(own):
    """Farten räknades för 220 meter; på 60 kaviterar den, och det sägs."""
    g, reports = _game(depth=150.0)
    g.station(SonarRoom)._call_evade("ping")
    _hunt(g, 400, yes=True)
    assert g.boat.state.ordered_depth == 220 and g.boat.state.ordered_speed >= 12
    t = g.now
    if own:
        g.command("djup 60")
    else:
        _shoal(g, 60)
    _hunt(g, 90, yes=True)
    cav = [r for r in reports if r.type == "eng.suggest.cavitation"]
    assert cav and g.boat.state.ordered_speed < 10 and g.now - t < 110


def test_the_cavitation_is_said_when_only_the_advice_waits():
    g, reports = _game(depth=60.0)
    st = g.boat.state
    st.ordered_depth, st.speed, st.ordered_speed = 220.0, 13.0, 13.0
    g.boat.sys.propulsion = "turbine"
    g.followed = (Followed("speed", 13.0, g.now, Level.ESCAPE, "off.suggest.shake"),)
    _hunt(g, 12)
    types = [r.type for r in reports]
    assert "eng.cavitating" in types and "eng.suggest.cavitation" not in types


def test_new_charges_at_the_depth_we_chose_give_a_new_depth_but_not_on_the_way():
    g, reports = _game(depth=60.0)
    sonar, st = g.station(SonarRoom), g.boat.state
    sonar._call_evade("charges")
    g.bus.publish(HuntSigns(g.now, "splash"))
    _run(g, 12)
    g.command("ja")
    first = st.ordered_depth
    _run(g, 5)
    sonar._call_evade("charges")                    # på väg ned: de är inte inställda på det nya djupet
    _run(g, 10)
    assert len(_shakes(reports)) == 1
    _run(g, 150)
    assert abs(st.depth - first) < 5
    sonar._call_evade("charges")
    _run(g, 10)
    assert len(_shakes(reports)) == 2 and _shakes(reports)[-1].data["depth"] != first


def test_charges_while_a_silent_torpedo_may_be_astern_give_a_depth():
    from sim.events import TorpedoInWater
    g, reports = _game(depth=60.0)
    g.bus.publish(TorpedoInWater(g.now, 1, "astern", 180.0, until=g.now + 700))
    _run(g, 70)
    g.station(SonarRoom)._call_evade("charges")
    g.bus.publish(HuntSigns(g.now, "splash"))
    _run(g, 15)
    r = _shakes(reports)[-1]
    assert r.data["depth"] > 60 and "fart" not in r.data["order"]       # farten är torpedens undanmanöver
    # hörs den nu är bara torpedens undanmanöver i fråga
    g, reports = _game(depth=60.0)
    g.knowledge.torpedo_t = g.now
    g.station(SonarRoom)._call_evade("charges")
    _run(g, 15)
    assert not _shakes(reports)


def test_the_decoy_is_in_the_one_advice_and_comes_back_when_it_is_withdrawn():
    from sim.stations.torpedo_room import TorpedoRoom
    g, reports = _game(depth=60.0)
    room = g.station(TorpedoRoom)
    n = room.decoys
    g.station(SonarRoom)._call_evade("ping")
    _hunt(g, 10)
    r = _shakes(reports)[-1]
    assert r.data["order"].endswith(", skenmål") and "skenmål, djup " in r.text and "имитатор" in r.speech
    assert "torp.suggest.decoy" not in [x.type for x in reports] and not room.decoy_due()
    g.boat.sys.reactor = "scram"
    for _ in range(40):
        _hunt(g, 1)
        if len(_shakes(reports)) == 2:
            break
    assert g.active_suggestion()[0].endswith(", skenmål")               # rådet i sin nya form har det med
    g.command("ja")
    _hunt(g, 60)
    assert room.decoys == n - 1 and "torp.suggest.decoy" not in [x.type for x in reports]


def test_the_radar_that_drove_us_down_is_remembered():
    """sundet: samma fixråd var trettionde minut, avbrutet av samma radar varje gång."""
    g, _ = _game()
    nav, off = g.station(NavigationStation), g.station(OfficerStation)
    assert _suggest(nav, "periskopdjup", Level.LEARN)
    _run(g, 5)
    g.command("ja")
    _run(g, 90)
    _suggest(off, "djup 60", Level.ESCAPE, key="ned", type="off.suggest.down", data={"reason": "Prov.", "why": "esm", "depth": 60})
    _run(g, 5)
    g.command("ja")
    t = g.drives[-1]
    off._esm_last["prov"] = ("mycket stark", t)     # radarn som drev ned oss
    g.invalidate_views()
    up, course = "periskopdjup", "kurs 090"
    g.followed = ()                                 # bara minnet, inte de tio minuterna

    def wait(level, *a, **k):
        return g.advice_wait(up, level, *a, **k)

    def at(s):
        g.world.time = t + s
        g.invalidate_views()
    at(400)                                         # fara (a) är över: bara minnet
    assert g.driven_down() and wait(Level.LEARN).rule == "driven" and wait(Level.MISSION).why == "radar"
    assert wait(Level.MISSION, deadline=g.now + 900) is None        # sambandstiden stänger
    assert g.advice_wait(course, Level.LEARN) is None and wait(Level.LEARN, "?") is None
    at(1900)                                        # det nödvändiga väntar en halvtimme, det andra en timme
    assert wait(Level.LEARN, needed=True) is None and wait(Level.MISSION, needed=True) is None and wait(Level.MISSION)
    at(3601)
    assert wait(Level.LEARN) is None and not g.driven_down()
    g.drives = (t - 4000, t)                        # en gång till: dubbelt så länge
    at(5000)
    assert wait(Level.LEARN) and wait(Level.MISSION) and wait(Level.LEARN, needed=True) is None
    x, y = g.own_position_estimate()
    g.drives_at = (x + 6.0, y)                      # båten har flyttat sig: det är inte samma område
    assert wait(Level.LEARN) is None


def test_a_necessary_way_up_says_the_risk_in_the_same_breath():
    g, reports = _game()
    off, nav = g.station(OfficerStation), g.station(NavigationStation)
    _run(g, 1300)
    off._esm_last["prov"] = ("mycket stark", g.now - 1200)
    g.invalidate_views()
    assert not _suggest(nav, "periskopdjup", Level.LEARN) and nav.waits.rule == "driven"
    assert _suggest(nav, "periskopdjup", Level.LEARN, needed=True)
    _run(g, 6)
    r = next(r for r in reports if r.type == "nav.suggest.fix")
    assert "Radarn var mycket stark för 20 minuter sedan: en kort titt." in r.text and "20 минут назад" in r.speech


def test_a_near_ping_holds_the_fix_and_a_far_one_does_not():
    g, _ = _game()
    nav, sonar = g.station(NavigationStation), g.station(SonarRoom)
    _run(g, 5)
    sonar.heard_ping_t = g.now
    g.invalidate_views()
    assert g.advice_wait("periskopdjup", Level.LEARN) is None and nav._idle_fix_sigma() == 1.0
    sonar._near_ping_t = g.now
    g.invalidate_views()
    assert g.advice_wait("periskopdjup", Level.LEARN).why == "ping"
    assert g.advice_wait("periskopdjup", Level.LEARN, needed=True).why == "ping"        # inte minuten efter
    g.world.time += 601
    g.invalidate_views()
    assert g.advice_wait("periskopdjup", Level.LEARN, needed=True) is None and g.advice_wait("periskopdjup", Level.LEARN)


def test_the_fix_that_cannot_wait_is_taken_before_the_boat_dives_for_the_radar():
    g, _ = _game()
    nav, off = g.station(NavigationStation), g.station(OfficerStation)
    _run(g, 5)
    off._esm_last["prov"] = ("mycket stark", g.now)
    nav._must_fix_t = g.now
    nav.last_fix_t = 0
    g.command("djup 17")
    g.invalidate_views()
    assert nav.fix_first() and not off.vetoes("fix") and g.advice_wait("fix", Level.LEARN) is None
    g.bus.publish(HuntSigns(g.now, "ping"))                     # jakten räcker för att vända
    g.invalidate_views()
    assert not nav.fix_first() and off.vetoes("fix")


def test_the_fix_must_be_taken_before_shoal_water_or_when_we_are_blind():
    g, _ = _game("sundet")
    nav = g.station(NavigationStation)
    nav.fix_sigma = 0.3
    assert nav.fix_must() is None
    nav.fix_sigma = 3.2
    assert nav.fix_must() == "blind"
    nav.fix_sigma = 1.5                                         # djupt vatten åt alla håll: fixen kan vänta
    assert nav.fix_must() is None
    chart = g.knowledge.bathymetry                              # samma osäkerhet, men grund inom räckhåll
    x, y = next((x, float(y)) for y in range(0, 40) for x in (nav.est_x,) if float(chart.depths(x, float(y))) < 21)
    nav.est_x, nav.est_y, nav._must_t = x, y - 1.0, None
    assert nav.fix_must() == "shoal"


def test_the_boat_stays_up_for_the_staffs_answer():
    from sim.stations.radio.common import REPLY_S
    g, _ = _game(depth=17.0)
    radio, sonar = g.station(RadioStation), g.station(SonarRoom)
    radio._reply_t = g.now + REPLY_S
    g.invalidate_views()
    assert radio.awaits_reply() and g.advice_wait("djup 120", Level.LEARN).why == "answer"
    assert g.advice_wait("djup 120", Level.ESCAPE) is None
    sonar._layer_for = "S-9"
    assert sonar._layer_level() == Level.LEARN
    sonar._layer_for = "ping"
    assert sonar._layer_level() == Level.ESCAPE
    radio._reply_t = None
    g.invalidate_views()
    assert g.advice_wait("djup 120", Level.LEARN) is None


def test_the_submarine_we_are_to_report_is_no_reason_to_stay_deep():
    from sim.duellen import DUEL
    from sim.knowledge import ContactTrack
    from sim.reports import Quality
    from sim.tma import Solution
    g, _ = _game()
    radio, k = g.station(RadioStation), g.knowledge
    k.tracks["S-1"] = ContactTrack("S-1", g.now, "ubåt, atomdriven", solution=Solution(
        g.now, g.now, (2.0, 0.0, 5.0, 0.0), 2.0, 0.0, 90.0, 5.0, 2.0, 90.0, 0.3, 5, 1, Quality.OSAKER, 40, 1200, True, 0.5))
    k.tracks["S-1"].held = True
    assert radio._threat_near()[0] == "S-1"
    k.order_tasks = frozenset({DUEL})
    assert radio._threat_near() is None


def test_sonar_does_not_ask_for_the_layer_while_we_sneak_from_the_shadower():
    from sim.duellen import TAIL
    g, _ = _game(depth=50.0)
    sonar = g.station(SonarRoom)
    asked = []
    sonar.suggest = lambda key, *a, **kw: asked.append(key) or True
    g.knowledge.order_tasks = frozenset({TAIL})
    assert sonar._suggest_layer("S-1") and not asked
    g.knowledge.order_tasks = frozenset({"patrull"})
    assert sonar._suggest_layer("S-1") and asked == ["layer"]


def test_the_boat_that_just_went_up_for_a_fix_is_not_asked_to_the_bottom():
    g, _ = _game(depth=60.0)
    nav, k = g.station(NavigationStation), g.knowledge
    _run(g, 5)
    k.threat_held = lambda *a, **kw: True
    nav._wreck_proposal = lambda: None
    nav.bottom_here = lambda: (110.0, "sand")
    nav._dive_forbidden_here = lambda: False
    nav._radio_window_pending = lambda: False
    nav.last_fix_t = 0
    assert nav._settle_proposal() is not None
    g.followed = (Followed("depth", 17.0, g.now, Level.LEARN, "nav.suggest.fix"),)
    assert nav._settle_proposal() is None
    nav.last_fix_t = g.now + 1                                  # fixen är tagen
    assert nav._settle_proposal() is not None
    k.order_tasks = frozenset({"fyrar"})
    nav.lights_done = lambda: False
    assert nav._settle_proposal() is None


def test_the_search_leg_waits_for_the_plots_leg():
    from sim.duellen import DUEL
    from sim.knowledge import Waypoint
    g, _ = _game()
    off, k = g.station(OfficerStation), g.knowledge
    _run(g, 5)
    x, y = g.own_position_estimate()
    k.order_tasks, k.task_place = frozenset({DUEL}), "rutan"
    k.waypoints["rutan"] = Waypoint("rutan", x, y, 0.1, g.now)
    asked = []
    off.suggest = lambda key, *a, **kw: asked.append(key) or True
    g.followed = (Followed("course", 90.0, g.now, Level.LEARN, "plot.suggest:S-1"),)
    off._duel_watch()
    assert not asked
    g.followed = ()
    off._duel_watch()
    assert asked == ["duel_search"]


def test_the_bottom_does_not_break_off_the_evasion():
    """karibien frö 102 och 104: sprang på turbinen, låg stilla vid vraket sex minuter senare och sänktes där."""
    g, _ = _game()
    f = (Followed("speed", 11.0, g.now, Level.ESCAPE, "off.suggest.shake"),)
    g.followed = f
    g.bus.publish(HuntSigns(g.now, "ping"))
    assert g.advice_wait("botten", Level.ESCAPE).rule == "steady"


def test_a_far_ping_does_not_break_off_a_fix():
    g, _ = _game(depth=17.0)
    sonar = g.station(SonarRoom)
    for cause, level in (("far", Level.LEARN), ("ping", Level.ESCAPE)):
        sonar._layer_for = cause
        assert sonar._layer_level() == level


def test_the_waiting_point_waits_for_the_hunt_to_go_quiet():
    g, _ = _game("sundet")
    nav = g.station(NavigationStation)
    nav._publish_wait_point = lambda: (nav.est_x + 3, nav.est_y)
    said = []
    nav.suggest = lambda key, *a, **k: said.append(key)
    g.knowledge.hunt_t = g.now - 400
    nav._harbor_watch()
    assert not said
    g.knowledge.hunt_t = g.now - 700
    nav._harbor_watch()
    assert said == ["harbor_wait"]


def test_the_radio_goes_up_after_the_aircraft_when_the_window_closes():
    """kuba-kort frö 110: flygradar, "jag säger till när vi kan gå upp", och sedan inget."""
    g, _ = _game()
    up = _parse(g, "periskopdjup")
    air = Concern(Level.ESCAPE, "air", 800, SHALLOW, last=1000, eases=120)
    assert danger(Level.MISSION, up, 60, [air], "", 1100, 1500) and danger(Level.MISSION, up, 60, [air], "", 1130)
    assert danger(Level.MISSION, up, 60, [air], "", 1130, 1500) is None
    assert danger(Level.MISSION, up, 60, [air], "", 1130, 4000).why == "air"       # gott om tid: vänta
    off = g.station(OfficerStation)
    off._air_close_t = off._air_since = g.now
    c = next(c for c in off.concerns() if c.why == "air")
    assert c.last == g.now and c.eases == 120


def test_a_promise_from_the_radio_is_taken_back_when_the_window_has_closed():
    g, reports = _game("kuba")
    radio = g.station(RadioStation)
    radio.windows[0] = g.now + 20
    radio.window_len = 60
    radio._wait_said, radio._wait_open = (0,), 0
    radio._prewarned.add(0)
    radio._next_msg = 1
    _run(g, 95)
    said = [r for r in reports if r.type in ("radio.wait_over", "radio.missed")]
    assert len(said) == 1 and radio._wait_open is None


def test_the_radio_does_not_say_wait_when_the_advice_is_free_in_a_moment():
    g, reports = _game("kuba")
    radio = g.station(RadioStation)
    radio.windows[0] = g.now + 300
    radio.window_len = 3600
    for left, n in ((120, 0), (400, 1)):
        g.followed = (Followed("depth", 60.0, g.now - HOLD_S + left, Level.ESCAPE, "off.suggest.down"),)
        assert not radio._advise(0, f"prov{left}", "radio.clear", {"what": "periskopdjup"}, order="periskopdjup", cooldown=0)
        _run(g, 8)
        assert [r.type for r in reports].count("radio.wait_advice") == n


def test_the_attack_the_captain_said_yes_to_says_what_it_waits_for():
    from sim import phrases as P
    d = dict(what="konvojen", basis="base", passage_min=8, dist=2.5, side=1, designation="S-1", target_course=200.0,
             target_speed=9.0, quality=None)
    text = P.PHRASES["nav.attack.arrived"]({**d, "waits": "hunted", "advice": "fart 3 och djup 90"})
    assert text.endswith("För skottet behöver vi fart 3 och djup 90, men det får vänta: de jagar oss.")
    assert "vänta" not in P.PHRASES["nav.attack.arrived"](d)
    # efter jakten är målet tvärs om några minuter: då står undanmanövern inte i vägen
    g, _ = _game()
    f = (Followed("speed", 13.0, g.now - 120, Level.ESCAPE, "off.suggest.shake"),)
    g.followed = f
    assert g.advice_wait("fart 3", Level.MISSION, "nav.suggest.attack")
    assert g.advice_wait("fart 3", Level.MISSION, "nav.suggest.attack", g.now + 480) is None


def test_every_broken_advice_has_words_for_what_is_broken_off():
    say = lambda what, axis: phrases._changed("Kapten, vakthavande. X.", {"what": what, "axis": axis, "why": None}, False)
    assert "Vi avbryter väntan i smyg." in say("nav.suggest.wait", "motor")
    for axis in ("depth", "speed", "course", "motor"):
        for ru in (False, True):
            assert phrases._changed("X.", {"what": "något.annat", "axis": axis, "why": None}, ru) != "X."


def test_the_layer_advice_says_what_is_new():
    g, reports = _game(depth=30.0)
    sonar = g.station(SonarRoom)
    assert sonar._suggest_layer("S-4")
    _run(g, 6)
    r = next(r for r in reports if r.type == "sonar.suggest.layer")
    assert "S-4 är ny, och vi ligger ovanför språngskiktet" in r.text and "цель 4" in r.speech


def test_the_layer_after_a_near_ping_is_a_way_to_escape_and_stands_when_the_hunt_begins():
    """jagad-kort: "djup 120", och sex sekunder senare "förslaget gäller inte längre"."""
    g, reports = _game(depth=30.0)
    assert g.station(SonarRoom)._suggest_layer("ping")
    _run(g, 5)
    g.bus.publish(HuntSigns(g.now, "ping"))
    _run(g, 3)
    assert "order.suggestion_dropped" not in [r.type for r in reports]


# --- andra granskningen 2026-12-23: ett test per fel ------------------------------------------------------
def test_the_turbine_comes_at_once_when_the_hunt_begins_after_an_advice_about_the_depth_only():
    """karibien frö 149: helikoptern doppade, "djup 200", och rådet om turbinen dröjde nio minuter in i jakten."""
    g, reports = _game(depth=120.0)
    g.command("smygmotor")
    g.command("fart 4")
    _run(g, 30)
    g.station(SonarRoom)._call_evade("ping")
    for _ in range(60):
        g.tick()
        if g.active_suggestion():
            g.command("ja")
    assert [("speed" in r.data) for r in _shakes(reports)] == [False]
    t = g.now
    _hunt(g, 15, every=5)
    r = _shakes(reports)[-1]
    assert "turbin, fart" in r.data["order"] and r.alarm and g.active_suggestion()[2] - t < 15
    g.command("ja")
    _hunt(g, 300)
    assert len(_shakes(reports)) == 2                           # och sedan står det


def test_the_radar_drives_us_down_when_the_necessary_fix_is_never_taken():
    """clyde frö 150: uppe för fixen, kursrådet trängde undan den, och båten låg fyra minuter under en stark radar."""
    from sim.stations.navigation.common import FIX_ASK_S
    g, _ = _game(depth=17.0)
    nav = g.station(NavigationStation)
    nav.last_fix_t, nav._must_fix_t = -1, g.now
    g.command("djup 17")
    _run(g, 5)
    assert nav.fix_first()
    asked = []
    nav.suggest = lambda key, *a, **kw: asked.append((key, kw.get("level"))) or True
    nav.uncertainty = lambda: 1.5
    g.knowledge.waypoints["platsen"] = _waypoint(g, 8.0)
    nav._suggest_task_course("platsen", cooldown=0)
    assert not asked and "_task_course_again" in [m for m, _ in nav._later]      # kursen väntar på fixen
    nav.update()
    assert ("fix_now", Level.MISSION) in asked
    _run(g, FIX_ASK_S)
    assert not nav.fix_first()                                  # ingen fix: radarn gäller igen
    nav.tasks["fix"] = object()
    assert nav.fix_first()                                      # tas den, tas den klart
    del nav.tasks["fix"]


def _waypoint(g, away):
    from sim.knowledge import Waypoint
    x, y = g.own_position_estimate()
    return Waypoint("platsen", x + away, y, 0.1, g.now)


def test_pings_while_a_silent_torpedo_may_be_astern_give_a_depth():
    from sim.events import TorpedoInWater
    g, reports = _game(depth=60.0)
    g.bus.publish(TorpedoInWater(g.now, 1, "astern", 180.0, until=g.now + 700))
    _run(g, 70)
    g.station(SonarRoom)._call_evade("ping")
    _hunt(g, 15)
    r = _shakes(reports)[-1]
    assert r.data["depth"] > 60 and "fart" not in r.data["order"]


def test_the_report_about_a_ship_does_not_wait_for_its_pings():
    """karibien och norska: målet pingade, väntan började om för varje ping, och lösningen blev för gammal."""
    g, _ = _game()
    _run(g, 5)
    sonar = g.station(SonarRoom)
    sonar._near_ping_t = g.now
    g.invalidate_views()
    up = "periskopdjup"
    assert g.advice_wait(up, Level.MISSION, needed=True).why == "ping"
    assert g.advice_wait(up, Level.MISSION, needed=True, about="S-1") is None
    sonar._near_ping_t = -1
    g.bus.publish(HuntSigns(g.now, "ping"))
    g.invalidate_views()
    assert g.advice_wait(up, Level.MISSION, needed=True, about="S-1").rule == "danger"      # jakten håller den
    risk = g.mast_risk()
    from sim.advice import masts
    parts = _parse(g, up)
    assert masts(Level.MISSION, parts, 100, [risk], 0, risk.t + 170, needed=True, about="S-1").why == "hunted"
    assert masts(Level.MISSION, parts, 100, [risk], 0, risk.t + 181, needed=True, about="S-1") is None
    assert masts(Level.MISSION, parts, 100, [risk], 1, risk.t + 181, needed=True)                   # det andra väntar längre


def test_the_way_to_a_place_stands_like_a_course_and_says_when_it_is_broken_off():
    """karibien frö 182: plottets ben, sonars kurs och "kurs mot linjejagaren 7" inom fyra minuter, utan ett ord om varför."""
    from sim.advice import settings
    g, reports = _game()
    nav, plot = g.station(NavigationStation), g.station(PlotTeam)
    assert settings(_parse(g, "kurs mot Linjejagaren 7, turbin")) == {"course": "linjejagaren 7", "motor": "turbine"}
    f = [Followed("course", "linjejagaren 7", 1000, Level.MISSION, "nav.suggest.task")]
    leg = _parse(g, "kurs 131")
    assert steady(Level.LEARN, leg, f, [], 1100).why == "nav.suggest.task"
    assert steady(Level.LEARN, _parse(g, "vak"), f, [], 1100).rule == "steady"      # inte råken för en fix mitt i vägen dit
    assert changed(_parse(g, "kurs mot linjejagaren 7"), f, 1100) == [] and changed(_parse(g, "väntläget"), f, 1100) == f
    # tvärtom: uppdraget får avbryta benet, och säger det
    g.knowledge.waypoints["platsen"] = _waypoint(g, 8.0)
    _suggest(plot, "kurs 131", Level.LEARN, type="plot.suggest", data={"designation": "S-1", "quality": 1, "course": 131, "first": True})
    _run(g, 5)
    g.command("ja")
    _run(g, 1)
    nav._suggest_task_course("platsen", cooldown=0)
    _run(g, 6)
    r = next(r for r in reports if r.type == "nav.suggest.task")
    assert "Vi avbryter plottets ben." in r.text and "Прекращаем галс." in r.speech


def test_the_navigator_does_not_ask_for_the_way_again_while_the_leg_runs():
    g, _ = _game()
    nav, k = g.station(NavigationStation), g.knowledge
    k.waypoints["platsen"] = _waypoint(g, 8.0)
    k.order_tasks, k.task_place = frozenset({"rapport"}), "platsen"
    nav.ship.ordered_course = 270.0
    asked = []
    nav.suggest = lambda key, *a, **kw: asked.append(key) or True
    g.followed = (Followed("course", 270.0, g.now, Level.LEARN, "plot.suggest:S-1"),)
    nav._task_watch()
    assert not asked
    g.followed = ()
    nav._task_watch()
    assert asked == ["task_platsen"]


def test_an_attack_on_the_contact_of_the_leg_is_the_next_step():
    from sim.advice import hearing
    g, _ = _game()
    f = [Followed("course", 131.0, 1000, Level.LEARN, "plot.suggest:S-1")]
    attack = _parse(g, "anfall S-1")
    assert changed(attack, f, 1100, hearing("S-1")) == [] and changed(attack, f, 1100, hearing("S-2")) == f


def test_a_no_is_remembered_for_the_same_advice():
    from sim.advice import DECLINED_S
    g, _ = _game()
    nav = g.station(NavigationStation)
    _suggest(nav, "kurs 090", Level.LEARN, cooldown=0)
    _run(g, 5)
    g.command("nej")
    _run(g, 60)
    assert not _suggest(nav, "kurs 090", Level.LEARN, cooldown=0)
    assert _suggest(nav, "kurs 120", Level.LEARN, key="annan", cooldown=0)          # en annan order
    assert _suggest(nav, "kurs 090", Level.ESCAPE, key="undan", cooldown=0)         # det som räddar oss kommer som förut
    assert _suggest(nav, "kurs 090", Level.LEARN, key="fråga", cooldown=0, follows=ASKED)
    assert Game.from_state(json.loads(json.dumps(g.to_state()))).declined == g.declined
    g.world.time += DECLINED_S
    g.invalidate_views()
    assert _suggest(nav, "kurs 090", Level.LEARN, cooldown=0)


def test_the_radio_does_not_send_us_up_when_there_is_no_time():
    """krig-kort frö 198: "föreslår antenndjup" på 180 meter, fyrtio sekunder innan tiden stängde."""
    g, _ = _game("kuba", depth=180.0)
    radio = g.station(RadioStation)
    radio.windows[0], radio.window_len = g.now - 100, 140
    for name in ("_threat_near", "_threat_lost"):
        setattr(radio, name, lambda *a, **k: None)
    asked = []
    radio._advise = lambda i, key, *a, **kw: asked.append(key) or True
    radio._clear_advice(0, radio.windows[0])
    assert not asked
    radio.window_len = 1000
    radio._clear_advice(0, radio.windows[0])
    assert asked == ["clear0"]


def test_sonar_does_not_take_back_the_speed_it_just_asked_for():
    g, _ = _game()
    sonar = g.station(SonarRoom)
    g.boat.state.speed = 13.0
    asked = []
    sonar.suggest = lambda key, *a, **kw: asked.append(key) or True
    sonar._back_t = g.now
    assert sonar._suggest_slow() and not asked
    g.world.time += 1801
    assert sonar._suggest_slow() and asked == ["slow"]


# --- uppdragets pågående steg (regel f, `stations/steps.py`) ----------------------------------
def test_a_step_keeps_what_it_needs_from_lower_advice_only():
    g, _ = _game(depth=17.0)
    c = [Concern(Level.MISSION, "step", 0, step=Step("fraktfartyget", up=True, way=90.0, speed=5.0, serves=("plot.suggest:S-2",)))]

    def waits(level, order, mark="", follows="", depth=17.0):
        return danger(level, _parse(g, order), depth, c, follows, mark=mark)
    for order in ("djup 120", "kurs 270", "fart 2", "botten", "kurs 270, fart 6"):
        assert waits(Level.LEARN, order) is not None and waits(Level.LEARN, order).rule == "step", order
        assert waits(Level.ROUTINE, order, follows=ANY) is not None         # också nästa steg i en plan
        for level in (Level.SAVE, Level.ESCAPE, Level.MISSION):
            assert waits(level, order) is None                              # faran och uppdraget själva
    for order in ("djup 25", "kurs 110", "fart 6", "periskop", "smygmotor"):
        assert waits(Level.LEARN, order) is None, order                     # det steget inte behöver
    assert waits(Level.LEARN, "kurs 270", mark="plot.suggest:S-2") is None  # benet mot fartyget hjälper det
    assert waits(Level.LEARN, "kurs 270", mark="plot.suggest:S-5") is not None


def test_a_step_is_no_news():
    c = Concern(Level.MISSION, "step", 500, step=Step("posten", afloat=True))
    f = Followed("depth", 17.0, 100, Level.MISSION, "nav.suggest.fix")
    g, _ = _game()
    assert steady(Level.MISSION, _parse(g, "djup 120"), [f], [c], 550) is not None      # det följda rådet står kvar
