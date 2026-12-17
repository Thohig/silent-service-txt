"""Gallringen av kunskapens bäringar ändrar inte spelet: krigspatrullen i 2,5 h med och utan gallring ger samma
rapporter och samma vyer (`kalibrering/gallring_ab.py` gör samma sak i längre spel)."""
import importlib.util
from pathlib import Path

import pytest

from sim import knowledge


def _ab():
    path = Path(__file__).resolve().parents[1] / "kalibrering" / "gallring_ab.py"
    spec = importlib.util.spec_from_file_location("gallring_ab", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.slow
def test_pruning_does_not_change_the_game(monkeypatch):
    ab = _ab()
    monkeypatch.setattr(knowledge, "OBS_KEEP_S", knowledge.OBS_KEEP_S)
    pruned = ab.run("krig", 1, 150)
    full = ab.run("krig", 1, 150, keep_s=10**9)
    assert pruned["pruned"] > 0 and full["pruned"] == 0
    for k in ("now", "reports", "report_hash", "view_hash"):
        assert pruned[k] == full[k], k
