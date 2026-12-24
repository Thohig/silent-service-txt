"""Orderfuzzen i ett privat rum (`duell-ovning`): två kaptener, order ur registret, och klockan som servern kör den.

    … rumsfuzz.py [frön=4] [order=300]
"""
import json
import random
import sys
import traceback
from collections import Counter

import gemensamt as G
import orderfuzz as F

ARG = dict(a.split("=", 1) for a in sys.argv[1:])
from server.lobby import Lobby  # noqa: E402

for seed in range(1, int(ARG.get("frön", 4)) + 1):
    rng = random.Random(seed)
    room = Lobby(rng=random.Random(seed)).create("duell-ovning", "a")
    seats = [room.take(), room.take()]
    fel, n, now = Counter(), 0, 0.0
    from sim.net import Clock
    klocka = Clock(room.step, lambda: seats, now=0.0)
    source = [F.orders(random.Random(f"{seed}:{i}"), room.games[i].registry, lambda: ["s-1", "s-2"]) for i in (0, 1)]
    for i in range(int(ARG.get("order", 300))):
        s = seats[i % 2]
        text = next(source[i % 2])
        try:
            s.handle(json.dumps({"op": "command", "a": [text]}))
            s.push()
        except Exception as e:
            fel[f"order {type(e).__name__}: {e}"] += 1
        try:
            for _ in range(rng.randrange(1, 25)):
                now += 1.0
                klocka.frame(now)
        except Exception:
            fel["KLOCKAN " + traceback.format_exc()[-300:]] += 1
            print(seed, "klockan föll efter", text)
            break
        n += 1
    print("frö", seed, n, "order", room.games[0].now, "s", [g.outcome_key() if g.over else None for g in room.games], dict(fel), flush=True)
