"""Clydes uppdrag (9.4) var för sig: en bot får ett bestämt uppdrag av staben när den går in, och vi ser hur det går.

Användning (från repots rot):
    PYTHONHASHSEED=0 uv run python kalibrering/clydes_uppdrag.py <inspelning|fyrar> [skede=fred|kris|krig] [bot=ja] [frön=8] [visa=1]

Havet är Clyde med en epok och en kapten av två. Raden per frö: utfallet, minuterna till det, hur långt efter ordern
Polarisbåten skulle passera, och det närmaste vi var den. `visa=1` skriver rapporterna."""
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "kalibrering")]

from varld import Captain, epoch_game  # noqa: E402

from sim.events import ReportDelivered  # noqa: E402
from sim.geo import distance  # noqa: E402
from sim.uppdrag import LIGHTS, RECORD, RECORD_AFTER_S  # noqa: E402

HOURS = 6


def give(g, kind):
    th, a = g.scenario.theatre, g.scenario.theatre.assignment(g.boat)
    return th._record_task(g.world, g.boat, a, now=True) if kind == RECORD else th._lights_task(g.world, g.boat, a)


def run(job):
    kind, phase, bot, seed, show = job
    g = epoch_game("clyde", seed, boats=2, phase=phase)
    a = g.scenario.theatre.assignment(g.boat)
    a.entry = False
    t, waited = give(g, kind), 0
    while t is None and waited < 14 * 3600:         # dag: vänta på natten
        for _ in range(600):
            g.tick()
        waited += 600
        t = give(g, kind)
    if t is None:
        return seed, "inget", 0, 0, 0.0
    if a.task is not None:
        g.scenario.theatre._withdraw(a) if a.told_t is None else g.scenario.theatre._resolve_for(g.world, a, "utbytt")
    g.scenario.theatre._give(a, t)
    a.stands = True
    cap, n, t0, near = Captain(bot), len(a.done), g.now, 99.0
    passes = (t.t_done - RECORD_AFTER_S - t0) // 60 if kind == RECORD else 0
    cap.begin(g)
    if show:
        g.bus.subscribe(ReportDelivered, lambda e: print(seed, g.clock_str(), e.report.type, "|", e.report.text[:400]))
    g.bus.subscribe(ReportDelivered, lambda e: cap.feed(g, e))
    while g.now - t0 < HOURS * 3600 and not g.over and len(a.done) == n:
        g.tick()
        cap.step(g)
        for v in t.targets:
            near = min(near, distance(g.boat.state.x, g.boat.state.y, v.state.x, v.state.y))
    return seed, a.done[-1]["result"] if len(a.done) > n else "förlorad" if g.over else "pågår", (g.now - t0) // 60, passes, near


def main():
    kind, opts = sys.argv[1], dict(x.split("=", 1) for x in sys.argv[2:])
    if kind not in (RECORD, LIGHTS):
        raise SystemExit(__doc__)
    phase, bot = opts.get("skede", "fred"), opts.get("bot", "ja")
    jobs = [(kind, phase, bot, s, opts.get("visa") == "1") for s in range(1, int(opts.get("frön", 8)) + 1)]
    with ProcessPoolExecutor() as ex:
        rows = list(ex.map(run, jobs))
    print(kind, phase, bot, dict(Counter(r[1] for r in rows)))
    for s, res, m, passes, near in rows:
        print(f"  frö {s}: {res} efter {m} min" + (f", passage väntad efter {passes} min, närmast {near:.1f} nm" if kind == RECORD else ""))


if __name__ == "__main__":
    main()
