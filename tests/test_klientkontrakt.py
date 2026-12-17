"""Webbklientens kontrakt: typerna (`web/typer.py`) och fixturerna (`web/fixturer.py`) stämmer med spelet.

Klienten (`web/client/`) packar upp fixturerna i sina egna tester och kräver samma vyer som `Game`. Här vaktas
att det klienten provas mot är det spelet skickar i dag: en ändrad dataklass eller ett ändrat spel utan nya
filer faller här (gör om dem med `uv run python web/typer.py` och `uv run python web/fixturer.py`; `tests/valj.py`
gör det när `sim/` ändrats)."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _run(script: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ROOT / "web" / script), "--kolla"], cwd=ROOT,
                          capture_output=True, text=True)


def test_the_client_types_match_the_dataclasses():
    r = _run("typer.py")
    assert r.returncode == 0, r.stdout + r.stderr


def test_the_client_fixtures_are_what_the_game_sends_today():
    r = _run("fixturer.py")
    assert r.returncode == 0, r.stdout + r.stderr


def test_every_class_on_the_wire_has_a_type():
    sys.path.insert(0, str(ROOT / "web"))
    import typer
    text = typer.generate()
    for cls in ("StatusSnapshot", "ChartView", "SonarView", "OverviewView", "Report", "GameEnded", "Gauge"):
        assert f"export interface {cls} " in text
    assert "unknown[]" not in text.replace("Record<string, unknown>", ""), "en lista utan typ når klienten"


def test_the_client_words_are_current():
    r = _run("exportera.py")
    assert r.returncode == 0, r.stdout + r.stderr


def test_no_client_word_is_an_order():
    """Klienten tar sina egna ord (vyer, ljud, tal) innan de går till servern: inget av dem får vara en order."""
    sys.path.insert(0, str(ROOT / "web"))
    import exportera
    import random
    from sim.game import Game
    from sim.orders import Unknown
    from sim.scenario import default_scenario
    reg = Game(default_scenario(random.Random(1)), seed=1, warm_up=False).registry
    orders = [w for w in exportera.client_words() if not isinstance(reg.parse(w), Unknown)]
    assert orders == []


def test_the_fixture_check_tolerates_the_last_bit_but_not_more():
    """CI prövar fixturerna på Linux: ett flyttal som skiljer i sista biten får inte fälla den, en riktig skillnad ska."""
    sys.path.insert(0, str(ROOT / "web"))
    import json
    import fixturer
    push = json.dumps({"push": {"s": {"now": 1}, "views": {"x": 0.1 + 0.2}}})
    old = json.dumps({"hello": "{}", "pushes": [push], "expected": {"y": 1.0}})
    near = old.replace(repr(0.1 + 0.2), "0.3")
    assert near != old and fixturer.same_fixture(old, near)
    assert not fixturer.same_fixture(old, old.replace(repr(0.1 + 0.2), "0.31"))
