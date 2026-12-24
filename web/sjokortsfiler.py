"""Sjökortets omgivning och detaljer som statiska filer (SK1, SK2): `<mål>/sjokort/`.

    uv run python web/sjokortsfiler.py web/client/dist      # lokalt, efter `node bygg.mjs`

De hör inte till kortet som går över rummet (`sim/chartfile.py`): numren där är orörda, servern vet inget om filerna här, och
en sida utan dem ritar kortet som förut. Klienten (`web/client/src/sjokortsdata.ts`) hämtar dem när kaptenen slår upp kortet.

- `omgivning-<område>-<hash>.json`: kusten och de grova djupen 300 sjömil åt varje håll (`web/omgivning.py`), namnen,
  lederna, vägarna till grannhaven (`sim/overfart.py`) och noterna (`web/kortnamn.json`).
- `detalj-<område>-<hash>.json`: djupsiffrorna, djupens toner och bottens slag i havet, ur **sjökortet** som besättningen har
  (`chartfile.fixed_chart(key).chart`, kunskapen), aldrig ur den sanna botten: samma djup som navigatören varnar efter, och
  ett berg som saknas på kortet saknas här. `prov` är några av kortets egna kurvor: klienten visar detaljerna bara när de
  finns på kortet den har, så att ett sparat hav med ett äldre kort inte får fel siffror.
- `sjokort.json`: vilka filer som gäller, per havets nyckel och per `namn|storlek` (uppdragen, som inte säger nyckeln).
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

import numpy as np

WEB = Path(__file__).resolve().parent
sys.path.insert(0, str(WEB.parent))
sys.path.insert(0, str(WEB))

from omgivning import OUT as SURROUNDINGS  # noqa: E402
from omgivning import project  # noqa: E402

from sim.area import AREAS  # noqa: E402
from sim.chart import Track  # noqa: E402
from sim.chartfile import fixed_chart  # noqa: E402
from sim.overfart import AREA_NAMES, HARBOR_LEGS, LEGS, PASS_LEGS  # noqa: E402

TONES = (0, 20, 50, 200, 1000, 2000)    # gränserna mellan tonerna: samma nivåer som kortets kurvor
STEP = 0.2                              # som `seabed.CONTOUR_STEP_NM`: tonens kant följer kurvan
UNIT = 100                              # heltal i filen: hundradels sjömil
SMOOTH_NM = 0.012
BOTTOM_KINDS = ("sand", "lera", "klippa")


def loops(z: np.ndarray, level: float, xs: np.ndarray) -> list[np.ndarray]:
    """Kanten runt ytan där `z > level` som slutna ringar (fylls evenodd). Rutnätets rand räknas som utanför."""
    n = len(xs)
    f = np.full((n + 2, n + 2), -1e-9)
    f[1:-1, 1:-1] = z - level
    f[f == 0] = -1e-9
    ax = np.r_[xs[0], xs, xs[-1]]
    up = f > 0
    # skärningarna ligger på rutornas sidor: (0, j, i) mot i + 1, (1, j, i) mot j + 1
    def point(e):
        k, j, i = e
        j2, i2 = (j, i + 1) if k == 0 else (j + 1, i)
        t = f[j, i] / (f[j, i] - f[j2, i2])
        return ax[i] + (ax[i2] - ax[i]) * t, ax[j] + (ax[j2] - ax[j]) * t

    links: dict = {}
    count = up[:-1, :-1].astype(int) + up[:-1, 1:] + up[1:, :-1] + up[1:, 1:]
    for j, i in zip(*np.nonzero((count > 0) & (count < 4))):
        j, i = int(j), int(i)
        sides = ((0, j, i), (1, j, i + 1), (0, j + 1, i), (1, j, i))
        corner = (up[j, i], up[j, i + 1], up[j + 1, i + 1], up[j + 1, i])
        hit = [s for s, a, b in zip(sides, corner, corner[1:] + corner[:1]) if a != b]
        for a, b in zip(hit[::2], hit[1::2]):
            links.setdefault(a, []).append(b)
            links.setdefault(b, []).append(a)
    out = []
    while links:
        start = at = next(iter(links))
        ring = []
        while at in links:
            ring.append(point(at))
            to = links[at].pop()
            if not links[at]:
                del links[at]
            back = links[to]
            back.remove(at)
            if not back:
                del links[to]
            at = to
            if at == start:
                break
        out.append(np.array(ring))
    return out


def thin(p: np.ndarray, tol: float) -> np.ndarray:
    """Färre punkter längs en ring (Douglas–Peucker), högst `tol` fel."""
    if len(p) < 6:
        return p
    keep = np.zeros(len(p), bool)
    half = int(np.argmax(np.hypot(*(p - p[0]).T)))
    q = np.vstack([p, p[:1]])
    stack = [(0, half), (half, len(p))]
    keep[[0, half]] = True
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        d = q[b] - q[a]
        r = q[a + 1:b] - q[a]
        length = np.hypot(*d)
        off = np.abs(d[0] * r[:, 1] - d[1] * r[:, 0]) / length if length > 1e-9 else np.hypot(*r.T)
        k = int(np.argmax(off))
        if off[k] > tol:
            k += a + 1
            keep[k] = True
            stack += [(a, k), (k, b)]
    return p[keep]


def ring_code(p: np.ndarray, unit: int = UNIT) -> list[int]:
    q = np.round(p * unit).astype(int)
    return np.vstack([q[:1], np.diff(q, axis=0)]).ravel().tolist()


def details(key: str) -> dict | None:
    """Detaljerna i områdets fasta kort."""
    fixed = fixed_chart(key)
    if fixed is None:
        return None
    chart, size = fixed.chart, fixed.size_nm
    xs = np.arange(0, size + STEP / 2, STEP)
    z = chart.depths(*np.meshgrid(xs, xs))
    tones = {}
    for level in TONES:
        rings = [r for r in (thin(r, SMOOTH_NM) for r in loops(z, level, xs)) if len(r) > 2]
        if rings and not (z > level).all():
            tones[str(level)] = [ring_code(r) for r in rings]
        elif (z > level).all():
            tones[str(level)] = [ring_code(np.array([[0, 0], [size, 0], [size, size], [0, size]], float))]
    step = 0.5 if size > 40 else 0.25
    ns = np.arange(0, size + step / 2, step)
    d = np.round(chart.depths(*np.meshgrid(ns, ns)))
    deep = d >= 100                                     # på djupt vatten i hela tiotal, som på gamla kort
    d = np.where(deep, np.round(d / 10) * 10, d).astype(int).clip(min=0)
    half = size / 24
    bottom = []
    for y in np.arange(half, size, size / 12):
        for x in np.arange(half, size, size / 12):
            if chart.depth_at(float(x), float(y)) > 2:
                bottom.append([round(float(x), 2), round(float(y), 2), BOTTOM_KINDS.index(chart.bottom_type(float(x), float(y)))])
    curves = [i for i in fixed.items if isinstance(i, Track) and len(i.points) == 2]
    probe = [curves[len(curves) * k // 5].points[0] for k in range(5)] if curves else []
    return {"storlek": size, "enhet": UNIT, "toner": tones, "steg": step, "djup": np.diff(d.ravel(), prepend=0).tolist(),
            "botten": bottom, "slag": list(BOTTOM_KINDS), "prov": [[round(c, 4) for c in p] for p in probe]}


def edge(key: str, to: str) -> tuple[float, float]:
    """Punkten där båten går ut ur havet på vägen till `to` (stabens ord, `sim/overfart.py`)."""
    return (LEGS.get((key, to)) or PASS_LEGS.get((key, to)) or HARBOR_LEGS[(key, to)]).point


def surroundings(key: str) -> dict:
    """Kusten och djupen, med namnen, lederna, vägarna och noterna i havets sjömil."""
    d = json.loads((SURROUNDINGS / f"{key}.json").read_text(encoding="utf-8"))
    n = json.loads((WEB / "kortnamn.json").read_text(encoding="utf-8"))[key]
    m = d["storlek"] / 2

    def at(lat, lon):
        x, y = project(d["mitt"], lon, lat)
        return round(float(x) + m, 2), round(float(y) + m, 2)
    d["namn"] = [[name, *at(lat, lon), kind, level] for name, lat, lon, kind, level in n["namn"]] \
        + [[*row, 1] for row in n["inne"]]                               # sista ettan: inne i havet
    d["leder"] = [[name, [at(*p) for p in pts]] for name, pts in n["leder"]]
    d["vagar"] = [[f"till {AREA_NAMES[to]}" + (f" genom {AREA_NAMES[via]}" if via else ""), [edge(key, to), *(at(*p) for p in pts)]]
                  for to, via, pts in n["vagar"]]
    d["missvisning"], d["noter"] = n["missvisning"], n["noter"]
    return d


def build(out: Path) -> Path:
    path = out / "sjokort"
    shutil.rmtree(path, ignore_errors=True)
    path.mkdir(parents=True)

    def write(name: str, data: dict) -> str:
        text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        name = f"{name}-{hashlib.sha256(text.encode()).hexdigest()[:12]}"
        (path / f"{name}.json").write_text(text, encoding="utf-8")
        return name
    around = {f.stem: write(f"omgivning-{f.stem}", surroundings(f.stem)) for f in sorted(SURROUNDINGS.glob("*.json"))}
    index: dict = {}
    for key, area in AREAS.items():
        entry: dict = {"x0": 0.0, "y0": 0.0}
        if key in around:
            entry["omgivning"] = around[key]
        elif area.window is not None and area.window[0] in around:      # kvadraterna ur Karibiens hav (7.3)
            entry |= {"omgivning": around[area.window[0]], "x0": area.window[1], "y0": area.window[2]}
        elif key == "norska-svansen":                                    # mitten av Norska havet
            o = (area.size_nm - AREAS["norska"].size_nm) / 2
            entry |= {"omgivning": around["norska"], "x0": -o, "y0": -o}
        if (d := details(key)) is not None:
            entry["detalj"] = write(f"detalj-{key}", d)
        index[key] = entry
        index[f"{area.name}|{area.size_nm:g}"] = entry
    (path / "sjokort.json").write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    return path


if __name__ == "__main__":
    print(build(Path(sys.argv[1]) if len(sys.argv) > 1 else WEB / "client" / "dist"))
