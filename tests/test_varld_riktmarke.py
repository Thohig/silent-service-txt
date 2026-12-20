"""Riktmärket i `kalibrering/varld.py` (M3b, 3.14): vad som räknas som värt kaptenens uppmärksamhet, och luckorna."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kalibrering"))

from varld import Attention, Hunts, attention_stats, hunt_stats, percentile, time_weighted_median  # noqa: E402

from sim.reports import Report  # noqa: E402


def rep(type: str, kind: str = "info", **data) -> Report:
    return Report(t_due=0, speaker="x", type=type, data=data, kind=kind)


def test_new_designation_counts_once_and_known_ones_not():
    a = Attention(known={"S-1"})
    a.feed(100, rep("sonar.bearing", "contact", designation="S-1"))         # känd från uppvärmningen
    a.feed(200, rep("sonar.new_contact", "contact", designation="S-2"))
    a.feed(400, rep("sonar.lost", "contact", designation="S-2"))             # samma igen: inget nytt
    # ett svep: beteckningarna står i tabellen och i "nearest"
    a.feed(600, rep("off.periscope.sweep", "contact", nearest={"designation": "S-3"},
                    table=[["S-3", "", "090", "2 nm", ""], ["S-4", "", "100", "3 nm", ""]]))
    assert [k for _, k in a.events] == ["kontakt", "kontakt"]
    assert a.seen >= {"S-1", "S-2", "S-3", "S-4"}
    assert a.moments == [200, 600]


def test_telegram_counts_but_not_radio_moscow():
    a = Attention()
    a.feed(60, rep("radio.moscow", telegram=1, telegram_kind="broadcast"))
    a.feed(120, rep("radio.message", telegram=2, telegram_kind="telegram"))
    assert a.events == [(120, "telegram")]


def test_suggestions_routine_and_repeats_do_not_count():
    a = Attention()
    a.feed(0, rep("nav.suggest.fix", "suggest", order="periskopdjup"))         # rutin
    a.feed(100, rep("off.suggest.down", "suggest", order="djup 60"))
    a.feed(700, rep("off.suggest.down", "suggest", order="djup 60"))           # samma inom 30 min
    a.feed(800, rep("off.suggest.down", "suggest", order="djup 120"))          # annan order
    a.feed(2400, rep("off.suggest.down", "suggest", order="djup 60"))          # 28 min efter förra tjatet
    a.feed(3000, rep("sonar.new_contact", "contact", designation="S-1"))
    a.feed(4300, rep("off.suggest.down", "suggest", order="djup 60"))          # 31 min efter, något hänt sedan
    assert a.events == [(100, "förslag"), (800, "förslag"), (3000, "kontakt"), (4300, "förslag")]


def test_unanswered_nagging_counts_once_until_something_else_happens():
    a = Attention()
    for h in range(4):                                     # maskin föreslår omstart varje timme, inget svar
        a.feed(h * 3600, rep("eng.suggest.restart", "suggest", order="starta reaktorn"))
    assert a.events == [(0, "förslag")]
    a.feed(4 * 3600 + 60, rep("radio.message"))
    a.feed(5 * 3600, rep("eng.suggest.restart", "suggest", order="starta reaktorn"))
    assert a.events[-1] == (5 * 3600, "förslag")


def test_events_within_a_minute_are_one_moment():
    a = Attention()
    a.feed(1000, rep("radio.message"))
    a.feed(1001, rep("radio.message"))
    a.feed(1059, rep("sonar.new_contact", "contact", designation="S-1"))
    a.feed(1060, rep("radio.message"))
    assert a.moments == [1000, 1060]
    assert len(a.events) == 4
    assert a.summary(2000)["moments"] == 2


def test_gaps_run_from_handover_to_end():
    a = Attention()
    for t in (600, 1800, 1830):
        a.feed(t, rep("radio.message"))
    assert a.moments == [600, 1800]                       # 1830 är samma stund som 1800
    assert a.gaps(3600) == [600, 1200, 1800]
    assert Attention().gaps(3600) == [3600]               # ingenting alls: en lucka hela spelet


def test_stats_over_games():
    one = {"gaps": [600.0, 1200.0, 1800.0], "end": 3600.0, "counts": {"telegram": 2}, "moments": 2}
    two = {"gaps": [7200.0], "end": 7200.0, "counts": {}, "moments": 0}
    s = attention_stats([one, two])
    assert s["median"] == pytest.approx(25.0)             # median av 10, 20, 30, 120 min
    assert s["p90"] == pytest.approx(percentile([600, 1200, 1800, 7200], 90) / 60)
    assert s["long"] == pytest.approx(7200 / 10800)        # bara 120-minutersluckan är över 30 min
    assert s["tw"] == pytest.approx(120.0)                 # två tredjedelar av tiden i den långa luckan
    assert s["per_h"] == pytest.approx(2 / 3)
    assert s["per_day"]["telegram"] == pytest.approx(2 / (10800 / 86400))


def test_percentile_and_time_weighted_median():
    assert percentile([1, 2, 3, 4, 5], 50) == 3
    assert percentile([0, 10], 90) == pytest.approx(9)
    # många korta luckor och en lång: vanliga medianen är kort, den vägda den långa
    gaps = [60.0] * 10 + [3000.0]
    assert percentile(gaps, 50) == 60
    assert time_weighted_median(gaps) == 3000


def test_hunted_time_is_not_dead_time():
    """Kaptenens beslut 2026-12-19: tiden då fienden har oss räknas inte i luckorna, och en jakt bryter en lucka."""
    a = Attention()
    a.feed(600, rep("radio.message"))
    a.hunted = [t for t in range(1800, 5400, 60)]          # jagade 30–90 min
    assert a.gaps(7200) == [600, 1200, 1800]                # 0–10, 10–30, 90–120 min
    assert a.gaps_all(7200) == [600, 6600]                  # som förut: jakten i luckan
    s = attention_stats([a.summary(7200)])
    assert s["hunted"] == pytest.approx(0.5)
    assert s["long"] == 0.0 and s["long_all"] == pytest.approx(6600 / 7200)


def test_hunts_from_the_truth_end_away_lost_or_running():
    h = Hunts()
    for t in range(0, 600, 10):                            # 10 min med anfall, sedan lugnt
        h.step(t, True, t > 100)
    for t in range(600, 2000, 10):
        h.step(t, False, False)
    for t in range(2000, 2300, 10):                        # har oss utan att någon anfaller: räknas inte
        h.step(t, True, False)
    for t in range(3500, 4000, 10):
        h.step(t, True, True)
    done = h.finish(4000, lost=True)
    assert [e[2] for e in done] == ["undan", "förlorad"]
    s = hunt_stats([{"chases": done}])
    assert s["n"] == 2 and s["undan"] == 1 and s["förlorad"] == 1
