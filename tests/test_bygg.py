"""Bygget till Pages (`web/bygg.py`, M8.2): startsidan är webbklienten, inte längre Textual i Pyodide."""
from __future__ import annotations

import os
import shutil
import sys
import zipfile
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parent.parent / "web"
sys.path.insert(0, str(WEB))

import bygg  # noqa: E402
import ljud  # noqa: E402

KRAV = "K114_KLIENT_KRAVS"
TESTER_YML = WEB.parent / ".github" / "workflows" / "tester.yml"


def test_bygget_har_ensamspelet_och_inte_den_gamla_webben(tmp_path, monkeypatch):
    monkeypatch.setattr(ljud, "build", lambda out: out.mkdir(parents=True) or {})   # ljudet: test_webbljud.py
    out = bygg.build(tmp_path / "dist", client=False)
    assert (out / ".nojekyll").exists() and (out / "ljud").is_dir()
    names = set(zipfile.ZipFile(out / "py" / "k114-sim.zip").namelist())
    assert {"worker.py", "sim/game.py"} <= names and not any(n.startswith("ui/") for n in names)
    assert (out / "kort" / "kort.json").exists() and list((out / "kort").glob("karibien-*.json"))   # 7.5
    assert not (out / "k114.zip").exists() and not (out / "fonts").exists() and not (out / "index.html").exists()


@pytest.mark.slow
def test_klienten_ar_startsidan_och_flerspel_skickar_vidare(tmp_path, monkeypatch):
    monkeypatch.setenv("K114_COMMIT", "c0ffee" * 6 + "abcd")
    client = WEB / "client"
    if not (client / "node_modules").exists() or not shutil.which("node"):
        # e2e-jobbet i tester.yml har node och sätter K114_KLIENT_KRAVS: där faller provet i stället för att hoppas över
        if os.environ.get(KRAV):
            pytest.fail("webbklienten är inte installerad (npm ci i web/client), men K114_KLIENT_KRAVS är satt")
        pytest.skip("webbklienten är inte installerad (npm ci i web/client)")
    out = bygg.build(tmp_path / "_site")
    html = (out / "index.html").read_text(encoding="utf-8")
    assert "<title>K-114</title>" in html and 'src="app.js"' in html
    for name in ("app.js", "worker.js", "stil.css", "siluetter.json", "py/k114-sim.zip", "ljud/ljud.json"):
        assert (out / name).exists(), name
    for name in ("app.js", "worker.js"):        # versionen som provet efter utläggningen läser (U2)
        assert "c0ffee" * 6 + "abcd" in (out / name).read_text(encoding="utf-8").splitlines()[0], name
    for size in (32, 180):         # varje ikon sidan länkar finns i bygget
        assert f'href="k114-{size}.png"' in html and (out / f"k114-{size}.png").exists()
    # förhandsbilden för länkar: og:image pekar på Pages, och bilden ligger i bygget
    assert 'property="og:image" content="https://thohig.github.io/silent-service-txt/social-preview.png"' in html
    assert (out / "social-preview.png").exists()
    assert len(list((out / "fonts").glob("*.woff2"))) == 4
    flytt = (out / "flerspel" / "index.html").read_text(encoding="utf-8")
    assert 'location.replace(new URL("../" + location.search + location.hash' in flytt
    assert not (out / "k114.zip").exists() and not (out / "start.py").exists()


def test_pages_bygget_provas_i_actions():
    """Pytest-jobben har ingen node, så bygget till Pages provas i e2e-jobbet (som har den), med kravet satt."""
    text = TESTER_YML.read_text(encoding="utf-8")
    e2e = text[text.index("\n  e2e:"):]
    npm = e2e.index("npm ci")
    steg = e2e.index("pytest -q --slow -n0 tests/test_bygg.py")
    assert steg > npm, "e2e-jobbet kör tests/test_bygg.py efter npm ci"
    rad = e2e[:steg].rsplit("- name:", 1)[1] + e2e[steg:].split("\n      - ", 1)[0]
    assert "--slow" in rad and f"{KRAV}: \"1\"" in rad, rad
