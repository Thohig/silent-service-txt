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


def test_takt_plan_and_arguments():
    """Takten (9.2): skedena går med till jobben, och bara till dem."""
    import matning_ci
    config, _ = matning_ci.to_config(["takt", "timmar=12", "botar=ja", "frön=2", "scenario=clyde-varld", "skede=fred,krig"])
    p = matning_ci.plan(config)
    assert p["mode"] == "takt" and p["args"] == "timmar=12 botar=ja scenario=clyde-varld skede=fred,krig"
    a = parse_args(["takt", *p["args"].split(), "frö=2"])
    assert (a["phases"], a["key"], a["seeds"]) == (["fred", "krig"], "clyde-varld", [2])
    assert parse_args(["ihop", "a.json", *p["args"].split()])["mode"] == "ihop"
    crew = matning_ci.plan(matning_ci.to_config(["takt", "timmar=2", "botar=ja", "frön=2", "medbatar=0,3"])[0])["args"]     # M10.3
    assert crew.endswith("medbatar=0,3") and parse_args(["takt", *crew.split(), "frö=2"])["crews"] == [0, 3]
    for bad in (["takt", "skede=vapenvila"], ["riktmärke", "medbatar=3"], ["riktmärke", "skede=fred"], ["takt", "scenario=krig"]):
        with pytest.raises(SystemExit):
            matning_ci.plan(matning_ci.to_config(bad)[0])


def test_quiet_splits_gaps_and_counts_empty_runs():
    q = varld.Quiet()
    q.task = [False, False, True, True]
    q.empty = [True, True, False, True]
    assert q.empty_runs() == [120, 60]
    assert q.split([(0, 100), (130, 200), (500, 510)]) == ([70, 10], [100])


@pytest.mark.slow
def test_takt_split_and_merged(tmp_path):
    whole = text(varld.main, ["takt", "0.3", "ja", "1,2", "clyde-varld", "skede=fred,kris"], parallel=False)
    assert "clyde-varld fred ja, 2 frön" in whole and "clyde-varld kris ja, 2 frön" in whole
    files = []
    for s in (2, 1):
        f = str(tmp_path / f"frö-{s}.json")
        text(varld.main, ["takt", "0.3", "ja", f"frö={s}", "scenario=clyde-varld", "skede=fred,kris", "--ut", f],
             parallel=False)
        files.append(f)
    assert text(varld.main, ["ihop", *files, "frön=1,2", "skede=fred,kris"]) == whole


def test_ctrl_c_only_once():
    """Ctrl-C når python två gånger (terminalen och `uv run`); den andra får inte avbryta städningen (`gh run cancel`,
    grenen bort), som i provet i Actions 2026-12-18."""
    import matning_ci
    handler = matning_ci.FirstInterrupt()
    with pytest.raises(KeyboardInterrupt):
        handler(2, None)
    handler(2, None)
    handler(2, None)


def test_snapshot_leaves_out_secrets_and_strange_files():
    """Mätningens commit blir offentlig: ospårade filer bara av spelets slag, aldrig något som liknar en hemlighet
    eller ett inbäddat git-repo (granskningen 2026-12-18: en ospårad `.env` kom med)."""
    import matning_ci
    take, leave = matning_ci.split_untracked([
        "sim/ny.py", "kalibrering/data.json", "tests/test_x.py", "ui/radio/a.ts", "server/rum.py", "web/a.json",
        "docs/x.md", "anteckning.md", "config.json", "deploy/k114.py", "server/.env", "server/secrets.json",
        "web/id_ed25519", "sim/nyckel.pem", "server/server.key", "kalibrering/gh_token.txt", "server/credentials.json",
        ".env", ".env.local", "sim/inbaddat/", "inbaddat/", "sim/bild.png", "sim/anteckningar", "sim/x.sqlite"])
    assert take == ["sim/ny.py", "kalibrering/data.json", "tests/test_x.py", "ui/radio/a.ts", "server/rum.py",
                    "web/a.json"]
    assert "config.json" in leave and "server/.env" in leave and "sim/inbaddat/" in leave


