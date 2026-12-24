"""Ett pass mellan haven (V4, `sim/passteatern.py`): botar går igenom det, och vi ser vad det kostade.

Användning (från repots rot):
    PYTHONHASHSEED=0 uv run python kalibrering/passet.py [pass=bjorno|giuk|hela] [håll=ut,in] [skede=fred,kris,krig]
        [botar=passiv,ja,smyg,fort,rusa,ångra,verktyg] [frön=1-16] [skadad=1] [visa=1] [--ut fil.json]
    uv run python kalibrering/passet.py ihop fil.json … [frön=…] [--ut fil.json]
    uv run python kalibrering/matning_ci.py passet [samma argument]          # hela matrisen i Actions

Båten kommer in med en packning som på servern (`varld.renewed_boat`, `Sea.wake`) och spelet slutar när den lämnat passet, är
förlorad, eller efter `HOURS`. Botarna: `passiv` gör ingenting (kursen in bär den mot andra kanten, men den lämnar aldrig
passet: framme vid kanten räknas som igenom), `ja` svarar ja på varje förslag, `smyg` går i 5 knop på 200 meter med smygmotorn,
`fort` 16 knop på turbinen, `rusa` 28, `ångra` 28 tills den märker att de har den och sedan smyg och ja på besättningens förslag, `verktyg` smyger, tar navigatörens lucka och går undan när den är jagad. `skadad`: båten kommer in med
skrovet på 60 % och en skadad propelleraxel. `hörd`: av hydrofonlinjen (sanning).

`pass=hela`: hela vägen Barents–Clyde (`ut`) eller tillbaka (`in`) genom båda passen i följd, med samma båt: skadorna så långt
besättningen hinner laga dem under halvorna till sjöss (`overfart.mend`), vapnen, och är den hörd i det första är den väntad i
det andra. Norska havet emellan spelas inte. En rad per resa: `hörd`, `jagad`, `anfall` och `lucka` i något av passen, tiden är båda."""
import os

for _k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):      # en process per kärna: inga trådar till i varje
    os.environ.setdefault(_k, "1")

import json  # noqa: E402
import random  # noqa: E402
import statistics  # noqa: E402
import sys  # noqa: E402
from collections import Counter  # noqa: E402
from concurrent.futures import ProcessPoolExecutor  # noqa: E402
from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "kalibrering")]

from varld import JA_EFTER_S, PHASE_W, Hunts, hunt_sample, parse_seeds  # noqa: E402

from sim.area import AREAS  # noqa: E402
from sim.epok import END_W  # noqa: E402
from sim.events import ReportDelivered  # noqa: E402
from sim.game import Game  # noqa: E402
from sim.overfart import at_edge, into, leg, mend  # noqa: E402
from sim.scenario.inpassering import condition, pack  # noqa: E402
from sim.scenario.varld import renewed_boat, world_patrol_room  # noqa: E402
from sim.sea import Sea  # noqa: E402

HOURS = 9
WAYS = {"bjorno": {"ut": ("nord3", "norska"), "in": ("norska", "nord3")},
        "giuk": {"ut": ("norska", "clyde"), "in": ("clyde", "norska")}}
WHOLE = "hela"
BOTS = ("passiv", "ja", "smyg", "fort", "rusa", "ångra", "verktyg")
PHASES = ("fred", "kris", "krig")


def bag_of(key: str, frm: str, to: str, damaged: bool = False) -> dict:
    """Packningen från det förra havet (`inpassering.pack`), för en hel eller skadad båt med full last."""
    health = {"propulsion": 0.55, "sonar": 0.8} if damaged else {}
    return {"from": frm, "to": key, "final": to, "mode": None, "hours": 12.0, "detected": False, "seed": 1, "name": "B-59",
            "hull": 0.6 if damaged else 1.0, "health": health, "cap": dict(health), "eroded_db": 0.0, "sea_h": 30.0,
            "fired": 0, "bound": None, "armament": None, "asked": False}


def pass_game(key: str, seed: int, way: str = "ut", phase: str = "fred", damaged: bool = False,
              bag: dict | None = None) -> Game:
    """Passet som servern öppnar det i läget `phase`, med en båt som just gått in (`bag`: dess packning, annars `bag_of`)."""
    w = PHASE_W[phase]
    state = {"w": w, "lage": phase, "steg": [], "slut_w": END_W, "nyheter": [], "namn": [], "slut_nara": False}
    scs = world_patrol_room(random.Random(seed), AREAS[key], boats=4, epoch=True, state=state)
    sea = Sea(scs[0].world)
    games = [Game(sc, seed=seed, sea=sea) for sc in scs]
    for n in range(len(games)):
        sea.rest(n)
    boat, sc = renewed_boat(scs[0], random.Random(f"in:{seed}"), 0, old=games[0].boat,
                            arrival=bag or bag_of(key, *WAYS[key][way], damaged))
    g = sea.renew(0, boat, lambda: Game(sc, seed=seed, sea=sea), idle=True)
    sea.wake(0, fresh=True)
    return g


