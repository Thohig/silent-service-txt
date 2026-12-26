"""Råden ända fram till skottet (AN1): en kapten som följer råden får ett anfall i krig, och vi ser om det blir ett skott.

Användning (från repots rot):
    PYTHONHASHSEED=0 uv run python kalibrering/anfallsrad.py [hav=karibien,norska] [frön=1-15] [timmar=3] [kärnor=1] [visa=1] [ut=FIL]
    … mot=<commit>                                                            # också på den commiten, samma hav och frön, parat
    uv run python kalibrering/anfallsrad.py jämför FÖRE.json EFTER.json       # samma hav och frön, parat
    uv run python kalibrering/matning_ci.py anfall frön=201-245 mot=<commit>  # i GitHub Actions, delat på tio jobb

Staben lägger ut konvojen runt båten (upplägget `konvoj`) och båten har ordern från början. Boten svarar ja på varje råd 20 s efter
och på torpedrummets frågor. Det enda han gör själv är skottet, när plottet har ett stort fartyg med god lösning inom `GOOD_NM` eller
osäker inom `FAIR_NM` och båten ligger så att det går (djupet och farten är rådens sak). Han vet bara det besättningen sagt."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "kalibrering")]

from varld import HUNT_SAMPLE_S, Captain, epoch_game, hunt_sample  # noqa: E402

from sim.events import ReportDelivered  # noqa: E402
from sim.reports import Quality  # noqa: E402
from sim.stations.officer import is_big_ship  # noqa: E402
from sim.stations.torpedo_room import MAX_LAUNCH_DEPTH, MAX_LAUNCH_SPEED  # noqa: E402

GOOD_NM, FAIR_NM = 4.5, 3.0
SALVO_EVERY_S, SALVOS = 45, 3
AFTER_S = 40 * 60               # så länge spelar vi vidare efter att uppdraget avgjorts, för förlusterna
ASKS = ("torp.confirm", "torp.long_shot", "torp.too_close", "torp.neutral")


class Shooter(Captain):
    """Ja-boten som också skjuter."""

    def __init__(self):
        super().__init__("ja")
        self.answer_t, self.last, self.salvos, self.over = None, -10**9, 0, False

    def feed(self, g, e):
        super().feed(g, e)
        if e.report.type in ASKS:
            self.answer_t = g.now + 4

    def step(self, g):
        if self.answer_t is not None and g.now >= self.answer_t:
            self.answer_t = None
            if g.active_question():
                g.command("ja")
        super().step(g)
        st = g.boat.state
        if self.over or self.salvos >= SALVOS or g.now - self.last < SALVO_EVERY_S or st.depth > MAX_LAUNCH_DEPTH or st.speed > MAX_LAUNCH_SPEED \
                or abs(g.boat.pitch) > 5:
            return
        if (target := target_now(g)) is not None:
            self.last = g.now
            g.command(f"salva {target}")


def target_now(g):
    out = []
    for tr in g.knowledge.tracks.values():
        s = tr.solution
        if tr.held and is_big_ship(tr) and not tr.sunk and not tr.friendly and s is not None and g.now - s.t <= 60 and (
                s.quality >= Quality.GOD and s.range_nm <= GOOD_NM or s.quality >= Quality.OSAKER and s.range_nm <= FAIR_NM):
            out.append((s.range_nm, tr.designation))
    return min(out)[1] if out else None


def run(job):
    hav, seed, hours, show = job
    g = epoch_game(hav, seed, 4, "krig")
    th = g.scenario.theatre
    a = th.assignment(g.boat)
    a.entry = False
    t, waited = None, 0
    while t is None and waited < 2 * 3600:          # en rutt som inte ryms runt båten: pröva igen
        t = th._setup_task(g.world, g.boat, ("anfall",), asked=True)
        if t is None:
            for _ in range(600):
                g.tick()
            waited += 600
    if t is None:
        return {"hav": hav, "seed": seed, "none": True}
    if a.task is not None:
        th._resolve_for(g.world, a, "inställd")
    th._give(a, t)
    a.stands = True
    cap, t0 = Shooter(), g.now
    cap.begin(g)
    row = {"hav": hav, "seed": seed, "none": False, "shot_t": None, "result": None, "hunted": 0, "window": 0, "window_ok": 0, "near": None, "orders": []}

    def nearest(ships):
        o = g.boat.state
        return min((round(((v.state.x - o.x) ** 2 + (v.state.y - o.y) ** 2) ** 0.5, 1) for v in ships if not v.sunk), default=None)

    def on(e):
        r = e.report
        cap.feed(g, e)
        if end is None and r.kind == "suggest" and r.data.get("order"):     # (min, råd, order, jagad, sant avstånd till målen och till eskorten)
            row["orders"].append((round((g.now - t0) / 60, 1), r.type, r.data["order"], g.knowledge.hunted(g.now), nearest(t.targets),
                                  nearest([v for v in t.vessels if v not in t.targets])))
        if r.type == "torp.fired":
            cap.salvos += g.now - row.get("last_fire", -99) > 20        # en salva är flera tuber
            row["last_fire"] = g.now
            if row["shot_t"] is None:
                row["shot_t"] = g.now - t0
        if show:
            s = g.boat.state
            print(f"{seed} {(g.now - t0) / 60:6.1f} [{s.depth:.0f} m {s.speed:.0f} kn {s.course:03.0f}] {r.type} | {r.text[:260]}", flush=True)
    end = None
    g.bus.subscribe(ReportDelivered, on)
    while g.now - t0 < hours * 3600 and not g.over and (end is None or g.now - end < AFTER_S):
        g.tick()
        cap.step(g)
        if end is None and (d := next((d for d in a.done if d["task"] == t.n), None)) is not None:
            end, row["result"], cap.over = g.now, d["result"], True      # efteråt skjuter han inte mer
        if g.now % HUNT_SAMPLE_S == 0:
            row["hunted"] += HUNT_SAMPLE_S * hunt_sample(g)[0]
            if end is None and target_now(g) is not None:           # hade vi ett mål att skjuta på, och låg vi så att det gick?
                s = g.boat.state
                row["window"] += HUNT_SAMPLE_S
                row["window_ok"] += HUNT_SAMPLE_S * (s.depth <= MAX_LAUNCH_DEPTH and s.speed <= MAX_LAUNCH_SPEED)
            if end is None:
                row["near"] = min((r for r in (row["near"], nearest(t.targets)) if r is not None), default=None)
    return {**row, "min": (g.now - t0) // 60, "fired": g.world.mission.get("torpedoes_fired", 0), "sunk": sum(v.sunk for v in t.targets),
            "lost": bool(g.boat.sunk), "hull": round(g.boat.sys.hull, 2)}


def solved(r):
    return r["sunk"] > 0


def line(r):
    if r["none"]:
        return f"{r['hav']:9}{r['seed']:>4} ingen konvoj"
    shot = f"skott {r['shot_t'] / 60:3.0f} min" if r["shot_t"] is not None else "inget skott "
    return f"{r['hav']:9}{r['seed']:>4} {shot} avfyrade {r['fired']:>2} sänkta {r['sunk']} {r['result'] or 'pågår':10} {'FÖRLORAD' if r['lost'] else ''} " \
        f"skrov {r['hull']:.2f} jagad {r['hunted'] // 60:>3} min, mål att skjuta på {r['window'] // 60:>2} min varav i läge {r['window_ok'] // 60:>2}, närmast {r['near'] or -1:.1f}"


def total(rows):
    rows = [r for r in rows if not r["none"]]
    n = len(rows)
    return f"{n} anfall: sköt {sum(r['shot_t'] is not None for r in rows)}, sänkte {sum(solved(r) for r in rows)} ({sum(r['sunk'] for r in rows)} fartyg), " \
        f"genomförda {sum(r['result'] == 'sänkt' for r in rows)}, förlorade {sum(r['lost'] for r in rows)}, jagad {sum(r['hunted'] for r in rows) / 60 / max(n, 1):.0f} min per anfall, " \
        f"mål {sum(r['window'] for r in rows) // 60} min varav i läge {sum(r['window_ok'] for r in rows) // 60}, skrov {sum(r['hull'] for r in rows) / max(n, 1):.2f}"


def sign_p(up, down):
    n = up + down
    return min(1.0, 2 * sum(comb(n, i) for i in range(min(up, down) + 1)) / 2 ** n) if n else 1.0


def compare(before, after):
    a, b = ({(r["hav"], r["seed"]): r for r in rows if not r["none"]} for rows in (before, after))
    keys = sorted(a.keys() & b.keys())
    print("före ", total([a[k] for k in keys]))
    print("efter", total([b[k] for k in keys]))
    for name, f in (("sköt", lambda r: r["shot_t"] is not None), ("sänkte", solved), ("genomförda", lambda r: r["result"] == "sänkt"), ("förlorade", lambda r: r["lost"])):
        up, down = sum(f(b[k]) and not f(a[k]) for k in keys), sum(f(a[k]) and not f(b[k]) for k in keys)
        print(f"{name}: bara efter {up}, bara före {down}, p {sign_p(up, down):.2f}")


def seeds_of(text):
    out = []
    for part in text.split(","):
        a, _, b = part.partition("-")
        out += range(int(a), int(b or a) + 1)
    return out


def play(jobs, cores, path=None):
    rows = []
    with ProcessPoolExecutor(cores) as ex:
        for r in ex.map(run, jobs):
            rows.append(r)
            print(line(r), flush=True)
            if path:
                Path(path).write_text(json.dumps(rows, ensure_ascii=False))
    return rows


def against(commit, argv):
    """Samma anfall på en äldre commit: ett eget arbetsträd med spelet därifrån och dagens bot (som `skytt.against`)."""
    if subprocess.run(["git", "cat-file", "-e", f"{commit}^{{commit}}"], cwd=ROOT, stderr=subprocess.DEVNULL).returncode:
        subprocess.run(["git", "fetch", "-q", "--depth=1", "origin", commit], cwd=ROOT, check=True)      # Actions: en grund kopia
    with tempfile.TemporaryDirectory(prefix="anfall-") as tmp:
        tree, out = Path(tmp) / "spel", Path(tmp) / "ut.json"
        subprocess.run(["git", "worktree", "add", "--detach", "-q", str(tree), commit], cwd=ROOT, check=True)
        try:
            for name in ("anfallsrad.py", "varld.py"):
                shutil.copyfile(ROOT / "kalibrering" / name, tree / "kalibrering" / name)
            subprocess.run([sys.executable, str(tree / "kalibrering" / "anfallsrad.py"), *argv, f"ut={out}"], cwd=tree, check=True)
            return json.loads(out.read_text()) if out.exists() else []
        finally:
            subprocess.run(["git", "worktree", "remove", "--force", str(tree)], cwd=ROOT)


def merged(files):
    """Delarna från jobben i Actions (`matning.yml`): raderna från alla."""
    parts = [json.loads(Path(f).read_text()) for f in files]
    return {k: [r for p in parts for r in p[k]] for k in ("efter", "före")}


def report(rows):
    if rows["före"]:
        for r in rows["före"]:
            print("före ", line(r))
    for r in rows["efter"]:
        print("efter", line(r))
    print()
    if rows["före"]:
        compare(rows["före"], rows["efter"])
    else:
        print(total(rows["efter"]))


def main(argv):
    if argv[:1] == ["jämför"]:
        return compare(*(json.loads(Path(f).read_text()) for f in argv[1:3]))
    out = None
    if "--ut" in argv:                              # som `varld.py` i Actions
        i = argv.index("--ut")
        out, argv = argv[i + 1], [*argv[:i], *argv[i + 2:]]
    o = dict(x.split("=", 1) for x in argv if "=" in x)
    if argv[:1] == ["ihop"]:
        rows = merged([x for x in argv[1:] if "=" not in x])
        report(rows)
        if out:
            Path(out).write_text(json.dumps(rows, ensure_ascii=False))
        done = {(k, r["hav"], r["seed"]) for k in rows for r in rows[k]}
        gone = [f"{k} {h} {s}" for k in ("efter", *(["före"] if "mot" in o else [])) for s in seeds_of(o["anfall"]) for h in o["hav"].split(",") if (k, h, s) not in done]
        if gone:
            print(f"saknas: {', '.join(gone)}", file=sys.stderr)
        return bool(gone)
    jobs = [(h, s, float(o.get("timmar", 3)), o.get("visa") == "1") for s in seeds_of(o.get("anfall") or o.get("frön", "1-15")) for h in o.get("hav", "karibien,norska").split(",")]
    if "delar" in o:
        jobs = jobs[int(o["frö"]) - 1::int(o["delar"])]     # numret i matrisen är delen
    cores = int(o.get("kärnor", os.cpu_count() if out else 1))
    rows = play(jobs, cores, o.get("ut"))
    before = against(o["mot"], [x for x in argv if not x.startswith(("mot=", "ut=", "kärnor="))] + [f"kärnor={cores}"]) if "mot" in o else []
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(json.dumps({"efter": rows, "före": before}, ensure_ascii=False))
    print(total(rows))
    if before:
        compare(before, rows)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
