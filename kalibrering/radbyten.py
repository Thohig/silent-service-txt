"""Rådbyten: hur ofta besättningen vänder på ett råd kaptenen just följt.

Kaptenens beslut 2026-12-23: råden ska stå fast (`sim/advice.py`, prioritetsordningen). Skriptet kör ja-boten (svarar
20 s efter varje förslag) eller den passiva över scenarierna och jämför varje förslag med dem som följts de senaste
tio minuterna, axel för axel (djup, fart, kurs, framdrivning):

- **vänd**: åt andra hållet än det följda rådet (minst 30 m, 3 knop eller 45°; annan motor);
- **åt samma håll**: ännu en ändring som inte vänder (djup 140 och sedan 220);
- **kedja**: nästa steg i en plan (lyssna akterut och tillbaka, grundare botten steg för steg, torpedens undanmanöver,
  ned efter sändningen, plottets ben och sonars gir om samma kontakt): räknas inte och ska inte hindras;
- av de vända: hur många som säger vad som avbryts eller varför (`data["change"]`; samma råd igen räknas inte).

Användning (från repots rot):
    uv run python kalibrering/radbyten.py [scenarier|alla] [frön] [timmar] [ja|passiv] [--spara fil.json] [--par n]

frön: antal (0 … n−1) eller `16-31`. Högst 4 processer. Den passiva följer inget: där räknas varje par av förslag som
säger emot varandra. Siffrorna i `kalibrering/HISTORIK.md` (Rådbyten).
"""
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # repots rot
import collections
import json
import random
import sys
from concurrent.futures import ProcessPoolExecutor

from sim.events import ReportDelivered
from sim.game import Game
from sim.orders import split_orders
from sim.scenario import build_scenario

ALLA = "karibien,kuba-kort,konvoj-kort,krig-kort,jagad-kort,sundet,clyde-in,arktis-kort,svansen-kort,duell-kort"
FONSTER_S = 600
JA_EFTER_S = 20
MINST = {"depth": 30.0, "speed": 3.0, "course": 45.0}
GRUND = ("nav.suggest.shoal", "nav.suggest.shoal_turn", "nav.suggest.land", "nav.suggest.chart_land")
BEN = ("plot.suggest", "sonar.suggest.astern_lost")
TORPED = ("sonar.suggest.spoil", "sonar.suggest.evade", "sonar.suggest.evade_quiet")


def axes(g: Game, order: str) -> dict:
    """Vad ordern sätter: djup, fart, kurs och framdrivning."""
    d: dict = {}
    for p in split_orders(order):
        o = g.registry.parse(p)
        for a in MINST:
            v = getattr(o, a, None)
            if isinstance(v, (int, float)) and type(o).__name__.startswith("Set"):
                d[a] = v
        w = p.split()[0].lower()
        if w in ("smygmotor", "turbin"):
            d["motor"] = w
        elif w == "stopp":
            d["speed"] = 0
    return d


def run(a):
    key, seed, hours, bot = a
    g = Game(build_scenario(key, random.Random(seed)), seed=seed)
    due: list = []
    ev: list[dict] = []

    def on(e):
        r = e.report
        if r.kind == "suggest" and r.data.get("order"):
            o = g.boat.state
            change = r.data.get("change")
            ev.append(dict(t=g.now, typ=r.type, order=r.data["order"], larm=r.alarm, ax=axes(g, r.data["order"]),
                           nu={"depth": round(o.ordered_depth), "speed": round(o.ordered_speed, 1),
                               "course": round(o.ordered_course),
                               "motor": "smygmotor" if g.boat.sys.propulsion == "electric" else "turbin"},
                           mal=r.data.get("designation"), skal=change, text=r.text, svar=None))
            due.append((g.now + JA_EFTER_S, len(ev) - 1))
    g.bus.subscribe(ReportDelivered, on)
    t0 = g.now
    for _ in range(int(hours * 3600)):
        if g.over:
            break
        g.tick()
        while due and g.now >= due[0][0]:
            _, i = due.pop(0)
            if bot == "ja" and (s := g.active_suggestion()) and s[0] == ev[i]["order"]:
                ev[i]["svar"] = g.now
                g.command("ja")
    return key, seed, (g.now - t0) / 3600, (g.world.outcome or {}).get("outcome") or "pågår", ev


