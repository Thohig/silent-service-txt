"""Buggjakt (radio-mal): staben, rapportmålet, systemtavlan, avbruten sändning och rysk kasus."""
import random

from sim import russian as R
from sim.dispatch import SentReport
from sim.enemy import DestroyerAI
from sim.events import EventBus, ReportTransmitted
from sim.game import Game
from sim.goals import ReportGoal
from sim.headquarters import SILENCE, Headquarters
from sim.scenario import default_scenario
from sim.stations import daylight
from sim.stations.radio import RadioStation
from sim.stations.radio import phrases as radio_phrases


def _report(t, n=1):
    return ReportTransmitted(t, SentReport(t, "short", (0.0, 0.0, 0.3), number=n))


def test_report_after_a_missed_window_clears_the_reminder_and_the_request():
    bus = EventBus()
    hq = Headquarters()
    hq.attach(bus)
    hq.request_report()                     # telegram: "rapportera vid första möjliga tillfälle"
    hq.window_closed(reported=False)        # fönstret stängde utan rapport
    bus.publish(_report(100))               # rapporten kommer mellan fönstren
    out = hq.outgoing()
    assert not any(t in SILENCE for t in out)
    assert out == ["FRÅN HUVUDSTABEN. ER RAPPORT NR 1 MOTTAGEN."]
    hq.window_closed(reported=False)        # nästa fönster utan ny rapport: staben har fått den
    assert hq.outgoing() == []


def test_standing_order_still_expects_a_report_every_window():
    bus = EventBus()
    hq = Headquarters(expects_report=True, standing=True)
    hq.attach(bus)
    bus.publish(_report(100))
    hq.outgoing()
    hq.window_closed(reported=False)
    assert hq.outgoing() == [SILENCE[0]]


def _goal_game():
    sc = default_scenario(random.Random(3))
    sc.radio_windows = [1200]
    sc.radio_window_len = 900
    sc.report_required = True
    sc.world.goals.append(ReportGoal(1200, 2100, "reported", "report_missed", contact_sigma_nm=0.5))
    return Game(sc, seed=3)


def test_a_later_report_does_not_undo_the_one_sent_in_the_window():
    g = _goal_game()
    dd = next(a for a in g.world.ais if isinstance(a, DestroyerAI))
    dd.vessel.state.x, dd.vessel.state.y = 19.5, 19.5
    o = g.world.own.state
    dd.start_hunt(o.x, o.y, 100, 0.1, t=0)                  # jagaren har oss när fönstret stänger
    g.world.mission["last_report_t"] = 1500
    g.world.mission["report_times"] = [1500]
    g.world.time = 2100
    g.world._check_outcome()
    assert g.world.outcome is None
    g.world.mission["last_report_t"] = 2200                 # kaptenen sänder en rapport till
    g.world.mission["report_times"].append(2200)
    g.world.time = 2200
    g.world._check_outcome()
    assert g.world.outcome is None
    dd.datum.sigma = 1.5
    g.world._check_outcome()
    assert g.world.outcome["outcome"] == "reported"


def test_the_radio_records_every_report_time():
    sc = default_scenario(random.Random(3))
    sc.radio_windows = [30]
    sc.radio_window_len = 900
    sc.radio_messages = []
    g = Game(sc, seed=3)
    g.world.ais.clear()
    s = g.world.own.state
    for n in range(2):
        s.depth = s.ordered_depth = 15.0
        g.command("sänd kort rapport")
        for _ in range(60):
            s.depth = s.ordered_depth = 15.0
            g.tick()
    times = g.world.mission.get("report_times")
    assert times is not None and len(times) == 2 and times[-1] == g.world.mission["last_report_t"]


def test_gauge_shows_the_next_window_not_the_one_already_received():
    sc = default_scenario(random.Random(3))
    sc.radio_windows = [100, 5000]
    sc.radio_window_len = 600
    sc.radio_messages = []
    g = Game(sc, seed=3)
    radio = g.station(RadioStation)
    g.world.time = 200
    radio._handled.add(0)                                    # mottaget, fönstret pågår
    gauge = next(x for x in radio.system_items() if x.label == "Nästa samband")
    assert gauge.text == g.clock_str(5000)[:5]


def test_aborted_transmission_takes_the_antenna_down():
    sc = default_scenario(random.Random(3))
    sc.radio_messages = []
    g = Game(sc, seed=3)
    g.world.ais.clear()
    s = g.world.own.state
    s.depth = s.ordered_depth = 15.0
    g.command("sänd rapport")
    radio = g.station(RadioStation)
    assert radio.tx_done_t is not None
    for _ in range(3):
        g.tick()
    s.depth = s.ordered_depth = 25.0                         # under periskopdjup: sändningen avbryts
    g.tick()
    assert radio.tx_done_t is None
    s.depth = s.ordered_depth = 15.0                         # tillbaka uppe genast
    g.tick()
    assert not g.world.own.masts_up(g.now)
    assert g.world.own.sys.transmit_until <= g.now


def test_russian_minutes_after_cherez_and_nazad_are_accusative():
    ru = radio_phrases.RU_PHRASES
    lost = ru["radio.wait_lost"]({"clock": "06:00", "designation": "S-2", "minutes": 1})
    assert "1 минуту назад" in lost
    closing = ru["radio.closing"]({"minutes": 1, "why": "hunted"})
    assert "через 1 минуту" in closing
    assert "через 1 минуту" in daylight.RU_PHRASES["light.sunset_soon"]({"minutes": 1})
    assert R.count(3, R.MINUTE_ACC) == "3 минуты" and R.count(5, R.MINUTE_ACC) == "5 минут"
