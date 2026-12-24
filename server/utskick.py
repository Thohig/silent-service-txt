"""Sändkön till en klient: allt lobbyn skickar på en anslutning går genom den, i ordning, och ingen väntar på någon annans.

Förut väntade den som läste ett områdes ramar på varje klient, upp till 2 s: en telefon på dåligt nät, eller fyra som inget
läste, stannade havet för alla (2–11 s åt gången). Nu läggs sändningen i kön (`put`) och kön skickar i sin egen takt.

Kön har två tak, och den som når något av dem får sin anslutning bruten (`Full`), bara den; klienten går in igen av sig själv
och får läget som det är då:
- `QUEUE_BYTES`: det som väntar, utom sändningen som är på väg ut. Clydes första sjökort (4,6 MB) ryms bredvid annat.
- `STALL_S`: så länge får en sändning ha väntat. En långsam telefon hinner ikapp; den som ligger längre efter än så ser ändå
  ett gammalt hav, och hans order är för gamla (`forbindelse.LATE_S`).
"""
from __future__ import annotations

import asyncio
import time
from collections import deque
from collections.abc import Awaitable, Callable

QUEUE_BYTES = 8 << 20
STALL_S = 20.0


class Full(Exception):
    """Klienten tar inte emot: anslutningen bryts."""


class Outbox:
    """send(text, numrerad): skickar en sändning (`Server._out`). failed(felet): kön är slut och anslutningen ska brytas."""

    def __init__(self, send: Callable[[str, bool], Awaitable[None]], failed: Callable[[BaseException], None],
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.send, self.failed, self.clock = send, failed, clock
        self._queue: deque[tuple[str, bool, float, asyncio.Future | None]] = deque()    # den första är på väg ut
        self._bytes = 0                             # det som väntar bakom den
        self._task: asyncio.Task | None = None
        self.error: BaseException | None = None     # kön är slut: inget mer går ut

    @property
    def idle(self) -> bool:
        return not self._queue

    def put(self, text: str, numbered: bool = False, done: asyncio.Future | None = None) -> None:
        """Lägg en sändning sist. `Full` när klienten inte tar emot; då är kön slut och tömd."""
        if self.error is not None:
            raise self.error
        now = self.clock()
        if self._queue:
            size = len(text)                        # tecken: nära nog, texten är nästan bara ASCII
            if self._bytes + size > QUEUE_BYTES or now - self._queue[0][2] > STALL_S:
                self._end(Full())
                self.failed(self.error)
                raise self.error
            self._bytes += size
        self._queue.append((text, numbered, now, done))
        if self._task is None:
            self._task = asyncio.ensure_future(self._run())

    async def say(self, text: str, numbered: bool = False) -> None:
        """Lägg en sändning sist och vänta tills den gått ut (`asyncio.TimeoutError` efter `STALL_S`)."""
        done = asyncio.get_running_loop().create_future()
        self.put(text, numbered, done)
        await asyncio.wait_for(done, STALL_S)

    async def _run(self) -> None:
        try:
            while self._queue:
                text, numbered, _, done = self._queue[0]
                await self.send(text, numbered)
                if self.error is not None:
                    return
                self._queue.popleft()
                if self._queue:
                    self._bytes -= len(self._queue[0][0])
                if done is not None and not done.done():
                    done.set_result(None)
        except Exception as e:                      # förbindelsen är stängd
            if self.error is None:
                self._end(e)
                self.failed(e)
        finally:
            self._task = None

    def _end(self, error: BaseException) -> None:
        self.error = error
        for *_, done in self._queue:
            if done is not None and not done.done():
                done.set_exception(error)
        self._queue.clear()
        self._bytes = 0

    def close(self) -> None:
        """Anslutningen är borta."""
        if self.error is None:
            self._end(Full())
        if self._task is not None:
            self._task.cancel()
