"""Modellernas trianglar (fartyg.py) → konturerna klienten ritar (web/client/siluetter.json). Körs av gor.py:

    uv run --no-project --with shapely python kontur.py trianglar.json ut.json

För var 5:e grad 0–90° från fören projiceras alla trianglar mot oss (parallellt, på vattenlinjens höjd) och förenas till en
ytterkontur, kropp och mast för sig, förenklade (`TOL_M`). Från styrbord ligger fören åt höger. Ett fartyg som är lika
på båda sidor har samma kontur vid v och 180° − v (förifrån och bakifrån: bara fram och bak byter plats, och det syns
inte i en siluett), så 90–180° behöver inte sparas; babord är speglingen. Skriptet stannar om något svävar, om fartyget
inte är lika på båda sidor eller om måtten inte är spelets.
"""
import json
import math
import sys
from pathlib import Path

from shapely import Polygon, union_all
from shapely.geometry import box

STEG = 5                                    # grader mellan konturerna
TOL_M, ENHET_M = 0.12, 0.1                   # förenklingen och banornas minsta steg; de små fartygen finare
TOL_SMA_M, ENHET_SMA_M, SMA_M = 0.05, 0.02, 40
ORD = json.loads((Path(__file__).resolve().parents[1] / "client/src/ord.json").read_text())["utsikt"]
EGNA = json.loads((Path(__file__).resolve().parents[1] / "client/src/siluettmatt.json").read_text())   # bara i klienten
PROFILER = {**ORD["profiler"], **EGNA}
HOJDER = {**ORD["hojder"], **{k: v["hojder"] for k, v in EGNA.items() if "hojder" in v}}


def delar(g):
    return [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and p.area > .02]


def projicera(tris, grader, topp):
    s, c = math.sin(math.radians(grader)), math.cos(math.radians(grader))
    q = [Polygon([(x * s - y * c, z) for x, y, z in t]) for t in tris]
    g = union_all([p.buffer(.01, join_style="mitre") for p in q if p.area > 1e-5])
    return g.intersection(box(-500, 0, 500, topp))


def bana(g, enhet):
    """SVG-bana i hela `enhet` (m), y nedåt, med relativa steg (kort och komprimerar väl). Hål följer med: evenodd."""
    ut = []
    for p in delar(g):
        for r in (p.exterior, *p.interiors):
            pts = []
            for x, y in list(r.coords)[:-1]:
                k = (round(x / enhet), round(-y / enhet))
                if not pts or k != pts[-1]:
                    pts.append(k)
            if len(pts) < 3:
                continue
            x, y = pts[0]
            d = f"M{x} {y}l"
            steg = []
            for a, b in pts[1:]:
                steg.append(f"{a - x} {b - y}")
                x, y = a, b
            ut.append(d + " ".join(steg).replace(" -", "-") + "z")
    return "".join(ut)


def fel(villkor, text):
    if not villkor:
        raise SystemExit(f"kontur.py: {text}")


def main(infil, utfil):
    ut = {}
    for typ, t in json.load(open(infil)).items():
        profil, (skrov, _, mast) = PROFILER[typ], HOJDER[typ]
        tol, enhet = (TOL_SMA_M, ENHET_SMA_M) if profil["langd"] < SMA_M else (TOL_M, ENHET_M)
        rader = []
        for v in range(0, 91, STEG):
            lager = {n: projicera(t[n], v, mast) for n in ("kropp", "mast")}
            for n, g in lager.items():
                if g.is_empty:
                    continue
                andra = projicera(t[n], 180 - v, mast)
                fel(g.symmetric_difference(andra).area < .02 * g.area + .1, f"{typ} {v}°: {n} är inte lika på båda sidor")
            kropp, m = (g.simplify(tol) for g in (lager["kropp"], lager["mast"]))
            # inget svävar: kroppen är ett stycke i vattnet, och allt i masten sitter i kroppen (eller går ned i vattnet)
            if skrov:
                fel(len(delar(kropp)) == 1, f"{typ} {v}°: kroppen är {len(delar(kropp))} stycken")
                fel(abs(kropp.bounds[1]) < .05, f"{typ} {v}°: kroppen når inte vattnet")
            for p in delar(m):
                fel(p.bounds[1] < .05 or p.distance(kropp) < .05, f"{typ} {v}°: något svävar vid {p.bounds}")
            x0, _, x1, topp = union_all([kropp, m]).bounds
            fel(abs(topp - mast) < .11, f"{typ} {v}°: toppen {topp} m, ska vara {mast}")
            if skrov:
                k = kropp.bounds
                bredd = profil["langd"] if v == 90 else profil["bredd"] if v == 0 else None
                fel(bredd is None or abs(k[2] - k[0] - bredd) < .25, f"{typ} {v}°: {k[2] - k[0]:.1f} m bred, ska vara {bredd}")
            if v == 90:                          # förstäven i vattenlinjen (bogvågen); utan skrov den högsta masten
                foren = round(kropp.intersection(box(-500, 0, 500, .3)).bounds[2], 1) if skrov else t["topp"][0]
            rader.append([round(x0, 2), round(x1, 2), bana(kropp, enhet), bana(m, enhet)])
        ut[typ] = {"enhet": enhet, "skorstenar": t["skorstenar"], "brygga": t["brygga"], "topp": t["topp"], "foren": foren,
                   "vinklar": rader}
    rad = ",\n".join(f"{json.dumps(k)}:{json.dumps(v, separators=(',', ':'))}" for k, v in ut.items())
    Path(utfil).write_text(f'{{"steg":{STEG},"typer":{{\n{rad}\n}}}}\n')
    for k, v in ut.items():
        tal = [(r[2] + r[3]).count("-") + (r[2] + r[3]).count(" ") for r in v["vinklar"]]
        print(f"{k:13} {len(json.dumps(v)) / 1000:6.1f} kB, tal i banan högst {max(tal)}")


if __name__ == "__main__":
    main(*sys.argv[1:])
