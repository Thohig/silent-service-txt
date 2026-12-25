"""Rapporterna och krisen (RA3, RA4): kommer kriget oftare eller tidigare, och förloras fler båtar, med lägesbilden och bevisen än utan?

  uv run python kalibrering/krislaget.py haven [timmar=8] [frön=1-3] [hav=karibien,clyde,nord3,norska] [skede=fred,kris,krig] [kaptener=6]
      [medbatar=0] [processer=3]
      # ja-kaptener i samma hav, spelat två gånger från samma frö: utan (som före RA3 och RA4) och med; `medbatar`: så många
      # medbåtar bredvid dem (`kaptener=1 medbatar=3`: en ensam kapten)
  uv run python kalibrering/krislaget.py varlden [frön=1-200] [bevis=0.5]
      # lobbyns läge (`server/varldslaget.py`) i hela epoken med tolv kaptener som skjuter olika ofta; `bevis` per kapten och dygn

`matning_ci.py krislaget` kör `haven` i Actions, ett frö per jobb.
`haven` säger det botarna gör (ja-boten skjuter aldrig i fred: vapen föreslås aldrig), och `varlden` svarar på kriget: skotten är
desamma med och utan bevis, så skillnaden är bara bevisen."""
import json
import os
import random
import statistics
import sys
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))



def _without() -> None:
    from sim.campaign import WorldTheatre
    WorldTheatre._picture_step = lambda self, world, friends, first: []
    WorldTheatre._picture_tell = lambda self, world, boat, a: None
    WorldTheatre._evidence_step = lambda self, world: None


def _keep_reports() -> list:
    """Allt i rapporterna som lägesbilden räknar med, för att pröva dess gränser i efterhand: [(båten, tiden, [(slag, x, y, kurs, fart, σ)])]."""
    from sim.campaign import WorldTheatre
    from sim.lagesbilden import _convoy
    rows, step = [], WorldTheatre._picture_step

    def keep(self, world, friends, first):
        for sent, truth in zip(world.mission.get("reports", [])[first:self._relayed], world.mission.get("report_truth", [])[first:self._relayed]):
            bid = truth.get("boat")
            seen = [r for c in sent.contacts if (r := self._relayed_contact(world, friends, bid, sent.t, c)) is not None]
            seen = seen if sent.convoy is None else [_convoy(bid, sent.t, sent.convoy), *seen]
            rows.append((bid, sent.t, [(r.what, r.x, r.y, r.course, r.speed, r.sigma) for r in seen]))
        return step(self, world, friends, first)
    WorldTheatre._picture_step = keep
    return rows


def sea_run(job) -> dict:
    area, phase, seed, hours, captains, crew, on = job
    if not on:
        _without()
    reported = _keep_reports()
    from skytt import Answer
    from kalibrering import medbatar
    from varld import epoch_game
    from sim.events import ReportDelivered, SituationReported
    g0 = epoch_game(area, seed, 8 if crew else captains + 1, phase)
    sea, w = g0.sea, g0.world
    for n in range(1, captains):
        sea.wake(n, fresh=True)
    games, caps = sea.games[:captains], [Answer("ja") for _ in range(captains)]
    for g, c in zip(games, caps):
        g.bus.subscribe(ReportDelivered, lambda e, g=g, c=c: c.feed(g, e))
    rigg = medbatar.Rigg(g0, crew, seed, first=captains) if crew else None
    th, high, pictures, told = w.spawners[0], 0.0, set(), Counter()
    for g in games:
        g.bus.subscribe(SituationReported, lambda e, b=g.boat.id: told.update([b]))
    for _ in range(int(hours * 3600)):
        for g, c in zip(games, caps):
            if not g.over:
                g.tick()
                c.step(g)
        if rigg is not None:
            rigg.step()
        if all(g.over for g in games):
            break
        if w.time % 600 == 0:
            high = max(high, th.readiness.at(w.time))
            pictures |= {(s.area.n, s.version) for s in th.picture.areas}
    outs = [(w.boat_outcome(g.boat.id) or {}).get("outcome") or "pågår" for g in games]
    return {"key": (area, phase, on), "outs": outs, "sent": len(w.mission.get("reports", [])), "pictures": len(pictures),
            "told": sum(told.values()), "saw": len(told), "reported": reported, "seed": seed,
            "proofs": len(w.epoch.evidence), "calm": sum(c for _, c in w.epoch.evidence), "high": high,
            "war": w.epoch.phase == "krig", "h": sum(min(w.time, hours * 3600) for g in games) / 3600}


def seas(a: dict) -> None:
    jobs = [(ar, ph, s, float(a["timmar"]), int(a["kaptener"]), int(a["medbatar"]), on) for ar in a["hav"].split(",") for ph in a["skede"].split(",") for s in _seeds(a["frön"])
            for on in (False, True)]
    with ProcessPoolExecutor(int(a["processer"]), max_tasks_per_child=1) as ex:
        rows = []
        for r in ex.map(sea_run, jobs):
            rows.append(r)
            print({k: v for k, v in r.items() if k != "reported"}, file=sys.stderr, flush=True)
    if a["ut"]:
        Path(a["ut"]).parent.mkdir(parents=True, exist_ok=True)
        Path(a["ut"]).write_text(json.dumps(rows, ensure_ascii=False))
    table(rows)


