"""Lasten per hav (ST5, `server/last.py`): pulsen, timraden, varningen för ett långsamt sparande och `k114-admin last`."""
import contextlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest
from test_admin import _tool, lobby  # noqa: F401
from test_omraden import _enter, _until

from server import admin, last, statistik
from server.handelser import files, read, stamp
from server.last import HOUR_S, Load, day, memory_mb
from server.omrade import Area, area_path
from server.spelare import new_key

LINUX = pytest.mark.skipif(not sys.platform.startswith("linux"), reason="minnet läses bara på Linux")


@pytest.fixture
def clock(monkeypatch):
    """Tiden och processortiden för hand."""
    t = {"now": 1000.0, "cpu": 10.0}
    monkeypatch.setattr(time, "monotonic", lambda: t["now"])
    monkeypatch.setattr(time, "process_time", lambda: t["cpu"])
    monkeypatch.setattr(last, "memory_mb", lambda: t.get("mb", 100.0))
    return t


def _pass(t, s, cpu=0.0):
    t["now"] += s
    t["cpu"] += cpu


def _rows(root, slag):
    return [r for r in read(files(root)) if r["slag"] == slag]


def test_the_pulse_has_the_latest_and_the_hours_highest(clock):
    x = Load()
    x.start()
    _pass(clock, 5, 2.5)
    x.saved(0.25, 300 * 1024)
    b = x.beat()
    assert b == {"cpu": 0.5, "sen": 0.0, "mb": 100.0, "spar_ms": 250, "spar_kb": 300, "sparningar": 1, "langa": 0,
                 "topp": {"cpu": 0.5, "sen": 0.0, "mb": 100.0, "spar_ms": 250, "spar_kb": 300}}
    _pass(clock, 5, 0.5)
    clock["mb"] = 90.0
    x.saved(0.1, 310 * 1024)
    b = x.beat()
    assert (b["cpu"], b["mb"], b["spar_ms"], b["spar_kb"]) == (0.1, 90.0, 100, 310)
    assert b["topp"] == {"cpu": 0.5, "sen": 0.0, "mb": 100.0, "spar_ms": 250, "spar_kb": 310} and b["sparningar"] == 2


def test_the_hours_row_is_the_mean_and_the_highest_and_a_new_hour_begins(clock):
    x = Load()
    x.start()
    assert not x.due() and x.hour(60) is None
    _pass(clock, 5, 5)
    x.beat()
    _pass(clock, HOUR_S - 5, 715)
    assert x.due()
    x.beat()
    row = x.hour()
    assert row["min"] == 60 and row["cpu"] == 0.2 and row["cpu_hogst"] == 1.0 and row["mb"] == row["mb_hogst"] == 100.0
    assert row["sparningar"] == 0 and row["langa"] is None and "spar_ms" not in row
    assert not x.due() and x.top == {}


def test_the_mean_is_never_over_the_highest_and_a_slow_save_is_never_lost(clock):
    x = Load()
    x.start()
    _pass(clock, 5, 0.1)
    x.beat()
    _pass(clock, 40, 30)                                                        # tungt sedan den senaste pulsen
    assert x.hour(60) is None                                                   # kort och utan långsamt sparande: ingen rad
    x.saved(3.0, 1024)
    row = x.hour(60)
    assert row["langa"] == 1 and row["cpu_hogst"] >= row["cpu"] > 0.6


def test_the_pulse_after_the_hours_row_does_not_count_the_hour_twice(clock):
    x = Load()
    x.start()
    x.saved(1.5, 1024)
    _pass(clock, HOUR_S, 60)
    b = x.beat()
    row = {"slag": "last", "omrade": "clyde", **x.hour()}
    d = day([row], {"clyde": b | x.since()})["clyde"]
    assert (d["sparningar"], d["langa"], d["spar_ms"]) == (1, 1, 1500)


def test_memory_that_cannot_be_read_is_left_empty(tmp_path, clock, monkeypatch):
    assert memory_mb(tmp_path / "finns-inte") is None
    (tmp_path / "statm").write_text("skräp")
    assert memory_mb(tmp_path / "statm") is None
    monkeypatch.setattr(last, "memory_mb", lambda: None)
    b = Load().beat()
    assert "mb" not in b and "mb" not in b["topp"]
    assert "–" in last.text({"nord3": b}, day([], {"nord3": b}), None, ["nord3"])


@LINUX
def test_the_memory_is_the_one_ps_shows():
    ps = int(subprocess.run(["ps", "-o", "rss=", "-p", str(os.getpid())], capture_output=True, text=True, check=True).stdout) / 1024
    assert abs(memory_mb() - ps) < max(5.0, 0.05 * ps)


def test_a_save_is_measured_with_the_files_size(tmp_path):
    a = Area("nord3", area_path(tmp_path, "nord3"), 3)
    a.enter(1, new_key())
    t0 = time.monotonic()
    a.save()
    took = 1000 * (time.monotonic() - t0)
    assert 0 < a.load.last["spar_ms"] <= took + 1
    assert a.load.last["spar_kb"] == round(area_path(tmp_path, "nord3").stat().st_size / 1024)
    assert not _rows(tmp_path, "sparning_lang")


