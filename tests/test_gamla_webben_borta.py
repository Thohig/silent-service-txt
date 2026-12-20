"""Den gamla webben (Textual i Pyodide med xterm.js) togs bort i M8.3: arbetsreglerna och README ska inte beskriva
den som gällande, så att ingen letar efter eller bygger upp den igen."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Namnen som bara fanns i den gamla webben (drivrutinen, ljudutgången, talet och de trådlösa vägarna i ui/)
GONE = ("pyodide_driver", "web_audio", "WebOut", "WebPlayer", "WebSpeech", "THREADS", "threaded=False")


def test_claude_md_and_readme_do_not_describe_the_old_web():
    for name in ("CLAUDE.md", "README.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert not [g for g in GONE if g in text], name


def test_the_old_names_are_gone_from_the_code():
    """Testet ovan är meningsfullt bara om namnen verkligen är borta ur ui/ och web/."""
    for d in ("ui", "web"):
        for f in (ROOT / d).rglob("*.py"):
            text = f.read_text(encoding="utf-8")
            assert not [g for g in GONE if g in text], f


def test_readme_leads_players_to_the_client_only():
    """Bytet (M8.4): Spela leder bara till klienten, med Världen och Flerspel i menyn; att köra med uv står under
    Utveckling och är ingen reserv för spelare (docs/BYTET.md, beslut 6)."""
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    play = text[text.index("## Spela\n"):text.index("## Order\n")]
    assert "Spela utan webbläsare" not in text
    assert "uv run" not in play and "fonster" not in text
    assert "### Världen" in play and "### Flerspel" in play
    assert "/flerspel/" not in play            # flerspelet är rader i menyn, inte en egen sida
    assert "## Utveckling" in text
