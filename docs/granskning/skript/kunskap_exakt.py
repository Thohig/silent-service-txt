"""Punkt 4: två exakta sanna tal till klienten. (1) `ping`: ett eko på en ny kontakt ger plottet den sanna bäringen, utan mätfel (sjökortets linje).
(2) fotoförslaget: ordern `foto` föreslås med det sanna avståndet till ankarplatsen, fast blicken i periskopet hade fel. (3) slutrapporten har båtens id.

    cd <main>; K114_KOD=$PWD python <granskning>/skript/kunskap_exakt.py [frö]
"""
import json
import math
import sys

import gemensamt as G
import orderfuzz as F


def find(o, cls):
    if isinstance(o, dict):
        if str(o.get("__c", "")).endswith(":" + cls):
            yield o["f"]
        for v in o.values():
            yield from find(v, cls)
    elif isinstance(o, list):
        for v in o:
            yield from find(v, cls)


seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
from lage import parse_change

h = G.Hav("karibien", seed, "krig")
h.enter(1, "a" * 32, captain="K1")
for _ in range(30):
    h.frame(1)
w = h.game(1).world
F.lage(h.game(1)).apply(parse_change("+jagare FZ1 = 1.4 nm 037 från B1, fart 3, kurs 100"))
h.order(1, "djup 40")
h.frame(1)
v = next(v for v in w.contacts if v.id == "FZ1")
h.out.clear()
b = w.true_bearing(v, boat=h.game(1).boat)
print("order: ping", [r["f"]["text"] for _, _, t in h.order(1, "aktiv") for r in find(json.loads(t), "Report") if False] or "")
for _ in range(15):
    b2 = w.true_bearing(v, boat=h.game(1).boat)
    h.frame(1)
    for _, k, t in h.out:
        if k == "o":
            m = json.loads(t)
            for r in find(m, "Ray"):
                print(f"  sjökortets linje: bäring {r['bearing']!r}; sant just då {b!r} / {b2!r}", "EXAKT" if r["bearing"] in (b, b2) else "")
            for r in (e for e in find(m, "Report")):
                if "active" in r["type"]:
                    print("  rapporten:", r["text"])
    h.out.clear()

h = G.Hav("karibien", seed, "krig")
h.enter(1, "a" * 32, captain="K1")
w = h.game(1).world
hit = False
for _ in range(30):
    h.frame(1)
L = F.lage(h.game(1))
at = None
own = h.game(1).boat
if at is None:
    from sim.geo import distance
    L.apply(parse_change("+handel FZ1 = 1.1 nm 037 från B1, fart 0, kurs 100"))
    at = next(v for v in w.contacts if v.id == "FZ1")
    w.ais = [a for a in w.ais if getattr(a, "vessel", None) is not at]
    at.kind = "moored"
h.order(1, "fart 3, periskopdjup")
for _ in range(400):
    h.frame(1)
    if own.state.depth < 13:
        break
h.out.clear()
h.order(1, "periskop")
for _ in range(120):
    r = w.true_range(at, boat=own)
    h.frame(1)
    r2 = w.true_range(at, boat=own)
    for _, k, t in h.out:
        if k == "o":
            for x in find(json.loads(t), "Report"):
                if "photo" in x["type"] or x["type"].startswith("off.suggest") or x["type"].startswith("off.periscope.c"):
                    print(f"  {x['type']}: {x['data'].get('range') if isinstance(x['data'], dict) else x['data']}; sant {r!r} {r2!r}; {x['text'][:150]}")
    h.out.clear()

h.order(1, "avbryt uppdraget bekräftat")
h.order(1, "ja")
for _ in range(30):
    h.frame(1)
for _, k, t in h.out:
    if k == "o":
        for e in find(json.loads(t), "GameEnded"):
            print("  GameEnded.summary.war:", json.dumps(e["summary"].get("war"))[:300])
