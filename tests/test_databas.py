"""Mätdatabasen (`kalibrering/databas.py`, MD1): samma spel en gång, skillnader märkta, och platser och längder aldrig blandade."""
import json
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kalibrering"))

import databas  # noqa: E402
import matning_ci  # noqa: E402
import skytt  # noqa: E402

A, B = "a" * 40, "b" * 40


@pytest.fixture
def base(tmp_path, monkeypatch):
    monkeypatch.setenv(databas.ENV, str(tmp_path / "bas.sqlite3"))
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setattr(databas, "date_of", lambda v: {"a": "2026-12-01 10:00", "b": "2026-12-02 10:00"}.get(v[:1], ""))
    db = databas.connect()
    yield db
    db.close()


def row(seed=1, out="pågår", mins=180, key="clyde krig ja", larm=(), **more):
    return {"key": key, "seed": seed, "shots": [], "out": out, "mins": mins,
            "larm": [{"typ": t, "klocka": "10:00:00", "text": x, "sammanhang": ["rad"]} for t, x in larm], **more}


def put(db, rows, commit=A, plats="linux", körning="k", **more):
    return databas.add(db, rows, commit=commit, plats=plats, körning=körning, **more)


def test_the_same_run_again_adds_nothing(base):
    rows = [row(s, larm=[("tjatar", "x")]) for s in (1, 2)]
    assert put(base, rows)["nya"] == 2
    assert put(base, rows, körning="igen") == {"fanns": 2}
    assert base.execute("SELECT count(*) FROM larm").fetchone()[0] == 2


def test_another_result_for_the_same_game_is_marked_and_both_are_kept(base, capsys):
    put(base, [row()])
    n = put(base, [row(out="lost", mins=90)], läge="snabbt")
    assert n["avvek"] == 1 and "VARNING" in databas.told(n, "k")
    assert put(base, [row(out="lost", mins=90)], läge="snabbt") == {"fanns": 1}
    assert [tuple(r) for r in base.execute("SELECT utfall, variant FROM spel ORDER BY id")] == [("pågår", 1), ("lost", 2)]
    databas.contents(base)
    assert "1 avvikande" in capsys.readouterr().out
    assert [r["utfall"] for r in databas.games(base, {})] == ["pågår"]


def test_place_length_and_rules_make_another_game(base):
    for more in ({}, {"plats": "mac"}, {"regler": B}):
        assert put(base, [row()], **more)["nya"] == 1
    assert put(base, [row(mins=360)])["nya"] == 1
    assert put(base, [row()], commit="", körning="x")["nya"] == put(base, [row()], commit="", körning="y")["nya"] == 1      # okänd version


def test_the_facit_is_kept_and_may_come_later(base):
    put(base, [row()])
    assert put(base, [row(facit={"kontakter": 3})]) == {"fanns": 1}
    assert put(base, [row()]) == {"fanns": 1}
    assert json.loads(base.execute("SELECT rad FROM spel").fetchone()[0])["facit"] == {"kontakter": 3}
    assert put(base, [row(facit={"kontakter": 4})])["avvek"] == 1


def test_the_length_comes_from_the_games_and_must_agree():
    pair, walk = row(key="duell krig ja", med=True, utan=False), row(key="följ karibien kris stammen", över=True)
    assert databas.lengths([row(), row(2, "lost", 20), row(key="clyde krig borta", mins=360), pair, walk], None, "snabbt") == ["3 h"] * 3 + ["4 h", "egen"]
    assert databas.lengths([row(1, "lost", 20)], None, "") == ["okänd"]
    with pytest.raises(databas.Fel):
        databas.lengths([row()], 6, "")
    assert databas.split(walk) == ("karibien", "kris", "", "följ") and databas.split(pair) == ("norska", "krig", "ja", "duell")


def test_the_copied_constants_are_the_ones_of_the_game():
    assert databas.PAIRS == {k: v[0] for k, v in skytt.TASKS.items()} and databas.LOST == skytt.LOST


