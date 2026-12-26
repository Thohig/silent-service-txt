"""Rapporterna ur GitHub Actions på mätgrenen (VK2, `kalibrering/ci_rapport.py`): skrivna i en commit överst på grenen och
hämtade med git, aldrig på någon annan gren; och de fallna testerna kort ur jobbens loggar."""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "kalibrering"))
import ci_rapport  # noqa: E402
import matning_ci  # noqa: E402


def git(cwd, *a):
    return subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x@x", *a], cwd=cwd, check=True, capture_output=True,
                          text=True).stdout.strip()


@pytest.fixture
def repos(tmp_path):
    """GitHub (ett tomt repo), löparens klon (grund, som actions/checkout) och startarens klon, med commiten som mäts på grenen."""
    hub, start, runner = tmp_path / "hub.git", tmp_path / "start", tmp_path / "runner"
    git(tmp_path, "init", "-q", "--bare", str(hub))
    git(tmp_path, "clone", "-q", str(hub), str(start))
    (start / "spel.py").write_text("x = 1\n")
    git(start, "add", ".")
    git(start, "commit", "-qm", "ett")
    (start / "spel.py").write_text("x = 2\n")
    git(start, "commit", "-qam", "två")
    git(start, "push", "-q", "origin", "HEAD:refs/heads/matning/prov", "HEAD:refs/heads/main")
    git(tmp_path, "clone", "-q", "--depth", "1", "-b", "matning/prov", f"file://{hub}", str(runner))
    rapport = runner / "rapport"
    rapport.mkdir()
    (rapport / "rapport.txt").write_text("förluster 0 av 8\n")
    (rapport / "alla.json").write_bytes(b'{"a": "\xc3\xa5"}')
    return hub, start, runner, git(start, "rev-parse", "HEAD")


def test_report_travels_by_git(repos, tmp_path):
    hub, start, runner, sha = repos
    out = tmp_path / "ut"
    assert ci_rapport.fetch(start, "matning/prov", sha, out) == []             # ingen rapport än
    top = ci_rapport.commit(runner / "rapport", "refs/heads/matning/prov", cwd=runner)
    assert git(hub, "rev-parse", "matning/prov") == top and git(hub, "rev-parse", "matning/prov^") == sha
    assert "spel.py" in git(hub, "ls-tree", "--name-only", "matning/prov")      # det mätta trädet är kvar
    assert sorted(ci_rapport.fetch(start, "matning/prov", sha, out)) == ["alla.json", "rapport.txt"]
    assert (out / "rapport.txt").read_text() == "förluster 0 av 8\n" and (out / "alla.json").read_bytes() == b'{"a": "\xc3\xa5"}'
    assert git(start, "status", "--porcelain") == "" and git(start, "rev-parse", "HEAD") == sha       # startarens träd rörs inte
    assert ci_rapport.fetch(start, "matning/prov", "0" * 40, out) == []        # en rapport om en annan commit räknas inte


@pytest.mark.parametrize("ref", ["refs/heads/main", "", "refs/heads/bygg/varlden", "refs/pull/3/merge", "refs/tags/matning/x",
                                 "refs/heads/matning/../main"])
def test_never_on_another_branch(repos, ref):
    hub, _, runner, sha = repos
    before = git(hub, "for-each-ref")
    assert ci_rapport.commit(runner / "rapport", ref, cwd=runner) is None
    assert git(hub, "for-each-ref") == before


def test_a_refused_push_does_not_fail_the_job(repos, capsys):
    hub, start, runner, _ = repos
    (start / "spel.py").write_text("x = 3\n")
    git(start, "commit", "-qam", "tre")
    git(start, "push", "-q", "origin", "HEAD:refs/heads/matning/prov")          # grenen har gått vidare
    assert ci_rapport.commit(runner / "rapport", "refs/heads/matning/prov", cwd=runner) is None
    assert "::warning::" in capsys.readouterr().out


LOG = """\ufeff2026-12-23T16:35:55.3604163Z ............F...
2026-12-23T16:35:55.3604163Z =================================== FAILURES ===================================
2026-12-23T16:35:55.3604163Z E       assert 1 == 2
2026-12-23T16:35:55.3604163Z =========================== short test summary info ============================
2026-12-23T16:35:55.3604163Z \x1b[31mFAILED\x1b[0m tests/test_x.py::test_y - assert 1 == 2
2026-12-23T16:35:55.3605016Z     [chromium] › bilder/mobil.spec.ts:25:7 › liggande › mobilvyn
2026-12-23T16:35:55.3605289Z 1 failed, 5 passed (53.0s)
2026-12-23T16:35:55.4269402Z ##[error]Process completed with exit code 1.
2026-12-23T16:35:56.4269402Z Post job cleanup.
"""


