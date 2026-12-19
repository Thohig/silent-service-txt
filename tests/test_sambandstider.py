"""Sambandstiderna i världspatrullen (M3b 3.10): lägesrapporten på fasta tider, stabens fråga när den saknas,
och fienden som lär sig rytmen (`stations/radio`, `headquarters.py`, `campaign.WorldTheatre._rhythm_acts`)."""
import random

import pytest

from sim.campaign import RHYTHM_LEAD_S, RHYTHM_N, RHYTHM_SIGMA_NM, StaffWarning
from sim.entities import Emission
from sim.events import ReportDelivered
from sim.game import Game
from sim.headquarters import Headquarters
from sim.scenario import build_scenario
from sim.stations.radio.common import PREWARN_S
from sim.stations.radio.station import RadioStation


def _game(seed: int = 1) -> Game:
    return Game(build_scenario("karibien", random.Random(seed)), seed=seed)


def _log(g: Game) -> list:
    out: list = []
    g.bus.subscribe(ReportDelivered, lambda e: out.append(e.report))
    return out


def _until(g: Game, t: int) -> None:
    while g.now < t and not g.over:
        g.tick()


def test_the_order_names_the_report_times_every_six_hours():
    g = _game(1)
    sc = g.scenario
    assert sc.report_windows == tuple(sc.radio_windows[::4])
    assert all(b - a == 6 * 3600 for a, b in zip(sc.report_windows, sc.report_windows[1:]))
    assert "01.30, 07.30, 13.30 OCH 19.30" in sc.secret_order
    assert sc.report_required is False
    # de gamla scenarierna har inga
    assert build_scenario("krig", random.Random(1)).report_windows == ()


@pytest.mark.slow
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_the_radio_asks_for_periscope_depth_before_a_report_time_and_the_cable_otherwise(seed):
    g = _game(seed)
    log = _log(g)
    radio = g.station(RadioStation)
    w0, w1 = g.scenario.radio_windows[:2]
    assert w0 in radio.report_windows and w1 not in radio.report_windows
    _until(g, w0 - PREWARN_S + 30)
    pre = [r for r in log if r.type.startswith("radio.prewarn")]
    assert pre and pre[-1].type == "radio.prewarn" and pre[-1].data.get("report")
    assert pre[-1].data.get("order") == "periskopdjup"
    assert "lägesrapport" in pre[-1].text
    assert radio.up_depth() is not None and radio.up_depth() <= 30
    assert "lägesrapport 07:30" in " ".join(i.text for i in radio.overview_items())
    g.boat.state.depth = g.boat.state.ordered_depth = 40.0      # kabeln tar emot, ingen rapport
    _until(g, w1 - PREWARN_S + 30)
    pre = [r for r in log if r.type.startswith("radio.prewarn")]
    assert pre[-1].type == "radio.prewarn_vlf"


@pytest.mark.slow
def test_at_periscope_depth_the_radio_suggests_the_short_report_and_the_staff_acknowledges_it():
    g = _game(1)
    log = _log(g)
    radio = g.station(RadioStation)
    w0, w1 = g.scenario.radio_windows[:2]
    _until(g, w0 - 60)
    g.command("periskopdjup, fart 4")
    _until(g, w0 + 5 * 60)
    sug = [r for r in log if r.type == "radio.suggest.report"]
    assert sug and sug[-1].data.get("position") and sug[-1].data.get("order") == "sänd kort rapport"
    assert "lägesrapport" in sug[-1].text
    g.command("sänd kort rapport")
    _until(g, w0 + 7 * 60)
    assert radio.sent and radio.sent[-1].kind == "short"
    assert not radio._report_pending()
    leave = [r for r in log if r.type == "radio.suggest.leave"]
    assert leave and leave[-1].data.get("order") in ("djup 100, fart 8", "djup 100, fart 4")
    g.command("djup 40, fart 3")
    _until(g, w1 + 10 * 60)
    texts = radio.delivered
    assert any("RAPPORT NR 1 MOTTAGEN" in t for t in texts)
    assert not any("LÄGESRAPPORTEN" in t for t in texts)


