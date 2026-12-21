"""Rapporten vid sambandstillfället (kuba-kort): målet, radions råd och sonarens hänsyn."""
import random

import pytest

from sim.enemy import DestroyerAI
from sim.events import ReportDelivered
from sim.game import Game
from sim.scenario import (KUBA_SHORT_WARM_S, KUBA_SHORT_WINDOW_IN_S, KUBA_SHORT_WINDOW_S,
                          SCENARIOS, build_scenario, default_scenario)
from sim.goals import ReportGoal
from sim.stations.radio import RadioStation
from sim.stations.sonar_room import SonarRoom


def _game(window_at=60, report=True, seed=3):
    sc = default_scenario(random.Random(seed))
    sc.radio_windows = [window_at]
    sc.radio_window_len = 300
    sc.report_required = report
    sc.world.goals.append(ReportGoal(window_at, window_at + 300, "reported", "report_missed",
                                     contact_sigma_nm=0.5))
    g = Game(sc, seed=seed)
    types = []
    g.bus.subscribe(ReportDelivered, lambda e: types.append((e.report.type, e.report.data)))
    return g, types


def _far(g):
    dd = next(a for a in g.world.ais if isinstance(a, DestroyerAI))
    dd.vessel.state.x, dd.vessel.state.y = 19.5, 19.5           # långt bort, tyst
    return dd


def test_no_report_in_the_window_fails():
    g, _ = _game()
    _far(g)
    g.world.time = 359
    g.tick()
    assert g.world.outcome["outcome"] == "report_missed"


def test_report_sent_and_no_contact_succeeds_but_a_fix_blocks_it():
    g, _ = _game()
    dd = _far(g)
    g.world.mission["last_report_t"] = 120
    o = g.world.own.state
    dd.start_hunt(o.x, o.y, 100, 0.1, t=0)                       # ett skarpt datum på oss
    g.world.time = 360
    g.world._check_outcome()
    assert g.world.outcome is None
    dd.datum.sigma = 1.5                                         # bara pejlingen av sändningen
    g.world._check_outcome()
    assert g.world.outcome["outcome"] == "reported"


def test_radio_suggests_sending_in_the_window_at_periscope_depth():
    g, types = _game(window_at=10)
    _far(g)
    g.command("periskopdjup, fart 3")
    for _ in range(200):
        g.tick()
        if g.active_suggestion() and g.active_suggestion()[0] == "sänd rapport":
            break
    assert any(t == "radio.suggest.report" and d.get("order") == "sänd rapport" for t, d in types)
    g.command("ja")
    for _ in range(40):
        g.tick()
    assert g.world.mission.get("last_report_t") is not None


def test_radio_waits_when_the_plot_has_a_threat_close():
    g, types = _game(window_at=700)
    radio = g.station(RadioStation)
    radio._threat_near = lambda sure_only=False: ("S-1", 3.2)
    g.world.time = 700 - 600
    for _ in range(15):
        g.tick()
    assert any(t == "radio.wait" for t, _ in types)
    assert not any(t == "radio.prewarn" for t, _ in types)
    radio._threat_near = lambda sure_only=False: None
    for _ in range(45):
        g.tick()
    assert any(t == "radio.clear" and d.get("order") == "periskopdjup" for t, d in types)


def test_radio_waits_while_we_attack_and_says_when_it_is_over():
    """Krig-kort frö 11: i skjutläget, konvojen tvärs om 7 minuter, föreslog radion djup 40."""
    from sim.stations.navigation import NavigationStation
    g, types = _game(window_at=700)
    _far(g)
    nav = g.station(NavigationStation)
    nav._attack_pass_t = 700
    g.world.time = 700 - 600
    for _ in range(15):
        g.tick()
    assert any(t == "radio.wait_attack" for t, _ in types)
    assert not any(t in ("radio.prewarn", "radio.clear") for t, _ in types)
    g.world.time = 700 + 300 - 170            # stänger snart: varför ingen rapport
    for _ in range(40):
        g.tick()
    assert any(t == "radio.closing" and d.get("why") == "attack" for t, d in types)
    nav._attack_pass_t = -10**9
    for _ in range(40):
        g.tick()
    clear = [d for t, d in types if t == "radio.clear"]
    assert clear and clear[0].get("attack_over")


