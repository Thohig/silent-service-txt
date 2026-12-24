"""Punkt 4: staben säger inget om en förlorad båt på fyra timmar (KM1), men ramen till de andra kaptenerna (`s.seats`, platsraden) säger det samma sekund.

    cd <main>; K114_KOD=$PWD python <granskning>/skript/kunskap_tyst.py [hav] [frö]
"""
import json
import sys

import gemensamt as G

key, seed = (sys.argv + ["karibien", "1"][len(sys.argv) - 1:])[1:3]
h = G.Hav(key, int(seed), "krig")
h.enter(1, "a" * 32, captain="K1")
h.enter(2, "b" * 32, captain="K2")
for _ in range(60):
    h.frame(1)


def seats():
    out = None
    for c, k, t in h.out:
        if c == 1 and k == "o":
            m = json.loads(t)
            if "push" in m and "seats" in m["push"]["s"]:
                out = [s for s in m["push"]["s"]["seats"][:2]]
    h.out.clear()
    return out


w, b2 = h.game(1).world, h.game(2).boat
print("före:", h.game(1).clock_str(), seats())
b2.sys.hull = 0.0
w.end("lost", boat=b2.id, cause="test") if h.game(2).over is False else None
for i in range(3):
    h.frame(1)
    print("efter", i + 1, "s:", h.game(1).clock_str(), seats())
print("båt 2 slut:", h.game(2).over if h.game(2) else "ute")
h.area.leave(2, grace=False)                # kaptenen har läst slutrapporten och går
for _ in range(3):
    h.frame(1)
print("kaptenen har gått:", h.game(1).clock_str(), seats())
th = h.game(1).scenario.theatre
print("staben om den tysta båten:", [b for b in th._unheard(w)], "sagt:", th.silent)
print("/k114/omraden, namnen ur havet:", h.area.summary().get("batar") if hasattr(h.area, "summary") else None)
