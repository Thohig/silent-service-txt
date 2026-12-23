"""Barents uppdrag (9.5) för sig: en bot får uppdraget att gå upp genom isen när den går in, och vi ser hur det går.

Användning (från repots rot):
    PYTHONHASHSEED=0 uv run python kalibrering/barents_uppdrag.py [skede=fred|kris|krig] [bot=ja|botkapten] [frön=8 | 17-32] [visa=1]

Havet är Nord-3 med en epok och en kapten av två. Raden per frö: utfallet, minuterna till det (speltid), minuterna till att båten
var uppe i ytläge vid platsen, hur långt platsen var från båten när ordern kom, och om radion och staben räknat olika."""
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "kalibrering")]

from varld import Captain, epoch_game, parse_seeds  # noqa: E402

from sim.botkapten import Botkapten  # noqa: E402
from sim.events import ReportDelivered  # noqa: E402
from sim.geo import distance  # noqa: E402

HOURS = 5


def run(job):
    phase, bot, seed, show = job
    g = epoch_game("nord3", seed, boats=2, phase=phase)
    th = g.scenario.theatre
    a = th.assignment(g.boat)
    a.entry = False
    t = th._ice_task(g.world, g.boat, a)
    if t is None:
        return seed, "inget", 0, None, 0.0, False
    if a.task is not None:
        th._withdraw(a) if a.told_t is None else th._resolve_for(g.world, a, "utbytt")
    th._give(a, t)
    a.stands = True
    cap, n, t0, up, said = Captain(bot), len(a.done), g.now, None, []
    away = distance(g.boat.state.x, g.boat.state.y, *t.at)
    cap.begin(g)
    mate = Botkapten.ny(seed) if bot == "botkapten" else None         # medbåtarnas kapten (M10)
    if mate is not None:
        mate.ta_befal(g)
    if show:
        g.bus.subscribe(ReportDelivered, lambda e: print(seed, g.clock_str(), e.report.type, "|", e.report.text[:400]))
    g.bus.subscribe(ReportDelivered, lambda e: said.append(e.report.type) if e.report.type == "radio.task_done" else None)
    g.bus.subscribe(ReportDelivered, lambda e: cap.feed(g, e))
    while g.now - t0 < HOURS * 3600 and not g.over and len(a.done) == n:
        g.tick()
        cap.step(g)
        if mate is not None:
            mate.step(g)
        if up is None and g.boat.surfaced and distance(g.boat.state.x, g.boat.state.y, *t.at) < 2.2:
            up = (g.now - t0) // 60
    for _ in range(60):
        if not g.over:
            g.tick()
    res = a.done[-1]["result"] if len(a.done) > n else "förlorad" if g.over else "pågår"
    return seed, res, (g.now - t0) // 60, up, away, bool(said) != (res == "rapporterad")


def main():
    opts = dict(x.split("=", 1) for x in sys.argv[1:])
    phase, bot = opts.get("skede", "fred"), opts.get("bot", "ja")
    jobs = [(phase, bot, s, opts.get("visa") == "1") for s in parse_seeds(opts.get("frön", "8"))]
    with ProcessPoolExecutor() as ex:
        rows = list(ex.map(run, jobs))
    print(phase, bot, dict(Counter(r[1] for r in rows)))
    for s, res, m, up, away, odd in rows:
        print(f"  frö {s}: {res} efter {m} min, uppe efter {up} min, platsen {away:.1f} nm bort" + (", RADION OCH STABEN OLIKA" if odd else ""))


if __name__ == "__main__":
    main()
