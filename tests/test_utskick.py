"""Sändkön per anslutning (`server/utskick.py`, granskningens S1): en klient som inte tar emot stannar ingen annan."""
import asyncio

import pytest

from server import utskick
from server.utskick import Full, Outbox


class Klient:
    def __init__(self):
        self.got, self.open, self.cut = [], asyncio.Event(), []
        self.open.set()

    async def send(self, text, numbered):
        await self.open.wait()
        self.got.append((text, numbered))


async def _calm():
    for _ in range(20):
        await asyncio.sleep(0)


def test_everything_goes_out_in_order_also_what_someone_waits_for():
    async def run():
        k = Klient()
        box = Outbox(k.send, k.cut.append)
        k.open.clear()
        box.put("a", True)
        box.put("b", True)
        waits = asyncio.ensure_future(box.say("fel"))
        await _calm()
        box.put("c", True)
        assert k.got == [] and not waits.done()
        k.open.set()
        await waits
        await _calm()
        assert [t for t, _ in k.got] == ["a", "b", "fel", "c"] and box.idle and box._bytes == 0 and not k.cut
        box.put("d")                                # kön startar igen
        await _calm()
        assert k.got[-1] == ("d", False)
    asyncio.run(run())


def test_a_full_queue_cuts_only_that_connection(monkeypatch):
    monkeypatch.setattr(utskick, "QUEUE_BYTES", 100)

    async def run():
        mute, fine = Klient(), Klient()
        a, b = Outbox(mute.send, mute.cut.append), Outbox(fine.send, fine.cut.append)
        mute.open.clear()
        a.put("x" * 5000)                           # en ensam stor sändning ryms alltid (sjökortet)
        a.put("y" * 60)
        waits = asyncio.ensure_future(a.say("z" * 40))
        await _calm()
        assert not mute.cut
        with pytest.raises(Full):
            a.put("!")
        assert len(mute.cut) == 1 and a.idle
        with pytest.raises(Full):
            await waits
        with pytest.raises(Full):
            a.put("mer")
        assert len(mute.cut) == 1
        for i in range(50):
            b.put(str(i))
            await _calm()
        assert len(fine.got) == 50 and not fine.cut
    asyncio.run(run())


def test_a_slow_phone_keeps_its_connection_and_a_stalled_one_does_not():
    async def run():
        t = [0.0]
        k = Klient()
        box = Outbox(k.send, k.cut.append, clock=lambda: t[0])
        for i in range(30):                         # 5 s per sändning: långsam, men tar emot
            k.open.clear()
            box.put(f"{i}")
            t[0] += 5.0
            k.open.set()
            await _calm()
        assert len(k.got) == 30 and not k.cut
        k.open.clear()
        box.put("fast")
        t[0] += utskick.STALL_S - 1
        box.put("väntar")
        t[0] += 2
        with pytest.raises(Full):
            box.put("för sent")
        assert len(k.cut) == 1
    asyncio.run(run())


def test_a_closed_connection_ends_the_queue():
    async def run():
        k = Klient()

        async def gone(text, numbered):
            raise ConnectionResetError("borta")
        box = Outbox(gone, k.cut.append)
        with pytest.raises(ConnectionResetError):
            await box.say("a")
        with pytest.raises(ConnectionResetError):
            box.put("b")
        assert len(k.cut) == 1
        k2 = Klient()
        box = Outbox(k2.send, k2.cut.append)
        k2.open.clear()
        box.put("a")
        await _calm()
        box.close()                                 # klienten gick medan något väntade
        k2.open.set()
        await _calm()
        assert k2.got == [] and not k2.cut
    asyncio.run(run())
