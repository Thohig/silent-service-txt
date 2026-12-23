"""Hytten (H1, H2): starpom med varje direktiv, mot starpom utan direktiv, i världens hav.

Kaptenen lämnar över direkt och är i hytten med direktivet, och låter tiden gå till sambandet. Ringer starpom svarar han
och säger ja. Kallas han till centralen är han ja-bot där tills det varit lugnt i tio minuter, och går sedan tillbaka och
ger direktivet igen.

    uv run python kalibrering/hytten.py [hav=clyde-varld,norska-varld] [skede=kris,krig] [frön=16] [timmar=4]
                                        [direktiv=inget,posten,…] [kärnor=4] [spara=fil]

Per direktiv: förlorade båtar, tiden jagad, kallelser till centralen, ringningar, hur direktivet följdes (nedan) och
tiden: hur många val som nåddes, och hur många som gick förbi (ska vara 0).
  posten       båtar som kom fram, och hur mycket närmare posten de andra kom (sjömil), av dem som hade en post
  patrullera   andel av tiden inom AREA_NM + 2 sjömil från mitten
  följ         andel av tiden som navigatören följer, av tiden kontakten hörs
  håll undan   medianavståndet (plottets) till närmaste möjliga fiende
  tyst … snabb medianfarten
"""
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # repots rot
import json
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from kalibrering.varld import epoch_game
from sim.events import ReportDelivered
from sim.geo import distance
from sim.reports import Quality
from sim.scenario.varld import WORLD_SCENARIOS
from sim.stations.cabin import STOP_S
from sim.stations.directives import AREA_NM
from sim.stations.navigation import NavigationStation
from sim.stations.starpom import FirstOfficer

ALL = ("inget", "posten", "patrullera", "följ", "håll undan", "tyst", "normal", "snabb")
CALM_S, JA_S = 600, 20


def run(args):
    area, phase, seed, hours, what = args
    g = epoch_game(WORLD_SCENARIOS[area], seed, phase=phase)
    xo, nav, k = g.station(FirstOfficer), g.station(NavigationStation), g.knowledge
    n = {"danger": 0, "ring": 0, "hunted": 0, "cabin": 0, "reached": 0, "passed": 0, "fast_late": 0}
    speeds, near, dist, inside, follow, held = [], [], [], [], 0, 0
    first = last = None
    arrived = False

    def on(e):
        t = e.report.type
        n["danger"] += t == "xo.danger"
        n["ring"] += t == "xo.ring"
        n["reached"] += t == "cabin.reached"
    g.bus.subscribe(ReportDelivered, on)

    def directive():
        if what in ("inget", "följ"):
            return
        g.command(f"direktiv {what}")

    def into():
        g.command("gå hytten")
        directive()
        g.command("tid till samband")

    into()
    calm_t, target = g.now, None
    end = g.now + int(hours * 3600)
    while g.now < end and not g.over:
        if xo.spool is not None and xo.spool.t is not None:
            target = xo.spool.t
        g.tick()
        # tiden ska vara 1× i tid före målet, aldrig efter
        if xo.spool is not None and not xo.spool.paused and target is not None and g.now > target:
            n["passed"] += 1
            target = None
        if target is not None and target - STOP_S < g.now <= target and g.time_scale > 1 and xo.spool is not None \
                and xo.spool.t == target:
            n["fast_late"] += 1
        now, hunted = g.now, k.hunted(g.now)
        n["hunted"] += hunted
        if hunted or k.torpedo_alarm(now):
            calm_t = now
        if xo.in_command:
            n["cabin"] += 1
            if xo.ring_t is not None and now - xo.ring_t >= 5:
                g.command("svara")
            elif xo._decision() and now % JA_S == 0:
                g.command("ja")
            elif xo.ring_t is None and (xo.spool is None or xo.spool.paused) and now % 30 == 0 and not hunted:
                g.command("fortsätt" if xo.spool is not None else "tid till samband")
        else:
            sug = g.active_suggestion()
            if sug is not None and now - sug[2] >= JA_S:
                g.command("ja")
            elif now - calm_t >= CALM_S and sug is None:
                into()
                calm_t = now
        if now % 30:
            continue
        if what == "följ" and xo.in_command and xo.directives.task != "follow":
            tr = next((t for t in k.tracks.values() if t.held and t.last_bearing is not None and not t.benign and not t.friendly
                       and t.solution is not None and t.solution.quality >= Quality.OSAKER), None)
            if tr is not None:
                g.command(f"direktiv följ {tr.designation}")
        if hunted or not xo.in_command:
            continue
        speeds.append(g.boat.state.ordered_speed)
        r = [t.solution.range_nm for t in k.tracks.values() if t.threat and t.solution is not None]
        if r:
            near.append(min(r))
        d = xo.directives
        if d.task == "follow" and (tr := k.track(d.designation)) is not None and tr.held:
            held += 1
            follow += nav.goal == "follow"
        if d.task == "area" and d.centre is not None:
            inside.append(distance(*nav.position_estimate(), *d.centre) <= AREA_NM + 2)
            arrived = arrived or what == "posten"
        if what == "posten" and d.task == "post" and k.task_place in k.waypoints:
            last = distance(*nav.position_estimate(), *k.waypoints[k.task_place].at(now))
            first = last if first is None else first
    out = (g.world.boat_outcome(g.boat.id) or {}).get("outcome")
    return {"what": what, "area": area, "phase": phase, "seed": seed, **n, "lost": out == "lost", "hours": g.now / 3600,
            "speed": statistics.median(speeds) if speeds else None, "near": statistics.median(near) if near else None,
            "inside": inside, "follow": (follow, held), "post": None if first is None and not arrived else (arrived, first, last)}


