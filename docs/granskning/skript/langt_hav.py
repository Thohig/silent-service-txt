"""Ett hav som aldrig stängs, hela epoken: växer minnet, sparfilen, tiden per steg och tiden att spara?

    … langt_hav.py [hav=karibien] [dygn=7.5] [båtar=2] [medbåtar=1] [frö=1]
Kaptenerna svarar ja på förslagen och går in igen när deras båt slutat. En rad i timmen (`rad=3600`) i havet.
"""
import random
import sys
import time

import gemensamt as G

ARG = dict(a.split("=", 1) for a in sys.argv[1:])
key, dygn, nb = ARG.get("hav", "karibien"), float(ARG.get("dygn", 7.5)), int(ARG.get("båtar", 2))
h = G.Hav(key, int(ARG.get("frö", 1)), "fred", staff=int(ARG.get("medbåtar", 1)))
rng = random.Random(1)


def rss():
    return next(int(r.split()[1]) // 1024 for r in open("/proc/self/status") if r.startswith("VmRSS"))


nycklar = {}
for c in range(1, nb + 1):
    h.enter(c, captain=f"K{c}")
import sim.net as N  # noqa: E402
N.IDLE_LEAVE_S = 10 ** 12
import server.omrade as O  # noqa: E402
O.IDLE_LEAVE_S = 10 ** 12
t_wall, nästa, senast_n, bytes_, nya = time.process_time(), 0, 0, 0, 0
print(f"{key}: dygn | ms per spelsekund | rss MB | fil kB | spara s | bytes per spelsekund och kapten | nya båtar | största delarna", flush=True)
n = 0
from sim.epok import AGREEMENT_W, CRISIS_W  # noqa: E402
sagt = {"kris": CRISIS_W, "avtal": AGREEMENT_W}
rev = 1
steg_nr = 0
while n < dygn * 86400:
    got = h.frame(1.0)
    h.out.clear()
    bytes_ += sum(len(x[2]) for x in got)
    steg_nr += 1
    n = h.area.room.games[0].world.time             # spelets sekunder: ett steg är tio när kaptenerna satt `tid 10`
    w = h.area._world_t()
    for lage, at in list(sagt.items()):
        if w >= at:
            rev += 1
            m = {**h.area.world, "rev": rev, "w": w, "lage": lage, "steg": [*h.area.world["steg"], {"lage": lage, "w": at, "batar": [], "skott": 0, "sankt": 0}]}
            h.area.world_state(m)
            del sagt[lage]
    if steg_nr % 10 == 0:
        for c in range(1, nb + 1):
            g = h.game(c)
            if g is None or g.over:
                h.area.leave(c, False)
                h.enter(c, f"{rng.getrandbits(128):032x}", captain=f"K{c}")
                nya += 1
            elif g.active_suggestion():
                h.order(c, "ja")
            elif g.time_scale == 1:
                h.order(c, "tid 10")
        h.out.clear()
    if n >= nästa:
        cpu = time.process_time()
        h.area.save()
        spar = time.process_time() - cpu
        steg = max(1, n - senast_n)
        world = h.area.room.games[0].world
        delar = {k: len(v) for k, v in vars(world).items() if hasattr(v, "__len__") and len(v) > 150}
        print(f"{w / 86400:5.2f} | {(cpu - t_wall) / steg * 1000:5.2f} | {rss()} | {h.path.stat().st_size // 1024} | {spar:.2f} | {bytes_ / steg / nb:.0f} | {nya} | {delar} journal {len(h.area.room.journal)}", flush=True)
        senast_n, bytes_, t_wall = n, 0, time.process_time()
        nästa += int(ARG.get("rad", 3600))