def test_snapshot_in_a_clone(tmp_path, monkeypatch):
    """I en klon: ändrade spårade och nya `.py` kommer med, `.env` och ett inbäddat repo inte; HEAD och indexet orörda."""
    import subprocess

    import matning_ci
    for k in ("GIT_AUTHOR_NAME", "GIT_COMMITTER_NAME"):
        monkeypatch.setenv(k, "prov")                    # CI har ingen git-identitet
    for k in ("GIT_AUTHOR_EMAIL", "GIT_COMMITTER_EMAIL"):
        monkeypatch.setenv(k, "prov@example.invalid")
    root = Path(matning_ci.ROOT)
    clone = tmp_path / "klon"
    subprocess.run(["git", "clone", "-q", "--depth", "1", f"file://{root}", str(clone)], check=True)
    (clone / ".env").write_text("SERVER=hemligt\n")
    (clone / "kalibrering" / "ny_fil.py").write_text("x = 1\n")
    (clone / "README.md").write_text("ändrad\n")
    (clone / "anteckning.md").write_text("server på 192.0.2.1\n")     # ospårat utanför spelets kataloger
    sub = clone / "sim" / "inbaddat"
    sub.mkdir()
    subprocess.run(["git", "init", "-q", str(sub)], check=True)
    (sub / "f.py").write_text("y = 2\n")
    subprocess.run(["git", "-C", str(sub), "add", "f.py"], check=True)
    subprocess.run(["git", "-C", str(sub), "-c", "user.name=a", "-c", "user.email=a@b", "commit", "-qm", "m"],
                   check=True)
    head = subprocess.run(["git", "-C", str(clone), "rev-parse", "HEAD"], capture_output=True, text=True).stdout
    monkeypatch.setattr(matning_ci, "ROOT", clone)
    sha = matning_ci.snapshot({"timmar": 1}, "prov")
    files = subprocess.run(["git", "-C", str(clone), "ls-tree", "-r", "--name-only", sha],
                           capture_output=True, text=True).stdout.split()
    assert "kalibrering/ny_fil.py" in files and ".matning.json" in files
    assert ".env" not in files and "anteckning.md" not in files
    assert not any(f.startswith("sim/inbaddat") for f in files)
    shown = subprocess.run(["git", "-C", str(clone), "show", f"{sha}:README.md"], capture_output=True, text=True)
    assert shown.stdout == "ändrad\n"
    assert subprocess.run(["git", "-C", str(clone), "rev-parse", "HEAD"], capture_output=True,
                          text=True).stdout == head
    assert subprocess.run(["git", "-C", str(clone), "diff", "--cached", "--name-only"], capture_output=True,
                          text=True).stdout == ""


def test_gh_errors_end_the_wait(monkeypatch):
    """`gh` som inte svarar (utloggat, API:t nere): find_run slutar med felet, inte efter 5 min tystnad, och
    check_gh stoppar före pushen."""
    import subprocess

    import matning_ci
    calls = []

    def broken(*args, check=True):
        calls.append(args)
        return subprocess.CompletedProcess(["gh", *args], 1, "", "not logged in")
    monkeypatch.setattr(matning_ci, "gh", broken)
    with pytest.raises(SystemExit, match="not logged in"):
        matning_ci.find_run("matning/x", "abc", wait_s=60, poll_s=0)
    assert len(calls) == 3
    with pytest.raises(SystemExit, match="gh auth login"):
        matning_ci.check_gh()


class _FakeRun:
    """`measure` utan GitHub: pushen, körningen och städningen antecknas."""

    def __init__(self, monkeypatch, matning_ci, during_watch):
        import subprocess
        self.log = []
        real_run = subprocess.run

        def git(*args, env=None, input=None):
            self.log.append(("git", *args))
            return "abc1234"

        def gh(*args, check=True):
            self.log.append(("gh", *args))
            return subprocess.CompletedProcess(["gh", *args], 0, "[]", "")

        def run(cmd, *a, **kw):
            if cmd[:2] == ["git", "push"]:
                self.log.append(tuple(cmd))
                return subprocess.CompletedProcess(cmd, 0, "", "")
            return real_run(cmd, *a, **kw)

        monkeypatch.setattr(matning_ci, "git", git)
        monkeypatch.setattr(matning_ci, "gh", gh)
        monkeypatch.setattr(matning_ci, "check_gh", lambda: None)
        monkeypatch.setattr(matning_ci, "snapshot", lambda config, message: "abc1234def")
        monkeypatch.setattr(matning_ci, "find_run", lambda *a, **kw: {"databaseId": 42, "url": "u"})
        monkeypatch.setattr(matning_ci, "watch", during_watch)
        monkeypatch.setattr(matning_ci.subprocess, "run", run)

    def cancelled(self):
        return ("gh", "run", "cancel", "42") in self.log

    def deleted(self):
        return any(c[:2] == ("git", "push") and "--delete" in c for c in self.log)


