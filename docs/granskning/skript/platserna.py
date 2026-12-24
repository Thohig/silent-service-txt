"""Inträdet mot fulla hav, mot staben och mot sig självt, över en riktig lokal server (utan gränser per adress).

    … platserna.py
Åtta kaptener fyller Clyde (medbåtarna är där sedan förut), den nionde får nej, staben sänder honom vidare, tolv är inne, den
trettonde får nej; samma nyckel i två flikar och två hav samtidigt; en överfart till det fulla havet.
"""
import asyncio

import gemensamt as G


async def main():
    s = G.Lokal(seed=4, lyft=True, env={"K114_MEDBATAR": "3"})
    try:
        k = [G.Klient(s, f"198.51.100.{i}") for i in range(1, 16)]
        await k[0].enter("clyde")
        await asyncio.gather(*(x.enter("clyde") for x in k[1:9]))
        print("i Clyde:", sum(bool(x.hello) for x in k[:9]), "| nej:", [x.error for x in k[:9] if x.error])
        nej = next(x for x in k[:9] if x.error)
        await nej.close()
        await nej.enter("staben", ny=True)
        print("staben:", (nej.hello or {}).get("area"), (nej.hello or {}).get("bytt"), nej.error)
        await asyncio.gather(*(x.enter("staben", ny=True) for x in k[9:12]))
        print("fler:", [(x.hello or {}).get("area") or x.error for x in k[9:12]])
        await k[12].enter("staben", ny=True)
        print("den trettonde:", (k[12].hello or {}).get("area"), k[12].error)
        v = s.http("omraden")
        print("menyn:", v["kaptener"], "av", v["max"], [(o["nyckel"], o.get("ledig"), o.get("kaptener"), o.get("medbatar")) for o in v["omraden"]])
        # två flikar med samma nyckel
        a, b = G.Klient(s, "198.51.100.1", k[0].player), G.Klient(s, "198.51.100.1", k[0].player)
        await a.enter("clyde", timeout=15)
        print("samma nyckel, samma hav:", bool(a.hello), a.error)
        await b.enter("nord3", timeout=15)
        print("samma nyckel, ett annat hav:", bool(b.hello), b.error)
        # två hav samtidigt med en ny nyckel (två flikar som trycker på en gång)
        for x in k[9:12]:
            await x.close()
        await asyncio.sleep(1)
        c, d = G.Klient(s, "198.51.100.30"), G.Klient(s, "198.51.100.30")
        d.player = c.player
        await asyncio.gather(c.enter("nord3", timeout=20), d.enter("norska", timeout=20))
        print("två hav på en gång:", bool(c.hello), c.error, "|", bool(d.hello), d.error)
        namn = [x.hello["name"] for x in (*k, c, d) if x.hello and "name" in x.hello]
        print("dubbla namn:", len(namn) - len(set(namn)), sorted(namn))
        print(s.loggen()[-1200:])
    finally:
        s.stop()

asyncio.run(main())
