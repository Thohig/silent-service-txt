"""Marginalen under språngskiktet i råden ned undan något (AN3): `stations/layer.below` med den som är mot 10, 15 och 20 meter.

  uv run python kalibrering/skiktmarginal.py [hav=norska,karibien,clyde,giuk] [skede=fred,krig] [kapten=håller,ja] [klocka=10,16,22] [timmar=6]
      [arm=nu,10,15,20] [frön=1-4] [kärnor=4] [--ut FIL]
  uv run python kalibrering/skiktmarginal.py ihop FIL… [--ut FIL]
  uv run python kalibrering/matning_ci.py skiktet … [namn=…]          # samma argument, ett frö per jobb

`nu` är regeln i spelet: 60 meter om det är minst 3 meter under skiktet, annars 20 meter under det, i hela tiotal. Armarna 10, 15 och 20 kräver
så många meter i båda fallen. Parat: samma hav, frö och klocka. Gav en arm samma svar på varje fråga som en redan spelad är spelet detsamma
och spelas inte om. `klocka` är timmen på dygnet när spelet börjar: skiktet stiger 10–16, sjunker 16–22 och är djupast 04.

Kaptenerna: `ja` följer varje råd. `håller` följer också varje råd, börjar på djupet rådet ned undan radarn ger och går tillbaka till det djup han
senast fick av ett sådant råd när ingen jagar: det är han som märker marginalen. Tiden "ovan" är när han ligger på rådets djup och ändå är över skiktet."""
from __future__ import annotations

import json
import math
import statistics as st
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]

from sim import skiktet  # noqa: E402
from sim.events import ReportDelivered  # noqa: E402
from sim.stations import layer as L  # noqa: E402
from sim.stations.officer import OfficerStation  # noqa: E402
from sim.stations.sonar_room import SonarRoom  # noqa: E402
from varld import HUNT_SAMPLE_S, Captain, epoch_game, hunt_sample, parse_seeds  # noqa: E402

DEFAULTS = {"hav": "norska,karibien,clyde,giuk", "skede": "fred,krig", "kapten": "håller", "klocka": "10,16,22", "timmar": "6",
            "arm": "nu,10,15,20", "frön": "1-4", "kärnor": "4"}
DOWN = ("off.suggest.down", "bridge.suggest.dive", "sonar.suggest.layer_moved")
NOW = L.below


def rule(arm: str):
    if arm == "nu":
        return NOW
    m = float(arm)
    return lambda layer, want: want if want >= layer + m else max(want, 10 * math.ceil((layer + m) / 10))


def play(area: str, phase: str, who: str, clock: float, hours: float, seed: int, arm: str) -> dict:
    asked, f = set(), rule(arm)

    def below(layer, want):
        asked.add((layer, want))
        return f(layer, want)

    L.below = below
    g = epoch_game(area, seed, 4, phase)
    env, sonar, cap, hold = g.world.env, g.station(SonarRoom), Captain("ja"), None
    env.clock_start = int(clock * 3600 - g.now) % 86400
    skiktet.step(g.world, area)                 # klockan är flyttad: skiktet dit den säger, och sonar har nyss mätt det
    sonar._layer_m, sonar._layer_bound, sonar._layer_side = env.layer_depth, False, None
    asked.clear()
    cap.begin(g)
    advised, officer, touched, stots = Counter(), g.station(OfficerStation), -10**9, 0

    def on_report(e):
        nonlocal hold, touched, stots
        cap.feed(g, e)
        r = e.report
        if r.type.startswith("bottom.") or r.type.startswith("nav.") and "shoal" in r.type:
            touched, stots = g.now, stots + (r.type == "bottom.collision")
        order = str(r.data.get("order") or "")
        if r.kind == "suggest" and order.startswith("djup ") and r.type in DOWN:
            advised[r.type] += 1
            hold = int(order.split()[1].rstrip(","))

    g.bus.subscribe(ReportDelivered, on_report)
    if who == "håller":
        hold = officer.hiding_depth(60) or 60
        g.command(f"djup {hold}")
    first, start = hold, g.now
    hunted = truly = lying = over = charges = 0
    for n in range(int(hours * 3600)):
        if g.over:
            break
        g.tick()
        cap.step(g)
        s = g.boat.state
        if who == "håller" and n % 60 == 0 and s.ordered_depth > 19.5 and not g.knowledge.hunted(g.now):
            # aldrig djupare än navigatören går med på: annars körde boten "djup 80" i botten varje minut i Clyde
            goal = officer.dive_depth(hold)
            if goal is not None and abs(s.ordered_depth - goal) > .5 and g.now - touched > 900:
                g.command(f"djup {goal}")
        if n % HUNT_SAMPLE_S == 0:
            hunted += bool(g.knowledge.hunted(g.now))
            has, attack = hunt_sample(g)
            truly += has
            charges += attack
            if hold is not None and abs(s.depth - hold) < 2:
                lying += 1
                over += env.layer_depth is not None and s.depth < env.layer_depth
    h, per = (g.now - start) / 3600, HUNT_SAMPLE_S / 3600
    return {"hav": area, "skede": phase, "kapten": who, "klocka": clock, "seed": seed, "arm": arm, "h": h, "lost": bool(g.boat.sunk), "jagad": hunted * per,
            "sann": truly * per, "anfall": charges * per, "ligger": lying * per, "ovan": over * per, "djup": first, "sist": hold, "råd": dict(advised), "stötar": stots, "slut": [round(g.boat.state.depth), (g.world.boat_outcome(g.boat.id) or {}).get("outcome"), str((g.world.boat_outcome(g.boat.id) or {}).get("text", ""))[:80]],
            "asked": sorted(asked)}


