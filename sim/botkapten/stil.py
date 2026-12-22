"""Botkaptenens stil: några lugna olikheter ur fröet, så att medbåtarna inte gör samma sak samtidigt. Ingen
personlighet: samma regler gäller för alla, bara måtten skiljer."""
from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass(frozen=True)
class Stil:
    namn: str               # "försiktig" eller "rak"
    svar_s: int             # så länge han tänker på ett förslag
    larm_s: int             # ... och på ett larm
    titt_s: int             # så ofta han tittar i periskopet när båten ändå är uppe
    skott_nm: float         # så nära målet ska vara
    anfaller: float         # andelen av stabens anfallsorder där han skjuter; annars skuggar han


def dra(rng: random.Random) -> Stil:
    """Stilen ur kaptenens egen ström."""
    if rng.random() < 0.5:
        return Stil("försiktig", svar_s=rng.randint(10, 18), larm_s=5, titt_s=rng.randint(420, 600),
                    skott_nm=3.0, anfaller=0.35)
    return Stil("rak", svar_s=rng.randint(5, 12), larm_s=5, titt_s=rng.randint(300, 420), skott_nm=4.0, anfaller=0.6)
