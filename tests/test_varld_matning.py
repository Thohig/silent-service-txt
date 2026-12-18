"""Mätningen i `kalibrering/varld.py` uppdelad (ett frö per jobb i GitHub Actions, `matning_ci.py`): rådatan
(`--ut`) slagen ihop (`ihop`) ger samma rapport som en körning i en process."""
import contextlib
import io
import sys
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kalibrering"))

import varld  # noqa: E402
from varld import merge, parse_args, parse_seeds, print_report, save_rows  # noqa: E402


def text(fn, *a, **kw) -> str:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        fn(*a, **kw)
    return buf.getvalue()


def row(bot: str, seed: int) -> dict:
    """En rad som `varld.run` ger, med det som går genom JSON på sitt eget sätt (Counter, None)."""
    return {"seed": seed, "bot": bot, "out": "pågår" if seed % 2 else "sänkt", "hours": 6.0 + seed / 10,
            "tasks": [f"a:lyckad{seed}"], "given": seed, "intel": 2 * seed, "sunk": seed % 3, "tons": 1000 * seed,
            "df": seed, "hunts": 1, "rises": Counter({"pejling": seed, "sänkt": seed % 2}),
            "curve": [0.1 * seed, 0.25, 1 / 3], "patrols": [1, seed], "max": 1 / 3 + seed,
            "first_suggest": None if seed == 2 else 61.0 * seed, "first_contact": 30 * seed,
            "moves": 0, "notices": 1, "attention": {"gaps": [600.0 / seed, 1234.5678, 1 / 7], "end": 7200.0 + seed,
                                                    "counts": {"kontakt": seed, "förslag": 1}, "moments": seed}}


def test_seeds_and_arguments_keep_the_old_form():
    assert parse_seeds("8") == list(range(1, 9))
    assert parse_seeds("3,7,9") == [3, 7, 9]
    assert parse_seeds("1-4,9") == [1, 2, 3, 4, 9]
    assert parse_seeds("3", single=True) == [3]
    a = parse_args(["24", "ja", "4"])
    assert (a["mode"], a["hours"], a["bots"], a["seeds"], a["key"]) == ("varld", 24, ["ja"], [1, 2, 3, 4], "karibien")
    a = parse_args(["riktmärke", "6", "passiv,ja", "16", "krig"])
    assert (a["hours"], a["bots"], a["seeds"], a["key"]) == (6.0, ["passiv", "ja"], list(range(1, 17)), "krig")
    a = parse_args(["frö=5", "timmar=2", "--ut", "x.json"])
    assert (a["seeds"], a["hours"], a["out"]) == ([5], 2, "x.json")
    a = parse_args(["ihop", "a.json", "b.json", "frön=1-3"])
    assert a["files"] == ["a.json", "b.json"] and a["seeds"] == [1, 2, 3]


@pytest.mark.parametrize("mode", ["varld", "riktmärke"])
def test_merged_seeds_give_the_same_report(tmp_path, mode):
    bots, seeds = ["passiv", "ja", "verktyg"], [1, 2, 3]
    rows = [row(b, s) for b in bots for s in seeds]
    hours = 6.0 if mode == "riktmärke" else 6
    args = {"mode": mode, "hours": hours, "key": "karibien", "bots": bots, "seeds": seeds}
    whole = text(print_report, mode, rows, "karibien", hours)
    files = []
    for s in reversed(seeds):                          # i fel ordning: ihop ordnar som en körning
        f = tmp_path / f"frö-{s}.json"
        save_rows(str(f), {**args, "seeds": [s]}, varld._normal([r for r in rows if r["seed"] == s]))
        files.append(str(f))
    meta, merged, missing = merge(files, {"bots": bots, "seeds": seeds})
    assert missing == []
    assert text(print_report, meta["mode"], merged, meta["key"], meta["hours"]) == whole
    out = text(varld.main, ["ihop", *files])
    assert out == whole


def test_missing_seed_is_named(tmp_path, capsys):
    args = {"mode": "varld", "hours": 6, "key": "karibien", "bots": ["ja"], "seeds": [1]}
    f = tmp_path / "frö-1.json"
    save_rows(str(f), args, varld._normal([row("ja", 1)]))
    assert varld.main(["ihop", str(f), "frön=1-3", "botar=ja"]) == 1
    assert "saknas: frö 2, frö 3" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        varld.main(["ihop", str(f), "timmar=24"])          # andra timmar än filerna


@pytest.mark.slow
def test_real_games_split_and_merged(tmp_path):
    """Riktiga spel (en halvtimme): fröna var för sig och ihop ger samma rapport som alla i en körning."""
    whole = text(varld.main, ["0.5", "passiv,ja", "1,2"], parallel=False)
    files = []
    for s in (1, 2):
        f = str(tmp_path / f"frö-{s}.json")
        text(varld.main, ["timmar=0.5", "botar=passiv,ja", f"frö={s}", "--ut", f], parallel=False)
        files.append(f)
    assert text(varld.main, ["ihop", *files, "frön=1,2"]) == whole


def test_plan_for_actions():
    """`.matning.json` till jobbens argument (`matning_ci.py plan`), och det som inte får stå på en kommandorad."""
    import matning_ci
    config, name = matning_ci.to_config(["riktmärke", "timmar=6", "botar=passiv,ja", "frön=1-3", "namn=prov"])
    assert name == "prov"
    p = matning_ci.plan(config)
    assert p["mode"] == "riktmärke" and p["args"] == "timmar=6 botar=passiv,ja scenario=karibien"
    assert p["seeds"] == "[1, 2, 3]" and p["seeds_csv"] == "1,2,3"
    assert parse_args(["riktmärke", *p["args"].split(), "frö=2"])["hours"] == 6.0
    assert matning_ci.plan({"timmar": 24})["args"] == "timmar=24 botar=passiv,ja,verktyg"
    for bad in ({"botar": ["ja; rm"]}, {"scenario": "krig"}, {"läge": "ihop"}, {"frön": list(range(100))},
                {"läge": "riktmärke", "scenario": "a b"}, {"timmar": "24"}):
        with pytest.raises(SystemExit):
            matning_ci.plan(bad)


def test_ctrl_c_only_once():
    """Ctrl-C når python två gånger (terminalen och `uv run`); den andra får inte avbryta städningen (`gh run cancel`,
    grenen bort), som i provet i Actions 2026-12-18."""
    import matning_ci
    handler = matning_ci.FirstInterrupt()
    with pytest.raises(KeyboardInterrupt):
        handler(2, None)
    handler(2, None)
    handler(2, None)
