"""Ljuden sonar minns, tätt packade i sparfilen (S10).

Sonarrummet minns varje ljud i djupprofilens tre timmar och vattenfallets timme. I krig är det tiotusentals pingar, och som ett objekt var i
sparfilens tabell var de två tredjedelar av filen och av tiden havet står still när det sparas. Här blir de kolumner: talen som arrayer, och det
som upprepas (slaget, symbolen, stilen, beteckningen) en gång i en tabell. Ingenting gallras: `unpack(pack(x)) == x`, också `True` och `1` för sig. En kolumn med
något annat än rena heltal eller decimaltal (None, en tid med decimaler) blir en vanlig lista i stället för en array.
"""
from __future__ import annotations

import dataclasses
from typing import Any

import numpy as np

Packed = dict[str, Any]


def _column(values: list, kind: type, dtype: type) -> np.ndarray | list:
    """Kolumnen som array om varje värde kommer tillbaka som det var, annars som den lista den är."""
    if all(isinstance(v, kind) and not isinstance(v, bool) for v in values):
        try:
            return np.array(values, dtype=dtype)
        except OverflowError:           # ett heltal utanför int64
            pass
    return values


def _values(column: np.ndarray | list) -> list:
    return column if isinstance(column, list) else column.tolist()


def pack(items: list, floats: tuple[str, ...] = ()) -> Packed:
    """Frysta dataklasser av samma klass med ett heltal `t`: kolumnerna `t` och `floats`, och resten som rader i `rows` (`row` pekar dit)."""
    if not items:
        return {}
    names = [f.name for f in dataclasses.fields(items[0]) if f.name != "t" and f.name not in floats]
    rows: dict[tuple, int] = {}
    row, table = [], []
    for e in items:
        values = [getattr(e, n) for n in names]
        key = (*values, *map(type, values))         # typen med: True, 1 och 1.0 är samma nyckel i en dict
        if (k := rows.get(key)) is None:
            k = rows[key] = len(table)
            table.append(values)
        row.append(k)
    return {"t": _column([e.t for e in items], int, np.int64), "row": np.array(row, dtype=np.int32), "names": names,
            "rows": table, **{f: _column([getattr(e, f) for e in items], float, np.float64) for f in floats}}


def unpack(cls: type, packed: Packed, floats: tuple[str, ...] = ()) -> list:
    """Tillbaka ur `pack`. Ett fält klassen fått sedan filen sparades får sitt standardvärde."""
    if not packed:
        return []
    rows = [dict(zip(packed["names"], r)) for r in packed["rows"]]
    columns = [_values(packed[f]) for f in floats]
    return [cls(t=t, **rows[k], **dict(zip(floats, v))) for t, k, *v in zip(_values(packed["t"]), packed["row"].tolist(), *columns)]
