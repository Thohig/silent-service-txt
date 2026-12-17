"""Gallringen av kunskapens bäringar (`ContactTrack.prune`, M3) ändrar inte spelet: samma frö med och utan gallring
(`OBS_KEEP_S` satt till 10⁹) ska ge samma rapporter och samma vyer.

Kör spelet med ja-boten (svarar ja 20 s efter varje förslag, byter kurs var 30:e spelminut som `varld_last.py`),
hashar varje levererad rapport (roll, typ, data, text) och var 5:e minut status, sjökort, profil, sonar, systemtavla
och översikt. Med och utan gallring körs i var sin process med PYTHONHASHSEED=0 (rapporternas ordning skiljer annars
mellan körningar redan utan gallring).

    uv run python kalibrering/gallring_ab.py [scenario=karibien] [frö=1] [spelminuter=360]

`karibien` är världspatrullen med en båt (`sim/scenario/varld.py`), annars ett scenario ur registret. Skriver
hasharna, antalet bäringar som finns kvar och hur många som gallrats; avslutar med 1 om något skiljer.
"""
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # repots rot
import dataclasses
import hashlib
import json
import os
import random
import subprocess
import sys


def run(key: str, seed: int, minutes: int, keep_s: int | None = None) -> dict:
    """Ett spel; keep_s ersätter OBS_KEEP_S (None: som i spelet)."""
    from sim import knowledge
    from sim.events import ReportDelivered
    from sim.game import Game
    if keep_s is not None:
        knowledge.OBS_KEEP_S = keep_s
    if key == "karibien":
        from sim.scenario.varld import world_patrol_room
        from sim.sea import Sea
        sc = world_patrol_room(random.Random(seed), boats=1)[0]
        g = Game(sc, seed=seed, sea=Sea(sc.world))
    else:
        from sim.scenario import build_scenario
        g = Game(build_scenario(key, random.Random(seed)), seed=seed)
    hr, hv = hashlib.sha256(), hashlib.sha256()
    due: list[int] = []
    n_reports = 0

    def on(e):
        nonlocal n_reports
        r = e.report
        hr.update(repr((r.role, r.type, r.data, r.text)).encode())
        n_reports += 1
        if r.kind == "suggest":
            due.append(g.now + 20)
    g.bus.subscribe(ReportDelivered, on)
    for _ in range(minutes * 60):
        if g.over:
            break
        g.tick()
        if due and g.now >= due[0]:
            due.pop(0)
            if g.active_suggestion():
                g.command("ja")
        if g.now % 1800 == 900:
            g.command(f"kurs {(90 * (g.now // 1800)) % 360:03d}")
        if g.now % 300 == 0:
            st = dataclasses.replace(g.status(), changing=tuple(sorted(g.status().changing)))
            hv.update(repr((st, g.chart(), g.profile(), g.sonar(), g.systems(), g.overview())).encode())
    tracks = g.knowledge.tracks.values()
    return {"now": g.now, "reports": n_reports, "report_hash": hr.hexdigest()[:16], "view_hash": hv.hexdigest()[:16],
            "bearings": sum(len(t.observations) for t in tracks), "pruned": sum(t.pruned_n for t in tracks)}


def main() -> int:
    args = sys.argv[1:]
    if args and args[0] == "--en":
        keep = None if args[4] == "-" else int(args[4])
        print(json.dumps(run(args[1], int(args[2]), int(args[3]), keep)))
        return 0
    key = args[0] if args else "karibien"
    seed = int(args[1]) if len(args) > 1 else 1
    minutes = int(args[2]) if len(args) > 2 else 360
    env = dict(os.environ, PYTHONHASHSEED="0")
    out = {}
    for name, keep in (("gallrad", "-"), ("hel", str(10**9))):
        p = subprocess.run([sys.executable, __file__, "--en", key, str(seed), str(minutes), keep],
                           env=env, capture_output=True, text=True, check=True)
        out[name] = json.loads(p.stdout.strip().splitlines()[-1])
        print(name, out[name])
    same = all(out["gallrad"][k] == out["hel"][k] for k in ("now", "reports", "report_hash", "view_hash"))
    print("samma" if same else "SKILJER")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())
