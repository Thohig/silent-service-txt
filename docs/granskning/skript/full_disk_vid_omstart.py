"""Filen går inte att skriva just när havet börjar om (`Area._restart`): vad gör klockan, och kommer nästa process upp?

    … full_disk_vid_omstart.py [hav=nord3]
"""
import errno
import sys
import time

import gemensamt as G

ARG = dict(a.split("=", 1) for a in sys.argv[1:])
import server.omrade as O  # noqa: E402

h = G.Hav(ARG.get("hav", "nord3"), 1)
h.enter(1)
for _ in range(5):
    h.frame()
O.RESTART_AFTER_S = 0.0
h.area.save()
h.area.room.end_world() if hasattr(h.area.room, "end_world") else None
_save = type(h.area.store).save


def full(self, *a, **k):
    raise OSError(errno.ENOSPC, "No space left on device")


def prov(vad):
    try:
        for _ in range(30):
            h.frame()
            time.sleep(0.01)
        print(vad, "klockan går, världen nummer", h.area.epoch, "anslutna", len(h.area.conns))
    except Exception as e:
        print(vad, "KLOCKAN FÖLL:", type(e).__name__, e, "| anslutna kvar:", len(h.area.conns))


prov("disken i ordning innan:") if "ok" in ARG else None
type(h.area.store).save = full
print("havet slut:", h.area._sea_over())
prov("full disk:")
try:                                                    # nästa process, disken fortfarande full
    a = O.Area(h.key, h.path, 1, now=0.0, world=h.world, staff=0)
    print("nästa process: uppe, värld", a.epoch, "slut", a._sea_over())
except Exception as e:
    print("nästa process FÖLL:", type(e).__name__, e)
type(h.area.store).save = _save
a = O.Area(h.key, h.path, 1, now=0.0, world=h.world, staff=0)
print("disken lagad: uppe, värld", a.epoch)
