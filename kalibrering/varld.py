"""Världspatrullen (karibien, M3): passiv bot, ja-boten och verktygsboten; beredskapen timme för timme.

Botarna är krigspatrullens (`krig.py`): ja svarar ja på förslagen 20 s efter; verktyg svarar också ja och gör det
kaptenen gör själv (periskop var 4:e min, `anfall` på konvojen i ordern, salva mot klassad transport/tanker ≤ 3 nm
med god lösning, sedan djupt bort en kvart).

Användning (från repots rot):
  uv run python kalibrering/varld.py [timmar=24] [botar=passiv,ja,verktyg] [frön=8]
  uv run python kalibrering/varld.py spara FIL timmar [frö=1] [bot=ja]     # spela, spara, läs in, spela lika länge
                                                                          # till: samma rapporter som utan avbrott?

Skriver per bot: utfallen, uppgifterna, sänkta, pejlingar, jaktgrupper, beredskapen var 3:e timme (median och
högst över fröna), tiden till första förslaget och första kontakten, och samma per frö.
"""
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # repots rot
import json
import random
import statistics
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

from sim.events import ReportDelivered
from sim.game import Game
from sim.reports import Quality
from sim.scenario import build_scenario

KEY = "karibien"
JA_EFTER_S = 20


class Captain:
    """Botarna: passiv, ja eller verktyg (se modulens text). `feed(e)` tar rapporterna, `step(g)` varje sekund."""

    def __init__(self, bot: str):
        self.bot, self.due, self.st = bot, [], {"phase": "search", "t_fire": None}
        self.first_suggest = self.first_contact = None
        self.start = 0

    def feed(self, g: Game, e) -> None:
        r = e.report
        if r.kind == "suggest" and self.first_suggest is None:
            self.first_suggest = g.now - self.start
        if r.type == "sonar.new_contact" and self.first_contact is None:
            self.first_contact = g.now - self.start
        if self.bot in ("ja", "verktyg") and r.kind == "suggest" and r.data.get("order"):
            self.due.append(g.now + JA_EFTER_S)

    def step(self, g: Game) -> None:
        if self.due and g.now >= self.due[0]:
            self.due.pop(0)
            if g.active_suggestion():
                g.command("ja")
        if self.bot != "verktyg":
            return
        from sim.stations.navigation import NavigationStation
        k, t, o, st = g.knowledge, g.now, g.boat.state, self.st
        if st["phase"] == "escape":
            if t - st["t_fire"] == 5:
                g.command("turbin, djup 200, fart 12")
                g.command(f"kurs {round((o.course + 180) % 360):03d}")
            elif t - st["t_fire"] >= 15 * 60 and not k.hunted(t):
                g.command("smygmotor, fart 4, djup 60")
                st["phase"] = "search"
            return
        if t % 240 == 0 and o.depth <= 19:
            g.command("periskop")
        if t % 300 == 150 and o.depth > 19 and not k.hunted(t):
            g.command("periskopdjup")
        if "anfall" in k.order_tasks and k.convoy and t % 120 == 0 and \
                g.station(NavigationStation).goal != "attack":
            g.command(f"anfall {k.convoy.members[0]}")
        if t % 30 == 0 and "anfall" in k.order_tasks:
            for tr in k.tracks.values():
                sol = tr.solution
                big = "trupptransport" in tr.classification or "tankfartyg" in tr.classification
                if big and tr.held and sol and sol.quality >= Quality.GOD and sol.range_nm <= 3.0 \
                        and t - sol.t < 60:
                    g.command(f"salva {tr.designation}")
                    g.command(f"salva {tr.designation}")
                    st["phase"], st["t_fire"] = "escape", t
                    break


def run(args):
    bot, seed, hours = args
    g = Game(build_scenario(KEY, random.Random(seed)), seed=seed)
    cap = Captain(bot)
    cap.start = g.now
    g.bus.subscribe(ReportDelivered, lambda e: cap.feed(g, e))
    th = g.scenario.theatre
    curve, patrols = [], []
    for _ in range(int(hours * 3600)):
        if g.over:
            break
        g.tick()
        cap.step(g)
        if (g.now - cap.start) % 3600 == 0:
            curve.append(round(th.readiness.at(g.now), 2))
            patrols.append(len([p for p in th.patrols if not p.leaving]))
    m = g.world.mission
    a = th.assignment(g.boat)
    return {
        "seed": seed, "bot": bot, "out": (g.world.outcome or {}).get("outcome") or "pågår",
        "hours": round((g.now - cap.start) / 3600, 1),
        "tasks": [f"{x['kind'][0]}:{x['result']}" for x in a.done], "given": a.n,
        "sunk": len(m.get("war_sunk", [])), "tons": sum(s["tons"] for s in m.get("war_sunk", [])),
        "df": m.get("war_df", 0), "hunts": th._hunter_n, "rises": Counter(w for _, w, _ in th.readiness.log),
        "curve": curve, "patrols": patrols, "max": max(curve, default=0.0),
        "first_suggest": cap.first_suggest, "first_contact": cap.first_contact,
        "moves": len(th.tasks), "notices": th.notice,
    }


