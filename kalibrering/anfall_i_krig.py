"""Stabens uppdrag i krig (UT6): hela pass i ett hav med krig, och hur stor del av uppdragen som är anfall.

Användning (från repots rot):
    PYTHONHASHSEED=0 uv run python kalibrering/anfall_i_krig.py [hav=karibien,norska] [bot=ja,verktyg,starpom] [frön=1-6] [timmar=9] [kärnor=2]

`starpom`: kaptenen är ja-bot i en kvart, lämnar sedan befälet och loggar ut. En rad per hav och bot: uppdragen som båten hört, anfallen
bland dem och hur många staben valde (resten nådde aldrig båten: missade tillfällen, eller valda sist i passet), två anfall i rad, hur
anfallen slutade, förlorade båtar, tiden som jagad, jakterna och tiden i luckor över 30 min (`varld.py`)."""
import random
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "kalibrering")]

from varld import HUNT_SAMPLE_S, LONG_GAP_S, Captain, Hunts, epoch_game, hunt_sample  # noqa: E402

from sim.events import BY_ROOM, ReportDelivered  # noqa: E402
from sim.stations.starpom import FirstOfficer  # noqa: E402

HAND_OVER_S = 15 * 60


def run(job):
    hav, bot, seed, hours = job
    g = epoch_game(hav, seed, 4, "krig")
    cap = Captain("ja" if bot == "starpom" else bot)
    cap.begin(g)
    g.bus.subscribe(ReportDelivered, lambda e: cap.feed(g, e))
    xo, a, hunts, given, t0 = g.station(FirstOfficer), g.scenario.theatre.assignment(g.boat), Hunts(), [], g.now
    chosen = set()
    for _ in range(int(hours * 3600)):
        if g.over:
            break
        g.tick()
        t = g.now - t0
        if bot == "starpom" and t > HAND_OVER_S:
            if g.now % 60 == 0:
                if not xo.in_command:
                    g.command("starpom har befälet", by=BY_ROOM)
                if g.knowledge.hunted(g.now):
                    cap.attention.hunted.append(t)
        else:
            cap.step(g)
        if a.task is not None and a.task.kind == "anfall":
            chosen.add(a.task.n)
        if a.task is not None and a.told_t is not None and (not given or given[-1][0] != a.task.n):
            given.append((a.task.n, a.task.kind))
        if g.now % HUNT_SAMPLE_S == 0:
            hunts.step(t, *hunt_sample(g))
    end = g.now - t0
    s = cap.attention.summary(end)
    return {"hav": hav, "bot": bot, "h": end / 3600, "sunk": bool(g.boat.sunk), "given": [k for _, k in given], "chosen": len(chosen),
            "attacks": [d["result"] for d in a.done if d["kind"] == "anfall"], "hunted": s["hunted"] / 3600,
            "long": sum(x for x in s["gaps"] if x > LONG_GAP_S) / 3600, "chases": [c[2] for c in hunts.finish(end, bool(g.boat.sunk))]}


def line(name, rows) -> str:
    h, kinds = sum(r["h"] for r in rows), [k for r in rows for k in r["given"]]
    n, pairs = kinds.count("anfall"), sum(p == q == "anfall" for r in rows for p, q in zip(r["given"], r["given"][1:]))
    chases = Counter(c for r in rows for c in r["chases"])
    return (f"{name:18} {len(rows):2} spel {h:5.0f} h  uppdrag {len(kinds):3}  anfall {n:2} ({100 * n / max(1, len(kinds)):.0f} %) av {sum(r['chosen'] for r in rows)} valda, i rad {pairs}, "
            f"{dict(Counter(x for r in rows for x in r['attacks']))}  förlorade {sum(r['sunk'] for r in rows)}  "
            f"jagad {100 * sum(r['hunted'] for r in rows) / h:.0f} %  jakter {dict(chases)}  luckor > 30 min {100 * sum(r['long'] for r in rows) / h:.0f} %")


def main() -> None:
    opt = dict(x.split("=", 1) for x in sys.argv[1:])
    lo, dash, hi = opt.get("frön", "1-6").partition("-")
    seeds = range(int(lo), int(hi) + 1) if dash else range(1, int(lo) + 1)
    jobs = [(h, b, s, float(opt.get("timmar", 9))) for s in seeds for b in opt.get("bot", "ja,verktyg,starpom").split(",")
            for h in opt.get("hav", "karibien,norska").split(",")]
    random.Random(1).shuffle(jobs)
    by = defaultdict(list)
    with ProcessPoolExecutor(int(opt.get("kärnor", 2))) as ex:
        for r in ex.map(run, jobs):
            by[r["hav"], r["bot"]].append(r)
    for (hav, bot), rows in sorted(by.items()):
        print(line(f"{hav} {bot}", rows))
    print(line("alla", [r for rows in by.values() for r in rows]))


if __name__ == "__main__":
    main()