def test_sonar_does_not_send_us_under_the_layer_while_up_for_the_radio():
    g, _ = _game(window_at=60)
    g.command("antenndjup")
    sonar = g.station(SonarRoom)
    g.world.time = 70
    assert sonar._up_for_radio()
    assert all(p.key != "idle_layer" for p in sonar.idle_proposals())


@pytest.mark.slow
def test_kuba_short_hands_over_with_the_destroyer_plotted_and_the_window_ahead():
    assert SCENARIOS["kuba-kort"].minutes
    plotted = 0
    for seed in range(4):
        g = Game(build_scenario("kuba-kort", random.Random(seed)), seed=seed, warm_up=False)
        g.warm_up()
        assert g.now == KUBA_SHORT_WARM_S and not g.over
        radio = g.station(RadioStation)
        assert radio.windows == [KUBA_SHORT_WARM_S + KUBA_SHORT_WINDOW_IN_S]
        assert g.world.patrol_end > KUBA_SHORT_WARM_S + KUBA_SHORT_WINDOW_IN_S + KUBA_SHORT_WINDOW_S
        plotted += any(t.threat and t.solution is not None for t in g.knowledge.tracks.values())
        types = []
        g.bus.subscribe(ReportDelivered, lambda e: types.append(e.report.type))
        for _ in range(20):
            g.tick()
        assert {"radio.prewarn", "radio.wait", "radio.wait_lost"} & set(types)   # wait_lost: jagaren nyss tappad
    assert plotted >= 3


def test_radio_does_not_suggest_sending_while_the_air_radar_is_close():
    from sim.events import AirRadarHeard
    from sim.stations import OfficerStation
    g, types = _game(window_at=10)
    _far(g)
    off = g.station(OfficerStation)
    heard = ["stark"]                                            # radarvarnaren hör flyget nära
    off._esm_air = lambda: g.bus.publish(AirRadarHeard(g.now, heard[0]))
    g.command("periskopdjup, fart 3")
    for _ in range(200):
        g.tick()
    assert not any(d.get("order") == "sänd rapport" for _, d in types)
    heard[0] = "medel"
    for _ in range(40):
        g.tick()
    assert any(d.get("order") == "sänd rapport" for _, d in types)


def test_radio_suggests_going_up_again_when_the_aircraft_has_been_quiet():
    from sim.events import AirRadarHeard
    from sim.stations.radio import AIR_QUIET_S
    g, types = _game(window_at=10)
    _far(g)
    g.command("djup 60, fart 3")
    for _ in range(20):
        g.tick()
    g.bus.publish(AirRadarHeard(g.now, "mycket stark"))          # flyget drev ned oss
    t0 = g.now
    while g.now < t0 + AIR_QUIET_S - 2:
        g.tick()
    assert not any(t == "radio.suggest.air_clear" for t, _ in types)
    for _ in range(30):                                          # förslaget når kaptenen
        g.tick()
    assert any(t == "radio.suggest.air_clear" and d.get("order") == "periskopdjup" for t, d in types)


def test_air_clear_needs_time_left_in_the_window():
    from sim.events import AirRadarHeard
    from sim.stations.radio import AIR_LEFT_S
    g, types = _game(window_at=10)                               # fönstret stänger 310
    _far(g)
    g.command("djup 60, fart 3")
    for _ in range(30):
        g.tick()
    g.world.time = 310 - AIR_LEFT_S
    g.bus.publish(AirRadarHeard(g.now - 200, "stark"))
    for _ in range(60):
        g.tick()
    assert not any(t == "radio.suggest.air_clear" for t, _ in types)


def test_radio_says_when_the_window_closes_without_a_report_and_why():
    """kuba-kort frö 7: radion teg medan jagaren hade oss, och spelet tog slut på en missad rapport
    utan ett ord. Nu säger radion halvvägs (högst 5 min före) att fönstret stänger och varför."""
    g, types = _game()
    _far(g)
    for _ in range(60 + 150 + 60):
        g.tick()
    closing = [d for t, d in types if t == "radio.closing"]
    assert len(closing) == 1 and closing[0]["why"] == "depth"


def test_no_closing_warning_once_the_report_is_sent():
    g, types = _game()
    _far(g)
    g.world.own.state.depth = g.world.own.state.ordered_depth = 15.0
    for _ in range(70):
        g.tick()
    g.command("sänd rapport")
    for _ in range(150):
        g.tick()
    assert ("radio.sent" in [t for t, _ in types]) and "radio.closing" not in [t for t, _ in types]


