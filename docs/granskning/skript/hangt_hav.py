"""Ett havs process hänger (stoppad med SIGSTOP, som en oändlig slinga): vad händer med de andra haven och med dem som vill in?

    … hangt_hav.py [sekunder=100] [tillbaka]
"""
import asyncio
import os
import signal
import sys
import time

import gemensamt as G


async def main(sek):
    s = G.Lokal(seed=6, lyft=True, env={"K114_MEDBATAR": "0"})
    pid = None
    try:
        a, b = G.Klient(s, "198.51.100.1"), G.Klient(s, "198.51.100.2")
        await a.enter("nord3")
        await b.enter("norska")
        for p in os.listdir("/proc"):
            if p.isdigit():
                try:
                    cmd = open(f"/proc/{p}/cmdline").read()
                except OSError:
                    continue
                if "server.omrade" in cmd and "nord3" in cmd and str(s.data) in cmd:
                    pid = int(p)
        os.kill(pid, signal.SIGSTOP)
        print("nord3 står, norska går", flush=True)
        b.gap = 0.0
        t0 = time.monotonic()

        async def ny(i, hav, vänta):
            await asyncio.sleep(vänta)
            t = time.monotonic()
            c = G.Klient(s, f"198.51.100.{i}")
            await c.enter(hav, timeout=sek - vänta - 5)
            print(f"ny kapten till {hav} efter {t - t0:.0f} s: {'inne' if c.hello else c.error or 'inget svar'} efter {time.monotonic() - t:.0f} s", flush=True)
        async def tillbaka():
            """Kaptenen i det friska havet laddar om sidan."""
            await b.close()
            await asyncio.sleep(1)
            t, igen = time.monotonic(), G.Klient(s, "198.51.100.2", b.player)
            await igen.enter("norska", timeout=sek - 6)
            print(f"norskas egen kapten tillbaka: {'inne' if igen.hello else igen.error or 'inget svar'} efter {time.monotonic() - t:.0f} s", flush=True)
        if "tillbaka" in sys.argv:
            await tillbaka()
            return
        await asyncio.gather(ny(3, "norska", 1), ny(4, "clyde", 2), ny(5, "nord3", 3))
        print(f"norska under tiden: längsta lucka {b.gap:.1f} s, tid {b.now}; {s.http('omraden')['kaptener']} kaptener enligt menyn")
        print(s.loggen()[-800:])
    finally:
        if pid:
            os.kill(pid, signal.SIGCONT)
        s.stop()
asyncio.run(main(float(sys.argv[1]) if len(sys.argv) > 1 else 100))
