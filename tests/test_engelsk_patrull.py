"""En hel patrull på engelska (`engelsk_patrull.py`): ingen svenska i rapporterna, vyerna, telegrammen eller slutrapporten.
De korta körs alltid; de långa (`--slow`) är en kapten i varje hav och skede, passen och några scenarier."""
import pytest

from engelsk_patrull import spela, svensk


def _prov(vad, fas, timmar, fro, typer):
    lasare, spelen = spela(vad, fas, timmar, fro)
    assert {k: sorted(v) for k, v in lasare.fel.items()} == {}
    assert spelen[0].over and spelen[0].registry.engelska
    assert len(lasare.typer) >= typer, "boten fick inte höra något"


def test_the_reader_knows_swedish_when_it_sees_it():
    assert all(svensk(t) for t in ("Kaptenen, sonar", "vrak", "klar", "Båten är nere"))
    assert not any(svensk(t) for t in ("Captain, sonar", "Firth of Clyde", "one meter", "radar"))


def test_a_short_patrol_in_english():
    _prov("karibien", "kris", 0.25, 1, 10)


@pytest.mark.slow
@pytest.mark.parametrize(("vad", "fas", "fro"), [
    ("karibien", "fred", 2), ("karibien", "kris", 1), ("karibien", "krig", 2), ("clyde", "fred", 1), ("clyde", "krig", 2),
    ("nord3", "kris", 2), ("nord3", "krig", 1), ("norska", "kris", 2), ("norska", "krig", 1), ("bjorno", "krig", 2), ("giuk", "krig", 2)])
def test_a_whole_patrol_in_english(vad, fas, fro):
    _prov(vad, fas, 2.0, fro, 40)


@pytest.mark.slow
@pytest.mark.parametrize("vad", ["kuba", "arktis-kort", "konvoj-kort", "sundet-in", "svansen-kort", "krig-kort"])
def test_a_scenario_in_english(vad):
    _prov(vad, "scenario", 1.5, 1, 25)
