"""Rådens ordning (`sim/advice.py`): bevara båten, undkomma, uppdraget, veta mer, rutin; stå fast; säg varför."""
import ast
import json
import random
from pathlib import Path

import pytest

from sim import phrases
from sim.advice import ANY, ASKED, EVERYTHING, HOLD_S, SHALLOW, Concern, Followed, Level, changed, danger, reason, steady
from sim.events import HuntSigns, ReportDelivered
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


# --- sparfiler -----------------------------------------------------------------------------------------
def test_an_older_save_without_the_new_fields_is_read():
    g, _ = _game()
    _suggest(g.station(NavigationStation), "kurs 090", Level.LEARN)
    _run(g, 5)
    g.command("ja")
    assert Game.from_state(json.loads(json.dumps(g.to_state()))).followed == g.followed
    for name in ("followed", "suggestion_advice", "_order_by"):
        g.__dict__.pop(name, None)
    for st in g.stations:
        for name in ("waits", "_put_back", "_later", "evade_call", "_call_seen", "_shake_depth", "_wait_said",
                     "_attack_own", "_task_name", "_air_since", "_radar_since"):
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
