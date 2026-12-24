"""Två eller tre kaptener i samma hav (KM2–KM3): förluster, råd per timme och tiden som jagad, mot en äldre version.

Användning (från repots rot):
    PYTHONHASHSEED=0 uv run python kalibrering/tillsammans.py [båtar=2] [skede=fred|krig] [hav=karibien] [timmar=6] [frön=1-8] [rot=KATALOG]

Alla båtarna styrs av ja-boten (den svarar också ja till staben, `staben ja`, där ordern finns) och börjar som i spelet.
`rot`: en annan utcheckning att mäta med samma skript, till exempel en klon av versionen före."""
import os
import random
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

OPTS = dict(x.split("=", 1) for x in sys.argv[1:] if "=" in x)
ROOT = Path(OPTS.get("rot") or os.environ.get("TILLSAMMANS_ROT") or Path(__file__).resolve().parents[1]).resolve()
os.environ["TILLSAMMANS_ROT"] = str(ROOT)
sys.path[:0] = [str(ROOT), str(ROOT / "kalibrering")]

from varld import END_W, PHASE_W, Captain  # noqa: E402

from sim.area import AREAS  # noqa: E402
from sim.events import ReportDelivered  # noqa: E402
from sim.game import Game  # noqa: E402
from sim.scenario.varld import world_patrol_room  # noqa: E402
from sim.sea import Sea  # noqa: E402

ANSWER_S = 60


def run(job):
    boats, phase, area, hours, seed = job
    w = PHASE_W[phase]
    state = {"w": w, "lage": phase, "steg": [], "slut_w": END_W, "nyheter": [], "namn": [], "slut_nara": False} if w else None
    scs = world_patrol_room(random.Random(seed), AREAS[area], boats=boats, epoch=True, state=state)
    sea = Sea(scs[0].world)
    games = [Game(sc, seed=seed, sea=sea) for sc in scs]
    for n in range(boats):
        sea.rest(n)
    for n in range(boats):
        sea.wake(n, fresh=True)
    bots, count, hunted, played, answer = [], Counter(), 0, 0, {}

    def hear(g, cap, n, e):
        r = e.report
        cap.feed(g, e)
        if r.data.get("order"):
            count["råd"] += 1
        count[r.type] += 1
        if "STABEN JA" in str(r.data.get("text", "")).upper():
            answer[n] = g.now + ANSWER_S
    for n, g in enumerate(games):
        cap = Captain("ja")
        cap.begin(g)
        g.bus.subscribe(ReportDelivered, lambda e, g=g, cap=cap, n=n: hear(g, cap, n, e))
        bots.append(cap)
    for _ in range(int(hours * 3600)):
        for n, g in enumerate(games):
            if g.over:
                continue
            g.tick()
            if g.over:
                continue
            bots[n].step(g)
            if answer.get(n) == g.now:
                g.command("staben ja")
            hunted += bool(g.knowledge.hunted(g.now))
            played += 1
    out = [(sea.world.boat_outcome(g.boat.id) or {}).get("outcome") for g in games]
    return {"frö": seed, "h": played / 3600, "jagad": hunted / 3600, "råd": count["råd"], "förlust": out.count("lost"),
            "samarbete": [c["result"] for c in sea.world.mission.get("coop", [])], "kanske våra": count["plot.maybe_ours"],
            "lampan": count["bridge.suggest.lamp"]}


def main():
    lo, hi = (int(x) for x in OPTS.get("frön", "1-8").split("-"))
    boats, phase, area, hours = int(OPTS.get("båtar", 2)), OPTS.get("skede", "krig"), OPTS.get("hav", "karibien"), float(OPTS.get("timmar", 6))
    with ProcessPoolExecutor() as ex:
        rows = list(ex.map(run, [(boats, phase, area, hours, s) for s in range(lo, hi + 1)]))
    h = sum(r["h"] for r in rows)
    print(f"{ROOT.name}: {boats} båtar, {phase}, {area}, frön {lo}-{hi}, {h:.0f} båttimmar: förluster {sum(r['förlust'] for r in rows)}, "
          f"råd {sum(r['råd'] for r in rows) / h:.1f}/h, jagade {100 * sum(r['jagad'] for r in rows) / h:.1f} %, gemensamma uppdrag "
          f"{dict(Counter(x for r in rows for x in r['samarbete']))}, kanske våra {sum(r['kanske våra'] for r in rows)}, lampan {sum(r['lampan'] for r in rows)}")
    for r in rows:
        print("  ", r)


if __name__ == "__main__":
    main()
