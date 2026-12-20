"""Bygget till Pages (`web/bygg.py`, M8.2): startsidan är webbklienten, inte längre Textual i Pyodide."""
from __future__ import annotations

import shutil
import sys
import zipfile
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parent.parent / "web"
sys.path.insert(0, str(WEB))

import bygg  # noqa: E402
import ljud  # noqa: E402


def test_bygget_har_ensamspelet_och_inte_den_gamla_webben(tmp_path, monkeypatch):
    monkeypatch.setattr(ljud, "build", lambda out: out.mkdir(parents=True) or {})   # ljudet: test_webbljud.py
    out = bygg.build(tmp_path / "dist", client=False)
    assert (out / ".nojekyll").exists() and (out / "ljud").is_dir()
    names = set(zipfile.ZipFile(out / "py" / "k114-sim.zip").namelist())
    assert {"worker.py", "sim/game.py"} <= names and not any(n.startswith("ui/") for n in names)
    assert not (out / "k114.zip").exists() and not (out / "fonts").exists() and not (out / "index.html").exists()


@pytest.mark.slow
def test_klienten_ar_startsidan_och_flerspel_skickar_vidare(tmp_path):
    client = WEB / "client"
    if not (client / "node_modules").exists() or not shutil.which("node"):
        pytest.skip("webbklienten är inte installerad (npm ci i web/client)")
    out = bygg.build(tmp_path / "_site")
    html = (out / "index.html").read_text(encoding="utf-8")
    assert "<title>K-114</title>" in html and 'src="app.js"' in html
    for name in ("app.js", "worker.js", "stil.css", "py/k114-sim.zip", "ljud/ljud.json"):
        assert (out / name).exists(), name
    for size in (32, 180):         # varje ikon sidan länkar finns i bygget
        assert f'href="k114-{size}.png"' in html and (out / f"k114-{size}.png").exists()
    assert len(list((out / "fonts").glob("*.woff2"))) == 4
    flytt = (out / "flerspel" / "index.html").read_text(encoding="utf-8")
    assert 'location.replace(new URL("../" + location.search + location.hash' in flytt
    assert not (out / "k114.zip").exists() and not (out / "start.py").exists()
