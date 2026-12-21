"""Den gamla webben (Textual i Pyodide med xterm.js) togs bort i M8.3: arbetsreglerna och README ska inte beskriva
den som gällande, så att ingen letar efter eller bygger upp den igen."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Namnen som bara fanns i den gamla webben (drivrutinen, ljudutgången, talet och de trådlösa vägarna i ui/)
GONE = ("pyodide_driver", "web_audio", "WebOut", "WebPlayer", "WebSpeech", "THREADS", "threaded=False")


def test_claude_md_and_readme_do_not_describe_the_old_web():
    for name in ("CLAUDE.md", "README.md", "README.sv.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert not [g for g in GONE if g in text], name


def test_the_old_names_are_gone_from_the_code():
    """Testet ovan är meningsfullt bara om namnen verkligen är borta ur ui/ och web/."""
    for d in ("ui", "web"):
        for f in (ROOT / d).rglob("*.py"):
            text = f.read_text(encoding="utf-8")
            assert not [g for g in GONE if g in text], f


def test_readme_leads_players_to_the_client_only():
    """Bytet (M8.4): Spela leder bara till klienten, med Världen i menyn; att köra med uv står under
    Utveckling och är ingen reserv för spelare (docs/BYTET.md, beslut 6). Den svenska README är README.sv.md (E6)."""
    text = (ROOT / "README.sv.md").read_text(encoding="utf-8")
    play = text[text.index("## Spela\n"):text.index("## Order\n")]
    assert "Spela utan webbläsare" not in text
    assert "uv run" not in play and "fonster" not in text
    assert "### Världen" in play and "### Utvecklingsläget" in play      # menyn visar bara världen (7.6)
    assert "/flerspel/" not in play            # flerspelet är rader i menyn, inte en egen sida
    assert "## Utveckling" in text


def test_english_readme_leads_players_to_the_client_only():
    """Den engelska README (E6, 2026-12-21): spelaren leds till klienten på Pages, uv står bara under Development, och
    den länkar till den svenska och till licensen."""
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    top = text[:text.index("## Development\n")]
    assert "https://thohig.github.io/silent-service-txt/" in top and "uv run" not in top
    assert "(README.sv.md)" in text and "(LICENSE)" in text
    for bild in ("docs/bilder/oversikt.png", "docs/bilder/sonar.png"):
        assert f"({bild})" in text and (ROOT / bild).exists(), bild
    assert (ROOT / "LICENSE").read_text(encoding="utf-8").startswith("MIT License")


def test_the_workshop_window_is_gone():
    """Verkstaden städad (M8.5, docs/BYTET.md beslut 4): fönstret och appen är borta, och inget beskriver dem som
    gällande; `ikon/bygg.py` och png-filerna står kvar för webbens ikoner, och `say`-talet står kvar (beslut 5)."""
    for gone in ("fonster.py", "ikon/bygg-app.sh", "ikon/webb", "ikon/K-114.icns", "tests/test_fonster.py"):
        assert not (ROOT / gone).exists(), gone
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "fonster" not in pyproject and "pywebview" not in pyproject and "textual-serve" not in pyproject
    assert "pywebview" not in (ROOT / "uv.lock").read_text(encoding="utf-8")
    assert "fonster" not in (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    assert all((ROOT / "ikon" / f"k114-{s}.png").exists() for s in (32, 180, 256))
    assert "class MacSay" in (ROOT / "ui" / "voices.py").read_text(encoding="utf-8")