def test_first_seen(base, capsys):
    put(base, [row(1), row(2)])
    put(base, [row(1, larm=[("råd_vänds", "djup 60")]), row(2)], commit=B)
    databas.main(["larm", "råd", "text=djup"])
    out = capsys.readouterr().out
    assert "först i bbbbbbbb" in out and "1 äldre versioner utan det, 1 av dem med något av samma spel" in out and "clyde krig ja frö 1" in out
    databas.main(["larm", "råd", "hav=norska"])
    assert "inget sådant larm" in capsys.readouterr().out


def test_losses_warn_when_there_is_little_to_go_on(base, capsys):
    put(base, [row(s, "lost" if s <= 10 else "pågår") for s in range(1, 101)])
    put(base, [row(1), row(1, key="duell krig ja", out="med sänkt, utan kvar", med=True, utan=False)], commit=B, läge="snabbt")
    databas.main(["förluster"])
    a, b = [x for x in capsys.readouterr().out.splitlines() if x.startswith(("  aaaa", "  bbbb"))]
    assert "10 av  100   10 % (6–17)" in a and "underlag" not in a
    assert "0 av    1" in b and "för litet underlag" in b


def test_two_versions_are_compared_only_at_the_same_place_and_length(base, capsys):
    put(base, [row(1), row(2)])
    put(base, [row(1)], commit=B, plats="mac")
    put(base, [row(1, mins=360)], commit=B)
    assert databas.main(["jämför", "aaaa", "bbbb"]) == 2
    assert "aldrig" in capsys.readouterr().err
    put(base, [row(1, "lost", 90, larm=[("tjatar", "nav.x")]), row(2)], commit=B, läge="snabbt")
    assert databas.main(["jämför", "aaaa", "bbbb"]) == 0
    out = capsys.readouterr().out
    assert "linux, 3 h: 2 gemensamma" in out and "förlorade 0 ⇒ 1" in out and "nytt: clyde krig ja frö 1" in out and "mac" not in out


def test_an_old_version_is_written_for_the_comparison(base, tmp_path, capsys):
    new, old = str(tmp_path / "ny.json"), str(tmp_path / "ute.json")
    put(base, [row(s) for s in (1, 2, 3)])
    Path(new).write_text(json.dumps({"rows": [row(1), row(2)], "plats": "linux"}))
    assert databas.main(["skriv", "aaaa", old, f"som={new}"]) == 0
    assert skytt.sea_main(["ihop", new, f"ute={old}"]) == 0
    Path(new).write_text(json.dumps({"rows": [row(1), row(2)], "plats": "mac"}))
    assert databas.main(["skriv", "aaaa", old, f"som={new}"]) == 2                  # inget från Mac i basen
    assert skytt.sea_main(["ihop", new, f"ute={old}"]) == 2
    Path(new).write_text(json.dumps({"rows": [row(1, mins=360)], "plats": "linux"}))
    assert databas.main(["skriv", "aaaa", old, f"som={new}"]) == 2
    assert "samma längd" in capsys.readouterr().err


def test_a_broken_or_locked_base_never_stops_the_measurement(tmp_path, monkeypatch, capsys, base):
    meta = dict(commit=A, plats="linux", körning="k")
    monkeypatch.setattr(databas, "WAIT_S", 0.05)
    other = sqlite3.connect(tmp_path / "bas.sqlite3", isolation_level=None)
    other.execute("BEGIN EXCLUSIVE")
    databas.spara([row()], **meta)
    other.execute("ROLLBACK")
    other.close()
    databas.spara(tmp_path / "finns-inte.json", **meta)
    (tmp_path / "trasig").write_text("inte en databas " * 100)
    monkeypatch.setenv(databas.ENV, str(tmp_path / "trasig"))
    databas.spara([row()], **meta)
    assert capsys.readouterr().err.count("kom inte in") == 3


