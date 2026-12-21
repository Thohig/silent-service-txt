"""Områdenas fasta kort som statiska filer (planens 7.5, `sim/chartfile.py`): `<mål>/kort/`.

    uv run python web/kortfiler.py web/client/dist      # lokalt, efter `node bygg.mjs`

En fil per område med fast kort (`area.AREAS`), `<namn>.json` med innehållets hash i namnet, och `kort.json`, som säger
vilken fil som är områdets nu: `{"karibien": "karibien-0123456789ab", …}`. `web/bygg.py` lägger dem på Pages; klienten
(`web/client/src/kortfil.ts`) hämtar områdets innan den går in i det.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

WEB = Path(__file__).resolve().parent
sys.path.insert(0, str(WEB.parent))

from sim.area import AREAS  # noqa: E402
from sim.chartfile import fixed_chart  # noqa: E402


def build(out: Path) -> Path:
    path = out / "kort"
    shutil.rmtree(path, ignore_errors=True)         # gamla filer (en annan hash) ligger inte kvar
    path.mkdir(parents=True)
    names = {}
    for key in AREAS:
        if (f := fixed_chart(key)) is not None:
            (path / f"{f.name}.json").write_text(f.text, encoding="utf-8")
            names[key] = f.name
    (path / "kort.json").write_text(json.dumps(names) + "\n", encoding="utf-8")
    return path


if __name__ == "__main__":
    print(build(Path(sys.argv[1]) if len(sys.argv) > 1 else WEB / "client" / "dist"))
