"""Språngskiktet över dygnet (UT4, sanning): solen värmer ytan, och skiktet stiger på eftermiddagen och sjunker på natten.

Bara i världens hav (`World.epoch`); scenarierna har sitt fasta skikt (`environment.Thermocline`). Djupet följer havets
lokala klocka och ingen slump: `SWING_M` meter upp och ned kring `MEAN_M`, olika mycket i varje hav (mest i Karibiens sol,
minst i Clyde, där tidvattnet rör om). Under packisen finns inget skikt. Havet minns bara skiktet som det är: svängningen läses
ur tabellen med områdets nyckel, så att ett hav som pågått sedan före utläggningen också får den.

Besättningen läser inte det här: sonar mäter skiktet när båten går genom det eller det går förbi båten
(`stations/layer.py`, `LayerMixin`).
"""
from __future__ import annotations

import math
from dataclasses import replace
from typing import TYPE_CHECKING

from .environment import Thermocline

if TYPE_CHECKING:
    from .world import World

MEAN_M = 60.0                       # som scenariernas fasta skikt
HIGHEST_CLOCK = 16 * 3600           # grundast på eftermiddagen, djupast tolv timmar senare
SWING_M = {"karibien": 10.0, "norska": 6.0, "bjorno": 5.0, "giuk": 6.0, "clyde": 4.0}


def depth_at(key: str, clock: int) -> float:
    """Skiktets djup (hela meter) i havet `key` när klockan där är `clock` (s efter midnatt)."""
    return float(round(MEAN_M - SWING_M.get(key, 0.0) * math.cos(2 * math.pi * (clock - HIGHEST_CLOCK) / 86400)))


def step(world: World, key: str) -> None:
    """Skådeplatsens steg: skiktet dit klockan säger."""
    env = world.env
    if world.epoch is None or key not in SWING_M or not isinstance(env.profile, Thermocline):
        return
    d = depth_at(key, env.clock(world.time))
    if d != env.profile.layer_depth:
        env.profile = replace(env.profile, layer_depth=d)