def test_failed_tests_in_short():
    jobs = [{"id": 1, "name": "pytest (1)", "status": "completed", "conclusion": "success"},
            {"id": 2, "name": "pytest (2)", "status": "completed", "conclusion": "failure"},
            {"id": 3, "name": "bilder", "status": "completed", "conclusion": "skipped"},
            {"id": 4, "name": "rapport", "status": "in_progress", "conclusion": None}]
    asked = []
    text = ci_rapport.report(jobs, lambda i: asked.append(i) or LOG)
    assert asked == [2]
    assert text.startswith("3 jobb klara, 1 fallna\n") and "2 fallna tester\n  FAILED tests/test_x.py::test_y - assert 1 == 2\n" in text
    assert "assert 1 == 2" in text and "Post job cleanup" not in text
    assert "alla gröna" in ci_rapport.report(jobs[:1], None)


RAW = "\x1b[31;1mFAILED\x1b[0m tests/test_å.py\t1\r\n\x1b]0;titel\x07\x1b]8;;https://x.se\x1b\\länk\x1b]8;;\x1b\\\x1b(B\x1b[?25l\x08 slut\n"
PLAIN = "FAILED tests/test_å.py\t1\nlänk slut\n"
REFUSED = "the response contains terminal escape sequences; pass --allow-escape-sequences"


@pytest.mark.parametrize("version", ["ny", "gammal"])
def test_a_log_with_escape_codes_from_a_new_and_an_old_gh(version, monkeypatch):
    calls = []

    def run(cmd, **_):
        calls.append(cmd)
        flag = "--allow-escape-sequences" in cmd
        if version == "gammal" and flag:
            return subprocess.CompletedProcess(cmd, 1, "", "unknown flag: --allow-escape-sequences\n\nUsage:  gh api <endpoint>")
        if version == "ny" and not flag:
            return subprocess.CompletedProcess(cmd, 1, "", REFUSED)
        return subprocess.CompletedProcess(cmd, 0, RAW, "")
    r = ci_rapport.gh_log("api", "repos/x/actions/jobs/2/logs", run=run)
    assert (r.returncode, r.stdout) == (0, PLAIN)
    assert len(calls) == (1 if version == "ny" else 2) and all(c[:3] == ["gh", "api", "repos/x/actions/jobs/2/logs"] for c in calls)


def test_a_log_that_cannot_be_fetched_is_asked_for_once():
    calls = []
    r = ci_rapport.gh_log("api", "x", run=lambda cmd, **_: calls.append(cmd) or subprocess.CompletedProcess(cmd, 1, "", "HTTP 404"))
    assert r.returncode == 1 and len(calls) == 1
    with pytest.raises(subprocess.CalledProcessError):
        r.check_returncode()                    # `report` skriver då att loggen inte kunde hämtas


def test_ci_writes_the_failed_log_without_escape_codes(monkeypatch):
    monkeypatch.setattr(sys, "path", [str(ROOT / "tests"), *sys.path])
    import ci
    monkeypatch.setattr(ci.m.ci_rapport, "gh_log", lambda *a, **_: subprocess.CompletedProcess(a, 0, ci_rapport.plain(RAW), ""))
    assert ci.failed_log(1) == PLAIN.strip() and ci.failed_log(1, lines=1) == "länk slut"
    monkeypatch.setattr(ci.m.ci_rapport, "gh_log", lambda *a, **_: subprocess.CompletedProcess(a, 1, "", "HTTP 404"))
    assert "HTTP 404" in ci.failed_log(1)