def _warship(g, range_nm, sigma, quality, held=True, seen_ago=0):
    from types import SimpleNamespace
    from sim.knowledge import ContactTrack
    from sim.reports import Quality as Q
    from sim.tma import BearingObs
    tr = ContactTrack("S-9", 0, classification="jagare, ångturbiner, två axlar", class_quality=Q.GOD,
                      held=held, observations=[BearingObs(g.now - seen_ago, 90.0, 1.0, 0.0, 0.0, 0.0)])
    tr.solution = SimpleNamespace(quality=quality, range_nm=range_nm, range_sigma=sigma, t=g.now)
    g.knowledge.tracks["S-9"] = tr
    return tr


def test_a_warship_on_a_poor_solution_counts_as_near_only_when_it_may_be():
    """Konvoj-kort frö 5: jagaren var säker på 4,1 nm, plottet började om efter en manöver (dålig, 5,8 nm)
    och radion föreslog djup 40 för långvågen; två minuter senare hade jagaren oss."""
    from sim.reports import Quality as Q
    g, _ = _game()
    _far(g)
    radio = g.station(RadioStation)
    _warship(g, 5.8, 3.0, Q.DALIG)
    assert radio._threat_near() == ("S-9", 5.8)          # 5,8 − 1,74 < 5
    _warship(g, 10.0, 6.0, Q.DALIG)
    assert radio._threat_near() is None                  # 10 − 3 ≥ 5


def test_radio_waits_after_losing_a_warship_close_by():
    from sim.reports import Quality as Q
    g, _ = _game()
    _far(g)
    radio = g.station(RadioStation)
    _warship(g, 3.0, 1.0, Q.OSAKER, held=False, seen_ago=300)
    assert radio._threat_lost() == ("S-9", 5)
    _warship(g, 3.0, 1.0, Q.OSAKER, held=False, seen_ago=1200)
    assert radio._threat_lost() is None                  # för länge sedan
    _warship(g, 9.0, 1.0, Q.GOD, held=False, seen_ago=300)
    assert radio._threat_lost() is None                  # säkert långt bort


def test_only_a_poor_solution_holding_us_down_makes_the_closing_a_suggestion():
    """Handprovet 2026-12-20 (kuba-kort frö 4, 12, 15): radion väntade på djupet för en jagare med dålig lösning,
    "kanske 4,7–5,6 nm" (sant 8–9 nm vid stängningen), och rapporten missades. När det enda skälet är den dåliga
    lösningen blir stängningen ett förslag att gå upp och sända."""
    g, types = _game()
    _far(g)
    radio = g.station(RadioStation)
    radio._threat_near = lambda sure_only=False: None if sure_only else ("S-9", 5.6)
    for _ in range(60 + 150 + 60):
        g.tick()
        if any(t == "radio.closing" for t, _ in types):
            break
    assert any(t == "radio.wait" for t, _ in types)
    closing = [d for t, d in types if t == "radio.closing"]
    assert len(closing) == 1 and closing[0]["why"] == "poor" and closing[0].get("order") == "periskopdjup"
    g.command("ja")
    for _ in range(140):
        g.tick()
        if any(t == "radio.sent" for t, _ in types):
            break
        if g.active_suggestion() and g.active_suggestion()[0].startswith("sänd"):
            g.command("ja")
    assert any(t == "radio.sent" for t, _ in types)
    # ett hot med en lösning som duger (eller jagade): ingen sändning, som förut
    g2, types2 = _game()
    _far(g2)
    g2.station(RadioStation)._threat_near = lambda sure_only=False: ("S-9", 3.0)
    for _ in range(60 + 150 + 60):
        g2.tick()
    closing = [d for t, d in types2 if t == "radio.closing"]
    assert len(closing) == 1 and closing[0]["why"] == "threat" and "order" not in closing[0]


