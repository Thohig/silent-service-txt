"""Oraklet (kalibrering/orakel.py) larmar för de fel det ska hitta."""
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kalibrering"))

import pytest  # noqa: E402

from orakel import SLOW_S, HavsOrakel, Orakel, truth_ids  # noqa: E402
from sim.events import ReportDelivered
from sim.game import Game  # noqa: E402
from sim.knowledge import ContactTrack  # noqa: E402
from sim.reports import Quality, Report  # noqa: E402
from sim.scenario import build_scenario  # noqa: E402
from sim.zigzag import ConvoyEstimate  # noqa: E402


def _game(key="kuba"):
    g = Game(build_scenario(key, random.Random(1)), seed=1, warm_up=False)
    return g, Orakel(g)


def _deliver(g, type_, data=None, kind="info", quality=None, role="navigator"):
    g._deliver(Report(g.now, "Test", type_, dict(data or {}), role=role, kind=kind, quality=quality))


def test_grounding_without_warning_is_flagged_and_with_warning_not():
    g, o = _game()
    g.world.mission["grounded_t"] = g.now
    o.tick()
    assert [a[0] for a in o.larm] == ["grund_utan_varning"]
    g2, o2 = _game()
    _deliver(g2, "nav.suggest.land", {"shoal": 10, "dist": 0.5, "course": 90, "order": "kurs 090"},
             kind="suggest")
    g2.world.mission["grounded_t"] = g2.now
    o2.tick()
    assert not any(a[0] == "grund_utan_varning" for a in o2.larm)


def test_the_same_suggestion_again_and_again_is_flagged():
    g, o = _game()
    for i in range(4):
        g.world.time += 120
        _deliver(g, "nav.suggest.fix", {"sigma": 1.2, "order": "periskopdjup"}, kind="suggest")
    assert any(a[0] == "tjatar" for a in o.larm)


def test_the_same_report_four_times_a_minute_is_flagged():
    """Länsningens "farligt mycket vatten" var 2–4:e s (handprovet 2026-12-20); torpedens bäring får komma tätt."""
    g, o = _game()
    for i in range(4):
        g.world.time += 10
        _deliver(g, "dc.bilge.danger", {"water": 8.0}, role="engineer")
        _deliver(g, "sonar.torpedo.bearing", {"bearing": 10 + i}, role="sonar")
    assert [a[0] for a in o.larm] == ["upprepar"]
    g2, o2 = _game()
    for i in range(4):
        g2.world.time += 30                             # 90 s: inget tjat
        _deliver(g2, "dc.bilge.danger", {"water": 8.0}, role="engineer")
    assert not o2.larm


def test_a_wrong_sure_solution_is_flagged():
    from sim.stations.sonar_room import SonarRoom
    from sim.tma import Solution
    g, o = _game()
    v = next(c for c in g.world.contacts if c.side == "enemy")
    sensor = g.station(SonarRoom).sensor
    d = "S-1"
    sensor.designation_of = lambda vid, d=d, v=v: d if vid == v.id else None
    g.knowledge.on_detection(d, g.now)
    tr = g.knowledge.tracks[d]
    own = g.world.own.state
    x, y = own.x + 10.0, own.y + 10.0                    # långt från sanningen
    tr.solution = Solution(t=g.now, t_ref=g.now, state=(x, y, 0.0, 0.0), x=x, y=y, course=0.0,
                           speed=0.0, range_nm=14.1, bearing=45.0, range_sigma=0.1, course_sigma=5.0,
                           speed_sigma=0.5, quality=Quality.SAKER, n_obs=40, span_s=1200,
                           own_maneuvered=True, rms_residual=0.5)
    from sim.stations.plot import solution_data
    _deliver(g, "plot.improved", {"designation": d, "solution": solution_data(tr.solution)},
             kind="solution", quality=Quality.SAKER, role="plot")
    assert any(a[0] == "säker_men_fel" for a in o.larm)


def test_text_checks():
    g, o = _game()
    _deliver(g, "system.text", {"text": "Avstånd 2.5 nm, kurs 45 och None"})
    kinds = [a[2] for a in o.larm if a[0] == "text"]
    assert any("None" in k for k in kinds) and any("punktdecimal" in k for k in kinds)