def _min(s):
    return "–" if s is None else f"{s / 60:.0f}"


def report(rows: list[dict], hours: int) -> None:
    for b in dict.fromkeys(r["bot"] for r in rows):
        mine = [r for r in rows if r["bot"] == b]
        print(f"\n{KEY} {b}, {len(mine)} frön, {hours} h: "
              + ", ".join(f"{k} {v}" for k, v in Counter(r["out"] for r in mine).items()))
        print("  uppgifter givna:", sum(r["given"] for r in mine), " avgjorda:",
              dict(sorted(Counter(x for r in mine for x in r["tasks"]).items())))
        print("  sänkta:", sum(r["sunk"] for r in mine), "(", sum(r["tons"] for r in mine), "ton )  pejlade:",
              sum(r["df"] for r in mine), " jaktgrupper:", sum(r["hunts"] for r in mine),
              " tecken:", dict(sum((r["rises"] for r in mine), Counter())))
        print("  beredskapen (median / högst över fröna) per timme:")
        n = max(len(r["curve"]) for r in mine)
        line = []
        for h in range(n):
            vals = [r["curve"][h] for r in mine if len(r["curve"]) > h]
            line.append(f"{h + 1}h {statistics.median(vals):.1f}/{max(vals):.1f}")
        for i in range(0, len(line), 6):
            print("    " + "  ".join(line[i:i + 6]))
        print("  första förslag (min, median):", _min(statistics.median(
                  [r["first_suggest"] for r in mine if r["first_suggest"] is not None] or [None]) if any(
                  r["first_suggest"] is not None for r in mine) else None),
              " första kontakt:", _min(statistics.median(
                  [r["first_contact"] for r in mine if r["first_contact"] is not None]) if any(
                  r["first_contact"] is not None for r in mine) else None))
        for r in mine:
            print(f"   {r['seed']:2d} {r['out']:12s} {r['hours']:5.1f} h  uppg {r['given']} {r['tasks']}  "
                  f"sänkta {r['sunk']} pejl {r['df']} jakt {r['hunts']}  ber högst {r['max']:.1f}, "
                  f"patruller högst {max(r['patrols'], default=0)}  förslag {_min(r['first_suggest'])} min, "
                  f"kontakt {_min(r['first_contact'])} min")


def save_and_continue(path: str, hours: float, seed: int, bot: str) -> None:
    """Spela `hours`, spara till `path`, läs in och spela båda lika länge till: samma rapporter?"""
    g = Game(build_scenario(KEY, random.Random(seed)), seed=seed)
    cap = Captain(bot)
    g.bus.subscribe(ReportDelivered, lambda e: cap.feed(g, e))
    for _ in range(int(hours * 3600)):
        if g.over:
            break
        g.tick()
        cap.step(g)
    text = json.dumps(g.to_state(), allow_nan=False)
    _Path(path).write_text(text)
    print(f"sparat efter {hours} h ({g.clock_str()}): {len(text) / 1e3:.0f} kB i {path}")
    g2 = Game.from_state(json.loads(_Path(path).read_text()))
    cap2 = Captain(bot)
    cap2.due, cap2.st = list(cap.due), dict(cap.st)
    logs = ([], [])
    for gg, c, log in ((g, cap, logs[0]), (g2, cap2, logs[1])):
        gg.bus.subscribe(ReportDelivered, lambda e, gg=gg, c=c, log=log: (c.feed(gg, e),
                                                                           log.append((gg.now, e.report.text))))
    for _ in range(int(hours * 3600)):
        for gg, c in ((g, cap), (g2, cap2)):
            if not gg.over:
                gg.tick()
                c.step(gg)
    same = logs[0] == logs[1]
    print(f"fortsatt {hours} h till: {len(logs[0])} rapporter, {'samma' if same else 'SKILJER'}; "
          f"utfall {g.world.outcome} / {g2.world.outcome}")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "spara":
        save_and_continue(sys.argv[2], float(sys.argv[3]), int(sys.argv[4]) if len(sys.argv) > 4 else 1,
                          sys.argv[5] if len(sys.argv) > 5 else "ja")
        sys.exit(0)
    hours = int(sys.argv[1]) if len(sys.argv) > 1 else 24
    bots = (sys.argv[2] if len(sys.argv) > 2 else "passiv,ja,verktyg").split(",")
    seeds = range(1, 1 + (int(sys.argv[3]) if len(sys.argv) > 3 else 8))
    jobs = [(b, s, hours) for b in bots for s in seeds]
    with ProcessPoolExecutor() as ex:
        rows = list(ex.map(run, jobs))
    report(rows, hours)