def test_a_vetoed_closing_suggestion_is_tried_again_and_never_says_we_are_up_on_the_depth():
    """Granskningen av H1 (3): kaptenen beordrade oss ned strax före stängningen, navigatören sa nej till
    periskopdjup (`DOWN_ORDER_HOLD_S`), och radion sa "vi är uppe, sänd rapport" på 150 m och teg sedan. Nu
    försöker radion igen tills förslaget får ges, och säger det som det är när tiden nästan gått."""
    g, types = _game()
    _far(g)
    radio = g.station(RadioStation)
    radio._threat_near = lambda sure_only=False: None if sure_only else ("S-9", 5.6)
    for _ in range(60 + 300):
        if 60 + 300 - g.now == 330:
            g.command("djup 150")
        g.tick()
        if any(t == "radio.closing" for t, _ in types):
            break
    closing = [d for t, d in types if t == "radio.closing"]
    assert len(closing) == 1 and closing[0]["why"] == "poor"
    assert closing[0].get("order") == "periskopdjup"            # förslaget kom när nejet hävdes
    assert g.boat.state.depth > 30                              # och vi var inte uppe
    # nekat ända till slutet: radion säger att vi behöver gå upp, inte att vi är uppe
    g2, types2 = _game()
    _far(g2)
    r2 = g2.station(RadioStation)
    r2._threat_near = lambda sure_only=False: None if sure_only else ("S-9", 5.6)
    g2.command("djup 150")
    r2.suggest = lambda *a, **k: False
    for _ in range(60 + 300):
        g2.tick()
    closing = [d for t, d in types2 if t == "radio.closing"]
    assert len(closing) == 1 and closing[0].get("held") and closing[0]["what"] == "periskopdjup"
    from sim import phrases
    text = phrases.PHRASES["radio.closing"](closing[0])
    assert "vi är uppe" not in text and "vi behöver periskopdjup" in text


def _cleared(g, types):
    radio = g.station(RadioStation)
    radio._threat_near = lambda sure_only=False: ("S-1", 3.2)
    g.world.time = 700 - 600
    for _ in range(15):
        g.tick()
    radio._threat_near = lambda sure_only=False: None
    for _ in range(45):
        g.tick()
        if any(t == "radio.clear" for t, _ in types):
            break
    assert g.active_suggestion() and g.active_suggestion()[0] == "periskopdjup"


def test_radio_says_clear_again_once_when_another_suggestion_took_its_place():
    """Handprovet 2026-12-20 (kuba-kort frö 3): radio.clear och plottets ben kom i samma sekund, boten sa ja till
    benet, och radion föreslog aldrig periskopdjup igen. Nu en gång till efter CLEAR_REPEAT_S."""
    from sim.reports import Report
    from sim.stations.radio.common import CLEAR_REPEAT_S
    g, types = _game(window_at=700)
    _far(g)
    _cleared(g, types)
    g._deliver(Report(g.now, "Sonar", "sonar.suggest.quiet", {"order": "smygmotor", "made_t": g.now},
                      role="sonar", kind="suggest"))
    g.command("ja")
    for _ in range(CLEAR_REPEAT_S + 40):
        g.tick()
    clear = [d for t, d in types if t == "radio.clear"]
    assert len(clear) == 2 and clear[1].get("again") and clear[1]["order"] == "periskopdjup"
    for _ in range(CLEAR_REPEAT_S * 3):
        g.tick()
    assert len([t for t, _ in types if t == "radio.clear"]) == 2       # en gång till, inte mer


def test_radio_does_not_say_clear_again_after_no():
    from sim.stations.radio.common import CLEAR_REPEAT_S
    g, types = _game(window_at=700)
    _far(g)
    _cleared(g, types)
    g.tick()
    g.command("nej")
    for _ in range(CLEAR_REPEAT_S * 2):
        g.tick()
    assert len([t for t, _ in types if t == "radio.clear"]) == 1


def test_a_warship_lost_with_only_a_poor_solution_counts_as_the_poor_solution_at_closing():
    """Kuba-kort frö 4, 12, 15 (handprovet 2026-12-20): jagaren med den dåliga lösningen tappades under väntan, och
    regeln om tappade örlogsfartyg höll oss nere till stängningen. Med bara en dålig lösning räknas den som den dåliga
    lösningen; tappad med en lösning som duger (eller ingen) håller den oss nere som förut."""
    from sim.reports import Quality as Q
    g, _ = _game()
    _far(g)
    radio = g.station(RadioStation)
    radio._threat_near = lambda sure_only=False: None
    _warship(g, 5.2, 2.0, Q.DALIG, held=False, seen_ago=300)
    assert radio._threat_lost() is not None and radio._only_poor_holds() == ("S-9", 5.2)
    _warship(g, 3.0, 0.5, Q.OSAKER, held=False, seen_ago=300)
    assert radio._only_poor_holds() is None