@pytest.mark.slow
def test_a_missed_report_time_is_asked_for_at_the_next_window():
    g = _game(1)
    radio = g.station(RadioStation)
    g.boat.state.depth = g.boat.state.ordered_depth = 40.0
    g.boat.state.ordered_speed = 3.0
    w = g.scenario.radio_windows
    _until(g, w[1] + 10 * 60)                 # 07.30 utan rapport; frågan kommer kl 09.00 (långvåg)
    assert any("LÄGESRAPPORTEN KL 07.30 SAKNAS" in t for t in radio.delivered), (radio.delivered, radio.hq)
    assert radio.hq.missed_reports == 1


def test_a_report_before_the_report_time_counts_for_it():
    g = _game(4)
    radio = g.station(RadioStation)
    w = g.scenario.radio_windows
    radio._reported_t = w[1] + 60             # en rapport vid 09.00, efter 07.30 och före 13.30
    assert w[4] in radio.report_windows and not radio._report_due(4)
    radio._reported_t = w[0] + 60             # vid 07.30: räknas inte för 13.30
    assert radio._report_due(4)


@pytest.mark.slow
def test_after_the_last_send_the_radio_remembers_what_came():
    from sim import phrases
    g = _game(1)
    radio = g.station(RadioStation)
    w = g.scenario.radio_windows
    _until(g, w[0] - 60)
    g.command("periskopdjup, fart 4")
    _until(g, w[0] + 3 * 60)
    g.command("sänd kort rapport")
    _until(g, w[0] + 5 * 60)
    assert radio.sent
    radio._answer = None
    g.knowledge.hunt_t = -10**9
    g.knowledge.air_close_t = radio.sent[-1].t + 14 * 60   # radarvarnaren: flyget nära 14 min efter
    radio._watch_answer()
    assert radio._answer is not None and radio._answer[1] == "air"
    d = radio._report_data(4)
    assert d == {"report": True, "after": "air", "after_min": 14}
    text = phrases.PHRASES["radio.prewarn"]({"clock": "13:30", **d})
    assert "lägesrapport" in text and "flygradar nära efter 14 minuter" in text
    assert "самолёт" in phrases.RU_PHRASES["radio.prewarn"]({"clock": "13:30", **d})
    assert radio._report_data(1) == {}       # inget lägesrapportstillfälle


def test_headquarters_forgets_its_question_when_the_report_comes():
    hq = Headquarters(at_war=True)
    hq.schedule_missed("07.30", None)
    assert hq.queue == ["FRÅN HUVUDSTABEN. LÄGESRAPPORTEN KL 07.30 SAKNAS. RAPPORTERA LÄGE VID NÄSTA SAMBANDSTID."]
    hq.schedule_missed("13.30", None)
    assert len(hq.queue) == 1 and "BEKRÄFTA" in hq.queue[0]
    hq.recalled = True
    hq.schedule_missed("19.30", None)
    assert len(hq.queue) == 1


def _heard(g: Game, t: int) -> None:
    o = g.boat.state
    g.world.emissions.append(Emission("hf", o.x, o.y, g.boat.id, t, duration=60.0))   # pejlas alltid


