"""Beredskapen och stridslarmet (SL1, `sim/stations/alert.py`): när kommer de, och hur lång förvarning ger de före sjunkbomberna?

    uv run python kalibrering/stridslarm.py mät [scenarier|alla] [frön=100-107] [timmar=2] [botar=ja,passiv] --ut fil.json
    uv run python kalibrering/stridslarm.py läs fil.json [fil2.json …]

Ja-boten svarar ja på förslag efter 20 s, passiv svarar aldrig. Haven (`karibien`, `norska-varld`, `barents-varld`) mäts för sig med
frön=100-104 timmar=4. Ett anfall är de första fientliga sjunkbomberna eller torpeden inom 6 nm efter 30 min utan. Skriptet
läser sanningen, också hur lång tid ett fartyg som sades vara några minuter bort hade kvar i sanningen; det går också att köra mot en äldre version av spelet (då finns bara stridslarmen).
"""
from __future__ import annotations

import collections
import json
import math
import os
import random
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, os.environ.get("K114_ROT") or str(Path(__file__).resolve().parents[1]))
from sim.events import ReportDelivered  # noqa: E402
from sim.game import Game  # noqa: E402
from sim.scenario import build_scenario  # noqa: E402

SHORT = ("kuba", "konvoj-kort", "krig-kort", "duell-kort", "sundet", "clyde-in", "jagad-kort", "svansen-kort", "konvoj-mot")
SEAS = ("karibien", "norska-varld", "barents-varld")
STEPS = {"off.ready": "beredskap", "off.battle_stations": "stridslarm"}
CALM_S = 1800
NEAR_NM = 6.0
LOOK_BACK_S = 5400


def build(key: str, seed: int):
    try:
        return build_scenario(key, random.Random(seed))
    except KeyError:
        from sim.scenario.varld import build_world
        return build_world(key, random.Random(seed))


def run(a) -> dict:
    key, seed, hours, bot = a
    g = Game(build(key, seed), seed=seed)
    w, b = g.world, g.boat
    due: list = []
    rows: list[dict] = []
    seen: dict[int, object] = {}
    attack_t = -10**9

    def dist(o) -> float:
        s = getattr(o, "state", o)
        return math.hypot(s.x - b.state.x, s.y - b.state.y)

    def nearest() -> list | None:
        near = min(((dist(v), str(v.kind)) for v in w.contacts if v.side == "enemy" and not v.sunk), default=None)
        return near and [round(near[0], 1), near[1]]

    sonar = next(st for st in g.stations if type(st).__name__ == "SonarRoom")

    def truth(name: str) -> dict:
        """Avståndet till fartyget besättningen kallar `name`, och minuterna till 1,5 nm i farten det närmar sig nu (None: det gör det inte)."""
        v = next((v for v in w.contacts if sonar.sensor.designation_of(v.id) == name), None)
        if v is None:
            return {}
        r, a, o = dist(v), v.state, b.state
        if r < 0.05:
            return {"sant_nm": round(r, 1), "sant_min": 0.0}
        ux, uy = (o.x - a.x) / r, (o.y - a.y) / r
        va, vo = ((s.speed * math.sin(math.radians(s.course)), s.speed * math.cos(math.radians(s.course))) for s in (a, o))
        closing = (va[0] - vo[0]) * ux + (va[1] - vo[1]) * uy
        return {"sant_nm": round(r, 1), "sant_min": round(max(0.0, r - 1.5) / closing * 60, 1) if closing > 0.5 else None}

    def on(e) -> None:
        r = e.report
        if r.type in STEPS:
            tr = g.knowledge.tracks.get(r.data.get("designation", ""))
            rows.append({"e": STEPS[r.type], "t": g.now, "why": r.data.get("why", "hunted"), "near": nearest(),
                         "class": tr.classification if tr else None, "min": r.data.get("minutes"), "text": r.text,
                         "kval": None if r.quality is None else int(r.quality), **(truth(tr.designation) if tr else {})})
        if bot == "ja" and r.kind == "suggest" and r.data.get("order"):
            due.append((g.now + 20, r.data["order"]))
    g.bus.subscribe(ReportDelivered, on)
    t0 = g.now
    while not g.over and g.now - t0 < hours * 3600:
        g.tick()
        while due and g.now >= due[0][0]:
            _, order = due.pop(0)
            if (s := g.active_suggestion()) and s[0] == order:
                g.command("ja")
        torps = [v for v in w.contacts if type(v).__name__ == "Torpedo" and getattr(v, "side", "") == "enemy"]
        for kind, things in (("sjunkbomb", getattr(w, "charges", ())), ("torped", torps)):
            for x in things:
                if id(x) in seen:
                    continue
                seen[id(x)] = x             # hålls kvar: annars återanvänds id:t
                if (d := dist(x)) > NEAR_NM:
                    continue
                if g.now - attack_t > CALM_S:
                    rows.append({"e": "anfall", "t": g.now, "why": kind, "near": [round(d, 1), kind]})
                attack_t = g.now
    return {"key": key, "seed": seed, "bot": bot, "h": (g.now - t0) / 3600, "outcome": (w.outcome or {}).get("outcome"), "rows": rows}


