"""Det som går att se på några sekunder, före en svit på 20 minuter i Actions (ST3): `tests/ci.py` och `tests/valj.py`.

- **Odefinierade namn** (ruff, F821 och F823), med samma kommando som jobbet `klient`: det läses ur `tester.yml`, så versionen, reglerna och
  katalogerna står bara där. Går ruff inte att hämta (inget nät) blir det en varning och inget stopp: Actions kör det ändå.
- **Ändringsloggen** (`tests/test_andringar.py`), och att ingen inbyggd post har sin fil ospårad: den följer inte med pushen, och då är loggen
  ur takt i Actions fast den är i takt här.
- **I slutprovet** (`alla=1`) ska också varje post vara inbyggd, som main kräver.
"""
from __future__ import annotations

import importlib.util
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FLODE = ROOT / ".github" / "workflows" / "tester.yml"
RUFF = re.compile(r"^\s*run: (uvx ruff@\d+\.\d+\.\d+ check --select F821,F823( [a-z]+)+)$", re.M)
HAMTA_S = 30                                    # så länge får hämtningen av ruff ta (första gången), sedan ligger den i uv:s cache
LOGGEN = ["uv", "run", "pytest", "-q", "-n0", "tests/test_andringar.py"]


def say(text: str) -> None:
    print(text, file=sys.stderr, flush=True)


def ruff_kommando() -> list[str]:
    """Kommandot i `tester.yml`: enda platsen för versionen."""
    traffar = RUFF.findall(FLODE.read_text(encoding="utf-8"))
    if len(traffar) != 1:
        raise SystemExit(f"{FLODE.name}: väntade ett steg \"run: uvx ruff@x.y.z check --select F821,F823 …\" på en rad, fann {len(traffar)}"
                         " (tests/forkontroll.py läser det)")
    return shlex.split(traffar[0][0])


def namnen() -> bool:
    """Inga odefinierade namn. Sant också när ruff inte gick att hämta, med en varning."""
    kommando = ruff_kommando()
    try:                                        # hämtningen för sig: dess fel går inte att skilja från ett fynd på felkoden
        r = subprocess.run([*kommando[:2], "--version"], cwd=ROOT, capture_output=True, text=True, timeout=HAMTA_S,
                           env={"UV_HTTP_RETRIES": "0", **os.environ})
        fel = r.stderr.strip().splitlines()[:1] if r.returncode else None
    except (FileNotFoundError, subprocess.TimeoutExpired) as e:
        fel = [type(e).__name__]
    if fel is not None:
        say(f"  VARNING: {kommando[1]} gick inte att hämta ({' '.join(fel)}): odefinierade namn är inte prövade här, bara i Actions")
        return True
    return subprocess.run(kommando, cwd=ROOT, stdout=sys.stderr).returncode == 0


def _bygg():
    spec = importlib.util.spec_from_file_location("andringar_bygg", ROOT / "docs" / "andringar" / "bygg.py")
    bygg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bygg)
    return bygg


def loggen(alla: bool = False, docs: Path = ROOT / "docs") -> list[str]:
    """Vad som är fel med ändringsloggen utöver dess test: inbyggda poster som inte följer med, och med `alla` de som väntar."""
    bygg = _bygg()
    vantar = bygg.waiting(docs)
    r = subprocess.run(["git", "ls-files", "-z", "--others", "--", "andringar"], cwd=docs, capture_output=True, text=True, check=True)
    osparade = {Path(p).name for p in r.stdout.split("\0") if p.endswith(".md")}
    fel = [f"docs/andringar/{n} är inbyggd i loggen men ospårad och följer inte med: git add" for n in sorted(osparade - set(vantar))]
    if alla and vantar:
        fel.append(f"{len(vantar)} poster väntar på att byggas in före slutprovet (python3 docs/andringar/bygg.py, och commita): {', '.join(vantar)}")
    return fel


def fore_pushen(alla: bool = False) -> None:
    """Stannar med `SystemExit` om något av det faller. Allt prövas, så att allt syns på en gång."""
    fel = []
    if not namnen():
        fel.append("odefinierade namn (ruff ovan)")
    if subprocess.run(LOGGEN, cwd=ROOT, stdout=sys.stderr).returncode:
        fel.append("ändringsloggens test (tests/test_andringar.py ovan)")
    else:
        fel += loggen(alla)
    if fel:
        raise SystemExit("\n".join(["Stannar före pushen, inget är startat i Actions:", *(f"  - {f}" for f in fel)]))
