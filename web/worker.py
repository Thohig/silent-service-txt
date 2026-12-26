"""Ensamspelet i webbläsarens worker (docs/historik/PLAN_VARLDEN_D3.md M6.4, docs/historik/GRAFIK_VAG_D.md § 2, form D3).

Webbklienten (`web/client/src/worker.ts`) laddar Pyodide, numpy och `k114-sim.zip` (`sim/` och den här filen,
`web/sim_paket.py`) i en Web Worker och kör ett rum med en båt (`sim.net.Room.scenario`) som servern kör sina rum:
samma `Seat`, samma sändningar (JSON-strängar som över websocketen) och samma klocka (`sim.net.Clock`), som
workern anropar på `setTimeout`. Inget Textual, ingen `rich` och inget ur `ui/` (`tests/test_webbworker.py`).

Ordningen: `Ensam(nyckel, frö)` → `hello()` (ordern skrivs ut på fjärrskrivaren) → `warm()` i bitar tills vakten
är klar (`Game.warm_up_steps`) → `befal()` när kaptenen tar befälet (platsen tas, vaktens händelser glöms, klockan
börjar) → `frame()` var `FRAME_S` och `command(rad)` för varje order.

Stilla (`still=True`, klientens `?stilla`, bara för bildjämförelsen i `web/client/bilder/`): klockan går inte av sig
själv; `step(n)` stegar n spelsekunder när provet ber om det, så att samma frö ger samma bild.
"""
from __future__ import annotations

import random
import time

from sim.net import FRAME_S, Clock, Room

# Så länge (s) utan en titt på klockan har sidan varit fryst (telefonen släckt, fliken i bakgrunden): kaptenen har inte sett
# något, och uppdraget ska stå där han lämnade det. Workerns titt kommer annars var FRAME_S, och en tung stund under 2 s.
FROZEN_S = 5.0

__all__ = ["Ensam", "FRAME_S"]


class Ensam:
    """Ett uppdrag ur menyn med en båt, i webbläsaren."""

    def __init__(self, key: str, seed: int | None = None, still: bool = False, sprak: str = "sv") -> None:
        self.still = bool(still)
        self.seed = seed if seed is not None else random.randrange(1_000_000)
        self.room = Room.scenario(key, self.seed)
        self.seat = self.room.seats[0]
        self.seat.speak(sprak)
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
        """En titt på klockan: stega havet och ge det som ska sändas. Efter ett långt uppehåll (`FROZEN_S`) går den som
        efter en bildruta."""
        if self.clock is None or self.still:
            return []
        now = time.monotonic() if now is None else now
        if now - self.clock.last > FROZEN_S:
            self.clock.last = now - FRAME_S
        return [out for _, out in self.clock.frame(now)]

    def step(self, seconds: int) -> list[str]:
        """Stilla: `seconds` spelsekunder (i rummets takt 1, oberoende av verklig tid), och det som ska sändas."""
        first = self.befal() if self.clock is None else []
        done = tries = 0
        while done < seconds and not self.room.over and tries < 2 * seconds + 2:
            done += self.room.advance(1.0 / self.room.scale())
            tries += 1
        out = self.seat.push()
        return first + ([out] if out else [])

    def command(self, line: str) -> list[str]:
        """Ett meddelande från klienten (`{"op": "command", "a": [text]}`); "Jest …" direkt."""
        first = self.befal() if self.clock is None else []
        self.seat.handle(line)
        out = self.seat.push()
        return first + ([out] if out else [])

    @property
    def over(self) -> bool:
        return self.room.over