def test_only_a_low_speed_the_crew_asked_for_is_flagged():
    """Kaptenens egen "fart 3", 30 s före sonars råd om fart 4 (karibien stavfel frö 1), är hans; följer han rådet är farten besättningens."""
    for own, order, flagged in ((3, None, False), (4, None, False), (None, 3, False), (None, 4, True)):
        g, o = _game()
        st = g.boat.state
        st.depth = st.ordered_depth = 60.0
        st.order_speed(own or 10)
        _deliver(g, "sonar.suggest.clear_baffles", {"minutes": 11, "course": 65, "speed": 4, "order": "kurs 065, fart 4"}, kind="suggest", role="sonar")
        if order:
            st.order_speed(order)
        for _ in range(SLOW_S // 60 + 3):
            g.world.time += 60 - g.now % 60
            o.tick()
        assert ("låg_fart_kvar" in [a[0] for a in o.larm]) is flagged, (own, order)


# ---------------------------------------------------------------------- haven (VK1)
def _sea(says_yes=True):
    g = Game(build_scenario("kuba", random.Random(1)), seed=1, warm_up=False)
    o = HavsOrakel(g, says_yes=says_yes)
    o.tick()
    return g, o


def _advise(g, o, type_, order, role="sonar", yes=True, after=20):
    """Ett råd, och kaptenens ja `after` sekunder senare."""
    _deliver(g, type_, {"order": order, "made_t": g.now, "sigma": 1.0, "depth": 100, "course": 10, "layer": 60, "speed": 5,
                        "minutes": 5, "designation": "S-1", "now": False, "why": "shot", "reason": "Radar.", "area": "havet", "dist": 5.0, "clear": False, "shoal": 60, "water": 60}, kind="suggest", role=role)
    if yes:
        g.world.time += after
        o.tick()
        g.suggestion = (order, "", g.now)
        g.command("ja")
        o.tick()


def _kinds(o):
    return [a[0] for a in o.larm]


def test_advice_taken_back_without_a_reason_is_flagged_and_with_one_not():
    for reason in (False, True):
        g, o = _sea()
        g.command("djup 60")
        g.world.time += 700
        o.tick()
        _advise(g, o, "sonar.suggest.layer", "djup 120")
        g.world.time += 240
        o.tick()
        if reason:
            o.reason_t = g.now
        g.world.time += 5
        _advise(g, o, "radio.suggest.task_report", "djup 60", yes=False)
        assert ("råd_vänds" in _kinds(o)) is not reason
        assert "råd_mot_varandra" not in _kinds(o)


def test_the_same_course_said_again_is_no_quarrel():
    """Clyde hem: land förut "kurs 170" och vägen ut "kurs 180" på kurs 350 är samma väg, fast girarna går åt var sitt håll. Och vägen ut
    tillbaka till kursen sonar redan bett om efter lyssningen är inget nytt råd, men det är den innan sonar lyssnat klart."""
    g, o = _sea()
    g.boat.state.ordered_course = 350.0
    _advise(g, o, "nav.suggest.search", "kurs 169", yes=False)
    g.world.time += 25
    _advise(g, o, "nav.suggest.exit", "kurs 180", yes=False)
    assert _kinds(o) == []
    for back in (True, False):
        g, o = _sea()
        g.command("kurs 270")
        g.world.time += 700
        o.tick()
        _advise(g, o, "sonar.suggest.clear_baffles", "kurs 330")
        g.world.time += 180
        if back:
            _advise(g, o, "sonar.baffles.clear", "kurs 270", yes=False)
            g.world.time += 240
        o.tick()
        _advise(g, o, "nav.suggest.exit", "kurs 270", yes=False)
        assert ("råd_vänds" in _kinds(o)) is not back


def test_two_stations_pulling_each_way_within_a_minute_are_flagged():
    g, o = _sea()
    g.command("djup 60")
    g.world.time += 700
    o.tick()
    _advise(g, o, "sonar.suggest.layer", "djup 120", yes=False)
    g.world.time += 30
    _advise(g, o, "nav.suggest.fix", "periskopdjup", yes=False)
    assert _kinds(o) == ["råd_mot_varandra"]
    g, o = _sea()                                       # samma håll, och en och samma station: inget
    _advise(g, o, "sonar.suggest.layer", "djup 120", yes=False)
    g.world.time += 30
    _advise(g, o, "off.suggest.down", "djup 150", yes=False)
    assert not o.larm


def test_the_same_advice_four_times_an_hour_although_the_captain_said_yes():
    for yes in (True, False):
        g, o = _sea()
        for _ in range(4):
            g.world.time += 900
            o.tick()
            _advise(g, o, "nav.suggest.fix", "fix", yes=yes)
        assert ("samma_råd" in _kinds(o)) is yes


def test_restarting_the_reactor_after_every_new_scram_is_not_the_same_advice():
    for scram in (True, False):
        g, o = _sea()
        for _ in range(4):
            g.world.time += 800
            o.tick()
            if scram:
                _deliver(g, "reactor.scram", {"cause": "tryckvåg"}, role="maskin")
            _advise(g, o, "eng.suggest.restart", "starta reaktorn", yes=False)
            o.accepted[("eng.suggest.restart", "starta reaktorn")] = g.now
        assert ("samma_råd" in _kinds(o)) is not scram


def test_advice_that_cannot_be_followed_is_flagged():
    g, o = _sea()
    _advise(g, o, "sonar.suggest.layer", "djup 420", yes=False)
    assert _kinds(o) == ["råd_omöjligt"]
    for order, bad in (("periskop", True), ("periskopdjup, periskop", False)):
        g, o = _sea()
        g.command("djup 100")
        o._possible(Report(g.now, "Test", "off.suggest.look", {}, role="officer", kind="suggest"), order)     # spelet släpper det redan
        assert _kinds(o) == (["råd_omöjligt"] if bad else [])


def test_a_boat_left_lying_still_is_flagged_unless_the_captain_stopped_it():
    for own in (False, True):
        g, o = _sea()
        st = g.boat.state
        if own:
            g.command("fart 0")
        st.speed = st.ordered_speed = 0.0
        st.depth = st.ordered_depth = 60.0
        for _ in range(70):
            g.world.time += 10
            o.tick()
        assert _kinds(o) == ([] if own else ["stilla"])


def test_a_torpedo_without_advice_is_flagged():
    for advised in (False, True):
        g, o = _sea()
        g.knowledge.torpedo_t = g.now
        o.tick()
        g.world.time += 30
        if advised:
            _advise(g, o, "sonar.suggest.evade", "kurs 090", yes=False)
        for _ in range(40):
            g.world.time += 1
            o.tick()
        assert ("fara_utan_råd" in _kinds(o)) is not advised


def test_only_advice_that_answers_the_danger_counts_and_an_old_order_does_not():
    for advice, order, before, silent in (("nav.suggest.fix", "periskopdjup", None, False), ("sonar.suggest.depth_change", "djup 160", None, True),
                                          ("", "", "djup 200", False), ("", "", "fart 20", False)):
        g, o = _sea()
        if before:                                      # djupt eller fort sedan förut: det svarar inte på det nya
            g.command(before)
            g.boat.state.depth = g.boat.state.ordered_depth
        g.world.time += 400
        o.tick()
        g.knowledge.torpedo_t = g.now
        o.tick()
        g.world.time += 20
        if advice:
            _advise(g, o, advice, order, yes=False)
        for _ in range(50):
            g.world.time += 1
            o.tick()
        assert ("fara_utan_råd" not in _kinds(o)) is silent, (advice, before)
    g, o = _sea()                                       # kaptenens egen order efter att faran började räknas
    g.knowledge.torpedo_t = g.now
    o.tick()
    g.world.time += 5
    g.command("djup 160")
    for _ in range(70):
        g.world.time += 1
        o.tick()
    assert "fara_utan_råd" not in _kinds(o)


def test_a_boat_still_running_on_the_crews_advice_needs_no_new_one_for_a_destroyer():
    for own in (False, True):
        g, o = _sea()
        _advise(g, o, "sonar.suggest.depth_change", "djup 200", yes=True)
        g.world.time += 700
        o.tick()
        if own:
            g.command("djup 50")                        # kaptenen bröt undanmanövern, över skiktet
            g.boat.state.depth = 50.0
            g.world.time += 700
        assert o._evading("jagare", g.now) is not own and not o._evading("sjunkbomb", g.now)


def test_a_shoal_in_the_middle_of_the_escape_does_not_end_it():
    """Navigatören lyfter oss över ett grund (Clyde, bevakningen; Karibien, spaningen): samma undanmanöver. Bröts den redan räknas inte grundet."""
    for broken in (False, True):
        g, o = _sea()
        _advise(g, o, "sonar.suggest.depth_change", "djup 200", yes=True)
        o.tick()
        if broken:
            g.command("djup 50")
            o.tick()
        g.world.time += 100
        _advise(g, o, "nav.suggest.shoal", "djup 40", role="navigator", yes=True)
        g.boat.state.depth = 40.0                       # över skiktet: under det räknas smygfarten för sig
        o.tick()
        assert o._evading("jagare", g.now) is not broken


def test_a_shoal_long_after_the_escape_is_no_part_of_it():
    g, o = _sea()
    _advise(g, o, "sonar.suggest.depth_change", "djup 200", yes=True)
    o.tick()
    g.world.time += 1200
    _advise(g, o, "nav.suggest.shoal", "djup 40", role="navigator", yes=True)
    g.boat.state.depth = 40.0
    o.tick()
    assert not o._evading("jagare", g.now)


@pytest.mark.parametrize("r, hunted, alarms", [(3.1, False, 0), (2.8, False, 1), (3.1, True, 1)])
def test_a_destroyer_that_only_brushed_the_limit_is_no_danger_and_one_that_stays_is(monkeypatch, r, hunted, alarms):
    """Jagad frö 9: jagaren passerade på 2,98 sjömil och gick ifrån, utan jakt."""
    from types import SimpleNamespace
    g, o = _sea()
    st = g.boat.state
    st.depth = st.ordered_depth = 40.0
    v = SimpleNamespace(id="U9E1", kind="destroyer", side="enemy", sunk=False, state=SimpleNamespace(x=st.x + r, y=st.y))
    monkeypatch.setattr(type(g.world), "contacts", property(lambda self: [v]), raising=False)
    monkeypatch.setattr(g.knowledge, "hunted", lambda *a, **k: hunted)
    o.escape, o.answered_t, o.evaded_t = (-1.0, -1.0), -10**9, -10**9
    o.danger["jagare"], o.danger_by = g.now, {v.id: g.now}
    g.world.time += 61
    o._dangers()
    assert len([a for a in o.larm if a[0] == "fara_utan_råd"]) == alarms


def test_the_watch_officer_who_says_why_we_stay_has_answered_the_destroyer():
    for told in ("off.tail_destroyer", "off.report"):
        g, o = _sea()
        _deliver(g, told, {"designation": "S-1", "range": None, "within": 3, "sneak": True, "now": 40, "depth": 120}, role="officer")
        assert o.answered_t < g.now and (o.stays_t == g.now) is (told == "off.tail_destroyer")


def test_advice_that_may_be_repeated_is_not_counted_as_nagging_with_another():
    g, o = _sea()
    o.says_yes = False
    for typ in ("nav.suggest.shoal",) * 5 + ("nav.suggest.search",):
        g.world.time += 60
        _advise(g, o, typ, "djup 60", yes=False)
    assert "tjatar" not in _kinds(o)


def test_the_advice_to_go_on_with_the_attack_is_no_answer_to_a_torpedo():
    """"Aktiv sonar" för skottets skull räknades som svar på en torped, och larmet teg."""
    g, o = _sea()
    _deliver(g, "off.suggest.attack_ping", {"order": "aktiv sonar", "designation": "S-1", "range": None, "within": 3, "sol": None, "hunted": True}, role="officer")
    assert o.answered_t < g.now and o.stays_t == g.now


@pytest.mark.parametrize("danger, alarms", [("jagare", 0), ("torped", 1), ("sjunkbomb", 1)])
def test_the_reason_why_we_stay_answers_only_the_destroyer(danger, alarms):
    """Under ett håll teg oraklet om allt, också om en torped som ingen gav råd om."""
    g, o = _sea()
    g.boat.state.depth = g.boat.state.ordered_depth = 40.0
    _deliver(g, "off.attack.hold", {"designation": "S-1", "range": None, "within": 3, "sol": None, "hunted": True}, role="officer")
    g.world.time += 40
    o.escape, o.answered_t, o.evaded_t = (-1.0, -1.0), -10**9, -10**9
    o.danger[danger] = g.now
    g.world.time += 61
    o._dangers()
    assert len([a for a in o.larm if a[0] == "fara_utan_råd"]) == alarms


def test_a_second_destroyer_that_brushes_the_limit_does_not_hide_the_first(monkeypatch):
    from types import SimpleNamespace
    g, o = _sea()
    st = g.boat.state
    st.depth = st.ordered_depth = 40.0
    a, b = (SimpleNamespace(id=i, kind="destroyer", side="enemy", sunk=False, state=SimpleNamespace(x=st.x + 3.2, y=st.y)) for i in "AB")
    monkeypatch.setattr(type(g.world), "contacts", property(lambda self: [a, b]), raising=False)
    monkeypatch.setattr(g.knowledge, "hunted", lambda *x, **k: False)
    monkeypatch.setattr(o, "_held", lambda v: True)
    monkeypatch.setattr(o, "_known_near", lambda v: True)
    o.escape, o.answered_t, o.evaded_t = (-1.0, -1.0), -10**9, -10**9
    for i in range(20):
        g.world.time += 10
        a.state.x = st.x + max(1.0, 3.2 - 0.08 * i)
        b.state.x = st.x + (2.95 if 6 <= i <= 9 else 3.2)
        o._destroyers()
        o._dangers()
    assert [x[0] for x in o.larm].count("fara_utan_råd") == 1


def test_a_danger_may_turn_a_lower_advice_and_a_told_reason_is_a_reason():
    """Rådens ordning: undkomma går före fixen, inte tvärtom; och säger rådet självt varför det vänder är det ett skäl."""
    for level, change, flagged in ((2, None, False), (4, None, True), (4, {"why": "radar"}, False), (4, {"why": None}, True)):
        g, o = _sea()
        g.command("djup 60")
        g.world.time += 700
        o.tick()
        _advise(g, o, "nav.suggest.fix", "periskopdjup")
        o.followed["djup"] = (*o.followed["djup"][:4], 4, o.followed["djup"][5])
        g.world.time += 240
        o.tick()
        data = {"order": "djup 120", "made_t": g.now, "layer": 60, "depth": 120}
        g.suggestion_advice = {"level": level, "mark": "sonar.suggest.layer"}      # som `Game._deliver`: nivån är inte i rapporten
        o._advice(Report(g.now, "Test", "sonar.suggest.layer", {**data, "change": change}, role="sonar", kind="suggest"), "djup 120")
        assert ("råd_vänds" in _kinds(o)) is flagged, (level, change)


def test_up_again_when_the_ship_has_passed_and_the_cable_on_the_way_home_are_planned():
    _, o = _sea()
    assert o._planned("djup", "sonar.collision_course", "off.suggest.freight_up") and o._planned("fart", "nav.suggest.exit", "radio.cable.fast")
    assert not o._planned("djup", "sonar.suggest.layer", "off.suggest.freight_up") and not o._planned("fart", "sonar.baffles.clear", "radio.cable.fast")


def test_the_level_is_read_from_a_real_suggestion():
    """Nivån tas ur rapporten innan den levereras: läses den på fel ställe är regeln om rådens ordning tyst utan verkan."""
    from sim.advice import Level
    from sim.stations.sonar_room import SonarRoom
    g, o = _sea()
    levels = []
    g.bus.subscribe(ReportDelivered, lambda e: levels.append(o._level(e.report)) if e.report.type == "sonar.suggest.slow" else None)
    g.station(SonarRoom).suggest("prov", "sonar.suggest.slow", {"speed": 10}, order="fart 4", level=Level.LEARN)
    for _ in range(30):
        g.tick()
    assert levels == [4]


def test_the_next_leg_and_a_turn_from_the_shoal_are_no_reversal():
    for first, then in (("plot.suggest", "plot.suggest"), ("sonar.suggest.astern_lost", "nav.suggest.shoal_turn")):
        g, o = _sea()
        assert o._planned("kurs", first, then) and not o._planned("kurs", then, "nav.suggest.search")


def test_tasks_the_staff_could_not_give_are_told(capsys):
    import skytt
    rows = [{"key": "frakt krig ja", "seed": s, "mins": 0, "larm": [], "shots": [], "out": "", "ej_givet": True} for s in range(3)]
    assert skytt.sea_report(rows) == 0 and "frakt krig ja: 0 av 3 gick att ge" in capsys.readouterr().out
    plan = skytt.sea_plan({"läge": "fullt", **dict.fromkeys(("hav", "skede", "bot", "frön", "timmar", "uppdrag"), "")})
    assert {j[1] for j in plan if j[0] == "par"} == set(skytt.TASKS) and {j[2] for j in plan if j[:2] == ("par", "frakt")} == {"kris"}


def test_truth_ids_in_a_reports_data_are_flagged_but_not_designations():
    assert truth_ids({"a": ["S-1", {"b": "DD1"}], "c": "mot SS2."}, {"DD1", "SS2", "S1"}) == {"DD1", "SS2"}
    g, o = _sea()
    vid = next(iter(o.ids - {g.boat.id}))
    _deliver(g, "nav.suggest.fix", {"sigma": 1.2, "order": "periskopdjup", "target": vid}, kind="suggest")
    assert "sanningsid" in _kinds(o)


def test_the_captain_who_misspells_orders_and_an_exception_in_the_clock_is_an_alarm():
    """Felstavade order i hytten med starpom i befälet fällde klockan: boten som stavar fel, och undantaget blir ett larm."""
    import skytt
    typist = skytt.sea_bot("stavfel", 5)
    slips = [typist.slip("gå hytten") for _ in range(200)]
    assert len(set(slips)) > 30 and sum(s != "gå hytten" for s in slips) > 150
    g, o = _game()
    given = []
    plain = g.command

    def command(text, *a, **kw):
        given.append(text)
        if len(given) == 25:
            raise KeyError("klockan")
        return plain(text, *a, **kw)
    g.command = command
    typist.begin(g)
    skytt._play(g, typist, o, 6 * 3600)
    assert len(given) == 25 and "undantag" in _kinds(o) and any("KeyError" in a[2] for a in o.larm)
    assert any(t not in typist.ORDERS and t != "ja" for t in given)


def test_the_known_faults_are_counted_apart_and_a_loss_needs_more_than_chance():
    import skytt
    assert skytt.known({"typ": "råd_mot_varandra", "text": "nav.suggest.fix 'periskopdjup' och 50 s senare sonar.suggest.layer 'djup 120'"}) is None
    assert skytt.known({"typ": "råd_vänds", "text": "off.suggest.shake (djup 17 ⇒ 120), 5 min senare radio.suggest.task_report 'periskopdjup'"})
    assert skytt.known({"typ": "råd_vänds", "text": "nav.suggest.area (kurs 50 ⇒ 170), 0 min senare sonar.baffles.clear 'kurs 050'"}) is None
    assert skytt.known({"typ": "råd_vänds", "text": "sonar.baffles.clear (kurs 170 ⇒ 50), 0 min senare nav.suggest.area 'kurs 170'"}) is None
    assert skytt.known({"typ": "samma_råd", "text": "nav.suggest.record_wait 'väntläget' 4 gånger"}) is None      # rättat 2026-12-25
    assert skytt.known({"typ": "stilla", "text": "nav.suggest.fix sonar.suggest.layer"}) is None
    assert skytt.known({"typ": "oense_om_uppdraget", "text": "staben avgjorde uppdrag 2 (frakt: rapporterad)"}) is None
    rows = [{"key": "duell krig ja", "med": i < 12, "utan": False} for i in range(24)]
    assert skytt.pair_verdict(rows)[:2] == (12, 0) and skytt.pair_verdict(rows)[2] < skytt.LOSS_P
    assert skytt.pair_verdict(rows[10:14])[2] == 0.25                       # två förluster av fyra: kan vara slump
    plan = skytt.sea_plan({"läge": "snabbt", **dict.fromkeys(("hav", "skede", "bot", "frön", "timmar", "uppdrag"), "")})
    assert {j[1] for j in plan} == {*skytt.SEAS, *skytt.PASSES} and {j[3] for j in plan} == set(skytt.SEA_BOTS)


def test_an_order_from_the_directives_is_not_advice_the_captain_followed():
    """Starpom med befälet: fart 8 enligt direktivet är inte rådet radion gav tio minuter tidigare."""
    g, o = _sea()
    g.command("fart 5")
    g.world.time += 700
    o.tick()
    _advise(g, o, "radio.suggest.leave", "djup 150, fart 4", yes=False)
    g.command("fart 8", by="starpom")
    assert "fart" not in o.followed
    g.command("djup 150", by="starpom")
    assert o.followed["djup"][3] == "radio.suggest.leave"


def test_the_way_home_is_played_and_only_in_the_seas():
    """`skede=hem`: krisen löses, staben kallar hem, och besättningens råd på vägen ut prövas."""
    import skytt
    from sim.game import Game
    a = dict.fromkeys(("hav", "skede", "bot", "frön", "timmar", "uppdrag"), "")
    fast = skytt.sea_plan({"läge": "snabbt", **a})
    assert sorted(j[1] for j in fast if j[2] == skytt.HOME) == sorted(skytt.SEAS)
    assert {j[1] for j in skytt.sea_plan({"läge": "fullt", **a}) if j[2] == skytt.HOME} == set(skytt.SEAS)
    g = skytt.sea_game("norska", 1, skytt.HOME)
    assert isinstance(g, Game) and g.world.epoch.phase == "kris"
    keep = skytt.called_home(g)
    keep()
    assert g.world.epoch.phase == "kris"
    g.world.time += skytt.HOME_S
    keep()
    assert g.world.epoch.phase == "avtal" and g.scenario.theatre.world_ending


# --- utläggning 12: larmen som var oraklets fel -------------------------------------------------------
def test_the_captains_own_words_after_did_you_mean_are_not_the_crews_advice():
    """"Menade ni djup 30?" ja: hans egen order, inte navigatörens "ytläge" från nyss (nord3 stavfel frö 1)."""
    for asked in (False, True):
        g, o = _sea()
        g.command("djup 100")
        g.world.time += 700
        o.tick()
        _advise(g, o, "sonar.suggest.layer", "djup 30", yes=False)
        g.world.time += 100
        o.tick()
        if asked:
            _deliver(g, "order.did_you_mean", {"order": "djup 30", "text": "djup 3o"}, kind="suggest")
        g.suggestion = ("djup 30", "", g.now)
        g.command("ja")
        o.tick()
        g.world.time += 30
        _advise(g, o, "radio.suggest.task_report", "djup 100", yes=False)
        assert ("råd_vänds" in _kinds(o)) is not asked


def test_a_reason_between_the_advice_and_the_captains_yes_counts():
    """Laddningarna föll två sekunder före hans ja till grundrådet: rådet undan dem har ett skäl (fyrar krig frö 24)."""
    for between in (False, True):
        g, o = _sea()
        g.command("djup 100")
        g.world.time += 700
        o.tick()
        _advise(g, o, "sonar.suggest.layer", "djup 60", yes=False)
        if between:
            g.world.time += 10
            o.reason_t = g.now
        g.world.time += 10
        o.tick()
        g.suggestion = ("djup 60", "", g.now)
        g.command("ja")
        o.tick()
        g.world.time += 5
        _advise(g, o, "radio.suggest.task_report", "djup 100", yes=False)
        assert ("råd_vänds" in _kinds(o)) is not between


def test_the_low_speed_is_not_left_behind_while_a_threat_is_heard(monkeypatch):
    """Fyra knop nära ett örlogsfartyg vi hör har ett skäl (karibien kris stavfel frö 2)."""
    for near in (False, True):
        g, o = _game()
        monkeypatch.setattr(g.knowledge, "threat_held", lambda n=near: n)
        st = g.boat.state
        st.depth = st.ordered_depth = 60.0
        st.order_speed(10)
        _deliver(g, "sonar.suggest.clear_baffles", {"minutes": 11, "course": 65, "speed": 4, "order": "kurs 065, fart 4"}, kind="suggest", role="sonar")
        st.order_speed(4)
        for _ in range(SLOW_S // 60 + 3):
            g.world.time += 60 - g.now % 60
            o.tick()
        assert ("låg_fart_kvar" in _kinds(o)) is not near


def test_the_cavitation_after_the_captains_own_way_up_and_the_next_steps_are_planned():
    _, o = _sea()
    assert not o._planned("fart", "off.suggest.shake", "eng.suggest.cavitation")
    o.own_up_t = o.g.now
    assert o._planned("fart", "off.suggest.shake", "eng.suggest.cavitation")
    for axis, first, then in (("djup", "off.suggest.shake", "passage.suggest.ridge"), ("fart", "nav.suggest.land_astern", "nav.suggest.way"),
                              ("djup", "nav.suggest.up", "nav.suggest.task_dive"), ("djup", "off.suggest.shake", "off.suggest.shake")):
        assert o._planned(axis, first, then) and not o._planned(axis, then, "sonar.suggest.slow")


def test_bombs_need_no_advice_when_the_boat_can_go_neither_deeper_nor_faster(monkeypatch):
    """Över botten i Clyde med reaktorn nere: inget djup och ingen fart kvar att föreslå (clyde krig ja frö 1 och 2, fyrarna frö 24)."""
    from sim.stations.navigation import NavigationStation
    for limit, kn, escape, ago, alarms in ((70.0, 2.0, None, 0, 0), (200.0, 2.0, None, 0, 1), (70.0, 12.0, None, 0, 1), (70.0, 12.0, 9.0, 60, 0),
                                           (70.0, 28.0, 4.0, 60, 1), (70.0, 28.0, 9.0, 3600, 1)):    # i smygfart, eller på ett gammalt råd: farten finns kvar
        g, o = _sea()
        st = g.boat.state
        st.depth = st.ordered_depth = 70.0
        monkeypatch.setattr(g.station(NavigationStation), "depth_limit", lambda limit=limit: limit)
        monkeypatch.setattr(g.boat, "max_speed", lambda kn=kn: kn)
        st.ordered_speed = 9.0 if escape is None else escape
        o.escape_t = g.now - ago
        o.escape = None if escape is None else (80.0, escape)      # redan i den fart de föreslog, grundare för bottens skull
        o.danger["sjunkbomb"], o.answered_t = g.now, -10**9
        g.world.time += 61
        o._dangers()
        assert len([a for a in o.larm if a[0] == "fara_utan_råd"]) == alarms


@pytest.mark.parametrize("depth, limit, kn, bottom, alarms", [
    (70.0, 70.0, 7.0, False, 0), (150.0, 150.0, 11.0, False, 0), (70.0, 200.0, 7.0, False, 1), (70.0, 70.0, 6.0, False, 1), (70.0, 70.0, 14.0, False, 1),
    (70.0, 70.0, 7.0, True, 1), (70.0, 70.0, 8.0, False, 0), (70.0, 70.0, 9.0, False, 1)])
def test_bombs_need_no_advice_when_the_boat_already_goes_as_fast_as_it_can_without_cavitating(monkeypatch, depth, limit, kn, bottom, alarms):
    """Inspelningen i Clyde och linjen frö 16: så djupt det går och i högsta tysta farten, på ett råd som är äldre än tio minuter. Nio knop när
    gränsen är 8,8 är för fort: då finns rådet att sakta (clyde krig sänder frö 1)."""
    from sim.stations.navigation import NavigationStation
    g, o = _sea()
    st = g.boat.state
    st.depth = st.ordered_depth = depth
    st.speed = st.ordered_speed = kn
    g.boat.sys.on_bottom = bottom
    monkeypatch.setattr(g.station(NavigationStation), "depth_limit", lambda: limit)
    monkeypatch.setattr(g.boat, "max_speed", lambda: 28.0)
    o.danger["sjunkbomb"], o.answered_t = g.now, -10**9
    g.world.time += 61
    o._dangers()
    assert len([a for a in o.larm if a[0] == "fara_utan_råd"]) == alarms


def test_a_destroyer_counts_from_when_the_crew_can_know_that_it_is_close(monkeypatch):
    """Svaga pingar och ingen lösning: besättningen vet inte att jagaren är inne på tre sjömil (jagad frö 9). Det räknas när den vet."""
    from types import SimpleNamespace
    g, o = _sea()
    st = g.boat.state
    v = SimpleNamespace(id="U9E1", kind="destroyer", side="enemy", sunk=False, state=SimpleNamespace(x=st.x + 4.0, y=st.y))
    monkeypatch.setattr(type(g.world), "contacts", property(lambda self: [v]), raising=False)
    monkeypatch.setattr(g.knowledge, "hunted", lambda *a, **k: True)
    monkeypatch.setattr(o, "_held", lambda v: True)
    known = [False]
    monkeypatch.setattr(o, "_known_near", lambda v: known[0])
    o._destroyers()
    v.state.x = st.x + 2.5
    for _ in range(10):
        g.world.time += 30
        o._destroyers()
    assert "jagare" not in o.danger
    known[0] = True
    o._destroyers()
    assert o.danger["jagare"] == g.now


def test_up_to_listen_and_down_again_is_planned():
    """UT10: radion ber om antenndjup för att lyssna, och två minuter senare om djupet vi hade."""
    for back in ("radio.listened", "radio.suggest.listen_down"):
        g, o = _sea()
        g.command("djup 60")
        g.world.time += 700
        o.tick()
        _advise(g, o, "radio.suggest.listen", "djup 28", role="radio")
        g.world.time += 120
        o.tick()
        _advise(g, o, back, "djup 60", role="radio", yes=False)
        assert "råd_vänds" not in _kinds(o), back


def test_looks_that_show_nothing_are_nagging_and_the_others_not():
    from sim.knowledge import ContactTrack
    from sim.tma import BearingObs
    for seen in (True, False):
        g, o = _sea()
        g.boat.state.depth = g.boat.state.ordered_depth = 17.0       # på djupet får vakthavande nej
        tr = g.knowledge.tracks["S-1"] = ContactTrack("S-1", first_t=g.now)
        tr.observations.append(BearingObs(g.now, 30.0, 1.0, 0.0, 0.0, 0.0, designation="S-1", source="periskop"))
        for _ in range(11):
            g.world.time += 240
            if seen:
                tr.observations.append(BearingObs(g.now, 30.0, 1.0, 0.0, 0.0, 0.0, designation="S-1", source="periskop"))
            _deliver(g, "off.suggest.convoy_look", {"order": "periskop S-1", "designation": "S-1"}, kind="suggest", role="officer")
        assert ("tjatar" in _kinds(o)) is not seen


# ---------------------------------------------------------------------- nattens falsklarm 2026-12-26 (LA1): varje rättning åt båda hållen
@pytest.mark.parametrize("seen, nags", [("var", False), ("aldrig", True), ("först", True)])
def test_looks_for_the_freighter_are_nagging_only_when_the_periscope_sees_nothing(seen, nags):
    """"Periskop S-1" var fjärde minut med nytt avstånd varje gång (frakt framme hytten 361); sonar hör det hela tiden och räknas inte."""
    from sim.knowledge import ContactTrack
    from sim.tma import BearingObs
    g, o = _sea()
    g.boat.state.depth = g.boat.state.ordered_depth = 17.0
    tr = g.knowledge.tracks["S-1"] = ContactTrack("S-1", first_t=g.now)
    for n in range(8):
        g.world.time += 240
        for source in ("sonar", *(("periskop",) if seen == "var" or seen == "först" and n == 0 else ())):
            tr.observations.append(BearingObs(g.now, 30.0, 1.0, 0.0, 0.0, 0.0, designation="S-1", source=source))
        _deliver(g, "off.suggest.freight_look", {"order": "periskop S-1", "designation": "S-1"}, kind="suggest", role="officer")
    assert ("tjatar" in _kinds(o)) is nags


@pytest.mark.parametrize("heard, alarms", [(False, 0), (True, 1)])
def test_away_from_the_shadower_after_the_turn_is_planned_only_when_the_turn_found_it(heard, alarms):
    """Svansen: giren hämtar fram ubåten akterut, och då gäller kursen undan den (norska krig frö 4). Hörde sonar den redan gick giren mot den
    (norska krig frö 501), och det är ett fel."""
    from sim.knowledge import ContactTrack
    g, o = _sea()
    st = g.boat.state
    st.course = st.ordered_course = 24.0
    g.knowledge.tracks.clear()
    tr = ContactTrack("S-7", first_t=g.now)
    tr.held = True
    if heard:
        g.knowledge.tracks["S-7"] = tr
    _deliver(g, "off.suggest.tail_turn", {"order": "kurs 124", "course": 124.0, "minutes": 10}, kind="suggest", role="officer")
    g.world.time += 150
    st.ordered_course = 124.0
    o.followed["kurs"] = (g.now - 150, 24.0, 124.0, "off.suggest.tail_turn", 9, g.now - 151)
    o.reason_t = -10**9
    g.knowledge.tracks["S-7"] = tr
    _deliver(g, "off.suggest.tail_away", {"order": "kurs 047", "designation": "S-7", "bearing": 122.0, "course": 47.0}, kind="suggest", role="officer")
    assert _kinds(o).count("råd_vänds") == alarms


def test_the_same_order_from_two_stations_is_not_nagging_but_from_one_it_is():
    """Undan jagaren till 110 meter två gånger, och ti minuter senare grundet två gånger (clyde krig borta 1)."""
    for types, flagged in ((("off.suggest.shake", "off.suggest.shake", "nav.suggest.shoal", "nav.suggest.shoal"), False),
                           (("nav.suggest.shoal",) * 4, True),
                           (("off.suggest.shake", "nav.suggest.shoal") * 3, True)):       # sex gånger: för många, vem det än är
        g, o = _game()
        for t in types:
            g.world.time += 120
            _deliver(g, t, {"order": "djup 110", "depth": 110, "reason": "", "designation": "S-1", "shoal": 90, "dist": 0.4, "course": 90}, kind="suggest")
        assert ("tjatar" in [a[0] for a in o.larm]) is flagged, types


def test_starpom_carrying_out_four_orders_repeats_nothing_but_the_same_one_does():
    for orders, flagged in ((("ladda tub 8", "kurs mot posten 1", "kurs 166", "djup 40"), False), (("djup 40",) * 4, True)):
        g, o = _game()
        for proposed in orders:
            g.world.time += 10
            _deliver(g, "xo.accept", {"who": "Navigatör", "proposed": proposed}, role="xo", kind="ack")
        assert ("upprepar" in [a[0] for a in o.larm]) is flagged, orders


def _slow_advice(g, type_, order="fart 4"):
    _deliver(g, type_, {"minutes": 11, "course": 65, "speed": 4, "order": order}, kind="suggest", role="sonar")


def test_the_low_speed_belongs_to_the_advice_the_captain_followed():
    """Lyssningsgiren i fart 4, och sex sekunder senare "vi hör dåligt, fart 4": hans ja gäller det senare, och den farten ska stå kvar
    (norska krig stavfel 2). Följde han giren först är den låga farten kvar av den, vad sonar än säger sedan."""
    for followed_first, flagged in ((False, False), (True, True)):
        g, o = _game()
        st = g.boat.state
        st.depth = st.ordered_depth = 60.0
        st.order_speed(8)
        _slow_advice(g, "sonar.suggest.clear_baffles", "kurs 065, fart 4")
        g.world.time += 6
        if followed_first:
            st.order_speed(4)
        _slow_advice(g, "sonar.suggest.slow")
        st.order_speed(4)
        for _ in range(SLOW_S // 60 + 3):
            g.world.time += 60 - g.now % 60
            o.tick()
        assert ("låg_fart_kvar" in [a[0] for a in o.larm]) is flagged


@pytest.mark.parametrize("moved_nm, flagged", [(0.16, False), (0.02, True)])
def test_the_next_lead_may_do_but_not_the_one_just_judged_too_narrow(moved_nm, flagged):
    """En råk på 130 meter var för trång, och nästa låg 290 meter bort (nord3 krig sänder 1). Samma råk som först döms ut och sedan duger larmar."""
    g, o = _sea()
    g.command("periskopdjup")
    g.world.time += 700
    o.tick()
    _deliver(g, "nav.vak.too_narrow", {"order": "fart 5, djup 60", "made_t": g.now, "length": 130, "depth": 60, "cramped": True}, kind="suggest")
    g.world.time += 20
    o.tick()
    g.suggestion = ("djup 60", "", g.now)
    g.command("ja")
    o.tick()
    g.world.time += 200
    g.boat.state.x += moved_nm
    o.tick()
    _deliver(g, "nav.suggest.up", {"order": "ytläge", "made_t": g.now, "kind": "nyis", "open": False}, kind="suggest")
    assert ("råd_vänds" in _kinds(o)) is flagged


@pytest.mark.parametrize("up, flagged", [(True, False), (False, True)])
def test_down_towards_the_lead_in_the_order_only_when_the_masts_have_been_up(up, flagged):
    """Uppe för rapporten och fixen, och sedan vägen till råken i ordern, är nästa ärende (nord3 krig vila 4). Ned igen innan båten var uppe larmar."""
    g, o = _sea()
    g.command("djup 60")
    g.world.time += 700
    o.tick()
    _deliver(g, "nav.suggest.up", {"order": "periskopdjup", "made_t": g.now, "kind": "råk", "open": True}, kind="suggest")
    g.world.time += 20
    o.tick()
    g.suggestion = ("periskopdjup", "", g.now)
    g.command("ja")
    o.tick()
    g.world.time += 280
    g.boat.state.depth = 17.0 if up else 45.0
    o.tick()
    _deliver(g, "nav.suggest.lead", {"order": "djup 60, sök råk", "made_t": g.now, "range": 4.9, "course": 306, "here": False, "depth": 60, "kind": "råk"}, kind="suggest")
    assert ("råd_vänds" in _kinds(o)) is flagged


def test_down_to_look_for_the_lead_and_up_in_it_is_planned():
    _, o = _sea()
    assert o._planned("djup", "nav.suggest.lead", "nav.suggest.up")
    assert not o._planned("djup", "nav.suggest.lead", "radio.suggest.report")


@pytest.mark.parametrize("moved_nm, flagged", [(0.0, True), (0.03, True), (0.3, False)])
def test_down_after_the_listening_and_up_again_only_in_another_lead(moved_nm, flagged):
    """"Djup 60 igen" efter lyssningen, och fem minuter senare "ytläge" i samma råk (nord3 kris frö 144): båten låg kvar, och det är en krock."""
    g, o = _sea()
    g.command("djup 28")
    g.world.time += 700
    o.tick()
    _deliver(g, "radio.listened", {"order": "djup 60", "made_t": g.now, "depth": 60, "clock": "03:40"}, kind="suggest")
    g.world.time += 20
    o.tick()
    g.suggestion = ("djup 60", "", g.now)
    g.command("ja")
    o.tick()
    g.world.time += 300
    g.boat.state.y += moved_nm
    o.tick()
    _deliver(g, "nav.suggest.up", {"order": "periskopdjup", "made_t": g.now, "kind": "råk", "open": True}, kind="suggest")
    assert ("råd_vänds" in _kinds(o)) is flagged


@pytest.mark.parametrize("bottom, flagged", [(200.0, False), (30.0, True)])
def test_back_towards_the_contact_after_the_shoal_only_where_the_bottom_allows(bottom, flagged):
    """Grundet är rundat, och sonar vill mot S-4 för bandet (clyde fred borta 1). Bär bottnen inte på den kursen är det ett fel."""
    g, o = _sea()
    g.command("djup 60")
    g.boat.state.ordered_course = 130.0
    g.world.time += 700
    o.tick()
    _deliver(g, "nav.suggest.shoal_turn", {"order": "kurs 063", "made_t": g.now, "shoal": 30.0, "dist": 0.4, "depth": 20, "course": 63}, kind="suggest")
    g.world.time += 20
    o.tick()
    g.suggestion = ("kurs 063", "", g.now)
    g.command("ja")
    o.tick()
    g.world.time += 270
    o.tick()

    class Seabed:
        def depth_at(self, x, y):
            return bottom
    g.world.env.seabed = Seabed()
    _deliver(g, "sonar.suggest.record_close", {"order": "kurs 231, fart 5", "made_t": g.now, "designation": "S-4", "bearing": 231, "course": 231, "speed": 5},
             kind="suggest", role="sonar")
    assert ("råd_vänds" in _kinds(o)) is flagged


def test_to_and_fro_between_the_shoal_and_the_contact_is_a_fault_the_second_time():
    """En gång rundas grundet. Kommer kursen tillbaka igen inom timmen pendlar båten mellan navigatören och sonar (granskningen av LA1)."""
    g, o = _sea()
    g.command("djup 60")
    g.boat.state.ordered_course = 130.0

    class Seabed:
        def depth_at(self, x, y):
            return 200.0
    g.world.env.seabed = Seabed()
    g.world.time += 700
    o.tick()
    for turn, flagged in ((1, False), (2, True)):
        for type_, order, role in (("nav.suggest.shoal_turn", "kurs 063", "navigator"), ("sonar.suggest.record_close", "kurs 231, fart 5", "sonar")):
            _deliver(g, type_, {"order": order, "made_t": g.now, "shoal": 30.0, "dist": 0.4, "depth": 20, "course": int(order[5:8]),
                                "designation": "S-4", "bearing": 231, "speed": 5}, kind="suggest", role=role)
            g.world.time += 20
            o.tick()
            g.suggestion = (order, "", g.now)
            g.command("ja")
            o.tick()
            g.world.time += 180
            o.tick()
        assert ("råd_vänds" in _kinds(o)) is flagged, turn


def test_only_advice_the_mate_may_not_answer_makes_the_boat_wait_for_the_captain():
    """Starpom säger aldrig ja till ytläge: båten under råken väntade på kaptenen, och låg inte fast (råken nord3 krig 360). Ett råd han får följa,
    ett som kaptenen svarat på och ett som ingen sagt igen på tjugo minuter är inget skäl att ligga still."""
    from orakel import CAPTAINS_S
    for order, answered, later, waits in (("ytläge", False, 600, True), ("djup 60", False, 600, False), ("ytläge", True, 600, False),
                                          ("ytläge", False, CAPTAINS_S + 1, False), ("sänd rapport", False, 600, False)):
        g, o = _sea()
        g.command("djup 100")
        g.world.time += 700
        o.tick()
        _deliver(g, "nav.suggest.up", {"order": order, "made_t": g.now, "kind": "öppet vatten", "open": True}, kind="suggest")
        if answered:
            _deliver(g, "order.declined", kind="ack")
        g.world.time += later
        assert o.waits_for_captain() is waits, (order, answered, later)


def test_under_the_lead_at_the_place_the_mate_waits_for_the_captain(monkeypatch):
    g, o = _sea()
    g.world.time += 700
    assert not o.waits_for_captain()
    monkeypatch.setattr(o._nav(), "_under_lead", lambda: True)
    assert o.waits_for_captain()


@pytest.mark.parametrize("cleared, alarms", [(True, 0), (False, 1)])
def test_the_course_to_the_freighter_after_the_listening_astern_is_planned_only_when_sonar_has_said_clear(cleared, alarms):
    """Sonar lyssnar akterut på kaptenens ja, säger "Akterut är tomt" utan väg tillbaka, och vakthavande ger kursen och farten mot fraktfartyget
    (karibien fred stavfel och borta frö 2, `baffles._freight_next`). Samma råd mitt under lyssningen är en vändning."""
    g, o = _sea()
    st = g.boat.state
    st.course = st.ordered_course = 97.0
    st.speed = st.ordered_speed = 13.0
    o.tick()
    _advise(g, o, "sonar.suggest.clear_baffles", "kurs 037, fart 4")
    assert o.followed["kurs"][3] == o.followed["fart"][3] == "sonar.suggest.clear_baffles"
    g.world.time += 180
    o.tick()
    o.reason_t = -10**9
    if cleared:
        _deliver(g, "sonar.baffles.clear", role="sonar")
        g.world.time += 9
        o.tick()
    _deliver(g, "off.suggest.freight_course", {"order": "kurs 105, fart 8", "course": 105, "speed": 8, "range": 5.4, "bearing": 10.0},
             kind="suggest", role="officer")
    assert _kinds(o).count("råd_vänds") == alarms
    assert "råd_mot_varandra" not in _kinds(o)


def test_sonar_saying_clear_before_the_turn_does_not_excuse_the_next_listening():
    """Ett "Akterut är tomt" från förra lyssningen gäller inte den som pågår."""
    g, o = _sea()
    st = g.boat.state
    st.course = st.ordered_course = 97.0
    _deliver(g, "sonar.baffles.clear", role="sonar")
    g.world.time += 900
    o.tick()
    _advise(g, o, "sonar.suggest.clear_baffles", "kurs 037")
    g.world.time += 60
    o.tick()
    o.reason_t = -10**9
    _deliver(g, "off.suggest.freight_course", {"order": "kurs 105", "course": 105, "speed": 5, "range": 5.4, "bearing": 10.0},
             kind="suggest", role="officer")
    assert _kinds(o).count("råd_vänds") == 1


def _lost(g, o, designation: str, order: str, yes=True) -> None:
    """Sonars gir mot en kontakt som tappats akterut, och kaptenens ja."""
    _deliver(g, "sonar.suggest.astern_lost", {"designation": designation, "bearing": 146.0, "course": 56, "solution": False, "order": order,
                                              "made_t": g.now}, kind="suggest", role="sonar")
    if yes:
        g.world.time += 20
        o.tick()
        g.suggestion = (order, "", g.now)
        g.command("ja")
        o.tick()


@pytest.mark.parametrize("heard, alarms", [("S-5", 0), (None, 1), ("S-6", 1), ("förut", 1), ("flera", 0), ("andra", 1), ("konvojen", 0),
                                           ("konvojen utan den", 1)])
def test_the_course_to_the_freighter_after_the_turn_towards_a_lost_contact_is_planned_only_when_it_is_heard_again(heard, alarms):
    """"S-5 ligger akterut nu … Föreslår kurs 056, så hör vi den igen", och tre minuter senare kursen mot fraktfartyget åt andra hållet (frakt
    karibien kris råd vila 363, båt 2): en vändning mitt under lyssningen. Har sonar sagt att just den kontakten hörs igen sedan giren följdes
    är giren gjord, och kursen dit nästa steg (`freighter._sonar_listens`). En annan kontakt, eller ett besked från före giren, räknas inte.
    Sonar säger det också på en samlad rad ("S-5 (150) och S-6 (170) hörs igen") och om konvojen som en enhet (`_say_regained`)."""
    g, o = _sea()
    st = g.boat.state
    st.course = st.ordered_course = 356.0
    o.tick()
    if heard == "förut":
        _deliver(g, "sonar.regained", {"designation": "S-5", "bearing": 150.0}, role="sonar")
        g.world.time += 60
        o.tick()
    _lost(g, o, "S-5", "kurs 056")
    assert o.followed["kurs"][3] == "sonar.suggest.astern_lost"
    g.world.time += 200
    o.tick()
    if heard in ("S-5", "S-6"):
        _deliver(g, "sonar.regained", {"designation": heard, "bearing": 150.0}, role="sonar")
    elif heard in ("flera", "andra"):
        both = ("S-5", "S-6") if heard == "flera" else ("S-6", "S-7")
        _deliver(g, "sonar.regained.many", {"contacts": [{"designation": d, "bearing": 150.0} for d in both]}, role="sonar")
    elif heard is not None and heard.startswith("konvojen"):
        for d in ("S-5", "S-6"):
            g.knowledge.tracks[d] = ContactTrack(d, g.now - 1200, classification="handelsfartyg", held=d == "S-6" or heard == "konvojen")
        g.knowledge.convoy = ConvoyEstimate(g.now, ("S-5", "S-6"), (), 0.0, 0.0, 90.0, 8.0, None, None, None)
        _deliver(g, "sonar.convoy.regained", {"bearing": 150.0, "held": 2, "total": 2}, role="sonar")
    if heard not in (None, "förut"):
        g.world.time += 9
        o.tick()
    o.reason_t = -10**9
    _deliver(g, "off.suggest.freight_course", {"order": "kurs 344, fart 5", "course": 344, "speed": 5, "range": 5.2, "bearing": 22.0},
             kind="suggest", role="officer")
    assert _kinds(o).count("råd_vänds") == alarms
    assert "råd_mot_varandra" not in _kinds(o)


def test_a_contact_heard_again_does_not_excuse_a_new_turn_towards_another_that_nobody_followed():
    """Giren mot S-5 följdes och S-5 hördes igen. Ber sonar senare om en gir mot S-7 som ingen svarar på, och vakthavande inom minuten om
    kursen mot fraktfartyget åt andra hållet, är det två råd mot varandra."""
    g, o = _sea()
    st = g.boat.state
    st.course = st.ordered_course = 356.0
    o.tick()
    _lost(g, o, "S-5", "kurs 056")
    g.world.time += 100
    o.tick()
    _deliver(g, "sonar.regained", {"designation": "S-5", "bearing": 150.0}, role="sonar")
    g.world.time += 1500
    o.tick()
    st.course = st.ordered_course = 56.0
    o.tick()
    o.reason_t = -10**9
    _lost(g, o, "S-7", "kurs 116", yes=False)
    g.world.time += 30
    o.tick()
    _deliver(g, "off.suggest.freight_course", {"order": "kurs 344, fart 5", "course": 344, "speed": 5, "range": 5.2, "bearing": 22.0},
             kind="suggest", role="officer")
    assert _kinds(o).count("råd_mot_varandra") == 1


@pytest.mark.parametrize("answered, alarms", [(False, 1), (True, 0)])
def test_an_earlier_listening_astern_does_not_excuse_a_new_turn_nobody_followed(answered, alarms):
    """En följd lyssningsgir och sonars "tomt" står kvar i oraklet tills något annat följs på axeln. Ber sonar 25 min senare om en ny gir som
    ingen svarar på, och vakthavande inom minuten om kursen mot fraktfartyget åt andra hållet, är det två råd mot varandra: spelets spärrar
    ska hindra det. Följdes den nya giren och sonar sade tomt inom minuten är paret nästa steg."""
    g, o = _sea()
    st = g.boat.state
    st.course = st.ordered_course = 97.0
    st.speed = st.ordered_speed = 13.0
    o.tick()
    _advise(g, o, "sonar.suggest.clear_baffles", "kurs 037, fart 4")
    g.world.time += 180
    o.tick()
    _deliver(g, "sonar.baffles.clear", role="sonar")
    g.world.time += 1500
    o.tick()
    st.course = st.ordered_course = 37.0
    o.tick()
    o.reason_t = -10**9
    _advise(g, o, "sonar.suggest.clear_baffles", "kurs 337, fart 4", yes=answered, after=10)
    if answered:
        g.world.time += 10
        o.tick()
        _deliver(g, "sonar.baffles.clear", role="sonar")
        o.reason_t = -10**9
    g.world.time += 30
    o.tick()
    _deliver(g, "off.suggest.freight_course", {"order": "kurs 105, fart 8", "course": 105, "speed": 8, "range": 5.4, "bearing": 10.0},
             kind="suggest", role="officer")
    assert _kinds(o).count("råd_mot_varandra") == alarms
    assert "råd_vänds" not in _kinds(o)


@pytest.mark.parametrize("pinger, alarms", [("S-5", 1), ("S-6", 0), (None, 0)])
def test_a_turn_to_find_a_contact_that_sonar_said_had_us_is_flagged(pinger, alarms):
    """Frakt karibien kris råd vila 363, båt 2: "Pingtakten från S-5 har ökat kraftigt. De har troligen kontakt med oss!" 07:35:39, och 07:42:04
    "S-5 ligger akterut nu … Föreslår kurs 056, så hör vi den igen". En annan kontakt som haft oss, eller en pingare utan namn, säger
    inget om S-5: det vet varken sonar eller oraklet."""
    g, o = _game()
    _deliver(g, "sonar.ping.fast", {"bearing": 146.0, **({"designation": pinger} if pinger else {})}, role="sonar")
    g.world.time += 385
    _deliver(g, "sonar.suggest.astern_lost", {"designation": "S-5", "bearing": 146.0, "course": 56, "solution": False, "order": "kurs 056"},
             kind="suggest", role="sonar")
    found = [a for a in o.larm if a[0] == "söker_upp_jägaren"]
    assert len(found) == alarms
    if alarms:
        assert "S-5" in found[0][2] and "kurs 056" in found[0][2]


def test_a_turn_to_find_a_pinger_named_after_it_had_us_is_flagged():
    """Pingaren hade oss innan maskinerna hördes: larmet kom utan namn, och namnet först i "Pingtakten från S-9 har minskat igen"."""
    g, o = _game()
    _deliver(g, "sonar.ping.fast", {"bearing": 180.0}, role="sonar")
    g.world.time += 300
    _deliver(g, "sonar.ping.slow", {"bearing": 180.0, "designation": "S-9"}, role="sonar")
    g.world.time += 400
    _deliver(g, "sonar.suggest.astern_lost", {"designation": "S-9", "bearing": 180.0, "course": 270, "solution": False, "order": "kurs 270"},
             kind="suggest", role="sonar")
    assert len([a for a in o.larm if a[0] == "söker_upp_jägaren"]) == 1


def test_a_turn_to_find_a_contact_before_it_had_us_is_not_flagged_and_each_later_turn_is():
    g, o = _game()
    turn = {"designation": "S-5", "bearing": 146.0, "course": 56, "solution": False, "order": "kurs 056"}
    _deliver(g, "sonar.suggest.astern_lost", turn, kind="suggest", role="sonar")
    assert not [a for a in o.larm if a[0] == "söker_upp_jägaren"]
    _deliver(g, "sonar.ping.fast", {"bearing": 146.0, "designation": "S-5"}, role="sonar")
    for _ in range(2):
        g.world.time += 900
        _deliver(g, "sonar.suggest.astern_lost", turn, kind="suggest", role="sonar")
    assert len([a for a in o.larm if a[0] == "söker_upp_jägaren"]) == 2