def covered(x: dict) -> bool:
    """Rymmer det sagda (ett tal eller [tidigast, senast]) tiden fartyget hade kvar i sanningen? Ett ensamt tal: på en fjärdedel när."""
    first, last = x["min"] if isinstance(x["min"], list) else (0.75 * x["min"], 1.25 * x["min"])
    true = x["sant_min"]
    if true is None:
        return last is None or x["sant_nm"] <= 1.5
    return first - 1 <= true and (last is None or true <= last + 1)


def read(paths: list[str]) -> None:
    res = [r for p in paths for r in json.loads(Path(p).read_text())]
    h = sum(r["h"] for r in res)
    print(f"{len(res)} spel, {h:.0f} h. Utfall: " + ", ".join(
        f"{b} {dict(collections.Counter(str(r['outcome']) for r in res if r['bot'] == b))}" for b in sorted({r["bot"] for r in res})))
    attacks = [(r, x) for r in res for x in r["rows"] if x["e"] == "anfall"]
    said = [x for r in res for x in r["rows"] if x.get("min")]
    ok = sum(covered(x) for x in said)
    lasts = [(x["min"][1] if isinstance(x["min"], list) else x["min"], x) for x in said]
    far = sum(m is not None and x["sant_nm"] > 1.5 and (x["sant_min"] is None or x["sant_min"] >= 2 * m) for m, x in lasts)
    vague = [x for r in res for x in r["rows"] if x.get("kval") is not None and not x.get("min")]
    print(f"minuter sagda {len(said)}: sanningen inom det sagda {ok}, minst dubbelt så långt eller på väg bort {far}; sagt som osäkert {len(vague)}")
    for step in STEPS.values():
        calls = [(r, x) for r in res for x in r["rows"] if x["e"] == step]
        followed = sum(any(y["e"] == "anfall" and -60 <= y["t"] - x["t"] <= 2700 for y in r["rows"]) for r, x in calls)
        print(f"== {step}: {len(calls)}, {len(calls) / h:.2f}/h, följt av anfall inom 45 min {followed}")
        for kind in ("sjunkbomb", "torped"):
            waits = []
            for r, x in attacks:
                if x["why"] == kind:
                    before = [x["t"] - y["t"] for y in r["rows"] if y["e"] == step and -60 <= x["t"] - y["t"] < LOOK_BACK_S]
                    waits.append(max(before) if before else None)
            got = [q for q in waits if q is not None]
            if waits:
                print(f"   {kind}: {len(waits)} anfall, utan {waits.count(None)}, förvarning median "
                      f"{statistics.median(got) if got else '-'} s, under 5 min {sum(q < 300 for q in got)}, "
                      f"minst 10 min {sum(q >= 600 for q in got)}")
        print("   skäl", dict(collections.Counter(x["why"] for _, x in calls).most_common()))
        print("   klasser", dict(collections.Counter(x.get("class") for _, x in calls if x.get("class")).most_common(8)))
        hours = collections.defaultdict(float)
        for r in res:
            hours[r["key"]] += r["h"]
        n = collections.Counter(r["key"] for r, _ in calls)
        print("   per timme", {k: round(n[k] / v, 2) for k, v in hours.items() if v})


def main() -> None:
    what, *rest = sys.argv[1:] or ["?"]
    if what == "läs":
        return read(rest)
    if what != "mät":
        raise SystemExit(__doc__)
    out = rest[rest.index("--ut") + 1] if "--ut" in rest else "stridslarm.json"
    opts = dict(x.split("=", 1) for x in rest if "=" in x)
    named = [x for x in rest if "=" not in x and x not in ("--ut", out)]
    keys = SHORT if not named or named[0] == "alla" else tuple(named[0].split(","))
    a, _, z = opts.get("frön", "100-107").partition("-")
    jobs = [(k, s, float(opts.get("timmar", 2)), b) for k in keys for s in range(int(a), int(z or a) + 1)
            for b in opts.get("botar", "ja,passiv").split(",")]
    with ProcessPoolExecutor(int(opts.get("jobb", os.cpu_count() or 1))) as ex:
        res = list(ex.map(run, jobs))
    Path(out).write_text(json.dumps(res, ensure_ascii=False))
    read([out])


if __name__ == "__main__":
    main()