class Bot:
    def __init__(self, kind: str):
        self.kind, self.due, self.evading = kind, [], False

    def feed(self, g: Game, r) -> None:
        if r.kind == "suggest" and r.data.get("order") and self.kind != "passiv":
            self.due.append((g.now + JA_EFTER_S, r.type))

    def start(self, g: Game) -> None:
        if self.kind in ("smyg", "verktyg"):
            g.command("smygmotor, djup 200, fart 5")
        elif self.kind == "fort":
            g.command("turbin, djup 100, fart 16")
        elif self.kind in ("rusa", "ångra"):
            g.command("turbin, djup 100, fart 28")

    def step(self, g: Game) -> None:
        if self.kind == "ångra" and not self.evading and g.knowledge.hunted(g.now):
            self.evading, self.due = True, []
            g.command("smygmotor, fart 5, djup 200")
        if self.due and g.now >= self.due[0][0]:
            _, typ = self.due.pop(0)
            sug = g.active_suggestion()
            own = typ.startswith("passage.") and typ != "passage.suggest.quiet"
            if sug and (self.kind in ("ja", "verktyg") or self.kind == "ångra" and self.evading or own and typ != "passage.suggest.gap"):
                if not (self.kind == "verktyg" and g.knowledge.hunted(g.now) and ("turbin" in sug[0] or "djup 60" in sug[0])):
                    g.command("ja")
        if self.kind == "verktyg" and g.now % 30 == 0:
            k, s, o = g.knowledge, g.boat.sys, g.boat.state
            if k.hunted(g.now):
                if not self.evading:
                    self.evading = True
                    g.command("smygmotor, fart 3, djup 220")
                elif s.propulsion == "turbine" or o.ordered_speed > 4:
                    g.command("smygmotor, fart 3")
            elif self.evading:
                self.evading = False
                g.command("smygmotor, fart 5, djup 200")


def run(job) -> dict:
    """Ett pass, eller hela vägen (`WHOLE`): raden för tabellen."""
    key, way, phase, kind, seed, damaged, show = job
    if key != WHOLE:
        return play(*job)[0]
    row, bag = None, None
    for k in (WAYS if way == "ut" else reversed(WAYS)):
        if bag is not None:                         # genom Norska havet, och in i nästa pass
            frm, to = WAYS[k][way]
            trip = into(frm, to, bag["detected"], random.Random(f"{seed}:{k}"))
            bag = {**bag, **trip, "health": mend(bag["health"], bag["cap"], trip["hours"])}
        r, bag = play(k, way, phase, kind, seed, damaged, show, bag)
        if row is None:
            row = r
        else:
            row = {**r, "min": row["min"] + r["min"], "nm": row["nm"] + r["nm"], "first": row["first"],
                   **{x: row[x] + r[x] for x in ("ground", "attacks", "gap")}, **{x: row[x] or r[x] for x in ("heard", "known", "chased")}}
        if bag is None:                             # sänkt, eller inte igenom
            break
    return {**row, "key": key}


def play(key: str, way: str, phase: str, kind: str, seed: int, damaged: bool, show: bool,
         arrival: dict | None = None) -> tuple[dict, dict | None]:
    """Botens väg genom ett pass: raden, och packningen när båten kommit igenom."""
    g = pass_game(key, seed, way, phase, damaged, arrival)
    bot, seen, t0 = Bot(kind), {"first": None, "gap": 0, "types": Counter()}, g.now

    def heard(e):
        r = e.report
        bot.feed(g, r)
        seen["types"][r.type] += 1
        if seen["first"] is None and g.now - t0 > 60 and (r.type in ("sonar.new_contact", "sonar.ping") or r.kind == "suggest"):
            seen["first"] = g.now - t0
        seen["gap"] += r.type in ("passage.suggest.gap", "passage.gap")
        if show:
            print(f"{seed} {g.clock_str()} {r.kind[:3]} {r.type} | {r.text[:260]}")
    g.bus.subscribe(ReportDelivered, heard)
    bot.start(g)
    way_out, th, hunts, stops, run_nm, last = leg(key, WAYS[key][way][1]), g.scenario.theatre, Hunts(), 0, 0.0, None
    while g.now - t0 < HOURS * 3600 and not g.over:
        g.tick()
        bot.step(g)
        o = g.boat.state
        run_nm += o.speed / 3600
        stop = g.boat.sys.hull_stop
        if stop is not None and stop[2] == "bottom" and (last is None or stop[0] - last > 300):
            stops += 1
        last = stop[0] if stop is not None else last
        if (g.now - t0) % 10 == 0:
            hunts.step(g.now - t0, *hunt_sample(g))
        if kind == "passiv" and at_edge(way_out, o.x, o.y, g.world.size_nm):
            break
    out = (g.world.boat_outcomes.get(g.boat.id) or g.world.outcome or {}).get("outcome")
    out = out or ("igenom" if kind == "passiv" and at_edge(way_out, g.boat.state.x, g.boat.state.y, g.world.size_nm) else "kvar")
    chases = hunts.finish(g.now - t0, out == "lost")
    h = th.heard.get(g.boat.id)
    bag = None
    if out == "transferred":
        bag = pack(g)
    elif out == "igenom":                           # den passiva lämnar aldrig passet själv: som om den gjort det
        bag = {**condition(g, g.now, 12.0), "detected": th.detected(g.world, g.boat)}
    row = {"key": key, "way": way, "phase": phase, "bot": kind, "seed": seed, "damaged": damaged,
            "out": "igenom" if out == "transferred" else out, "min": (g.now - t0) / 60, "nm": run_nm, "ground": stops,
            "heard": h is not None, "at_nm": round(h.x, 1) if h else None, "known": th.detected(g.world, g.boat),
            "chased": g.boat.id in th.chased, "attacks": len(chases), "gap": seen["gap"], "first": seen["first"],
            "hull": round(g.boat.sys.hull, 2)}
    return row, bag


