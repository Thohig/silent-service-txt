"""Dötiden (`kalibrering/dotid.py`) och snabbmätningen av världen (`kalibrering/snabbvarld.py`)."""
from dataclasses import dataclass, field

import pytest

from kalibrering import dotid
from kalibrering.dotid import Dotid


@dataclass
class R:
    type: str
    data: dict = field(default_factory=dict)
    kind: str = "info"
    alarm: bool = False
    rank: int = 1


def test_kinds():
    d = Dotid(known={"S-1"})
    assert d.classify(0, R("sonar.new_contact", {"contact": "S-1"})) == ["vikt"]       # känd sedan uppvärmningen
    assert d.classify(0, R("sonar.new_contact", {"contact": "S-2"}, alarm=True)) == ["kontakt", "larm"]
    assert d.classify(0, R("radio.message", {"text": "…"}, alarm=True)) == ["telegram"]
    assert d.classify(0, R("radio.moscow")) == []
    assert d.classify(0, R("nav.ack", kind="ack")) == []                               # svar på kaptenens order
    assert d.classify(0, R("sonar.bearing", rank=0)) == []                             # rutin
    assert d.classify(0, R("nav.suggest.fix", kind="suggest", rank=2)) == []           # skötsel
    assert d.classify(0, R("plot.table", {"rows": [["S-3", "god"]]}, kind="plot")) == ["kontakt"]   # i en tabell


def test_repeated_suggestion_counts_once():
    d = Dotid()
    s = R("sonar.suggest.depth_change", {"order": "djup 200"}, kind="suggest", rank=2)
    d.report(0, s)
    d.report(300, s)                    # inom 30 min
    d.report(2200, s)                   # efter 30 min, men tjatet: inget annat har hänt sedan
    d.event(2300, "order")
    d.report(4300, s)                   # efter 30 min och något annat hände emellan
    d.report(4400, R("sonar.suggest.depth_change", {"order": "djup 100"}, kind="suggest", rank=2))
    assert [k for _, k in d.events] == ["förslag", "order", "förslag", "förslag"]


def test_gaps_moments_and_hunted_time():
    d = Dotid()
    for t, k in ((100, "kontakt"), (130, "larm"), (1000, "vikt"), (4000, "telegram")):
        d.event(t, k)
    assert d.moments() == [100, 1000, 4000]               # larmet 30 s efter kontakten är samma stund
    assert d.gaps(5000) == [100, 900, 3000, 1000]
    assert d.gaps(5000, dotid.STRICT) == [100, 3900, 1000]
    for t in range(2000, 2600, 60):                       # jagade 10 min: ingen dötid
        d.busy(t)
    assert d.gaps(5000) == [100, 900, 1000, 1400, 1000]
    s = d.summary(5000, boat="OWN")
    assert s["busy"] == 600 and s["counts"] == {"kontakt": 1, "larm": 1, "vikt": 1, "telegram": 1}
    st = dotid.stats([s])
    assert st["max"] == 1400 and st["wall"]["max"] == 140 and st["median"] == 1000
    assert st["p95"] == pytest.approx(dotid.percentile(s["gaps"], 95))
    assert "längsta 23 min (2:20)" in dotid.fmt(st)


def test_stats_pool_boats():
    a, b = Dotid(), Dotid()
    a.event(600, "kontakt")
    b.event(1200, "order")
    st = dotid.stats([a.summary(1800, "OWN"), b.summary(1800, "OWN2")])
    assert st["n"] == 4 and st["max"] == 1200
    assert st["per_h"] == pytest.approx(2 / 1.0)


def test_snabbvarld_args():
    from kalibrering.snabbvarld import parse
    a = parse([])
    assert (a["key"], a["seeds"], a["hours"], a["bot"]) == ("karibien", [1, 2], 6.0, "ja")
    a = parse(["område=clyde", "frön=3,5", "timmar=0.5", "bot=passiv"])
    assert (a["key"], a["seeds"], a["hours"], a["bot"]) == ("clyde-varld", [3, 5], 0.5, "passiv")
    with pytest.raises(SystemExit):
        parse(["okänt"])


@pytest.mark.slow
def test_snabbvarld_runs(capsys):
    from kalibrering.snabbvarld import main
    assert main(["område=clyde", "frön=1", "timmar=0.5"]) == 0
    out = capsys.readouterr().out
    assert "clyde-varld ja, 1 frön" in out and "dötid" in out and "utan vikt" in out
