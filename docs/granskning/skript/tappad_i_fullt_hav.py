"""Åtta kaptener är inne i ett hav. En tappar nätet utan att förbindelsen stängs (telefonen byter nät) och ansluter igen med samma
nyckel innan servern märkt det (ping var 20:e s, 20 s väntan): vad svarar servern? Samma sak i ett hav med sju som jämförelse.

    … tappad_i_fullt_hav.py
"""
import asyncio
import time

import gemensamt as G


async def main(n):
    s = G.Lokal(seed=5, lyft=True, env={"K114_MEDBATAR": "0"})
    try:
        k = [G.Klient(s, f"198.51.100.{i}") for i in range(1, n + 1)]
        await k[0].enter("nord3")
        await asyncio.gather(*(x.enter("nord3") for x in k[1:]))
        k[2].task.cancel()
        k[2].ws.transport.pause_reading()          # inget kommer fram, och servern vet inget
        t0, ut = time.monotonic(), []
        while time.monotonic() - t0 < 50:
            igen = G.Klient(s, "198.51.100.3", k[2].player)
            await igen.enter("nord3", timeout=10, igen=True)
            ut.append((round(time.monotonic() - t0), "inne" if igen.hello else igen.error["error"]))
            if igen.hello:
                break
            await igen.close()
            await asyncio.sleep(8)
        print(f"{n} kaptener inne:", ut, flush=True)
    finally:
        s.stop()


async def bada():
    await asyncio.gather(main(8), main(7))
asyncio.run(bada())
