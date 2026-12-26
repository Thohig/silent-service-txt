"""`tests/valj.py` väljer testerna efter vad en ändring rör."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import valj  # noqa: E402
from valj import plan  # noqa: E402


def names(files):
    return [w for w, _ in plan(files)]


def test_documentation_needs_no_tests():
    assert plan(["docs/SERVER.md", "README.md", ".github/workflows/pages.yml"]) == []


def test_the_fast_tests_always_run_for_code():
    assert names(["kalibrering/README.md", "sim/fmt.py"])[:2] == ["odefinierade namn (ruff)", "de snabba testerna"]
    assert names(["web/client/src/main.ts"])[0] == "de snabba testerna"         # ingen Python: ingen ruff


def test_interface_changes_run_the_slow_interface_tests_only():
    steps = dict(plan(["ui/app.py"]))
    assert steps["gränssnittets långsamma tester"][-1] == "slow and ui"
    assert not any("fingeravtryck" in w for w in steps)


def test_game_changes_ask_the_fingerprint_and_the_net_its_own_tests():
    got = names(["sim/stations/sonar_room.py", "sim/net.py"])
    assert "fingeravtrycket (samma frö, samma spel?)" in got and "rummet och nätet" in got


def test_dependencies_or_test_settings_run_everything():
    assert names(["uv.lock", "ui/app.py"]) == ["odefinierade namn (ruff)", "alla tester (beroenden eller testernas inställning ändrade)"]


def test_the_web_client_runs_its_own_tests_not_the_textual_ones():
    got = dict(plan(["web/client/src/main.ts"]))
    assert got["webbklientens tester"] == "klient"
    assert "gränssnittets långsamma tester" not in got


def test_game_changes_remake_the_client_contract():
    got = dict(plan(["sim/systems.py"]))
    assert got["webbklientens kontrakt (typerna och fixturerna görs om)"] == "kontrakt"


def test_client_and_server_changes_run_the_e2e_test():
    for f in ("web/client/src/skarm.ts", "server/app.py", "sim/net.py"):
        assert ("e2e: två kaptener genom servern", "e2e") in plan([f]), f
    assert ("e2e: två kaptener genom servern", "e2e") not in plan(["sim/sonar.py"])


def test_deploy_changes_run_the_deploy_tests():
    assert "utläggningen av servern" in names(["deploy/k114-byt"])
    assert "utläggningen av servern" not in names(["server/app.py"])


def test_the_web_python_runs_its_own_tests_not_the_textual_ones():
    """Den gamla webben (Textual i Pyodide) är borta (M8.3): web/*.py ger sina egna tester, inte gränssnittets."""
    got = dict(plan(["web/worker.py", "web/ljud.py"]))
    assert "gränssnittets långsamma tester" not in got
    cmd = got["webbens Python (workern, bygget, ljudet)"]
    assert "--slow" in cmd and {"tests/test_webbworker.py", "tests/test_webbljud.py", "tests/test_bygg.py"} <= set(cmd)
    assert "webbens Python (workern, bygget, ljudet)" not in dict(plan(["web/exportera.py"]))


def test_the_client_build_files_run_the_build_test():
    """Typsnitten ligger i web/client/fonts/ sedan 8.3: ett borttaget woff2 ska märkas lokalt, inte först i Actions."""
    for f in ("web/client/fonts/k114-mono.woff2", "web/client/bygg.mjs"):
        got = dict(plan([f]))
        assert "tests/test_bygg.py" in got["webbens Python (workern, bygget, ljudet)"], f
    assert "webbens Python (workern, bygget, ljudet)" not in names(["web/client/src/main.ts"])


def test_the_client_looks_run_the_image_comparison():
    """Bildjämförelsen (steg V4) för det som syns i klienten: klienten och dess bygge, workern och spelet i den (sim/,
    också nätet: rapporterna, plottet och sjökortet syns i bilderna), inte för servern eller klientens andra prov."""
    for f in ("web/client/src/stil.css", "web/client/bilder/bilder.spec.ts", "web/worker.py", "web/sim_paket.py",
              "sim/fmt.py", "sim/phrases.py", "sim/net.py", "sim/scenario/kuba.py", "web/client/index.html",
              "web/client/bygg.mjs", "web/client/fonts/x.woff2"):
        assert "bildjämförelsen av klienten" in names([f]), f
    for f in ("server/app.py", "web/client/e2e/duell.spec.ts", "tests/test_net.py", "deploy/k114-deploy"):
        assert "bildjämförelsen av klienten" not in names([f]), f


def test_the_image_comparison_is_only_a_reminder_here(monkeypatch, capsys):
    """RB1: bilderna jämförs bara i Actions; här körs inget, och inget faller."""
    monkeypatch.setattr(valj, "changed", lambda ref: (["web/client/src/stil.css"], "a" * 40))
    monkeypatch.setattr(valj, "plan", lambda files: [s for s in plan(files) if s[1] == "bilder"])
    monkeypatch.setattr(valj.subprocess, "run", lambda *a, **_: (_ for _ in ()).throw(AssertionError(a)))
    monkeypatch.setattr(sys, "argv", ["valj.py"])
    assert valj.main() == 0
    last = capsys.readouterr().out.strip().splitlines()[-1]
    assert "bilder är inte jämförda" in last and "tests/ci.py bilder=1" in last
    monkeypatch.setattr(valj, "plan", lambda files: [("inget", "namnen")])
    monkeypatch.setattr(valj.forkontroll, "namnen", lambda: True)
    assert valj.main() == 0 and capsys.readouterr().out.strip().splitlines()[-1] == "Allt gick igenom."
