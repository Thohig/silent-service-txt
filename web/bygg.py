"""Bygg webbklienten till en mapp som kan läggas på GitHub Pages (eller provas lokalt).

    uv run python web/bygg.py [mål]          # standard web/dist
    python -m http.server -d web/dist 8000   # prova på http://localhost:8000

Sedan bytet (M8.2, docs/BYTET.md) är startsidan klienten (`web/client/`), inte längre Textual i Pyodide. Mappen får
klientens ljud (`ljud/`, `web/ljud.py`, 6.1), ensamspelets paket (`py/k114-sim.zip`, `web/sim_paket.py`, 6.4),
områdenas fasta kort (`kort/`, `web/kortfiler.py`, 7.5), sjökortets omgivning och detaljer (`sjokort/`,
`web/sjokortsfiler.py`) och `.nojekyll`. Är klienten installerad (`web/client/node_modules`, `npm ci`) byggs den också, till roten: sidan,
`app.js`, `worker.js`, stilen, typsnitten, ikonerna och `flerspel/`, som skickar vidare till startsidan
(`web/client/bygg.mjs`). Pages bygger klienten i ett eget steg i `pages.yml`, med serverns värd.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"


def build(out: Path, client: bool = True) -> Path:
    """`client`: bygg klienten också, om node och `node_modules` finns (Pages bygger den själv efteråt)."""
    out.mkdir(parents=True, exist_ok=True)
    (out / ".nojekyll").touch()
    sys.path.insert(0, str(WEB))
    import kortfiler
    import ljud
    import sim_paket
    import sjokortsfiler
    ljud.build(out / "ljud")
    kortfiler.build(out)                       # områdenas fasta kort (7.5): kort/
    sjokortsfiler.build(out)                   # sjökortets omgivning och detaljer (SK1, SK2): sjokort/
    sim_paket.build(out)                       # ensamspelets worker (M6.4): py/k114-sim.zip
    node = WEB / "client"
    if client and (node / "node_modules").exists() and shutil.which("node"):
        subprocess.run(["node", "bygg.mjs", str(out.resolve())], cwd=node, check=True, capture_output=True)
    return out


if __name__ == "__main__":
    print(build(Path(sys.argv[1]) if len(sys.argv) > 1 else WEB / "dist"))
