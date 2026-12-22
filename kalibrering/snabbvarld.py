"""Snabbmätningen av världen: varld.py i liten skala lokalt (~1 min), med dötiden per båt.

Standard 2 frön, 6 h, ja-boten (samma botar som `varld.py`: passiv, ja, verktyg, undvik). Skriver per frö och
sammanlagt de huvudsiffror `varld.py` har, i kort form: utfallet, stabens uppgifter (givna och avgjorda), sänkta,
kontakter (nya beteckningar), jakter med anfall (undan, förlorad, pågår) och förlusterna. Sedan dötiden
(`kalibrering/dotid.py`): luckorna mellan händelserna (kontakt, order från staben, telegram, förslag, larm, rapport av
vikt) i speltid och i väggtid i tid 10, median, 95:e percentilen och längsta, per båt och ihop, med och utan rapporterna
av vikt. Tiden då fienden har oss är ingen lucka (som i riktmärket).

Användning (från repots rot):
  uv run python kalibrering/snabbvarld.py [område=karibien] [frön=2] [timmar=6] [bot=ja] [--ut FIL.json] [--seriellt] [--epok]

`område` är ett av världens områden (`karibien`, `clyde`; `sim.scenario.varld.WORLD_SCENARIOS`, också nyckeln
`clyde-varld`) eller ett scenario (`krig`, som jämförelse). `frön` som i `varld.py`: `2` är 1–2, `3,7` en lista, `1-4`
ett intervall. `--epok`: havet som på servern (7.8, K1): åtta båtar, epoken från havets startdag, en kapten som går in
först och sju platser i vila. `--ut` skriver raderna som JSON (dötiden som `dotid.Dotid.summary`, går att slå ihop med `dotid.stats`).
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # repots rot

import json
import random
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

from kalibrering import dotid
from kalibrering.varld import Captain, Hunts, HUNT_SAMPLE_S, build, hunt_sample, parse_seeds
from sim.events import ReportDelivered
from sim.game import Game
from sim.area import AREAS
from sim.scenario.varld import WORLD_SCENARIOS, world_patrol_room
from sim.sea import Sea

DEFAULTS = {"område": "karibien", "frön": "2", "timmar": "6", "bot": "ja"}
AREA_KEYS = {area: key for key, area in WORLD_SCENARIOS.items()}    # områdets nyckel → världspatrullens ("clyde" …)


def scenario_key(area: str) -> str:
    """Världspatrullens nyckel för ett område (`clyde` ⇒ `clyde-varld`), annars nyckeln som den är."""
    return AREA_KEYS.get(area, area)


def epoch_game(area: str, seed: int, boats: int = 8) -> Game:
    """Havet i en ny epok som servern öppnar det, med en kapten: den första båten har gått in, de andra vilar."""
    scs = world_patrol_room(random.Random(seed), AREAS[area], boats=boats, epoch=True)
    sea = Sea(scs[0].world)
    games = [Game(sc, seed=seed, sea=sea) for sc in scs]
    for n in range(boats):
        sea.rest(n)
    sea.wake(0, fresh=True)
    return games[0]


def run(args: tuple) -> dict:
    """Ett spel: (nyckel, bot, frö, timmar, epok) ⇒ en rad med huvudsiffrorna och dötidens sammanfattning."""
    key, bot, seed, hours, epoch = args
    t_wall = time.monotonic()
    g = epoch_game(WORLD_SCENARIOS.get(key, key), seed) if epoch else Game(build(key, seed), seed=seed)
    cap = Captain(bot)
    cap.begin(g)
    g.bus.subscribe(ReportDelivered, lambda e: cap.feed(g, e))
    dt = dotid.follow(g, start=cap.start)
    hunts = Hunts()
    for _ in range(int(hours * 3600)):
        if g.over:
            break
        g.tick()
        cap.step(g)
        t = g.now - cap.start
        if t % HUNT_SAMPLE_S == 0:
            hunts.step(t, *hunt_sample(g))
        if t % 60 == 0 and g.knowledge.hunted(g.now):
            dt.busy(t)
    end = g.now - cap.start
    out = (g.world.boat_outcome(g.boat.id) or {}).get("outcome") or "pågår"
    th = g.scenario.theatre
    m = g.world.mission
    a = th.assignment(g.boat) if th is not None and hasattr(th, "assignment") else None
    first = {k: next((round(t / 60, 1) for t, kind in dt.events if kind == k), None) for k in ("kontakt", "telegram", "order")}
    return {"key": key, "first_min": first, "seed": seed, "bot": bot, "out": out, "hours": round(end / 3600, 2),
            "given": a.n if a is not None else 0,
            "tasks": [f"{x['kind'][0]}:{x['result']}" for x in a.done] if a is not None else [],
            "sunk": len(m.get("war_sunk", [])), "df": m.get("war_df", 0),
            "contacts": sum(1 for _, k in dt.events if k == "kontakt"),
            "chases": hunts.finish(end, out == "lost"), "lost": out == "lost",
            "dotid": dt.summary(end, boat=f"{g.boat.id} frö {seed}"),
            "wall_s": round(time.monotonic() - t_wall, 1)}


def parse(argv: list[str]) -> dict:
    a = dict(DEFAULTS)
    out, parallel, epoch = None, True, False
    rest = list(argv)
    while rest:
        x = rest.pop(0)
        if x == "--ut":
            out = rest.pop(0)
        elif x.startswith("--ut="):
            out = x.split("=", 1)[1]
        elif x == "--seriellt":
            parallel = False
        elif x == "--epok":
            epoch = True
        elif "=" in x and x.split("=", 1)[0] in (*DEFAULTS, "frö", "scenario", "botar"):
            k, v = x.split("=", 1)
            a[{"scenario": "område", "botar": "bot"}.get(k, k)] = v
        else:
            raise SystemExit(f"okänt argument: {x} (område= frön= timmar= bot= --ut FIL --seriellt)")
    seeds = parse_seeds(a["frö"], single=True) if "frö" in a else parse_seeds(a["frön"])
    return {"key": scenario_key(a["område"]), "seeds": seeds, "hours": float(a["timmar"]), "bot": a["bot"],
            "out": out, "parallel": parallel, "epoch": epoch}


def measure(args: dict) -> list[dict]:
    jobs = [(args["key"], args["bot"], s, args["hours"], args.get("epoch", False)) for s in args["seeds"]]
    if args["parallel"] and len(jobs) > 1:
        with ProcessPoolExecutor(max_workers=len(jobs)) as ex:
            return list(ex.map(run, jobs))
    return [run(j) for j in jobs]


def _chases(rows: list[dict]) -> str:
    how = Counter(e[2] for r in rows for e in r["chases"])
    return f"jakter med anfall {sum(how.values())} (undan {how['undan']}, förlorad {how['förlorad']}, pågår {how['pågår']})"


def report(rows: list[dict], args: dict, wall_s: float | None = None) -> None:
    key, hours = args["key"], args["hours"]
    outs = Counter(r["out"] for r in rows)
    print(f"{key} {args['bot']}, {len(rows)} frön, {hours:g} h"
          + (f" ({wall_s:.0f} s)" if wall_s is not None else "") + ": "
          + ", ".join(f"{k} {v}" for k, v in outs.items()))
    print(f"  uppgifter {sum(r['given'] for r in rows)} "
          f"{dict(sorted(Counter(x for r in rows for x in r['tasks']).items()))}, "
          f"sänkta {sum(r['sunk'] for r in rows)}, pejlade {sum(r['df'] for r in rows)}, "
          f"kontakter {sum(r['contacts'] for r in rows)}, {_chases(rows)}, "
          f"förluster {sum(r['lost'] for r in rows)}")
    for r in rows:
        print(f"   {r['seed']:2d} {r['out']:10s} {r['hours']:4.1f} h  uppg {r['given']} {r['tasks']}  sänkta "
              f"{r['sunk']}  kontakter {r['contacts']}  {_chases([r])}  ({r['wall_s']:.0f} s)")
        print("      första " + ", ".join(f"{k} {'–' if v is None else f'{v:.0f} min'}" for k, v in r["first_min"].items()))
    sums = [r["dotid"] for r in rows]
    tid = dotid.TID
    print(f"  dötid (speltid; väggtid i tid {tid} inom parentes, min:s):")
    for s in sums:
        print(f"   {s['boat']:14s} " + dotid.fmt(dotid.stats([s])))
    print(f"   {'ihop':14s} " + dotid.fmt(dotid.stats(sums)))
    print(f"   {'utan vikt':14s} " + dotid.fmt(dotid.stats(sums, key="gaps_strict")))
    print("   händelser: " + dotid.fmt_counts(dotid.stats(sums)))


def main(argv: list[str]) -> int:
    args = parse(argv)
    t0 = time.monotonic()
    rows = measure(args)
    report(rows, args, time.monotonic() - t0)
    if args["out"]:
        with open(args["out"], "w") as f:
            json.dump({"args": {k: v for k, v in args.items() if k != "out"}, "rows": rows}, f, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
