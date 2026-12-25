"""Ljuden sonar minns, tätt packade i sparfilen (S10).

Sonarrummet minns varje ljud i djupprofilens tre timmar och vattenfallets timme. I krig är det tiotusentals pingar, och som ett objekt var i
sparfilens tabell var de två tredjedelar av filen och av tiden havet står still när det sparas. Här blir de kolumner: talen som arrayer, och det
som upprepas (slaget, symbolen, stilen, beteckningen) en gång i en tabell. Ingenting gallras: `unpack(pack(x)) == x`.
"""
from __future__ import annotations

import dataclasses
from typing import Any

import numpy as np

Packed = dict[str, Any]


def pack(items: list, floats: tuple[str, ...] = ()) -> Packed:
    """Frysta dataklasser av samma klass med ett heltal `t`: kolumnerna `t` och `floats`, och resten som rader i `rows` (`row` pekar dit)."""
    if not items:
        return {}
    names = [f.name for f in dataclasses.fields(items[0]) if f.name != "t" and f.name not in floats]
    rows: dict[tuple, int] = {}
    row = [rows.setdefault(tuple([getattr(e, n) for n in names]), len(rows)) for e in items]
    return {"t": np.array([e.t for e in items], dtype=np.int64), "row": np.array(row, dtype=np.int32), "names": names,
            "rows": [list(r) for r in rows], **{f: np.array([getattr(e, f) for e in items], dtype=np.float64) for f in floats}}


def unpack(cls: type, packed: Packed, floats: tuple[str, ...] = ()) -> list:
    """Tillbaka ur `pack`. Ett fält klassen fått sedan filen sparades får sitt standardvärde."""
    if not packed:
        return []
    rows = [dict(zip(packed["names"], r)) for r in packed["rows"]]
    columns = [packed[f].tolist() for f in floats]
    return [cls(t=t, **rows[k], **dict(zip(floats, v))) for t, k, *v in zip(packed["t"].tolist(), packed["row"].tolist(), *columns)]
