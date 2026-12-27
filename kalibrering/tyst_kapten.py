"""Den tysta kaptenen genom serverns egen väg in (`Area.enter`): får han det första uppdraget av staben, och när (FT3, TK1)?

Användning (från repots rot):
    uv run python kalibrering/tyst_kapten.py [hav=karibien,clyde,norska,nord3] [skede=fred,kris,krig] [vad=tyst,fore5,strax5,sent5] [frön=1-8]
        [minuter=20] [jobb=4] [rot=<en annan arbetskopia, för siffrorna före en ändring>] [visa=1] [summa=1]

Kaptenen säger bara det `vad` säger; tiderna är verkliga sekunder efter att frågan nått honom (`fore`: `tid 5` genast vid inträdet):
`tyst` ingenting, `strax` efter 5 s, `sent` efter 45 s (siffran är takten), `vaxla` 5, 1, 2, 10 och 1 med tio sekunder emellan,
`ja`/`nej` det svaret efter 8 s, `jatid`/`nejtid` `tid 5` efter 5 s och svaret efter 8, `kurs`/`maskin`/`strunt` en annan inmatning efter 20 s.
Klockan går som på servern: 0,2 verkliga sekunder i taget. Spelet slutar när
ordern kommit; med `summa=1` går det hela tiden ut, och `sum` i `rader=<fil>` är alla rapporter med sekund och text: jämför två arbetskopior."""
import hashlib
import json
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import median

KEY = "matningens-nyckel-0123456789"
STEP_S = 0.2
SAYS = {"kurs": "kurs 090", "maskin": "maskin", "strunt": "nonsens"}


def words(what: str) -> list[tuple[float, str]]:
    """(verkliga sekunder efter frågan, ordern)."""
    name, n = what.rstrip("0123456789"), what.lstrip("abcdefghijklmnopqrstuvwxyz") or "5"
    return {"strax": [(5, f"tid {n}")], "sent": [(45, f"tid {n}")], "vaxla": [(5, "tid 5"), (15, "tid 1"), (25, "tid 2"), (35, "tid 10"), (45, "tid 1")],
            "ja": [(8, "ja")], "nej": [(8, "nej")], "jatid": [(5, "tid 5"), (8, "ja")], "nejtid": [(5, "tid 5"), (8, "nej")],
            **{k: [(20, v)] for k, v in SAYS.items()}}.get(name, [])


def run(job: tuple) -> dict:
    root, area, phase, what, seed, minutes, show, whole = job
    if root not in sys.path:
        sys.path[:0] = [root, f"{root}/kalibrering"]
    from server.omrade import Area
    from sim.events import ReportDelivered
    from sim.stations.harbor_officer import OFFERS
    from varld import PHASE_W
    from sim.epok import END_W
    world = {"op": "varlden", "rev": 1, "nummer": 1, "w": PHASE_W[phase], "lage": phase, "steg": [], "nyheter": [], "slut_w": END_W, "slut_nara": False,
             "forra": None, "namn": [], "kamrater": [], "bragder": {}, "varningar": [], "odet_fran": 0.0, "odets_tal": 0}
    a = Area(area, Path(tempfile.mkdtemp()) / f"{area}.json", seed=seed, now=0.0, world=world)
    a.enter(1, KEY, offers=list(OFFERS))
    seat = a.conns[1]
    g, real, asked, asks, order, out, todo = a.room.games[seat.n], 0.0, None, 0, None, [], words(what)
    t0, first, tour = g.now, None, None
    g.bus.subscribe(ReportDelivered, lambda e: out.append((g.now - t0, e.report.type, e.report.text)))

    def say(text: str) -> None:
        a.message(1, json.dumps({"op": "command", "a": [text]}))

    if what.startswith("fore"):
        say(f"tid {what[4:] or 5}")
    seen, task = 0, g.scenario.theatre.assignment(g.boat)
    while g.now - t0 < minutes * 60 and not g.over:
        real += STEP_S
        a.touch(1)
        a.frame(real)
        for t, type, text in out[seen:]:
            if show:
                print(f"{real:7.1f} {t:5d} ×{g.time_scale} {type}: {text[:160]}")
            if type == "first.offer":
                asked, asks = asked if asked is not None else real, asks + 1
            tour = tour or (t if type == "tour.offer" else None)
        seen = len(out)
        if order is not None and not whole:
            break
        if asked is not None and todo and real - asked >= todo[0][0]:
            say(todo.pop(0)[1])
        if order is None and task.told_t is not None:
            order, first = (g.now - t0, real, None if asked is None else real - asked), bool(task.first)
    return dict(area=area, phase=phase, what=what, seed=seed, asked=asked, asks=asks, given=bool(first), order=order, tour=tour,
                sum=hashlib.sha256(json.dumps(out).encode()).hexdigest()[:12])


def seeds(text: str) -> range:
    lo, _, hi = text.rpartition("-")
    return range(int(lo or 1), int(hi) + 1)


def main() -> None:
    o = dict(x.split("=", 1) for x in sys.argv[1:])
    root = str(Path(o.get("rot", Path(__file__).resolve().parents[1])).resolve())
    jobs = [(root, a, p, w, s, float(o.get("minuter", 20)), "visa" in o, "summa" in o) for w in o.get("vad", "tyst,fore5,strax5,sent5").split(",")
            for a in o.get("hav", "karibien").split(",") for p in o.get("skede", "fred,kris,krig").split(",") for s in seeds(o.get("frön", "1-8"))]
    with ProcessPoolExecutor(int(o.get("jobb", 4))) as ex:
        rows = list(ex.map(run, jobs))
    if "rader" in o:
        Path(o["rader"]).write_text(json.dumps(rows))
    print("vad       hav       gavs   verkliga s från frågan   spelsekunder från inträdet   vanlig uppgift (spelsekunder)   frågor")

    def span(xs: list[float]) -> str:
        return f"{median(xs):.0f} ({min(xs):.0f}–{max(xs):.0f})" if xs else "–"
    for w in dict.fromkeys(j[3] for j in jobs):
        for a in dict.fromkeys(j[1] for j in jobs):
            r = [x for x in rows if (x["what"], x["area"]) == (w, a)]
            got, other = [x for x in r if x["given"]], [x for x in r if x["order"] and not x["given"]]
            print(f"{w:9} {a:9} {len(got)}/{len(r)}  {span([x['order'][2] for x in got if x['order'][2] is not None])}  {span([x['order'][0] for x in got])}  "
                  f"{len(other)}: {span([x['order'][0] for x in other])}; ingen {sum(x['order'] is None for x in r)}  {max(x['asks'] for x in r)}")
            if missed := [(x["phase"], x["seed"]) for x in r if not x["given"]]:
                print("          inte:", *(f"{p} {s}" for p, s in missed))


if __name__ == "__main__":
    main()
