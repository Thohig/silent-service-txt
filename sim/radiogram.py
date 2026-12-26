"""Ett radiogram från huvudstaben: texten, flaggorna och en position den meddelar.

Scenarierna lägger dem i `Scenario.radio_messages` (ett per sambandstillfälle); krigsskådeplatsen
(`theatre.py`) skriver dem under spelet. Radion levererar dem (`stations/radio/reception.py`).

Flaggorna radion förstår: `nuclear`/`war` (kärnvapenordern), `report_requested` (staben väntar en
rapport), `tasks` (ordern byts: det besättningen ska göra nu, `Knowledge.order_tasks`). Alla flaggor
skrivs också i `World.mission` (sanningens mål läser dem, t.ex. `recalled`).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .lagesomrade import SituationArea
from .world_map import FleetWord


@dataclass
class RadioMessage:
    text: str
    flags: dict = field(default_factory=dict)
    # (namn, x, y, sigma nm, simtid) – en position huvudstaben meddelar
    waypoint: tuple[str, float, float, float, int] | None = None
    # (kurs, fart i knop) för en position som rör sig (en konvoj), annars None
    motion: tuple[float, float] | None = None
    # en position till, som `waypoint` och `motion`: den andra av två jagare (9.3)
    also: tuple[tuple[str, float, float, float, int], tuple[float, float] | None] | None = None
    # en annan spelares båt i området (7.0): (namn, i området); radion lägger den i kunskapen
    # (`events.FriendlyBoatReported`, `Knowledge.friendly_boats`)
    friend: tuple[str, bool] | None = None
    # medbåtarna i området (M10.2), flera i ett telegram: (namn, i området, läget som i `waypoint` eller None)
    staff: tuple[tuple[str, bool, tuple[float, float, float, int] | None], ...] = ()
    # stabens fråga om ett gemensamt uppdrag (KM2): (numret, båten, slaget, senast), och för ett par (BK2) om tystnad skiljer dem åt
    ask: tuple[int, str, str, int] | tuple[int, str, str, int, bool] | None = None
    ask_over: bool = False              # frågan om det gemensamma uppdraget gäller inte längre: radion väntar inte på kaptenens svar
    confirm: tuple[str, str, int] | None = None     # stabens följdfråga (RA2): (beteckningen eller "", målet, senast)
    confirm_over: bool = False          # följdfrågan är avgjord hos staben: radion väntar inte på något mer svar
    # ordern gäller ett mål någon redan rapporterat (RA1): en kontakt från före ordern räknas, och rapporten väntas tidigast så här långt efter den (s)
    again: int | None = None
    signal: tuple[str, str] | None = None           # en färdig signal från en annan båt (KM3): (namnet, orden)
    world: FleetWord | None = None      # världens läge och båtarna i andra hav (V3): till världskartan
    area: SituationArea | None = None   # stabens lägesbild (RA3): området till sjökortet


def second_place(name: str) -> str:
    """Namnet på den andra positionen i samma uppgift (`RadioMessage.also`)."""
    return f"{name}, andra"
