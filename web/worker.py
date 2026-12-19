"""Ensamspelet i webbläsarens worker (docs/PLAN_VARLDEN_D3.md M6.4, docs/GRAFIK_VAG_D.md § 2, form D3).

Webbklienten (`web/client/src/worker.ts`) laddar Pyodide, numpy och `k114-sim.zip` (`sim/` och den här filen,
`web/sim_paket.py`) i en Web Worker och kör ett rum med en båt (`sim.net.Room.scenario`) som servern kör sina rum:
samma `Seat`, samma sändningar (JSON-strängar som över websocketen) och samma klocka (`sim.net.Clock`), som
workern anropar på `setTimeout`. Inget Textual, ingen `rich` och inget ur `ui/` (`tests/test_webbworker.py`).

Ordningen: `Ensam(nyckel, frö)` → `hello()` (ordern skrivs ut på fjärrskrivaren) → `warm()` i bitar tills vakten
är klar (`Game.warm_up_steps`) → `befal()` när kaptenen tar befälet (platsen tas, vaktens händelser glöms, klockan
börjar) → `frame()` var `FRAME_S` och `command(rad)` för varje order.
"""
from __future__ import annotations

import random

from sim.net import FRAME_S, Clock, Room

__all__ = ["Ensam", "FRAME_S"]


class Ensam:
    """Ett uppdrag ur menyn med en båt, i webbläsaren."""

    def __init__(self, key: str, seed: int | None = None) -> None:
        self.seed = seed if seed is not None else random.randrange(1_000_000)
        self.room = Room.scenario(key, self.seed)
        self.seat = self.room.seats[0]
        self.game = self.room.games[0]
        self.clock: Clock | None = None
        self._warm = self.game.warm_up_steps()

    def hello(self) -> str:
        return self.seat.hello()

    def warm(self) -> bool:
        """En bit av vakten före kaptenen (60 spelsekunder); sant när den är klar (också utan uppvärmning)."""
        if self._warm is None:
            return True
        try:
            next(self._warm)
            return False
        except StopIteration:
            self._warm = None
            return True

    @property
    def warmed(self) -> bool:
        return self._warm is None

    def befal(self) -> list[str]:
        """Kaptenen tar befälet: vakten görs klar om den inte är det, platsen tas (`Seat.connect` glömmer vaktens
        händelser) och klockan börjar. Den första sändningen, med alla vyer."""
        while not self.warm():
            pass
        if self.clock is None:
            self.room.take()
            self.clock = Clock(self.room.step, self._seats)
        out = self.seat.push()
        return [out] if out else []

    def _seats(self) -> list:
        return [self.seat] if self.seat.connected else []

    def frame(self, now: float | None = None) -> list[str]:
        """En titt på klockan: stega havet och ge det som ska sändas."""
        if self.clock is None:
            return []
        return [out for _, out in self.clock.frame(now)]

    def command(self, line: str) -> list[str]:
        """Ett meddelande från klienten (`{"op": "command", "a": [text]}`); "Jest …" direkt."""
        first = self.befal() if self.clock is None else []
        self.seat.handle(line)
        out = self.seat.push()
        return first + ([out] if out else [])

    @property
    def over(self) -> bool:
        return self.room.over
