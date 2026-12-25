"""Minnet per hav med alla platser tagna (UT3, 7.10): havets område (`server.omrade.Area`) i en egen process, utan nät, och en
bot per båt med havets fasta kort som klienten. Båtarna går i tid 10, svarar `ja` var 20:e s och girar var 30:e spelminut.

    uv run python kalibrering/havsminne.py [hav=karibien,norska,nord3,clyde] [timmar=4] [skede=fred] [båtar=8]
                                           [arbete=45] [vila=15] [delar=1]

Ett hav åt gången, och efter `arbete` sekunder vilar processen i `vila`, så att datorn hinner med annat. Skriver minnet (RSS, MB) när
modulerna är inlästa, när kaptenerna gått in, varje speltimme och som högst, och sist minnet när en ny process läst filen och alla gått in.
`delar=1`: räknar vid slutet sjökortets delar (`remote.ChartItems`): hur många båtarnas egna tabeller har, och hur många
skilda objekt det är.
Siffrorna gäller datorn de mäts på: jämför bara hav mätta på samma ställe (`docs/SERVER.md` § 6)."""
import json
import os
import resource
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "kalibrering")]
FRAME_S = 0.25
AFTER_S = 300                           # efter en omstart: så många verkliga sekunder i tid 10


def rss() -> float:
    return int(subprocess.run(["ps", "-o", "rss=", "-p", str(os.getpid())], capture_output=True, text=True).stdout) / 1024


def top() -> float:
    v = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return v / (1024 * 1024 if sys.platform == "darwin" else 1024)


def chart_parts(area) -> dict:
    """Delarna i båtarnas tabeller: rader i allt, och skilda objekt."""
    tables = [s._items for s in area.room.seats]
    return {"rader": sum(len(t.ids) for t in tables), "objekt": len({id(i) for t in tables for i in t.ids})}


def process(what: str, key: str, path: str, phase: str, hours: float, boats: int, work: float, rest: float, parts: bool) -> None:
    from passet import WAYS, bag_of
    from server import omrade
    from server.varldslaget import WorldState  # noqa: F401  (samma moduler som områdets process)
    from sim.chartfile import fixed_chart
    from sim.epok import END_W
    from sim.ownship import BOAT_NAMES
    from varld import PHASE_W
    out: dict = {"moduler": round(rss())}
    world = {"op": "varlden", "rev": 1, "nummer": 1, "w": PHASE_W[phase] + (int(hours * 3600) if what == "läs" else 0), "lage": phase,
             "steg": [], "nyheter": [], "slut_w": END_W, "slut_nara": False, "forra": None, "namn": []}
    a = omrade.Area(key, Path(path), 7, now=0.0, world=world if key in omrade.WORLD_AREAS + omrade.PASS_AREAS else None)    # hamnen är för sig
    out["laddat"] = round(rss())
    chart = fixed_chart(key)
    entered = 0

    def enter(c: int) -> None:
        nonlocal entered
        crossing = None
        if key in WAYS and what == "spela":
            way = list(WAYS[key].values())[c % 2]
            crossing = {"id": f"prov{entered}", "bag": bag_of(key, *way) | {"name": BOAT_NAMES[c], "seed": entered}}
        got = a.enter(c, player=f"{c:02d}" + "a" * 30, chart=chart.name if chart else None, crossing=crossing)
        assert any(k == "o" for _, k, _ in got), got
        entered += 1

    def order(c: int, text: str) -> None:
        if c in a.conns:
            a.message(c, json.dumps({"op": "command", "a": [text]}))

    n = min(boats, omrade.boats_of(key))
    for c in range(n):
        enter(c)
    out["inne"] = round(rss())
    now, i, ended = 0.0, 0, 0
    span = hours * 360 if what == "spela" else AFTER_S
    hourly, slice_t = [], time.monotonic()
    while now < span:
        now, i = now + FRAME_S, i + 1
        a.frame(now)
        for c in range(n):
            if now % 3 == 0:
                order(c, "tid 10")
            if now % 20 == 0:
                order(c, "ja")
            if now % 180 == 0 and key not in WAYS:
                order(c, f"kurs {(90 * int(now // 180) + 45 * c) % 360:03d}")
            if now % 20 == 0 and c in a.conns and a.room.games[a.conns[c].n].over and key not in WAYS:
                a.leave(c)                              # båten har slutat: in igen, en ny båt
                enter(c)
                ended += 1
        if now % 30 == 0:
            a.save()                                    # var 5:e spelminut, som på servern
        if now % 360 == 0:
            hourly.append(round(rss()))
        if time.monotonic() - slice_t > work:
            time.sleep(rest)
            slice_t = time.monotonic()
    out |= {"varje timme": hourly, "slut": round(rss()), "speltid_h": round(a.room.games[0].now / 3600, 1), "slutade": ended,
            "båtar": sum(not g.over for g in a.room.games)}
    if parts:
        out["kortets delar"] = chart_parts(a)
    a.save()
    out["topp"] = round(top())
    print(json.dumps(out, ensure_ascii=False))


def main() -> None:
    if sys.argv[1:2] == ["_process"]:
        w, k, p, s, h, b, x, r, d = sys.argv[2:]
        process(w, k, p, s, float(h), int(b), float(x), float(r), d == "1")
        return
    o = dict(x.split("=", 1) for x in sys.argv[1:])
    for key in o.get("hav", "karibien,norska,nord3,clyde").split(","):
        with tempfile.TemporaryDirectory() as tmp:
            for what in ("spela", "läs"):
                r = subprocess.run([sys.executable, __file__, "_process", what, key, str(Path(tmp) / f"{key}.json.gz"),
                                    o.get("skede", "fred"), o.get("timmar", "4"), o.get("båtar", "8"), o.get("arbete", "45"),
                                    o.get("vila", "15"), o.get("delar", "0")],
                                   capture_output=True, text=True, env={**os.environ, "PYTHONHASHSEED": "0"}, cwd=ROOT)
                if r.returncode:
                    raise SystemExit(r.stderr[-3000:])
                print(key, what, r.stdout.splitlines()[-1], flush=True)


if __name__ == "__main__":
    main()
