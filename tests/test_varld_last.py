"""Mätningen i `kalibrering/varld_last.py`."""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kalibrering"))

from varld_last import _deep, table_bytes  # noqa: E402


def test_table_bytes_counts_shared_points_once():
    # Blocken är snitt av spårens punkter: samma tupler i båda. De ska räknas en gång.
    points = tuple((float(i) + 0.5, float(i) + 0.25) for i in range(64))
    ids = {("track", points): 1}
    blocks = {points[0:32]: 2, points[32:64]: 3}
    items = SimpleNamespace(ids=ids, blocks=blocks)
    shared = table_bytes(items)
    separate = _deep(ids, set()) + _deep(blocks, set())
    point_bytes = _deep(points, set()) - sys.getsizeof(points)
    assert shared == separate - point_bytes
