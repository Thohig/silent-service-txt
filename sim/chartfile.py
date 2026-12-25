"""Områdenas fasta kort som statiska filer (planens 7.5): land, djupkurvor, vrak och fyrar.

Ett område med fast kort (`area.AreaDef.chart_seed` eller `window`) har samma land och djupkurvor i varje spel.
`web/kortfiler.py` skriver dem som `kort/<namn>.json` på Pages, och webbklienten hämtar filen innan den går in i
området och säger namnet i sitt första meddelande (`"kort"`, `server/app.py`). Är det kortet rummet har (`for_game`)
är filens delar redan numrerade 0, 1, 2 … i båda ändarna (`remote.ChartItems`, `ChartTable`), och de skickas aldrig:
bara numren går. Passar namnet inte (en äldre sida, ett sparat hav med ett äldre kort, ett område utan fil) skickas allt
över rummet som förut.

Namnet är områdets nyckel och början av innehållets SHA-256, så en fil ändras aldrig och kan cachas för gott. Filen
och namnet räknas var för sig (bygget på Pages, servern): koordinaterna är avrundade till `DECIMALS` (~0,2 m), så att
sista decimalen, som skiljer mellan datorer, inte ger ett annat namn.

Filen: `{"antal": n, "grupper": [{"typ": "Track", "falt": {…}, "xy": [[x0, y0, x1, y1], …]}, …]}`, delarna i ordning, de
med samma fält i följd i en grupp (`web/client/src/kortfil.ts` läser den).
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
import random
import re
from dataclasses import dataclass, field
from functools import cached_property, lru_cache
from itertools import groupby
from typing import TYPE_CHECKING, Any

from .area import AREAS
from .chart import Mark, Track
from .stations.navigation.bottom import contour_items, light_items, wreck_items

if TYPE_CHECKING:
    from .game import Game
    from .seabed import Seabed

DECIMALS = 4                    # nm: 0,0001 nm är 0,2 m
HASH_CHARS = 12
_NAME = re.compile(r"[a-z0-9-]{1,40}-[0-9a-f]{%d}" % HASH_CHARS)


@dataclass(frozen=True)
class FixedChart:
    """Ett områdes fasta kort: kortet det ritats ur, delarna i ordning och deras nummer."""
    name: str
    chart: Seabed
    lights: tuple
    size_nm: float
    items: tuple
    text: str                                   # filens innehåll
    ids: dict[Any, int] = field(repr=False)     # delen → numret: delas av alla båtar (`ChartItems.base`), ändras aldrig

    @cached_property
    def by_object(self) -> dict[int, tuple[Any, int]]:
        """Samma nummer efter objektet självt (`remote._ById`): båtarnas kort är samma objekt (`bottom.contour_items`)."""
        return {id(item): (item, i) for i, item in enumerate(self.items)}


def valid_name(name: Any) -> str | None:
    """Namnet ur klientens meddelande, eller None: inget eller inget som ser ut som ett."""
    return name if isinstance(name, str) and _NAME.fullmatch(name) else None


def _split(item: Mark | Track) -> tuple[str, dict, list[float]]:
    """(slaget, fälten utan läget, koordinaterna)."""
    f = {k.name: getattr(item, k.name) for k in dataclasses.fields(item)}
    if isinstance(item, Track):
        xy = [c for p in f.pop("points") for c in p]
    else:
        xy = [f.pop("x"), f.pop("y")]
    return type(item).__name__, f, [round(c, DECIMALS) + 0.0 for c in xy]       # + 0.0: aldrig -0.0


def dump(items: tuple) -> str:
    """Filens innehåll."""
    groups = [{"typ": typ, "falt": json.loads(falt), "xy": [xy for _, _, xy in g]}
              for (typ, falt), g in groupby(map(_split, items), key=lambda s: (s[0], json.dumps(s[1])))]
    return json.dumps({"antal": len(items), "grupper": groups}, ensure_ascii=False, separators=(",", ":"))


def file_name(key: str, text: str) -> str:
    return f"{key}-{hashlib.sha256(text.encode()).hexdigest()[:HASH_CHARS]}"


@lru_cache(maxsize=None)
def fixed_chart(key: str) -> FixedChart | None:
    """Områdets fasta kort (`AREAS`), räknat en gång per process; None: området finns inte eller har inget."""
    area = AREAS.get(key)
    if area is None or (area.chart_seed is None and area.window is None):
        return None
    chart = area.make_seabed(random.Random(0))[1]           # fast: fröet används inte
    items = contour_items(chart, area.size_nm) + wreck_items(chart) + light_items(area.lights)
    text = dump(items)
    return FixedChart(file_name(key, text), chart, tuple(area.lights), area.size_nm, items, text,
                      {item: i for i, item in enumerate(items)})


def for_game(name: str | None, game: Game) -> FixedChart | None:
    """Kortet klienten har (`name`), om det är det båten i `game` har; annars None (allt skickas)."""
    if valid_name(name) is None:
        return None
    f = fixed_chart(name.rpartition("-")[0])
    k = game.knowledge
    if f is None or f.name != name or k.bathymetry != f.chart or tuple(k.lights) != f.lights \
            or game.world.size_nm != f.size_nm:
        return None
    return f
