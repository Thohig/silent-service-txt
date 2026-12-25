"""Vart skickar staben båtarna (UT9)? Reglerna i `server/intradet.py` med 1, 2, 5 och 12 spelare, utan server och utan hav.

    uv run python kalibrering/intradet_fordelning.py [inträden per spelare=20] [frön=200]

Varje spelare går in, spelar (10 min till 3 h, i snitt en timme), och är borta (i snitt två timmar) innan nästa båt. Var tredje båt
går förlorad: då är Clyde och Barents stängda för spelaren i två timmar (som värst). `före` är reglerna utan turordning (`Turns`), som i
utläggning 12, för den som tog "Gå in i världen". Raderna: andelen båtar per hav; hur ofta en van spelare fick samma hav som
sist fast ett lika bra var öppet; längsta följden i samma hav; hur många av spelarna som såg alla fyra haven; och hur många som
började i Barents hav.
"""
from __future__ import annotations

import heapq
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from server.intradet import Turns, choose, ranked  # noqa: E402
from server.nybat import CLOSED_S  # noqa: E402
from server.omrade import BOATS, MAX_WORLD_BOATS, WORLD_AREAS  # noqa: E402

SMALL = ("clyde", "nord3")              # haven som stänger för den som förlorat en båt där


def play(players: int, entries: int, seed: int, turns: bool, phase: str = "fred") -> dict:
    """Ett frö: vart båtarna gick."""
    rng = random.Random(seed)
    order = Turns()
    inside: dict[str, set[int]] = {k: set() for k in WORLD_AREAS}
    went: list[list[str]] = [[] for _ in range(players)]
    lost: list[dict[str, float]] = [{} for _ in range(players)]
    again = chances = 0
    events = [(rng.uniform(0, 7200), i, "in") for i in range(players)]
    heapq.heapify(events)
    while events:
        t, i, what = heapq.heappop(events)
        if what == "ut":
            sea = went[i][-1]
            inside[sea].discard(i)
            if rng.random() < 1 / 3:
                lost[i][sea] = t
            if len(went[i]) < entries:
                heapq.heappush(events, (t + rng.expovariate(1 / 7200), i, "in"))
            continue
        rows = [{"nyckel": k, "kaptener": len(inside[k]), "platser": BOATS, "ledig": len(inside[k]) < BOATS, "borjar_om": None}
                for k in WORLD_AREAS]
        if sum(map(len, inside.values())) >= MAX_WORLD_BOATS:
            heapq.heappush(events, (t + 600, i, "in"))
            continue
        shut = {k for k, at in lost[i].items() if k in SMALL and t - at < CLOSED_S}
        last = went[i][-1] if went[i] else None
        seas = ranked(rows, phase, not went[i], t, order if turns else None)
        got = choose(seas, last, shut)
        assert got is not None
        if went[i]:
            equal = {o["hav"] for o in seas if o["grupp"] == got["grupp"] and o["hav"] not in shut}
            chances += len(equal) > 1
            again += len(equal) > 1 and got["hav"] == went[i][-1]
        order.sent(got["hav"], phase)
        went[i].append(got["hav"])
        inside[got["hav"]].add(i)
        heapq.heappush(events, (t + min(10800, max(600, rng.expovariate(1 / 3600))), i, "ut"))
    run = 0
    for seas_of in went:
        n = 0
        for a, b in zip([None, *seas_of], seas_of):
            n = n + 1 if a == b else 1
            run = max(run, n)
    return {"hav": Counter(k for w in went for k in w), "igen": again, "chanser": chances, "foljd": run,
            "alla": sum(set(w) == set(WORLD_AREAS) for w in went), "barents": sum(w[0] == "nord3" for w in went)}


def table(entries: int, seeds: int, phase: str = "fred") -> list[str]:
    out = [f"{'spelare':>7}  {'regler':6}  " + "  ".join(f"{k:>8}" for k in WORLD_AREAS)
           + "  samma hav igen  längsta följd (median, värst)  såg alla fyra  började i Barents"]
    for players in (1, 2, 5, 12):
        for turns in (False, True):
            rows = [play(players, entries, s, turns, phase) for s in range(seeds)]
            seas = sum((r["hav"] for r in rows), Counter())
            total, runs = seas.total(), sorted(r["foljd"] for r in rows)
            out.append(f"{players:>7}  {'efter' if turns else 'före':6}  "
                       + "  ".join(f"{100 * seas[k] / total:>6.0f} %" for k in WORLD_AREAS)
                       + f"  {100 * sum(r['igen'] for r in rows) / max(1, sum(r['chanser'] for r in rows)):>12.0f} %"
                       + f"  {runs[len(runs) // 2]:>22}, {runs[-1]:<5}"
                       + f"  {100 * sum(r['alla'] for r in rows) / (players * seeds):>11.0f} %  {sum(r['barents'] for r in rows):>18}")
    return out


if __name__ == "__main__":
    n, m = [*(int(a) for a in sys.argv[1:3]), *(20, 200)[len(sys.argv) - 1:]]
    for ph in ("fred", "krig"):
        print(f"\n{ph}: {n} inträden per spelare, {m} frön")
        print("\n".join(table(n, m, ph)))