def table(rows: list[dict]) -> str:
    out = [f"{'pass':7}{'håll':5}{'läge':5}{'bot':9}{'n':>3} {'förlorad':>8} {'kvar':>5} {'grund':>5} {'hörd':>6} {'jagad':>6} "
           f"{'anfall':>6} {'lucka':>5} {'minuter (tid 10)':>17} {'sjömil':>6} {'första min':>10}"]
    keys = sorted({(r["key"], r["way"], PHASES.index(r["phase"]), BOTS.index(r["bot"]), r["damaged"]) for r in rows})
    for key, way, p, b, dam in keys:
        s = [r for r in rows if (r["key"], r["way"], r["phase"], r["bot"], r["damaged"]) == (key, way, PHASES[p], BOTS[b], dam)]
        n = len(s)
        mins = [r["min"] / 10 for r in s if r["out"] == "igenom"] or [0.0]
        first = [HOURS * 60 if r["first"] is None else r["first"] / 60 for r in s]
        out.append(f"{key:7}{way:5}{PHASES[p]:5}{BOTS[b] + ('*' if dam else ''):9}{n:3} {sum(r['out'] == 'lost' for r in s):8} "
                   f"{sum(r['out'] not in ('lost', 'igenom') for r in s):5} {sum(r['ground'] for r in s):5} "
                   f"{100 * sum(r['heard'] for r in s) / n:5.0f}% {100 * sum(r['chased'] for r in s) / n:5.0f}% "
                   f"{sum(r['attacks'] > 0 for r in s):6} {sum(r['gap'] > 0 for r in s):5} "
                   f"{statistics.median(mins):7.0f} ({min(mins):.0f}–{max(mins):.0f}) {statistics.median(r['nm'] for r in s):6.0f} "
                   f"{statistics.median(first) / 10:4.1f}, {max(first) / 10:.1f}")
    lost = [f"{r['way']}/{r['phase']}/{r['bot']} frö {r['seed']}" for r in rows if r["out"] == "lost"]
    odd = [f"{r['way']}/{r['phase']}/{r['bot']} frö {r['seed']}: {r['out']}" for r in rows if r["out"] not in ("lost", "igenom")]
    return "\n".join(out + (["förlorade: " + ", ".join(lost)] if lost else []) + (["annat: " + ", ".join(odd[:20])] if odd else [])
                     + ["(* skadad båt; första min: första kontakten, pingen eller förslaget i tid 10, median och högst)"])


def seeds_of(o: dict) -> list[int]:
    """`frö=9` är bara 9 (ett jobb i Actions), `frön=9` är 1–9."""
    return parse_seeds(o["frö"], single=True) if "frö" in o else parse_seeds(o.get("frön", "1-16"))


def main() -> int:
    a, out = sys.argv[1:], None
    if "--ut" in a:
        i = a.index("--ut")
        out = Path(a[i + 1])
        del a[i:i + 2]
    o = dict(x.split("=", 1) for x in a if "=" in x and not x.endswith(".json"))
    seeds = seeds_of(o)
    missing: list[int] = []
    if a[:1] == ["ihop"]:
        rows = [r for f in a[1:] if f.endswith(".json") for r in json.loads(Path(f).read_text())]
        missing = sorted(set(seeds) - {r["seed"] for r in rows}) if "frön" in o else []
    else:
        show = o.get("visa") == "1"
        jobs = [(o.get("pass", "bjorno"), way, phase, bot, seed, o.get("skadad") == "1", show)
                for way in o.get("håll", "ut,in").split(",") for phase in o.get("skede", ",".join(PHASES)).split(",")
                for bot in o.get("botar", ",".join(BOTS)).split(",") for seed in seeds]
        if show:
            rows = [run(j) for j in jobs]
        else:
            with ProcessPoolExecutor() as ex:
                rows = list(ex.map(run, jobs))
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(rows))
    print(table(rows))
    if missing:
        print(f"saknas: frö {', '.join(map(str, missing))}", file=sys.stderr)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
