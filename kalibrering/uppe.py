"""Båten som ligger uppe: en bot som ger order om ytläge och ligger kvar tills patrullen är slut.

Prövar att inget spel fastnar (kaptenens beslut 2026-12-22: ytläget avslutar aldrig en patrull) och vad fienden gör.

    uv run python kalibrering/uppe.py [frön, 2]
"""
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # repots rot
from sim.game import Game  # noqa: E402
from sim.scenario import SCENARIOS, build_scenario  # noqa: E402

MAX_H = 65                  # världspatrullen är 60 h


def run(args) -> tuple:
    key, seed = args
    g = Game(build_scenario(key, random.Random(seed)), seed=seed)
    end, up = g.world.patrol_end, 0
    for i in range(MAX_H * 3600):
        if g.over:
            break
        if i % 300 == 0 and g.world.own.state.ordered_depth > 1:
            g.command("djup 0")
            g.command("djup 0")             # navigatören frågar en gång
        g.tick()
        up += g.world.own.surfaced
    o = g.world.outcome or {}
    return (key, seed, o.get("outcome") or "pågår", o.get("cause") or "", f"slut {g.now // 60} min",
            f"tidsgräns {end // 60 if end else '-'}", f"uppe {up // 60}", f"skrov {g.world.own.sys.hull:.2f}")


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    jobs = [(k, s) for k in SCENARIOS if k != "provtur" for s in range(n)]
    with ProcessPoolExecutor(4) as ex:
        for row in ex.map(run, jobs):
            print(*row, flush=True)