def test_the_enemy_learns_the_report_times_and_the_aircraft_waits_for_the_next():
    g = _game(1)
    th = g.scenario.theatre
    w = th.report_windows
    for k in range(RHYTHM_N):              # pejlad vid två sambandstider i rad
        g.world.time = w[k] + 60
        _heard(g, g.world.time)
        th._hunt_consequences(g.world)
        g.world.time = w[k] + 30 * 60
        th._rhythm_acts(g.world)
    r = th.rhythm[g.boat.id]
    assert r.n == RHYTHM_N and r.warned and r.datum is not None
    warnings = [i for i in th.assignment(g.boat).queue if isinstance(i, StaffWarning)]
    assert len(warnings) == 1 and "VID ERA SAMBANDSTIDER" in warnings[0].text
    th.air_cue = None
    g.world.time = w[RHYTHM_N] - RHYTHM_LEAD_S - 10
    th._rhythm_acts(g.world)
    assert th.air_cue is None
    g.world.time = w[RHYTHM_N] - RHYTHM_LEAD_S
    th._rhythm_acts(g.world)
    assert th.air_cue == (g.world.time, *r.datum, RHYTHM_SIGMA_NM)
    assert g.world.mission.get("war_rhythm_air") == 1
    # en sambandstid utan pejling: fienden är inte längre säker, och flyget väntar inte vid nästa
    g.world.time = w[RHYTHM_N] + 30 * 60
    th._rhythm_acts(g.world)
    assert r.n == RHYTHM_N - 1 and not r.warned
    th.air_cue = None
    g.world.time = w[RHYTHM_N + 1] - RHYTHM_LEAD_S
    th._rhythm_acts(g.world)
    assert th.air_cue is None


def test_rhythm_is_counted_per_report_time_and_forgets_one_without_a_fix():
    from sim.campaign import Rhythm
    g = _game(2)
    th = g.scenario.theatre
    w = th.report_windows
    th.rhythm[g.boat.id] = Rhythm(n=RHYTHM_N, heard=[], datum=(10.0, 10.0), warned=True)
    g.world.time = w[0] + 31 * 60
    th._rhythm_acts(g.world)
    assert th.rhythm[g.boat.id].n == RHYTHM_N - 1
    th.rhythm[g.boat.id].heard.append(w[1] + 5 * 60)
    g.world.time = w[1] + 31 * 60
    th._rhythm_acts(g.world)
    assert th.rhythm[g.boat.id].n == RHYTHM_N and th.rhythm[g.boat.id].heard == []


@pytest.mark.slow
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_a_look_in_the_periscope_comes_before_the_report(seed):
    from sim.stations.periscope import PeriscopeWatch
    from sim.stations.radio.common import LOOK_WAIT_S
    g = _game(seed)
    log = _log(g)
    w0 = g.scenario.radio_windows[0]
    _until(g, w0 - 3 * 60)
    g.command("periskopdjup, fart 4")
    _until(g, w0 + 30)
    types = [r.type for r in log if r.type in ("radio.suggest.look", "radio.suggest.report")]
    assert types and types[0] == "radio.suggest.look", types
    look = next(r for r in log if r.type == "radio.suggest.look")
    assert look.data.get("order") == "periskop" and "rundblick" in look.text
    g.command("periskop")
    _until(g, w0 + LOOK_WAIT_S - 10)        # efter titten, före väntetidens slut
    assert g.station(PeriscopeWatch).last_look_t >= w0
    assert any(r.type == "radio.suggest.report" and r.data.get("position") for r in log)


@pytest.mark.slow
def test_the_report_comes_anyway_when_no_one_looks():
    from sim.stations.radio.common import LOOK_WAIT_S
    g = _game(1)
    log = _log(g)
    w0 = g.scenario.radio_windows[0]
    _until(g, w0 - 3 * 60)
    g.command("periskopdjup, fart 4")
    _until(g, w0 + LOOK_WAIT_S + 60)
    assert [r.type for r in log if r.type == "radio.suggest.look"]
    assert any(r.type == "radio.suggest.report" for r in log)


@pytest.mark.slow
def test_the_prewarn_is_tried_again_when_the_captain_just_ordered_us_down():
    g = _game(1)
    log = _log(g)
    w0 = g.scenario.radio_windows[0]
    _until(g, w0 - PREWARN_S - 30)
    g.command("djup 120")                   # 30 s före förvarningen: masterna föreslås inte på 2 min
    _until(g, w0 - PREWARN_S + 150)
    pre = [r for r in log if r.type == "radio.prewarn"]
    assert pre and pre[0].data.get("order") == "periskopdjup"


