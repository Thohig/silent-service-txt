"""Ett planterat fel (spelet självt ändras inte): hur långt når ett undantag, och kommer spelarna in igen?

    … planterat_fel.py klockan      # ett tillstånd i havet får dess klocka att kasta: vad händer när kaptenerna går in igen?
    … planterat_fel.py rummet       # ett privat rum (`duell-ovning`) kastar: går de andra rummen vidare?
    … planterat_fel.py livet        # `life_clock` kastar en gång: vad är kvar av lobbyns tillsyn?
"""
import asyncio
import json
import sys
import time

import gemensamt as G

HAVET = """
import sim.world as W
_tick = W.World.tick
def tick(self, *a, **k):
    if any(b.state.ordered_depth == 77 for b in self.all_boats):
        raise RuntimeError('planterat: någon har beordrat 77 m')
    return _tick(self, *a, **k)
W.World.tick = tick
"""
RUMMET = """
from server.app import Server
_step = Server.step
n = [0]
import time
t0 = time.monotonic()
def step(self, *a, **k):
    if time.monotonic() - t0 > 12 and not n[0]:
        n[0] = 1
        raise RuntimeError('planterat: ett rum kastar en gång')
    return _step(self, *a, **k)
Server.step = step
"""
LIVET = """
from server.app import Server
_life = Server.life
n = [0]
import time
t0 = time.monotonic()
def life(self):
    if time.monotonic() - t0 > 12 and not n[0]:
        n[0] = 1
        raise RuntimeError('planterat: livstecknet kastar en gång')
    return _life(self)
Server.life = life
"""


async def klockan():
    srv = G.Lokal(seed=3, omraden=HAVET, lyft=True)
    try:
        a, b = G.Klient(srv, "198.51.100.1"), G.Klient(srv, "198.51.100.2")
        await a.enter("nord3")
        await b.enter("nord3")
        print("inne:", bool(a.hello), bool(b.hello))
        await a.order("djup 77")
        await asyncio.sleep(3)
        for k in range(4):
            await a.close(), await b.close()
            await asyncio.sleep(1)
            await b.enter("nord3", timeout=25)          # den andra kaptenen, som inget gjort
            await asyncio.sleep(4)
            print(f"försök {k + 1}: inne {bool(b.hello)}, fel {b.error}, havets tid {b.now}, bruten {getattr(b, 'closed', b.ws.close_code)}")
        print("".join(r + "\n" for r in srv.loggen().splitlines() if "klockan" in r or "läses" in r or "kopia" in r))
    finally:
        srv.stop()


async def rummen(fel):
    from websockets.asyncio.client import connect
    srv = G.Lokal(seed=3, fore=fel, lyft=True)
    try:
        a = G.Klient(srv, "198.51.100.1")
        a.last = time.monotonic()
        a.ws = await connect(srv.url, max_size=None, additional_headers={"X-Forwarded-For": a.addr})
        await a.ws.send(json.dumps({"op": "create", "room": "duell-ovning"}))
        a.task = asyncio.ensure_future(a._read())
        for t in range(6):
            await asyncio.sleep(5)
            print(f"{(t + 1) * 5} s: rummets tid {a.now}, senaste sändningen för {time.monotonic() - a.last:.1f} s sedan", flush=True)
        b = G.Klient(srv, "198.51.100.2")
        await b.enter("nord3")
        b.gap = 0.0
        await asyncio.sleep(25)
        print("havet svarar:", bool(b.hello), "tid", b.now, "längsta luckan", round(b.gap, 1), "| /health:", srv.http("../health") if False else "")
        print(srv.loggen()[-600:])
    finally:
        srv.stop()

sort = sys.argv[1] if len(sys.argv) > 1 else "klockan"
asyncio.run(klockan() if sort == "klockan" else rummen(RUMMET if sort == "rummet" else LIVET))
