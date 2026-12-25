"""Kalibreringskontrollen i delar (`kalibrering/kontroll.py delar=… frö=…` och `ihop`, jobben i Actions)."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "kalibrering"))
import kontroll  # noqa: E402

BASE = json.loads(kontroll.BASLINJE.read_text())
KEYS = [k for k in kontroll.SCENARIOS if k not in kontroll.UTAN]


@pytest.mark.parametrize("n", [1, 6, 20])
def test_every_game_is_in_exactly_one_part(n):
    jobs = kontroll.games(KEYS, None)
    parts = kontroll.parts(jobs, n, BASE)
    assert len(parts) == n and sorted(j for p in parts for j in p) == sorted(jobs)
    assert parts == kontroll.parts(list(reversed(jobs)), n, BASE), "samma delning vilken ordning spelen än kommer i"


def test_the_parts_are_equally_long():
    load = [sum(kontroll.expected_min(j, BASE) for j in p) for p in kontroll.parts(kontroll.games(KEYS, None), 6, BASE)]
    assert max(load) < 1.02 * min(load)


def _part(path, rows):
    path.write_text(json.dumps({"rader": rows, "sekunder": 12.0}))
    return str(path)


def _rows(key="kuba", n=None):
    """Baslinjens egna utfall som rader: då är svaret "som baslinjen"."""
    b = BASE[key]
    return [[k, bot, s, b[bot]["frön"][str(s)], b[bot]["minuter"][b[bot]["frön"][str(s)]]] for k, bot, s in kontroll.games([key], n)]


def _ihop(monkeypatch, capsys, *files):
    monkeypatch.setattr(sys, "argv", ["kontroll.py", "ihop", *files, "--bara", "kuba", "delar=2", "frön=1,2"])
    status = kontroll.main()
    r = capsys.readouterr()
    return status, r.out, r.err


def test_the_parts_together_give_the_verdict(monkeypatch, capsys, tmp_path):
    rows = _rows()
    a, b = _part(tmp_path / "1.json", rows[::2]), _part(tmp_path / "2.json", rows[1::2])
    status, out, _ = _ihop(monkeypatch, capsys, a, b)
    assert status == 0 and "som baslinjen" in out and "2 delar" in out
    lost = [[*r[:3], "lost", r[4]] for r in rows]
    status, out, _ = _ihop(monkeypatch, capsys, a, _part(tmp_path / "2.json", lost[1::2]))
    assert status == 1 and "flyttat:" in out


@pytest.mark.parametrize("second", ["saknas", "dubbel", "främmande"])
def test_no_verdict_without_all_games(monkeypatch, capsys, tmp_path, second):
    rows = _rows()
    files = [_part(tmp_path / "1.json", rows if second != "saknas" else rows[::2])]
    if second == "dubbel":
        files.append(_part(tmp_path / "2.json", rows[:1]))
    if second == "främmande":
        files.append(_part(tmp_path / "2.json", [["krig", "ja", 0, "lost", 5]]))
    status, out, err = _ihop(monkeypatch, capsys, *files)
    assert status == 2 and "inget omdöme" in err and "som baslinjen" not in out
