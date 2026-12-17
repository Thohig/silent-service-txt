"""Havet: världen och båtarnas spel. `Sea` äger `World` och ett `Game` per båt (`World.boats`).

Ett tick: världen ett steg (som förut), sanningsloggen, sedan varje båts stationer, rapportkö och
förslag i båtarnas ordning (`Game._after_world`). Med en båt är `Sea` bara ett skal: `Game(scenario)`
skapar det själv och spelet är detsamma som förut (fingeravtrycket).

Med flera båtar går tiden i lås: ett `Game.tick()` är båtens begäran om nästa sekund, och världen går
ett steg först när alla båtar bett om det. Rummets takt blir då den lägsta någon önskat (tidskomprimeringen
är varje båts egen önskan), och ett larm som sänker en båts takt till 1× håller alla där. Uppvärmning
(`Scenario.warmup`) finns bara med en båt.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .game import Game
    from .reports import Report
    from .truthlog import TruthLog
    from .world import World


class Sea:
    SAVE_SKIP = ("truth_log",)

    def _after_load(self) -> None:
        self.truth_log = None

    def to_state(self) -> dict:
        """Havet med världen och alla båtarnas spel, som JSON-vänlig dict (`sim/state.py`)."""
        from .state import save
        return save(self)

    @staticmethod
    def from_state(state: dict, truth_log: TruthLog | None = None) -> Sea:
        """Havet ur `to_state`: världen och spelen går vidare som om de aldrig sparats."""
        from .state import StateError, load
        sea = load(state)
        if not isinstance(sea, Sea):
            raise StateError("sparfilen är inte ett hav")
        sea.truth_log = truth_log
        for g in sea.games:
            g.truth_log = truth_log
        return sea

    def __init__(self, world: World, truth_log: TruthLog | None = None) -> None:
        self.world = world
        self.truth_log = truth_log
        self.games: list[Game] = []
        self._wanted: dict[int, int] = {}            # båtens nummer → begärda sekunder
        self._delivered: dict[int, list[Report]] = {}

    def join(self, game: Game) -> int:
        """Ett spel för nästa båt i `World.boats`; dess nummer (index i båtarna)."""
        n = len(self.games)
        if n >= len(self.world.boats):
            raise ValueError("ingen båt kvar i världen")
        self.games.append(game)
        self._wanted[n] = 0
        self._delivered[n] = []
        return n

    def request(self, n: int) -> list[Report]:
        """Båt n vill ha nästa sekund. Världen går när alla bett om det; svaret är rapporterna båten
        fått sedan förra begäran (tomt om världen väntar på någon annan)."""
        self._wanted[n] += 1
        while self._ready():
            self.step()
        out, self._delivered[n] = self._delivered[n], []
        return out

    def _ready(self) -> bool:
        """Alla båtar har ett spel och har bett om nästa sekund (en båt som slutat väntar ingen på)."""
        return len(self.games) == len(self.world.boats) and \
            all(w > 0 or self.games[k].over for k, w in self._wanted.items()) and \
            not all(g.over for g in self.games)

    def step(self) -> None:
        """En sekund för världen och alla båtar."""
        for k in self._wanted:
            self._wanted[k] = max(0, self._wanted[k] - 1)
        if all(g.over for g in self.games):
            return
        self.world.tick(1)
        if self.truth_log:
            self.truth_log.tick(self.world)
        for n, g in enumerate(self.games):
            if not g.over:
                self._delivered[n] += g._after_world()


def open_room(key: str, seed: int, truth_log: TruthLog | None = None) -> list[Game]:
    """Ett rum för flera spelare (`sim.scenario.ROOMS`): havet och ett `Game` per båt, i båtarnas ordning."""
    import random

    from .game import Game
    from .scenario import build_room
    scenarios = build_room(key, random.Random(seed))
    sea = Sea(scenarios[0].world, truth_log)
    return [Game(sc, seed=seed, truth_log=truth_log, sea=sea) for sc in scenarios]
