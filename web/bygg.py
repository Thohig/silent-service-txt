"""Bygg webbversionen till en mapp som kan läggas på GitHub Pages (eller provas lokalt).

    uv run python web/bygg.py [mål]          # standard web/dist
    python -m http.server -d web/dist 8000   # prova på http://localhost:8000

Finns webbklienten installerad (`web/client/node_modules`, `npm ci`) byggs flerspelet till `flerspel/` också, så att
huvudmenyns Flerspel fungerar lokalt (Pages bygger det i `pages.yml`). Klientens ljud förrenderas alltid till
`flerspel/ljud/` (`web/ljud.py`, 6.1).

Mappen får `index.html`, ikonerna (1024, 32 och 180 px), typsnittet (`fonts/`, `typsnitt.py`) och `k114.zip` (sim/, ui/ och startfilerna). Pyodide,
numpy, Textual och xterm.js hämtas av webbläsaren från CDN och PyPI.
"""
from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
PACKAGES = ("sim", "ui")
START = ("start.py", "pyodide_driver.py", "web_audio.py")
ICON_SIZES = (32, 180)


def _versioned(index: Path) -> str:
    """Sidan med typsnittens kontrollsumma i adressen (`fonts/k114-mono.woff2?v=…`): ett ändrat typsnitt
    hämtas då på nytt. Med ett gammalt typsnitt i webbläsarens cache och ny kod blev tecken som bara
    finns i det nya (periskopets fyllda rutor) rutor med frågetecken."""
    html = index.read_text(encoding="utf-8")
    for font in sorted((WEB / "fonts").glob("*.woff2")):
        digest = hashlib.sha1(font.read_bytes()).hexdigest()[:10]
        html = html.replace(f'fonts/{font.name}"', f'fonts/{font.name}?v={digest}"')
    return html


def build(out: Path) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out / "k114.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for pkg in PACKAGES:
            for f in sorted((ROOT / pkg).rglob("*")):
                if f.is_file() and "__pycache__" not in f.parts and f.suffix != ".pyc":
                    z.write(f, f.relative_to(ROOT).as_posix())
        for name in START:
            z.write(WEB / name, name)
    (out / "index.html").write_text(_versioned(WEB / "index.html"), encoding="utf-8")
    shutil.copy(ROOT / "ikon" / "k114-1024.png", out / "k114.png")
    for size in ICON_SIZES:   # Safari tar hellre en liten flikikon och en apple-touch-icon
        shutil.copy(ROOT / "ikon" / f"k114-{size}.png", out / f"k114-{size}.png")
    shutil.copytree(WEB / "fonts", out / "fonts", dirs_exist_ok=True)
    (out / ".nojekyll").touch()
    sys.path.insert(0, str(WEB))
    import ljud
    import sim_paket
    ljud.build(out / "flerspel" / "ljud")
    sim_paket.build(out / "flerspel")          # ensamspelets worker (M6.4): flerspel/py/k114-sim.zip
    client = WEB / "client"
    if (client / "node_modules").exists() and shutil.which("node"):
        subprocess.run(["node", "bygg.mjs", str((out / "flerspel").resolve())], cwd=client, check=True,
                       capture_output=True)
    return out


if __name__ == "__main__":
    print(build(Path(sys.argv[1]) if len(sys.argv) > 1 else WEB / "dist"))