def chain(a: dict, b: dict) -> bool:
    """Är b nästa steg i planen a började?"""
    x, y = a["typ"], b["typ"]
    return x == "sonar.suggest.clear_baffles" and y.startswith("sonar.baffles.") \
        or x in GRUND and y in GRUND or x in TORPED and y in TORPED \
        or x.startswith("radio.") and y == "radio.suggest.leave" \
        or x in BEN and y in BEN and a["mal"] == b["mal"] \
        or x.split(".")[0] == y.split(".")[0] in ("train", "tour", "trial")


def compare(a: dict, b: dict) -> str | None:
    """Vad b gör med rådet a: "vänd", "samma" (samma håll), "kedja" eller None (ingen ändring)."""
    out = None
    for k in a["ax"].keys() & b["ax"].keys():
        va, vb = a["ax"][k], b["ax"][k]
        if k == "motor":
            if va != vb:
                out = "vänd"
            continue
        diff = abs((va - vb + 180) % 360 - 180) if k == "course" else abs(va - vb)
        if diff < MINST[k] or k == "course" and diff <= MINST[k]:
            continue
        if k == "course" or (va - a["nu"][k]) * (vb - va) < 0:
            out = "vänd"
        elif out is None:
            out = "samma"
    return "kedja" if out is not None and chain(a, b) else out


def count(ev: list[dict], bot: str):
    """(slag, a, b) för varje förslag b mot det senaste rådet a det ändrar."""
    for i, b in enumerate(ev):
        for a in reversed(ev[:i]):
            if b["t"] - a["t"] > FONSTER_S:
                break
            if bot == "ja" and a["svar"] is None:
                continue
            if (what := compare(a, b)) is not None:
                yield what, a, b
                break


def main() -> int:
    argv = sys.argv[1:]
    opt = {f: argv[argv.index(f) + 1] for f in ("--spara", "--par") if f in argv}
    args = [x for i, x in enumerate(argv) if not x.startswith("--") and (i == 0 or argv[i - 1] not in opt)]
    keys = (ALLA if not args or args[0] == "alla" else args[0]).split(",")
    span = args[1] if len(args) > 1 else "4"
    seeds = range(int(span.split("-")[0]), int(span.split("-")[1]) + 1) if "-" in span else range(int(span))
    hours, bot = float(args[2]) if len(args) > 2 else 2.0, args[3] if len(args) > 3 else "ja"
    with ProcessPoolExecutor(4) as ex:
        rows = list(ex.map(run, [(k, s, hours, bot) for k in keys for s in seeds]))
    if "--spara" in opt:
        _Path(opt["--spara"]).write_text(json.dumps(rows, ensure_ascii=False))
    pairs: collections.Counter = collections.Counter()
    example: dict = {}
    total: collections.Counter = collections.Counter()
    print(f"{'':14s} {'h':>5s} {'råd/h':>6s} {'vända/h':>8s} {'med skäl':>8s} {'samma/h':>8s} {'kedjor':>6s}")
    for k in keys:
        R = [r for r in rows if r[0] == k]
        h = sum(r[2] for r in R) or 1.0
        c: collections.Counter = collections.Counter(n=sum(len(r[4]) for r in R))
        for r in R:
            for what, a, b in count(r[4], bot):
                c[what] += 1
                c["skäl"] += what == "vänd" and bool(b["skal"] and (b["skal"]["what"] or b["skal"]["why"]))
                if what == "vänd":
                    pairs[p := (a["typ"], b["typ"])] += 1
                    example.setdefault(p, (k, r[1], a, b))
        total += c
        total["h"] += h
        print(f"{k:14s} {h:5.1f} {c['n'] / h:6.1f} {c['vänd'] / h:8.1f} {c['skäl']:8d} {c['samma'] / h:8.1f} "
              f"{c['kedja']:6d}  {dict(sorted(collections.Counter(r[3] for r in R).items()))}")
    h = total["h"]
    print(f"{'alla':14s} {h:5.1f} {total['n'] / h:6.1f} {total['vänd'] / h:8.2f} {total['skäl']:8d} {total['samma'] / h:8.2f} "
          f"{total['kedja']:6d}  vända {total['vänd']}, åt samma håll {total['samma']}, råd {total['n']}")
    for p, n in pairs.most_common(int(opt.get("--par", 20))):
        k, s, a, b = example[p]
        print(f"{n:4d} {p[0]} -> {p[1]}  ({k} frö {s}, {a['t']} + {b['t'] - a['t']} s: '{a['order']}' -> '{b['order']}')")
        print(f"       {a['text'][:170]}\n       {b['text'][:170]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
