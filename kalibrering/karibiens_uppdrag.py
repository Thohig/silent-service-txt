"""Karibiens uppdrag (9.3) var för sig: en bot får ett bestämt uppdrag av staben, och vi ser hur det går.

Användning (från repots rot):
    PYTHONHASHSEED=0 uv run python kalibrering/karibiens_uppdrag.py <frakt|linjen|jagad> [skede=fred|kris|krig] [bot=ja] [frön=8] [visa=1]

Havet är Karibien med en epok och en kapten av två. Går uppdraget inte att ge genast (mörkt, inget fartyg) väntar vi, högst fyra
timmar. I kris läggs karantänlinjen ut från början. `visa=1` skriver rapporterna."""
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "kalibrering")]

from varld import Captain, epoch_game  # noqa: E402

from sim.events import ReportDelivered  # noqa: E402
from sim.uppdrag import FREIGHT, HUNTED, LINE  # noqa: E402

LINJEN = (24.0, 46.0, 60.0, 46.0)
HOURS = 4.3


def give(g, kind):
    th, w, a = g.scenario.theatre, g.world, g.scenario.theatre.assignment(g.boat)
    return {FREIGHT: lambda: th._freight_task(w, g.boat, a), LINE: lambda: th._line_task(w, g.boat, a),
            HUNTED: lambda: th._hunted_task(w, g.boat)}[kind]()


def run(job):
    kind, phase, bot, seed, show = job
    g = epoch_game("karibien", seed, boats=2, phase=phase)
    th = g.scenario.theatre
    a = th.assignment(g.boat)
    a.entry = False
    if phase == "kris" and kind == LINE:
        th._draw_line(g.world, LINJEN, 1.0, in_place=True)
    t, waited = give(g, kind), 0
    while t is None and waited < 4 * 3600:
        for _ in range(600):
            g.tick()
        waited += 600
        t = give(g, kind)
    if t is None:
        return seed, "inget", 0
    th._give(a, t)
    a.stands = True
    cap, n, t0 = Captain(bot), len(a.done), g.now
    cap.begin(g)
    if show:
        g.bus.subscribe(ReportDelivered, lambda e: print(seed, g.clock_str(), e.report.type, "|", e.report.text[:300]))
    g.bus.subscribe(ReportDelivered, lambda e: cap.feed(g, e))
    while g.now - t0 < HOURS * 3600 and not g.over and len(a.done) == n:
        g.tick()
        cap.step(g)
    return seed, a.done[-1]["result"] if len(a.done) > n else "förlorad" if g.over else "pågår", (g.now - t0) // 60


def main():
    kind, opts = sys.argv[1], dict(x.split("=", 1) for x in sys.argv[2:])
    phase, bot = opts.get("skede", "fred" if kind == FREIGHT else "kris"), opts.get("bot", "ja")
    jobs = [(kind, phase, bot, s, opts.get("visa") == "1") for s in range(1, int(opts.get("frön", 8)) + 1)]
    with ProcessPoolExecutor() as ex:
        rows = list(ex.map(run, jobs))
    print(kind, phase, bot, dict(Counter(r[1] for r in rows)), " ".join(f"{s}:{res}({m} min)" for s, res, m in rows))


if __name__ == "__main__":
    main()
