"""Det som går att se på några sekunder, före en svit på 20 minuter i Actions (ST3): `tests/ci.py` och `tests/valj.py`.

- **Odefinierade namn** (ruff, F821 och F823), med samma kommando som jobbet `klient`: det läses ur `tester.yml`, så versionen, reglerna och
  katalogerna står bara där. Går ruff inte att hämta (inget nät) blir det en varning och inget stopp: Actions kör det ändå. Finns
  versionen inte stannar den: då faller jobbet också där.
- **Ändringsloggen** (`tests/test_andringar.py`), och att ingen inbyggd post har sin fil ospårad: den följer inte med pushen, och då är loggen
  ur takt i Actions fast den är i takt här.
- **I slutprovet** (`alla=1`) ska också varje post vara inbyggd, som main kräver.

Före pushen prövas det som pushas: en ospårad fil som inte följer med (`matning_ci.split_untracked`) stannar ingenting, och ett ospårat
utkast till en post blir en varning.
"""
from __future__ import annotations

import importlib.util
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FLODE = ROOT / ".github" / "workflows" / "tester.yml"
RUFF = re.compile(r"^\s*run: (uvx ruff@\d+\.\d+\.\d+ check --select F821,F823( [a-z]+)+)$", re.M)
HAMTA_S = 30                                    # så länge får hämtningen av ruff ta (första gången), sedan ligger den i uv:s cache
# Takten prövar `loggen` själv, mot det som pushas: testet läser också ospårade utkast.
LOGGEN = ["uv", "run", "pytest", "-q", "-n0", "tests/test_andringar.py", "--deselect", "tests/test_andringar.py::test_the_log_is_in_step"]


def say(text: str) -> None:
    print(text, file=sys.stderr, flush=True)


def ruff_kommando() -> list[str]:
    """Kommandot i `tester.yml`: enda platsen för versionen."""
    traffar = RUFF.findall(FLODE.read_text(encoding="utf-8"))
    if len(traffar) != 1:
        raise SystemExit(f"{FLODE.name}: väntade ett steg \"run: uvx ruff@x.y.z check --select F821,F823 …\" på en rad, fann {len(traffar)}"
                         " (tests/forkontroll.py läser det)")
    return shlex.split(traffar[0][0])


def osparade(cwd: Path, *arg: str) -> list[str]:
    r = subprocess.run(["git", "ls-files", "-z", "--others", *arg], cwd=cwd, capture_output=True, text=True, check=True)
    return [p for p in r.stdout.split("\0") if p]


def foljer_inte_med() -> list[str]:
    """Python-filerna som `matning_ci.snapshot` lämnar utanför pushen."""
    from matning_ci import split_untracked          # `ci.py` har lagt till katalogen; `valj.py` behöver den inte
    return [p for p in split_untracked(osparade(ROOT, "--exclude-standard"))[1] if p.endswith(".py")]


def namnen(utom: Sequence[str] = ()) -> bool:
    """Inga odefinierade namn (filerna i `utom` prövas inte). Sant också när ruff inte gick att hämta, med en varning."""
    kommando = ruff_kommando()
    try:                                        # hämtningen för sig: dess fel går inte att skilja från ett fynd på felkoden
        r = subprocess.run([*kommando[:2], "--version"], cwd=ROOT, capture_output=True, text=True, timeout=HAMTA_S,
                           env={"UV_HTTP_RETRIES": "0", **os.environ})
        fel = r.stderr.strip().splitlines()[:1] if r.returncode else None
    except (FileNotFoundError, subprocess.TimeoutExpired) as e:
        fel = [type(e).__name__]
    else:
        if fel and "there is no version of" in r.stderr and "UV_OFFLINE" not in os.environ:      # utan nät vet uv inte det
            raise SystemExit(f"{kommando[1]} finns inte: rätta versionen i {FLODE.name}")
    if fel is not None:
        say(f"  VARNING: {kommando[1]} gick inte att hämta ({' '.join(fel)}): odefinierade namn är inte prövade här, bara i Actions")
        return True
    kommando += [x for p in utom for x in ("--extend-exclude", p)]
    return subprocess.run(kommando, cwd=ROOT, stdout=sys.stderr).returncode == 0


def _bygg():
    spec = importlib.util.spec_from_file_location("andringar_bygg", ROOT / "docs" / "andringar" / "bygg.py")
    bygg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bygg)
    return bygg


def loggen(alla: bool = False, docs: Path = ROOT / "docs") -> list[str]:
    """Vad som är fel med ändringsloggen som den pushas: ur takt med posterna, inbyggda poster som inte följer med, och med `alla` de som väntar."""
    bygg = _bygg()
    nya = {Path(p).name for p in osparade(docs, "--", "andringar") if p.endswith(".md")}
    try:
        inbyggda = set(bygg.tags(bygg.parts((docs / "ANDRINGAR.md").read_text(encoding="utf-8"))[1])[0])
        utkast = nya - inbyggda
        for n in sorted(utkast):
            say(f"  VARNING: docs/andringar/{n} är ospårad och följer inte med: ska den med, git add och bygg, annars flytta undan den")
        with tempfile.TemporaryDirectory() as tmp:              # loggen och posterna utan utkasten
            shutil.copytree(docs / "andringar", Path(tmp) / "andringar", ignore=lambda _, namn: utkast & set(namn))
            shutil.copy(docs / "ANDRINGAR.md", tmp)
            vantar = bygg.waiting(Path(tmp))
    except bygg.Fel as e:
        return [str(e)]
    fel = [f"docs/andringar/{n} är inbyggd i loggen men ospårad och följer inte med: git add" for n in sorted(nya & inbyggda)]
    if alla and vantar:
        fel.append(f"{len(vantar)} poster väntar på att byggas in före slutprovet (python3 docs/andringar/bygg.py, och commita): {', '.join(vantar)}")
    return fel


def fore_pushen(alla: bool = False) -> None:
    """Stannar med `SystemExit` om något av det faller. Allt prövas, så att allt syns på en gång."""
    fel = []
    if not namnen(utom=foljer_inte_med()):
        fel.append("odefinierade namn (ruff ovan)")
    if subprocess.run(LOGGEN, cwd=ROOT, stdout=sys.stderr).returncode:
        fel.append("ändringsloggens test (tests/test_andringar.py ovan)")
    fel += loggen(alla)
    if fel:
        raise SystemExit("\n".join(["Stannar före pushen, inget är startat i Actions:", *(f"  - {f}" for f in fel)]))