def test_a_save_over_a_second_is_warned_about_once_an_hour(tmp_path, monkeypatch, capsys):
    a = Area("nord3", area_path(tmp_path, "nord3"), 3)
    a.enter(1, new_key())
    real, t = a.store.save, [0.0]
    monkeypatch.setattr(last.time, "monotonic", lambda: t[0])

    def slow(parts):
        t[0] += 1.4
        return real(parts)
    monkeypatch.setattr(a.store, "save", slow)
    a.save()
    a.save()
    (row,) = _rows(tmp_path, "sparning_lang")
    assert row["omrade"] == "nord3" and row["ms"] == 1400 and row["kb"] > 0 and isinstance(row["hav"], int)
    assert capsys.readouterr().err.count("att spara tog 1.4 s") == 1
    assert a.load.slow == 2                                                     # timraden räknar båda
    t[0] += HOUR_S
    a.save()
    assert len(_rows(tmp_path, "sparning_lang")) == 2


def test_the_days_highest_is_the_logs_and_the_pulses(tmp_path):
    rows = [{"slag": "last", "omrade": "clyde", "mb_hogst": 400.0, "spar_ms_hogst": 900, "langa": 1, "sparningar": 100},
            {"slag": "last", "omrade": "clyde", "mb_hogst": 300.0, "cpu_hogst": 0.3, "sparningar": 90},
            {"slag": "skott", "omrade": "nord3"}]
    live = {"clyde": {"mb": 210.0, "topp": {"mb": 220.0, "spar_ms": 1200}, "langa": 1, "sparningar": 3}, "norska": None}
    d = day(rows, live)
    assert d == {"clyde": {"mb": 400.0, "spar_ms": 1200, "cpu": 0.3, "langa": 2, "sparningar": 193}}
    out = last.text(live, d, 61.4, ["clyde", "norska"])
    assert "210 (400)" in out and "– (0,30)" in out and "193, 2 över 1 s" in out and "lobbyn: 61 MB" in out
    assert next(r for r in out.split("\n") if r.startswith("norska")).endswith("ingen puls än")


def test_the_tool_reads_the_day_from_the_log_without_a_server(capsys):
    tmp_path = Path(tempfile.mkdtemp(prefix="k114l", dir="/tmp"))           # en unix-socket har en kort väg (macOS 104)
    (tmp_path / "logg").mkdir()
    now = time.time()
    (tmp_path / "logg" / "clyde.jsonl").write_text("".join(json.dumps(
        {"tid": stamp(now - h * 3600), "slag": "last", "omrade": "clyde", "mb_hogst": mb, "sparningar": 1}) + "\n"
        for h, mb in ((30, 999.0), (23, 410.0), (1, 205.0))))
    assert admin.main(["--data", str(tmp_path), "last"]) == 0
    out = capsys.readouterr().out
    assert "– (410)" in out and "stängt" in out and "999" not in out
    assert admin.main(["--data", str(tmp_path / "tom"), "last"]) == 0 and "Ingen last mätt" in capsys.readouterr().out
    assert statistik.collect(tmp_path)["alla"]["spelare"] == 0                  # raderna är ingen spelares


def test_measuring_costs_the_sea_nothing_worth_noting(tmp_path):
    """Pulsen var femte sekund, timraden och måttet på sparandet, mot tiden de mäter. Det bästa av fem: datorn kan vara upptagen."""
    a = Area("nord3", area_path(tmp_path, "nord3"), 3)
    a.enter(1, new_key())

    def ms(step, n):
        t0 = time.perf_counter()
        for _ in range(n):
            step()
        return 1000 * (time.perf_counter() - t0) / n

    def an_hour():
        a.load._t -= HOUR_S
        a.log_load()
    beat = min(ms(lambda: json.dumps(a.load.beat()), 200) for _ in range(5))
    hour = min(ms(an_hour, 20) for _ in range(5))
    saved = min(ms(lambda: a.load.saved(0.1, 1000), 200) for _ in range(5))
    assert len(_rows(tmp_path, "last")) == 100
    assert beat < 1.0 and saved < 0.1 and hour < 20.0                           # 1 ms på 5 s är 0,02 %


@pytest.mark.slow
def test_the_tool_shows_a_sea_that_plays(lobby, capsys):  # noqa: F811
    addr, srv, root = lobby
    with contextlib.ExitStack() as stack:
        game, _ = _enter(stack, addr)
        assert _until(lambda: any(srv.areas.load().values()), [game], 30)
        code, out, _ = _tool(srv, root, "last", "--json", capsys=capsys)
        r = json.loads(out)
        (key, now), = r["omraden"].items()
        assert code == 0 and now["cpu"] >= 0 and 0 <= now["sen"] <= 1 and set(r["dygnet"]) == {key}
        if sys.platform.startswith("linux"):
            pid = srv.areas.open[key].proc.pid
            ps = int(subprocess.run(["ps", "-o", "rss=", "-p", str(pid)], capture_output=True, text=True, check=True).stdout) / 1024
            assert abs(now["mb"] - ps) < 0.15 * ps and r["lobbyn_mb"] > 10
        assert key in _tool(srv, root, "last", capsys=capsys)[1]
