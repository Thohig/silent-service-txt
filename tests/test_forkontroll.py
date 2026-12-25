"""Det billiga före en svit i Actions (ST3, `tests/forkontroll.py`): fel stannar `tests/ci.py` innan något pushats, utan nät en varning."""
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ci  # noqa: E402
import forkontroll  # noqa: E402
import valj  # noqa: E402


def uvx(tmp_path, monkeypatch, skript: str) -> Path:
    """Ett låtsat `uvx` först i PATH som antecknar sina argument."""
    d = tmp_path / "bin"
    d.mkdir()
    (d / "uvx").write_text(f'#!/bin/sh\necho "$@" >> "{d}/anrop"\n{skript}\n')
    (d / "uvx").chmod(0o755)
    monkeypatch.setenv("PATH", f"{d}{os.pathsep}{os.environ['PATH']}")
    return d / "anrop"


FYND = 'case "$2" in --version) exit 0;; esac; echo "F821 Undefined name"; exit 1'
RENT = "exit 0"
INGET_NAT = 'echo "error: Request failed" >&2; exit 1'          # samma felkod som ett fynd


def test_ruff_has_one_version():
    """Versionen, reglerna och katalogerna läses ur `tester.yml`, och ingen annan fil säger en egen."""
    kommando = forkontroll.ruff_kommando()
    assert re.fullmatch(r"ruff@\d+\.\d+\.\d+", kommando[1]) and kommando[2:5] == ["check", "--select", "F821,F823"]
    assert {"sim", "server", "web", "kalibrering", "tests", "ui"} == set(kommando[5:])
    rot = forkontroll.ROOT
    andra = [f for f in [*rot.glob("tests/*.py"), *rot.glob(".github/workflows/*.yml"), rot / "pyproject.toml"]
             if re.search(r"ruff\s*[@=>~]+\s*\d", f.read_text(encoding="utf-8"))]
    assert [f.name for f in andra] == ["tester.yml"]


def test_a_moved_step_is_told(tmp_path, monkeypatch):
    monkeypatch.setattr(forkontroll, "FLODE", tmp_path / "tester.yml")
    forkontroll.FLODE.write_text("        run: uvx ruff check sim\n")
    with pytest.raises(SystemExit, match="fann 0"):
        forkontroll.ruff_kommando()


def test_an_undefined_name_stops(tmp_path, monkeypatch):
    anrop = uvx(tmp_path, monkeypatch, FYND)
    assert not forkontroll.namnen()
    assert anrop.read_text().splitlines()[1].split() == forkontroll.ruff_kommando()[1:]


@pytest.mark.parametrize("fel", ["felkod", "saknas", "hänger"])
def test_without_the_net_it_warns_and_goes_on(tmp_path, monkeypatch, capfd, fel):
    if fel == "saknas":
        monkeypatch.setenv("PATH", str(tmp_path))
    else:
        uvx(tmp_path, monkeypatch, INGET_NAT if fel == "felkod" else "exec sleep 20")
        if fel == "hänger":
            monkeypatch.setattr(forkontroll, "HAMTA_S", 0.2)
    assert forkontroll.namnen()
    assert "VARNING: ruff@" in capfd.readouterr().err


def test_a_version_that_does_not_exist_stops(tmp_path, monkeypatch):
    """uv:s svar när indexet är läst men versionen saknas; samma svar utan nät (`UV_OFFLINE`) säger ingenting."""
    uvx(tmp_path, monkeypatch, 'echo "  cause: Because there is no version of $1 and you require it" >&2; exit 1')
    monkeypatch.delenv("UV_OFFLINE", raising=False)
    with pytest.raises(SystemExit, match="finns inte: rätta versionen i tester.yml"):
        forkontroll.namnen()
    monkeypatch.setenv("UV_OFFLINE", "1")
    assert forkontroll.namnen()


@pytest.fixture
def docs(tmp_path):
    """En egen logg i ett eget repo: en inbyggd post och en som väntar, båda spårade."""
    d = tmp_path / "docs"
    (d / "andringar").mkdir(parents=True)
    bygg = forkontroll._bygg()
    (d / "ANDRINGAR.md").write_text(f"# Logg\n\n{bygg.START}\n\n{bygg.SLUT}\n")
    for i, namn in enumerate(("2026-12-24-inbyggd", "2026-12-25-vantar")):
        (d / "andringar" / f"{namn}.md").write_text(f"## {namn[:10]} – x\n\n- rad\n")
        if not i:
            bygg.build(d)
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    return d


def test_waiting_posts_stop_only_the_final_run(docs):
    assert forkontroll.loggen(False, docs) == []
    fel, = forkontroll.loggen(True, docs)
    assert "1 poster väntar" in fel and "2026-12-25-vantar.md" in fel
    forkontroll._bygg().build(docs)
    assert forkontroll.loggen(True, docs) == []