@pytest.mark.parametrize("sig", [s for s in ("SIGTERM", "SIGHUP", "SIGINT") if hasattr(__import__("signal"), s)])
def test_signal_stops_the_run_and_removes_the_branch(monkeypatch, sig):
    """SIGTERM och SIGHUP (terminalen stängd, kill) som Ctrl-C: körningen stoppas och grenen tas bort. Förut avslutade
    de python utan `finally`, och grenen blev kvar."""
    import os
    import signal
    import time

    import matning_ci
    before = {s: signal.getsignal(s) for s in matning_ci.STOP_SIGNALS}

    def watch(run_id):
        os.kill(os.getpid(), getattr(signal, sig))
        time.sleep(5)                                   # signalen kommer före
        return 0
    fake = _FakeRun(monkeypatch, matning_ci, watch)
    assert matning_ci.measure(["timmar=1", "botar=ja", "frön=1", "namn=prov"]) == 130
    assert fake.cancelled() and fake.deleted()
    assert {s: signal.getsignal(s) for s in matning_ci.STOP_SIGNALS} == before


def test_error_after_push_stops_the_run(monkeypatch):
    """Ett fel efter pushen (gh som slutar svara medan vi väntar): körningen stoppas också, inte bara grenen bort."""
    import matning_ci

    def watch(run_id):
        raise SystemExit("gh run watch: API:t svarar inte")
    fake = _FakeRun(monkeypatch, matning_ci, watch)
    assert matning_ci.measure(["timmar=1", "botar=ja", "frön=1", "namn=prov"]) == 1
    assert fake.cancelled() and fake.deleted()


def test_the_seas_plan_takes_only_known_words():
    """`matning_ci.py haven …` (VK1): spelen delas på jobben, och bara kända ord når kommandoraden."""
    import matning_ci
    p = matning_ci.plan({"läge": "haven", "argument": {"läge": "fullt", "hav": "nord3,clyde", "frön": "1-4"}})
    assert p["mode"] == "haven" and p["args"] == "läge=fullt hav=nord3,clyde frön=1-4 delar=16" and p["seeds"].count(",") == 15
    for bad in ({"hav": "nord3;ls"}, {"mot": "main"}, {"frön": "1 2"}, {"ut": "x"}, {"bot": ""}):
        with pytest.raises(SystemExit):
            matning_ci.plan({"läge": "haven", "argument": bad})


def test_the_parts_of_the_seas_plan_are_the_whole_plan():
    import skytt
    a = {"läge": "fullt", **dict.fromkeys(("hav", "skede", "bot", "frön", "timmar", "uppdrag"), "")}
    plan = skytt.sea_plan(a)
    assert sorted(j for i in range(16) for j in plan[i::16]) == sorted(plan) and any(j[0] == "par" for j in plan)


def test_sending_measurement_plan():
    """`matning_ci.py sändningar …` (RA5): bara kända ord når kommandoraden."""
    import matning_ci
    config, _ = matning_ci.to_config(["sändningar", "hav=clyde", "kapten=ofta", "frön=1-3"])
    p = matning_ci.plan(config)
    assert p["script"] == "sandningar" and p["args"] == "hav=clyde skede=kris,krig kapten=ofta fiende=före,efter timmar=8" and p["seeds"] == "[1, 2, 3]"
    with pytest.raises(SystemExit):
        matning_ci.plan({"läge": "sändningar", "hav": ["; rm"]})