def table(rows: list[dict]) -> None:
    print("| hav, skede | | båttimmar | rapporter | lägesbilder | hörda av kaptenerna | bevis (lugnande) | krig | högsta beredskap (median) | slut |")
    for key in dict.fromkeys(tuple(r["key"]) for r in rows):
        rs = [r for r in rows if tuple(r["key"]) == key]
        n = lambda k: sum(r[k] for r in rs)         # noqa: E731
        print(f"| {key[0]}, {key[1]} | {'med' if key[2] else 'utan'} | {n('h'):.0f} | {n('sent')} | {n('pictures')} | {n('told')} (av {n('saw')} av {sum(len(r['outs']) for r in rs)} båtar) | {n('proofs')} ({n('calm')}) "
              f"| {n('war')} av {len(rs)} | {statistics.median(r['high'] for r in rs):.2f} | {dict(Counter(o for r in rs for o in r['outs']))} |")


def world_run(job) -> tuple:
    """En epok i lobbyn: (tiden till krig i dygn eller None, tiden till kris). Skotten dras före bevisen, ur en egen ström."""
    seed, shots, proofs, calm = job
    from server.omrade import WORLD_AREAS
    from server.varldslaget import WorldState
    from sim.epok import AGREEMENT_W, CRISIS, WAR
    rs, rp = random.Random(f"skott:{seed}"), random.Random(f"bevis:{seed}")
    step, keys = 600, list(WORLD_AREAS)[:4]
    with tempfile.TemporaryDirectory() as d:
        ws = WorldState(d, WORLD_AREAS)
        ws._saved = lambda: True
        ws.fate_w = 10**9                           # bara det spelarna tippar, inte kriget som kommer av sig självt (UT7, `utbrottet.py`)
        war = crisis = None
        n = 0
        for w in range(step, AGREEMENT_W, step):
            frames = {k: [] for k in keys}
            for c in range(12):
                hit, heavy = rs.random() < shots * step / 86400, rs.random() < 0.15
                proof, kind = rp.random() < proofs * step / 86400, rp.random() < calm
                n += 1
                if hit:
                    frames[keys[c % 4]].append({"id": f"s{n}", "rev": 1, "slag": "skott", "bat": f"B-{c}", "kapten": str(c),
                                                "vikt": 2 if heavy else 1, "skott": 1, "sankt": int(heavy)})
                if proof:
                    frames[keys[c % 4]].append({"id": f"b{n}", "rev": 1, "slag": "kamrat", "bat": f"B-{c}", "vad": "bevis",
                                                "fartyg": "lugnar" if kind else "skärper", "nr": ""})
            for k in keys:
                ws.heard(k, {"nummer": ws.number, "w": w, "handelser": frames[k]})
            crisis = w if crisis is None and ws.phase == CRISIS else crisis
            if ws.phase == WAR:
                war = w
                break
    return war and war / 86400, crisis and crisis / 86400


def world(a: dict) -> None:
    seeds, rate = _seeds(a["frön"]), float(a["bevis"])
    print("| skott per kapten och dygn | bevis per kapten och dygn | krig | dygn till krig (median) | dygn till kris (median) | tidigare krig än utan bevis |")
    with ProcessPoolExecutor(int(a["processer"])) as ex:
        for shots in (0.05, 0.1, 0.2, 0.5):
            before = []
            for proofs, calm in ((0.0, 0.7), (rate, 0.7), (4 * rate, 1.0), (4 * rate, 0.0)):
                rows = list(ex.map(world_run, [(s, shots, proofs, calm) for s in seeds], chunksize=10))
                before = before or rows                 # raden utan bevis är först
                sooner = sum(bool(w) and (not b or w < b) for (w, _), (b, _) in zip(rows, before))
                wars, crises = [w for w, _ in rows if w], [c for _, c in rows if c]
                med = lambda v: f"{statistics.median(v):.1f}" if v else "–"       # noqa: E731
                print(f"| {shots} | {proofs:g}{', bara skärpande' if not calm else ', bara lugnande' if calm == 1 else ''} | {len(wars)} av {len(rows)} | {med(wars)} | {med(crises)} | {sooner} |",
                      flush=True)


def _seeds(text: str) -> list[int]:
    return [s for p in text.split(",") for s in (range(int(p.split("-")[0]), int(p.split("-")[1]) + 1) if "-" in p else (int(p),))]


if __name__ == "__main__":
    mode, argv = (sys.argv[1:2] or ["haven"])[0], sys.argv[2:]
    if "--ut" in argv:                              # i Actions (`matning_ci.py krislaget`)
        i = argv.index("--ut")
        argv[i:i + 2] = [f"ut={argv[i + 1]}"]
    argv = [x.replace("frö=", "frön=", 1) if x.startswith("frö=") else x for x in argv]
    a = {"timmar": "8", "frön": "1-200" if mode == "varlden" else "1-3", "hav": "karibien,clyde,nord3,norska", "skede": "fred,kris,krig", "kaptener": "6", "medbatar": "0", "processer": str(min(4, os.cpu_count() or 3)) if os.environ.get("CI") else "3",
         "bevis": "0.5", "ut": ""} | dict(x.split("=", 1) for x in argv if "=" in x)
    if mode == "ihop":
        done = [json.loads(Path(f).read_text()) for f in argv if "=" not in f]
        table([r for rows in done for r in rows])
        Path(a["ut"]).write_text(json.dumps(done, ensure_ascii=False)) if a["ut"] else None
        sys.exit(f"{len(_seeds(a['frön'])) - len(done)} frön saknas" if len(done) < len(_seeds(a["frön"])) else 0)
    world(a) if mode == "varlden" else seas(a)