def kept(what, rows) -> str:
    med = lambda key: statistics.median([r[key] for r in rows if r[key] is not None] or [0])      # noqa: E731
    if what == "posten":
        p = [r["post"] for r in rows if r["post"]]
        closer = [a - b for ok, a, b in p if not ok]
        return f"framme {sum(ok for ok, *_ in p)} av {len(p)}, de andra närmare {statistics.median(closer or [0]):.1f} nm"
    if what == "patrullera":
        i = [x for r in rows for x in r["inside"]]
        return f"inom området {100 * sum(i) / max(1, len(i)):.0f} %"
    if what == "följ":
        f, h = (sum(r["follow"][j] for r in rows) for j in (0, 1))
        return f"följer {100 * f / max(1, h):.0f} % av {h / 120:.1f} h"
    return f"fart {med('speed'):.0f} kn, närmaste {med('near'):.1f} nm"


def main() -> None:
    opt = dict(a.split("=", 1) for a in sys.argv[1:])
    areas = opt.get("hav", "clyde-varld,norska-varld").split(",")
    phases = opt.get("skede", "kris,krig").split(",")
    whats = opt["direktiv"].split(",") if "direktiv" in opt else ALL
    jobs = [(a, p, s, float(opt.get("timmar", 4)), w) for a in areas for p in phases for w in whats
            for s in range(1, int(opt.get("frön", 16)) + 1)]
    # spara=fil: en rad per båt när den är klar, och nästa körning med samma fil gör bara resten
    saved = Path(opt["spara"]) if "spara" in opt else None
    done = {}
    if saved is not None and saved.exists():
        done = {tuple(d["jobb"]): d["rad"] for d in map(json.loads, saved.read_text().splitlines())}
    left = [j for j in jobs if j not in done]
    with ProcessPoolExecutor(int(opt.get("kärnor", 4))) as ex:
        for f in as_completed(running := {ex.submit(run, j): j for j in left}):
            done[running[f]] = f.result()
            if saved is not None:
                with saved.open("a") as out:
                    print(json.dumps({"jobb": running[f], "rad": f.result()}, ensure_ascii=False), file=out)
    rows = [done[j] for j in jobs]
    for a in areas:
        for p in phases:
            print(f"\n{a} {p}")
            for w in whats:
                rs = [r for r in rows if (r["area"], r["phase"], r["what"]) == (a, p, w)]
                hours = sum(r["cabin"] for r in rs) / 3600
                print(f"  {w:11} förlorade {sum(r['lost'] for r in rs)}/{len(rs)} {[r['seed'] for r in rs if r['lost']]}, jagad "
                      f"{sum(r['hunted'] for r in rs) / 60 / len(rs):.0f} min/båt, till centralen {sum(r['danger'] for r in rs)}, "
                      f"ringt {sum(r['ring'] for r in rs) / max(hours, 0.1):.1f}/h; {kept(w, rs)}; tiden: nådd "
                      f"{sum(r['reached'] for r in rs)}, förbi {sum(r['passed'] for r in rs)}, för fort {sum(r['fast_late'] for r in rs)}")


if __name__ == "__main__":
    main()