def test_the_moved_and_the_missing_images_are_laid_ready(tmp_path, monkeypatch, capsys):
    """RB1: artefaktens bilder som flyttat (Playwrights namn) och de som saknas i repot, med referensens namn; de andra inte."""
    monkeypatch.setattr(sys, "path", [str(ROOT / "tests"), *sys.path])
    import ci
    repo, ut = tmp_path / "referens", tmp_path / "bilder-ci"
    repo.mkdir()
    for name in ("meny-morka.png", "meny-ljusa.png"):
        (repo / name).write_text("gammal")

    def gh(*a, **_):
        linux, moved = ut / "bilder" / "referens" / "linux", ut / "bilder-resultat" / "bilder-menyn-chromium"
        linux.mkdir(parents=True), moved.mkdir(parents=True)
        for name in ("meny-morka.png", "meny-ljusa.png"):
            (linux / name).write_text("gammal")
        (linux / "ny.png").write_text("ny")
        for kind in ("actual", "expected", "diff"):
            (moved / f"meny-morka-{kind}.png").write_text(kind)
        return subprocess.CompletedProcess(a, 0, "", "")
    monkeypatch.setattr(ci, "BILDER_CI", ut)
    monkeypatch.setattr(ci, "REFERENS", repo)
    monkeypatch.setattr(ci.m, "gh", gh)
    ci.fetch_images(1)
    assert {p.name: p.read_text() for p in (ut / "nya").iterdir()} == {"meny-morka.png": "actual", "ny.png": "ny"}
    assert "2 bilder" in capsys.readouterr().err
    assert "web/client/bilder-resultat/\n" in (ROOT / ".github" / "workflows" / "tester.yml").read_text()


def test_a_missing_reference_image_fails_the_job(tmp_path):
    """`--update-snapshots=missing` skriver referensen och låter provet gå igenom: steget efter fäller jobbet, och bilderna laddas upp ändå."""
    yml = (ROOT / ".github" / "workflows" / "tester.yml").read_text()
    step, after = yml.split("      - name: Varje bild har sin referens i repot\n")[1].split("      - name: Rapporten och bilderna\n")
    cond, script = step.split("        run: |\n")
    assert cond == "        if: always()\n" and after.startswith("        if: always()\n")

    def git(*a):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=tmp_path, check=True, capture_output=True)

    def run():
        return subprocess.run(["bash", "-e", "-c", script], cwd=tmp_path, capture_output=True, text=True)
    linux = tmp_path / "web" / "client" / "bilder" / "referens" / "linux"
    linux.mkdir(parents=True)
    (linux / "meny.png").write_text("bild")
    git("init", "-q")
    git("add", "-A")
    git("commit", "-qm", "x")
    assert run().returncode == 0
    (linux / "ny.png").write_text("ny")
    r = run()
    assert r.returncode == 1 and "ny.png" in r.stdout


def test_kontroll_as_a_measurement():
    config, name = matning_ci.to_config(["kontroll", "scenarier=kuba,konvoj-kort", "frön=4", "namn=k"])
    p = matning_ci.plan(config)
    assert name == "k" and p["script"] == "kontroll" and p["args"] == "--bara kuba,konvoj-kort --frön 4 delar=6"
    assert p["seeds"] == "[1, 2, 3, 4, 5, 6]" and p["seeds_csv"] == "1,2,3,4,5,6"
    assert matning_ci.plan(matning_ci.to_config(["kontroll", "delar=3"])[0])["args"] == "delar=3"
    for bad in ({"läge": "kontroll", "scenarier": ["kuba; rm -rf /"]}, {"läge": "kontroll", "antal": "4; ls"},
                {"läge": "kontroll", "delar": 21}, {"läge": "kontroll", "delar": "2; ls"}):
        with pytest.raises(SystemExit):
            matning_ci.plan(bad)


def test_flows_write_only_where_the_report_goes():
    """Skrivrätten i flödena står bara i jobben som lägger rapporten på grenen, och testernas jobb går bara på test/."""
    flows = ROOT / ".github" / "workflows"
    tester, matning = (flows / "tester.yml").read_text(), (flows / "matning.yml").read_text()
    assert tester.count("contents: write") == 1 == tester.count("ci_rapport.py commit")
    assert "startsWith(github.ref, 'refs/heads/test/')" in tester
    assert matning.count("contents: write") == 1 == matning.count("ci_rapport.py commit")
    for other in ("kalibrering.yml", "pages.yml", "sparprov.yml"):
        assert "contents: write" not in (flows / other).read_text()


def test_one_seed_per_job_in_the_passes():
    """`frö=9` i ett jobb är bara 9: förut spelade jobbet 1–9, och de låga fröna räknades flera gånger i sammanslagningen."""
    import passet
    assert passet.seeds_of({"frö": "9"}) == [9] and passet.seeds_of({"frön": "3"}) == [1, 2, 3]
