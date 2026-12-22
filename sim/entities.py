"""Grundtyper för sanningslagret: fartyg, transienter och emissioner."""
from __future__ import annotations

from dataclasses import dataclass

from . import acoustics
from .ship import ShipState


ABOVE_WATER_M = 10.0         # grundare än så här bryter ett fartyg (eller tornet på en ubåt) ytan


@dataclass
class Vessel:
    id: str          # sanningens id, t.ex. "DD1" – visas aldrig för spelaren
    kind: str        # "submarine", "destroyer", "torpedo", "decoy", ...
    state: ShipState
    side: str = "enemy"     # "own", "enemy", "neutral"
    sunk: bool = False
    has_radar: bool = False
    drifts_with_ice = False      # klassattribut: står på isen och driver med den
    airborne = False             # klassattribut: flyger (ingen ström, inget ljud i vattnet)
    sonar_kind = None            # klassattribut: sonarns klassningssteg (`sonar._CLASS_STAGES`) om inte `kind`s

    @property
    def depth(self) -> float:
        return self.state.depth

    def shows_as(self) -> str | None:
        """Vad ögat och radarn har att se ovanför ytan: `kind`, något mindre (bara master, `periscope.MAST_KINDS`)
        eller ingenting (None). Den enda regeln: periskopet, bryggan och radarn frågar genom `periscope.above_water`."""
        return self.kind if self.depth < ABOVE_WATER_M else None

    @property
    def is_ship(self) -> bool:
        return self.kind not in ("torpedo", "decoy", "ice", "station", "aircraft", "sonobuoy")

    def radiated_level(self, env) -> float:
        """Utstrålat bredbandsljud (dB). Sjunkna fartyg är tysta."""
        if self.sunk:
            return -999.0
        return acoustics.source_level(self.kind, self.state.speed)

    @property
    def target_strength(self) -> float:
        return acoustics.TARGET_STRENGTH.get(self.kind, 15.0)


@dataclass(frozen=True)
class Transient:
    """Momentant ljud: ping, plask, explosion, utskjutning, undervattenstelefon …"""
    kind: str
    x: float
    y: float
    depth: float
    level: float
    source_id: str
    t: int
    practice: bool = False
    high: bool = False      # en boj fälld från hög höjd (sökandet, `buoys.py`): ett tyngre plask, som sonar hör skillnad på


@dataclass(frozen=True)
class Emission:
    """Elektromagnetisk utsändning (radar eller kortvågsradio), eller det som syns: signallampan och granaterna."""
    kind: str        # "radar", "hf", "lamp", "shell"
    x: float
    y: float
    source_id: str
    t: int
    duration: float = 0.0   # sekunder (kortvåg: sändningens längd, avgör pejlingen)
    target: str = ""        # båten som lampan eller granaten är riktad mot
    hit: bool = False       # granaten träffade