def test_a_built_post_that_would_not_be_pushed_stops(docs):
    """`ci.py` tar inte med ospårade filer i docs/: posten står då i loggen men saknar sin fil i Actions."""
    subprocess.run(["git", "rm", "-q", "--cached", "docs/andringar/2026-12-24-inbyggd.md", "docs/andringar/2026-12-25-vantar.md"],
                   cwd=docs.parent, check=True)
    fel, = forkontroll.loggen(False, docs)
    assert "2026-12-24-inbyggd.md" in fel and "git add" in fel


def test_an_untracked_draft_only_warns(docs, capfd):
    """Utkastet följer inte med pushen: det stannar varken en körning eller slutprovet, vad det än heter."""
    forkontroll._bygg().build(docs)
    for namn in ("2026-12-26-utkast.md", "Dalig.md"):
        (docs / "andringar" / namn).write_text("## 2026-12-26 – x\n\n- rad\n")
    assert forkontroll.loggen(False, docs) == forkontroll.loggen(True, docs) == []
    err = capfd.readouterr().err
    assert "2026-12-26-utkast.md är ospårad" in err and "Dalig.md är ospårad" in err
    subprocess.run(["git", "add", "."], cwd=docs.parent, check=True)                # spårad följer den med, och då stannar den
    fel, = forkontroll.loggen(False, docs)
    assert "Dalig.md" in fel


def test_a_log_out_of_step_stops(docs):
    (docs / "andringar" / "2026-12-24-inbyggd.md").write_text("## 2026-12-24 – x\n\n- ändrad\n")
    fel, = forkontroll.loggen(False, docs)
    assert "stämmer inte" in fel


def test_the_step_is_checked_in_one_place():
    """Loggens test körs utom takten, som läser disken; namnet ska finnas, annars hoppas inget över."""
    fil, namn = forkontroll.LOGGEN[-1].split("::")
    assert f"def {namn}(" in (forkontroll.ROOT / fil).read_text(encoding="utf-8")


def test_a_file_left_out_of_the_push_is_not_checked(tmp_path, monkeypatch, inget_pushas):
    """`snapshot` lämnar filen utanför på grund av namnet: ruff får den inte heller. En ny fil som följer med prövas."""
    anrop = uvx(tmp_path, monkeypatch, RENT)
    monkeypatch.setattr(forkontroll, "osparade", lambda *a: ["kalibrering/token_x.py", "kalibrering/ny.py", "docs/token.md"])
    with pytest.raises(RuntimeError, match="förbi"):
        ci.run([])
    assert anrop.read_text().splitlines()[1].split() == [*forkontroll.ruff_kommando()[1:], "--extend-exclude", "kalibrering/token_x.py"]


@pytest.fixture
def inget_pushas(monkeypatch):
    """Allt som når GitHub är utbytt: `check_gh` är det första efter förkontrollen."""
    def fram(*a, **k):
        raise RuntimeError("förbi förkontrollen")
    for namn in ("check_gh", "gh", "git", "snapshot"):
        monkeypatch.setattr(ci.m, namn, fram)
    monkeypatch.setattr(forkontroll, "LOGGEN", ["true"])
    monkeypatch.setattr(forkontroll, "loggen", lambda alla: ["en post väntar"] if alla else [])


def test_ci_stops_before_anything_is_pushed(tmp_path, monkeypatch, inget_pushas):
    uvx(tmp_path, monkeypatch, FYND)
    monkeypatch.setattr(forkontroll, "LOGGEN", ["false"])
    with pytest.raises(SystemExit) as e:                        # båda felen på en gång
        ci.run([])
    assert "odefinierade namn" in str(e.value) and "test_andringar.py" in str(e.value)


def test_ci_goes_on_when_all_is_well(tmp_path, monkeypatch, inget_pushas):
    uvx(tmp_path, monkeypatch, RENT)
    for argv in ([], ["hela=1"], ["fallna=12"]):
        with pytest.raises(RuntimeError, match="förbi"):
            ci.run(argv)
    with pytest.raises(SystemExit, match="en post väntar"):
        ci.run(["alla=1"])


def test_valj_stops_at_the_names_before_the_tests(tmp_path, monkeypatch, capfd):
    uvx(tmp_path, monkeypatch, FYND)
    monkeypatch.setattr(valj, "changed", lambda ref: (["sim/fmt.py"], "a" * 40))
    monkeypatch.setattr(valj, "PYTEST", ["false"])
    monkeypatch.setattr(sys, "argv", ["valj.py"])
    assert valj.main() == 1
    assert "Stoppade: odefinierade namn" in capfd.readouterr().out
