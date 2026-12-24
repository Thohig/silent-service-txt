"""Pejlplatsen (RA5): långa eller täta sändningar från samma plats, och vad det betyder.

Pejlnätet får ett fix på en sändning (`enemy.df_probability`). Ett enda kort fix är en plats någon har lämnat. Sänder båten igen
från samma plats, eller länge, vet fienden att någon håller till där: nätet lägger ihop fixen till ett skarpare, och jagarna söker
tätare kring platsen och längre (`campaign.WorldTheatre._search`). Bara i världens hav (`World.epoch`), inte i passen: där finns bara bevakningen.

Samma regel läses från två håll som aldrig möts: fienden ur sina fix (`WorldTheatre.fixes`), och radiomannen ur det han själv
sänt och bestickets läge (`stations/radio/spot.py`). Rena funktioner, utan världen.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from .geo import distance

SPOT_NM = 5.0               # två lägen så nära varandra är samma plats
SPOT_S = 2 * 3600           # … om sändningarna ligger så nära i tiden
LONG_S = 60                 # så lång sändning (eller så långa ihop) från en plats räcker ensam; den korta tar 22–34 s
HEARD_S = 10                # kortare än så hinner nätet aldrig (`enemy.DF_MIN_S`)
HEAVY_N, HEAVY_S = 3, 120   # så många sändningar, eller så länge: de vet att vi håller till där
MOVE_NM = 8                 # radiomannens råd: så långt bort innan vi sänder igen (en timme i 8 knop)


@dataclass(frozen=True)
class Fix:
    """En sändning och var den kom ifrån, som den som antecknar den tror: läget och dess fel (1σ, nm), och längden (s)."""
    t: int
    x: float
    y: float
    sigma: float
    seconds: float


def weight(fixes: Sequence[Fix]) -> int:
    """Hur tydlig platsen är: 0 en kort sändning (som förut), 1 två sändningar eller en lång, 2 fler eller längre än så."""
    seconds = sum(f.seconds for f in fixes)
    if len(fixes) >= HEAVY_N or seconds >= HEAVY_S:
        return 2
    return 1 if len(fixes) >= 2 or seconds >= LONG_S else 0


def same_place(fixes: Sequence[Fix], x: float, y: float, now: int) -> list[Fix]:
    """Sändningarna från platsen (x, y) som ännu räknas."""
    return [f for f in fixes if now - f.t <= SPOT_S and distance(f.x, f.y, x, y) <= SPOT_NM]


def center(fixes: Sequence[Fix]) -> tuple[float, float, float]:
    """Fixen ihop: platsen och dess fel (vägt efter felen, som oberoende pejlingar)."""
    w = [1.0 / f.sigma ** 2 for f in fixes]
    total = sum(w)
    return (sum(a * f.x for a, f in zip(w, fixes)) / total, sum(a * f.y for a, f in zip(w, fixes)) / total,
            1.0 / math.sqrt(total))
