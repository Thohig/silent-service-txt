"""Högst en följd per rapport (`sim/foljder.py`)."""
from types import SimpleNamespace

from sim import foljder


def test_a_report_leads_to_one_thing_and_the_old_ones_are_forgotten():
    w = SimpleNamespace(mission={})
    assert foljder.taken(w, "own", 1) is None and not w.mission
    foljder.note(w, "own", 1, "bevis")
    assert foljder.taken(w, "own", 1) == "bevis"
    assert foljder.taken(w, "own", 2) is None and foljder.taken(w, "own2", 1) is None
    for n in range(2, foljder.KEPT + 2):
        foljder.note(w, "own", n, "lägesbilden")
    assert foljder.taken(w, "own", 1) is None and foljder.taken(w, "own", 2) == "lägesbilden"