def cell(job: tuple) -> list[dict]:
    *where, arms = job
    out = []
    for arm in arms:
        f = rule(arm)
        same = next((r for r in out if all(rule(r["arm"])(*c) == f(*c) for c in r["asked"])), None)
        out.append({**same, "arm": arm, "samma": same["arm"]} if same else play(*where, arm))
    return out


def show(rows: list[dict]) -> None:
    pairs = defaultdict(dict)
    for r in rows:
        pairs[r["kapten"], r["skede"], r["hav"], r["klocka"], r["seed"]][r["arm"]] = r
    groups = defaultdict(list)
    for k, v in pairs.items():
        for name in ((k[0], k[1], k[2], ""), (k[0], k[1], "", f"kl {k[3]:g}"), (k[0], k[1], "alla", "")):
            groups[name].append(v)
    print("ovan: andelen av tiden på rådets djup som båten ändå var över skiktet. ±: medelfelet för skillnaden mellan paren, mot nu. p: teckenprovet på förlusterna")
    for name, vs in sorted(groups.items()):
        print(f"{' '.join(x for x in name if x)}: {len(vs)} par")
        for arm in [a for a in ("nu", "10", "15", "20") if a in vs[0]]:
            R, B = [v[arm] for v in vs], [v["nu"] for v in vs]

            def diff(f):
                x = [f(r) - f(b) for r, b in zip(R, B)]
                return f"({st.mean(x):+.1f} ± {st.stdev(x) / len(x) ** .5:.1f})" if arm != "nu" and len(x) > 1 else ""

            def hunted(r):
                return 100 * r["jagad"] / max(r["h"], .01)

            def truly(r):
                return 100 * r["sann"] / max(r["h"], .01)

            worse = sum(r["lost"] and not b["lost"] for r, b in zip(R, B))
            better = sum(b["lost"] and not r["lost"] for r, b in zip(R, B))
            n = worse + better
            p = min(1.0, 2 * sum(math.comb(n, i) for i in range(min(worse, better) + 1)) / 2 ** n) if n else 1.0
            lying = sum(r["ligger"] for r in R)
            print(f"  {arm:3} förlorade {sum(r['lost'] for r in R):3}" + (f" (+{worse} −{better}, p {p:.2f})" if arm != "nu" else "") +
                  f"  jagad {st.mean(map(hunted, R)):4.1f} % {diff(hunted)}  de har oss {st.mean(map(truly, R)):4.1f} % {diff(truly)}"
                  f"  ovan {100 * sum(r['ovan'] for r in R) / max(lying, .01):4.1f} % av {lying:.0f} h  flyttat-råd {sum(r['råd'].get('sonar.suggest.layer_moved', 0) for r in R)}"
                  f"  stötar mot botten {sum(r.get('stötar', 0) for r in R)}  andra spel {sum(r is not b and 'samma' not in r for r, b in zip(R, B))}")


def main(argv: list[str]) -> None:
    out = Path(argv[argv.index("--ut") + 1]) if "--ut" in argv else None
    argv = argv[:argv.index("--ut")] if out else argv
    if argv[:1] == ["ihop"]:
        rows = [r for f in argv[1:] if f.endswith(".json") for r in json.loads(Path(f).read_text())]
    else:
        o = {**DEFAULTS, **dict(x.split("=", 1) for x in argv)}
        seeds = parse_seeds(o["frö"], single=True) if "frö" in o else parse_seeds(o["frön"])
        jobs = [(a, p, w, float(c), float(o["timmar"]), s, o["arm"].split(",")) for s in seeds for w in o["kapten"].split(",")
                for p in o["skede"].split(",") for a in o["hav"].split(",") for c in o["klocka"].split(",")]
        with ProcessPoolExecutor(int(o["kärnor"])) as pool:
            rows = [r for rs in pool.map(cell, jobs) for r in rs]
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(rows, ensure_ascii=False))
    show(rows)


if __name__ == "__main__":
    main(sys.argv[1:])
