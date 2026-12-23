"""Minnet för ett pass (V4), innan servern byggs: en attrapp för servern kör passets område (`server.omrade.Area`) i en egen
process, med fyra båtar som kommer in med en överfart och spelar, sparar och stänger; sedan läser en ny process filen och
kaptenerna går in på en gång, som efter en omstart.

    uv run python kalibrering/pass_minne.py [pass=bjorno] [timmar=2] [skede=krig] [prov=2] [ihop=1]

Skriver processens minne (VmRSS, toppen VmHWM, och Pss: delade bibliotek räknade en gång) i MB. Målet per pass är
(900 MB − den värsta omstarten efter V2)/2, `docs/SERVER.md` § 6. `ihop=1`: två pass i samma process (reservvägen), båda ur samma
havsområde om bara ett finns."""
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "kalibrering")]
WORST_MB, LIMIT_MB = 737, 900           # den värsta omstarten efter V2 (docs/SERVER.md § 6), och målet
CAPTAINS = 4


def memory() -> dict:
    s = Path("/proc/self/status").read_text()
    out = {k: int(s.split(f"{n}:")[1].split()[0]) / 1024 for k, n in (("nu", "VmRSS"), ("topp", "VmHWM"))}
    r = Path("/proc/self/smaps_rollup").read_text()
    return out | {"pss": int(r.split("\nPss:")[1].split()[0]) / 1024}


def process(what: str, files: list[str], phase: str, hours: float) -> None:
    from server import omrade
    from server.varldslaget import WorldState  # noqa: F401  (samma moduler som områdets process)
    from sim.chartfile import fixed_chart
    out = {"moduler": memory()}
    omrade.BOATS = CAPTAINS
    keys = [Path(f).name.split(".")[0].split("-")[0] for f in files]
    omrade.WORLD_AREAS += tuple(k for k in dict.fromkeys(keys) if k not in omrade.WORLD_AREAS)
    from passet import WAYS, bag_of
    from sim.epok import END_W
    from sim.ownship import BOAT_NAMES
    from varld import PHASE_W
    world = {"op": "varlden", "rev": 1, "nummer": 1, "w": PHASE_W[phase], "lage": phase, "steg": [], "nyheter": [], "slut_w": END_W,
             "slut_nara": False, "forra": None, "namn": []}
    if what == "läs":
        world["w"] += int(hours * 3600)
    t = time.monotonic()
    areas = [omrade.Area(k, Path(f), 7 + i, now=0.0, world=world) for i, (k, f) in enumerate(zip(keys, files))]
    out["laddat"], out["ladda_s"] = memory(), round(time.monotonic() - t, 1)
    for a in areas:
        chart = fixed_chart(a.key)
        for c in range(CAPTAINS):
            way = list(WAYS[a.key].values())[c % 2]
            bag = bag_of(a.key, *way) | {"name": BOAT_NAMES[c], "seed": c}
            got = a.enter(c, player=f"{c:02d}" + "a" * 30, chart=chart.name if chart else None,
                          crossing={"id": f"prov{c}", "bag": bag} if what == "spela" else None)
            assert any(k == "o" for _, k, _ in got), got
            a.message(c, json.dumps({"op": "command", "a": ["tid 10"]}))
    out["inne"] = memory()
    now, span = 0.0, (hours if what == "spela" else 5 / 6) * 3600 / 10       # efteråt fem verkliga minuter i tid 10
    while now < span:
        now += 0.25
        for a in areas:
            a.frame(now)
            for c in range(CAPTAINS):
                if now % 20 == 0:
                    a.message(c, json.dumps({"op": "command", "a": ["ja"]}))
                if now % 3 == 0:
                    a.message(c, json.dumps({"op": "command", "a": ["tid 10"]}))
    out["spelat"] = memory()
    out["speltid_h"] = [round(a.room.games[0].now / 3600, 1) for a in areas]
    out["båtar"] = [sum(not g.over for g in a.room.games) for a in areas]
    for a in areas:
        a.save()
    out["sparat"] = memory()
    print(json.dumps(out, ensure_ascii=False))


def main() -> None:
    if sys.argv[1:2] == ["_process"]:
        process(sys.argv[2], sys.argv[5:], sys.argv[3], float(sys.argv[4]))
        return
    o = dict(x.split("=", 1) for x in sys.argv[1:])
    keys, both = o.get("pass", "bjorno").split(","), o.get("ihop") == "1"
    env = {**os.environ, "PYTHONHASHSEED": "0"}
    limit = (LIMIT_MB - WORST_MB) / 2
    with tempfile.TemporaryDirectory() as tmp:
        tops = []
        for n in range(1 if both else int(o.get("prov", len(keys)))):
            d = Path(tmp) / str(n) / "omraden"
            d.mkdir(parents=True)
            names = [keys[i % len(keys)] + f"-{i}" for i in range(2)] if both else [keys[n % len(keys)]]
            files = [str(d / f"{k}.json.gz") for k in names]
            for what in ("spela", "läs"):
                r = subprocess.run([sys.executable, __file__, "_process", what, o.get("skede", "krig"), o.get("timmar", "2"), *files],
                                   capture_output=True, text=True, env=env, cwd=ROOT)
                if r.returncode:
                    raise SystemExit(r.stderr[-3000:])
                row = json.loads(r.stdout.splitlines()[-1])
                print(f"{'+'.join(names)} {what}: " + ", ".join(
                    f"{k} {v['nu']:.0f} (topp {v['topp']:.0f}, pss {v['pss']:.0f})" if isinstance(v, dict) else f"{k} {v}"
                    for k, v in row.items()))
            tops.append(max(v["topp"] for v in row.values() if isinstance(v, dict)))
    total = sum(tops) if both or len(tops) > 1 else 2 * tops[0]
    print(f"\npassen tillsammans efter en omstart: {total:.0f} MB; plats för {2 * limit:.0f} ({limit:.0f} per pass): "
          f"{'ryms' if total <= 2 * limit else 'RYMS INTE'}")


if __name__ == "__main__":
    main()