@pytest.mark.slow
@pytest.mark.parametrize("seed", [1, 2])
def test_the_report_is_suggested_while_the_captain_holds_the_periscope_up(seed):
    """Granskningen av 3.10: med periskopet uppe ("periskop upp", pilarna i periskopvyn) väntade radion på titten
    hela sambandstiden och föreslog aldrig rapporten. Kaptenen som håller periskopet har tittat."""
    from sim.stations.periscope import PeriscopeWatch
    from sim.stations.radio.common import LOOK_WAIT_S
    g = _game(seed)
    log = _log(g)
    w0 = g.scenario.radio_windows[0]
    _until(g, w0 - 60)
    g.command("periskopdjup, fart 4")
    _until(g, w0 + 60)
    g.command("periskop upp")
    _until(g, w0 + 60 + LOOK_WAIT_S)
    assert g.station(PeriscopeWatch).mode == "hold"
    assert any(r.type == "radio.suggest.report" and r.data.get("position") and r.t_due > w0 + 60 for r in log)


def _task_track(g: Game, designation: str = "S-50"):
    from sim.reports import Quality
    from sim.tma import Solution
    tr = g.knowledge.on_detection(designation, g.now + 1)
    tr.solution = Solution(t=g.now + 1, t_ref=g.now + 1, state=(1.0, 1.0, 0.0, -14.0), x=1.0,
                           y=1.0, course=200.0, speed=14.0, range_nm=6.0, bearing=10.0,
                           range_sigma=0.6, course_sigma=10.0, speed_sigma=1.0,
                           quality=Quality.GOD, n_obs=20, span_s=600, own_maneuvered=True,
                           rms_residual=0.5)
    return tr


def test_a_short_position_report_does_not_answer_the_reconnaissance_task():
    """Granskningen av 3.10: den korta lägesrapporten (inga kontakter) räknades som spaningens rapport, och
    radion föreslog den aldrig mer: uppgiften blev missad."""
    from sim.events import TasksOrdered
    g = _game(1)
    log = _log(g)
    radio = g.station(RadioStation)
    g.bus.publish(TasksOrdered(g.now, ("rapport",)))
    assert "rapport" in g.knowledge.order_tasks
    o = g.boat.state
    o.depth = o.ordered_depth = 15.0
    g.command("sänd kort rapport")
    _until(g, g.now + 120)
    assert radio.sent and radio.sent[-1].kind == "short"
    _task_track(g)
    _until(g, g.now + 120)
    sug = [r for r in log if r.type == "radio.suggest.task_report"]
    assert sug and sug[-1].data["order"] == "sänd rapport"


@pytest.mark.slow
def test_the_task_report_is_suggested_instead_of_the_short_one_at_a_report_time():
    """Spaningen har en lösning när sambandstiden öppnar: radion föreslår hela rapporten (den gäller också som
    lägesrapport), inte den korta."""
    from sim.events import TasksOrdered
    from sim.stations.radio.common import LOOK_WAIT_S
    g = _game(1)
    log = _log(g)
    radio = g.station(RadioStation)
    w0 = g.scenario.radio_windows[0]
    _until(g, w0 - 3 * 60)
    g.bus.publish(TasksOrdered(g.now, ("rapport",)))
    g.command("periskopdjup, fart 4")
    _until(g, w0)
    _task_track(g)
    g.command("periskop upp")
    _until(g, w0 + LOOK_WAIT_S + 60)
    in_window = [r for r in log if r.t_due >= w0 and r.type in ("radio.suggest.report", "radio.suggest.task_report")]
    assert in_window and in_window[0].type == "radio.suggest.task_report", [r.type for r in in_window]
    assert in_window[0].data["order"] == "sänd rapport"
    assert not any(r.type == "radio.suggest.report" and r.data.get("order") == "sänd kort rapport"
                   for r in in_window)
    g.command("sänd rapport")
    _until(g, g.now + 120)
    assert radio.sent and radio.sent[-1].kind == "full"
    assert not radio._report_due(0)          # den gällde som lägesrapport
