"""Övningsduellen (rummet `duell-ovning`) med två botar: var sin båt, samma värld.

Varje bot säger ja till besättningens förslag (var 5:e sekund) och skjuter (`eld S-x`) när plottet har en
lösning minst god (osäker inom 1,5 nm) på en kontakt klassad som ubåt, högst var 4:e minut. Utfallet per frö: vem som vann,
när, och hur nära båtarna kom.

Användning (från repots rot):
    uv run python kalibrering/duell_ovning.py [frön]      # standard 8 (frön 1 … n)
"""
from __future__ import annotations

import math
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sim.reports import Quality  # noqa: E402
from sim.sea import open_room  # noqa: E402

SHOT_GAP_S = 240


def play(seed: int) -> dict:
    games = open_room("duell-ovning", seed)
    last = [-10**9] * len(games)
    shots = [0] * len(games)
    closest = 99.0
    first_contact = [None] * len(games)
    A, B = games[0].world.boats
    while not games[0].over:
        for n, g in enumerate(games):
            st = g.status()
            if st.suggestion and g.now % 5 == 0:
                g.command("ja")
            held = [tr for tr in g.knowledge.tracks.values() if tr.held and "ubåt" in tr.classification]
            if held and first_contact[n] is None:
                first_contact[n] = g.now
            for tr in held:
                sol = tr.solution
                ok = sol is not None and (sol.quality >= Quality.GOD or
                                          (sol.quality >= Quality.OSAKER and sol.range_nm < 1.5))
                if ok and g.now - last[n] >= SHOT_GAP_S:
                    last[n] = g.now
                    shots[n] += 1
                    g.command(f"eld {tr.designation}")
                    break
            g.tick()
        closest = min(closest, math.hypot(A.state.x - B.state.x, A.state.y - B.state.y))
    o = games[0].world.outcome
    return {"seed": seed, "outcome": games[0].outcome_key(), "t_min": round(o["t"] / 60),
            "shots": shots, "contact_min": [None if c is None else round(c / 60) for c in first_contact],
            "closest_nm": round(closest, 2)}


def main() -> int:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    rows = [play(s) for s in range(1, n + 1)]
    for r in rows:
        print(r)
    print(Counter(r["outcome"] for r in rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
