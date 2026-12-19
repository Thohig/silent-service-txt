"""Paketet till ensamspelets worker (M6.4): `sim/` och `web/worker.py` i `<mål>/py/k114-sim.zip`.

    uv run python web/sim_paket.py web/client/dist      # lokalt, efter `node bygg.mjs`

`web/bygg.py` lägger det i `flerspel/py/` på Pages. Bara `sim/`: inget `ui/`, ingen Textual (`tests/test_webbworker.py`).
"""
from __future__ import annotations

import sys
import zipfile
from pathlib import Path

WEB = Path(__file__).resolve().parent
ROOT = WEB.parent
NAME = "k114-sim.zip"


def files() -> list[tuple[Path, str]]:
    """(fil, namnet i zippen): `sim/` utan cachar, och workerns modul i roten."""
    out = [(f, f.relative_to(ROOT).as_posix()) for f in sorted((ROOT / "sim").rglob("*"))
           if f.is_file() and "__pycache__" not in f.parts and f.suffix == ".py"]
    out.append((WEB / "worker.py", "worker.py"))
    return out


def build(out: Path) -> Path:
    path = out / "py" / NAME
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for f, name in files():
            z.writestr(zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0)), f.read_bytes(), zipfile.ZIP_DEFLATED)
    return path


if __name__ == "__main__":
    print(build(Path(sys.argv[1]) if len(sys.argv) > 1 else WEB / "client" / "dist"))