def test_nothing_is_stored_in_actions(base, monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    databas.spara([row()], commit=A, plats="linux", körning="k")
    assert not base.execute("SELECT count(*) FROM spel").fetchone()[0]


def test_the_measurements_store_their_games(base, tmp_path, monkeypatch):
    (tmp_path / "alla.json").write_text(json.dumps({"rows": [row()]}))
    matning_ci.to_base({"läge": "haven", "argument": {"mot": B}, "version": A}, "prov", tmp_path)
    matning_ci.to_base({"läge": "varld"}, "prov", tmp_path)

    class Here:
        def __init__(self, *_): pass
        def __enter__(self): return self
        def __exit__(self, *_): pass
        def map(self, f, plan, chunksize): return [row(j[4], key=" ".join(j[1:4]), mins=int(j[5] * 60)) for j in plan]
    monkeypatch.setattr(skytt, "ProcessPoolExecutor", Here)
    monkeypatch.setattr(databas, "version", lambda *_: A)
    argv = ["hav=nord3", "skede=krig", "bot=ja", "timmar=1"]
    skytt.sea_main(argv)                                                             # utan ut= läggs inget in
    skytt.sea_main([*argv, f"ut={tmp_path / 'ny.json'}"])
    assert [tuple(r) for r in base.execute("SELECT version, regler, plats, längd, nyckel FROM spel ORDER BY id")] == [
        (B, A, "linux", "3 h", "clyde krig ja"), (A, A, databas.here(), "1 h", "nord3 krig ja")]


def test_files_by_hand_and_files_of_another_kind(base, tmp_path, capsys):
    good, other = tmp_path / "ny.json", tmp_path / "varld.json"
    good.write_text(json.dumps({"rows": [row()]}))
    other.write_text(json.dumps({"rows": [{"seed": 1, "bot": "ja", "out": "lost"}]}))
    assert databas.main(["läs", str(good), str(other), f"commit={A}", "plats=linux"]) == 0
    assert "hoppas över" in capsys.readouterr().out
    assert databas.main(["läs", str(good), f"commit={A}"]) == 1                      # platsen måste sägas
    assert databas.main(["läs", str(good), "plats=linux"]) == 2                      # och commiten
    assert base.execute("SELECT count(*) FROM spel").fetchone()[0] == 1


def test_the_nights_are_fetched_with_their_commit(base, monkeypatch, capsys):
    now = databas.time.strftime("%Y-%m-%dT%H:%M:%SZ", databas.time.gmtime())

    def gh(*args):
        if args[:2] == ("run", "list"):
            return json.dumps([{"databaseId": 7, "headSha": A, "createdAt": now, "status": "completed"},
                               {"databaseId": 6, "headSha": B, "createdAt": "2026-01-01T00:00:00Z", "status": "completed"}])
        if args[:2] == ("run", "view"):
            return json.dumps({"jobs": [{"name": "spel (1)"}, {"name": "spel (2)"}, {"name": "larm"}]})
        into = Path(args[args.index("--dir") + 1])
        assert not list(into.iterdir())
        (into / "del-1").mkdir()
        (into / "del-1" / "del-1.json").write_text(json.dumps({"rows": [row(mins=360)]}))
        return ""
    monkeypatch.setattr(databas, "gh", gh)
    assert databas.main(["natt"]) == 1 and "1 av 2 delar" in capsys.readouterr().out
    assert [tuple(r) for r in base.execute("SELECT version, körning, läge, plats FROM spel")] == [(A, "natt-7", "fullt", "linux")]


def test_all_working_copies_share_the_file_and_a_changed_game_is_another_version(tmp_path, monkeypatch):
    git = lambda *a: databas.git("-c", "user.name=t", "-c", "user.email=t@t", *a, root=tmp_path / "rot")       # noqa: E731
    (tmp_path / "rot" / "sim").mkdir(parents=True)
    (tmp_path / "rot" / "sim" / "a.py").write_text("1")
    git("init", "-q"), git("add", "."), git("commit", "-qm", "x"), git("worktree", "add", "-q", str(tmp_path / "kopia"))
    monkeypatch.delenv(databas.ENV, raising=False)
    monkeypatch.setattr(databas.git, "__defaults__", None)
    monkeypatch.setattr(databas.git, "__kwdefaults__", {"root": tmp_path / "kopia"})
    assert databas.path_of().resolve() == (tmp_path / "rot" / ".matning" / "matdatabas.sqlite3").resolve()
    clean = databas.version(tmp_path / "kopia")
    assert len(clean) == 40
    (tmp_path / "kopia" / "sim" / "a.py").write_text("2")
    changed = databas.version(tmp_path / "kopia")
    assert changed.startswith(clean + "+") and databas.short(changed) == clean[:8] + changed[40:]
