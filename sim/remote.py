"""Spelet på andra sidan en tråd: `GameHost` håller ett `Game` och svarar på frågor i JSON, och
`RemoteGame` är samma `GameView` (`sim/protocol.py`) för gränssnittet, byggt bara ur svaren.

Ett meddelande är en fråga {"op": ..., "a": [...]} och ett svar {"r": resultat, "ev": [händelser],
"s": läget}. Läget (slut, tidsskala, tid, uppvärmning och vyernas version) följer med varje svar,
och händelserna som gränssnittet lyssnar på (`UI_EVENTS`) samlas mellan svaren och publiceras på
`RemoteGame.bus` när svaret kommer fram. Vyerna hålls i `RemoteGame` tills versionen ändras, som i
`Game._view`. Transporten är en funktion text → text: i samma process `GameHost.handle`
(`RemoteGame.local`); över nätet en websocket (inte byggd än, `docs/FLERSPEL.md`).
"""
from __future__ import annotations

import json
from typing import Any, Callable, Iterator

from . import events as ev_mod
from . import wire
from .events import EventBus
from .protocol import UI_EVENTS

Transport = Callable[[str], str]

# frågor som byggs en gång per läge (vyernas version) och därför kan hållas i klienten
CACHED = frozenset({"status", "chart", "profile", "sonar", "systems", "overview", "pictures", "heard", "clock"})


class GameHost:
    """Serversidan: ett `Game` och de frågor som får ställas till det."""

    def __init__(self, game) -> None:
        self.game = game
        self._events: list = []
        self._warmup: Iterator[int] | None = None
        for name in UI_EVENTS:
            game.bus.subscribe(getattr(ev_mod, name), self._collect)

    def _collect(self, event) -> None:
        self._events.append(event)

    # ------------------------------------------------------------------ frågorna
    def op_hello(self) -> dict:
        return {"secret_order": self.game.secret_order}

    def op_command(self, text: str, by: str = "captain") -> None:
        self.game.command(text, by=by)

    def op_tick(self) -> list:
        return self.game.tick()

    def op_warm_up(self) -> None:
        self.game.warm_up()

    def op_warm_up_start(self, every: int = 60) -> None:
        self._warmup = self.game.warm_up_steps(every)

    def op_warm_up_next(self) -> int | None:
        """Nästa bit av uppvärmningen; None när den är slut."""
        if self._warmup is None:
            return None
        try:
            return next(self._warmup)
        except StopIteration:
            self._warmup = None
            return None

    def op_clock(self, sim_t: int | None = None) -> str:
        return self.game.clock_str(sim_t)

    def op_status(self):
        return self.game.status()

    def op_chart(self):
        return self.game.chart()

    def op_profile(self):
        return self.game.profile()

    def op_sonar(self):
        return self.game.sonar()

    def op_systems(self):
        return self.game.systems()

    def op_overview(self):
        return self.game.overview()

    def op_pictures(self) -> tuple:
        g = self.game
        return (g.bridge_picture, g.periscope_picture, g.periscope_blocked)

    def op_heard(self) -> tuple:
        return self.game.heard_contacts()

    # ------------------------------------------------------------------ tråden
    def state(self) -> dict:
        g = self.game
        return {"over": g.over, "time_scale": g.time_scale, "now": g.now,
                "warmup_pending": g.warmup_pending, "v": [g._version, g.bus.published]}

    def handle(self, request: str) -> str:
        msg = json.loads(request)
        fn = getattr(self, "op_" + str(msg.get("op")), None)
        if fn is None:
            raise ValueError(f"okänd fråga: {msg.get('op')!r}")
        result = fn(*wire.decode(msg.get("a", [])))
        out, self._events = self._events, []
        return wire.dumps({"r": result, "ev": out, "s": self.state()})


class RemoteGame:
    """Gränssnittets spel när spelet finns någon annanstans: samma namn som `Game` (`GameView`)."""

    def __init__(self, transport: Transport) -> None:
        self._send = transport
        self.bus = EventBus()
        self._state: dict[str, Any] = {}
        self._cache: dict[tuple, tuple[Any, Any]] = {}
        self.secret_order: str = self._call("hello")["secret_order"]

    @classmethod
    def local(cls, game) -> "RemoteGame":
        """Samma process, men allt går genom JSON (testerna, och vägen till en server)."""
        return cls(GameHost(game).handle)

    # ------------------------------------------------------------------ tråden
    def _call(self, op: str, *args) -> Any:
        reply = wire.loads(self._send(json.dumps({"op": op, "a": wire.encode(list(args))})))
        self._state = reply["s"]
        for e in reply["ev"]:
            self.bus.publish(e)
        return reply["r"]

    def _cached(self, op: str, *args) -> Any:
        key = (op, *args)
        hit = self._cache.get(key)
        if hit is not None and hit[0] == self._state.get("v"):
            return hit[1]
        value = self._call(op, *args)
        self._cache[key] = (self._state.get("v"), value)
        return value

    # ------------------------------------------------------------------ läget
    @property
    def over(self) -> bool:
        return self._state["over"]

    @property
    def time_scale(self) -> int:
        return self._state["time_scale"]

    @property
    def now(self) -> int:
        return self._state["now"]

    @property
    def warmup_pending(self) -> bool:
        return self._state["warmup_pending"]

    # ------------------------------------------------------------------ order och tid
    def command(self, text: str, by: str = "captain") -> None:
        self._call("command", text, by)

    def tick(self) -> list:
        return self._call("tick")

    def warm_up(self) -> None:
        self._call("warm_up")

    def warm_up_steps(self, every: int = 60) -> Iterator[int]:
        self._call("warm_up_start", every)
        while (t := self._call("warm_up_next")) is not None:
            yield t

    # ------------------------------------------------------------------ vyerna
    def clock_str(self, sim_t: int | None = None) -> str:
        return self._cached("clock", sim_t)

    def status(self):
        return self._cached("status")

    def chart(self):
        return self._cached("chart")

    def profile(self):
        return self._cached("profile")

    def sonar(self):
        return self._cached("sonar")

    def systems(self):
        return self._cached("systems")

    def overview(self):
        return self._cached("overview")

    @property
    def bridge_picture(self):
        return self._cached("pictures")[0]

    @property
    def periscope_picture(self):
        return self._cached("pictures")[1]

    @property
    def periscope_blocked(self):
        return self._cached("pictures")[2]

    def heard_contacts(self) -> tuple:
        return self._cached("heard")


def local_remote_game(scenario, **kw) -> RemoteGame:
    """Som `Game(scenario, **kw)`, men gränssnittet når det bara genom JSON (`SubApp(game_factory=...)`)."""
    from .game import Game
    return RemoteGame.local(Game(scenario, **kw))
