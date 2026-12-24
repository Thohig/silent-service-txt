"""Omgivningen på sjökortet (SK1): kusten och de grova djupen ungefär 300 sjömil åt varje håll från varje havs mitt.

    git clone --depth 1 https://github.com/nvkelso/natural-earth-vector <mapp>
    uv run --with shapely --with contourpy python web/omgivning.py <mapp>/geojson [område …]
    uv run --with shapely --with contourpy python web/omgivning.py --tillagg <land-10m.json> [område …]

Källan är Natural Earth 1:10 000 000 (allmän egendom, public domain; versionen står i `web/README.md`): land, småöar och
djupkurvorna 200–5000 m. Skriptet körs en gång och utdragen, `web/omgivning/<område>.json`, ligger i repot; bygget
(`web/sjokortsfiler.py`) och testerna behöver varken källan eller shapely.

**Projektionen** är azimutal och avståndstrogen kring havets mitt (`AreaDef.place`, en bågminut är en sjömil): x österut och
y norrut i sjömil, i samma koordinater som havets kvadrat. Den är rätt också över nordpolen, och riktningen från mitten är
storcirkelns. Klienten räknar likadant (`web/client/src/vyer/projektion.ts`).

**Skarven**: spelets hav har sin egen kust (Clyde, Kolafjorden), och inne i ramen gäller den. Utanför går den över i den
riktiga på `BAND_NM`: kusten är nollinjen av de två avstånden till stranden, vägda efter hur långt från ramen man är.
Därför stämmer den precis vid ramen. Ändras områdets fasta kort måste skriptet köras om (`tests/test_sjokortsfiler.py`).

**Ej sjömätt** (`omatt`, SK4): vatten i verkligheten som är land i spelet (sunden runt Arran och Bute, Loch Fyne), i ramen och i
skarven. Kortet streckar det, aldrig som vatten: båten går på grund där. **Lodningarna** (`lod`, SK4) utanför ramen är räknade
mellan de två närmaste djupkurvorna i utdraget och avrundade till hundra meter; djupare än den sista kurvan står "över",
grundare än 200 meter och intill havet står inget, för där säger källan inget. `--tillagg` lägger bara dessa två till de utdrag
som redan finns, med den riktiga kusten ur npm-paketet `world-atlas` 2.0.2 (Natural Earth 1:10 000 000, samma allmänna egendom).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

WEB = Path(__file__).resolve().parent
sys.path.insert(0, str(WEB.parent))

HALF_NM = 300.0                 # så långt når kortet från havets mitt, åt varje håll
AREAS = ("karibien", "clyde", "norska", "nord3", "bjorno", "giuk", "kola")
DEPTHS = {200: "K_200", 1000: "J_1000", 2000: "I_2000", 3000: "H_3000", 4000: "G_4000", 5000: "F_5000"}
LAND_TOL, DEPTH_TOL = 0.03, 0.25  # förenklingen, sjömil
LAND_MIN, DEPTH_MIN = 0.05, 25.0  # mindre ytor än så (kvadratsjömil) är borta
BAND_NM = 8.0
UNIT = 40                       # heltal i filen: fyrtiondels sjömil
LOD_STEP = 6.0                  # lodningarnas rutnät, sjömil
LOD_FRAME_NM = 6.0              # så nära havets ram står inga: där gäller spelets djup
OPEN_NM = 0.35                  # smalare remsor än dubbla det är bara två kuster som inte ligger lika
OMATT_MIN = 0.6                 # kvadratsjömil
ISLAND_NM2, SHORE_SHARE = 20.0, 0.35
OUT = WEB / "omgivning"


def project(place, lon, lat):
    """(x, y) i sjömil från `place` (latitud, longitud)."""
    p0, l0 = map(math.radians, place)
    p, dl = np.radians(lat), np.radians(lon) - l0
    cosc = np.clip(math.sin(p0) * np.sin(p) + math.cos(p0) * np.cos(p) * np.cos(dl), -1, 1)
    c = np.arccos(cosc)
    k = np.where(c < 1e-9, 1.0, c / np.where(c < 1e-9, 1.0, np.sin(c))) * 60 * 180 / math.pi
    return (k * np.cos(p) * np.sin(dl),
            k * (math.cos(p0) * np.sin(p) - math.sin(p0) * np.cos(p) * np.cos(dl)))


def layer(src: Path, name: str, place):
    """Lagrets ytor runt `place`, projicerade och klippta till bladet."""
    import shapely
    from shapely.geometry import box, shape
    lat, lon = place
    r = HALF_NM * 1.5 / 60
    band = r / max(0.05, math.cos(math.radians(min(89.0, abs(lat) + r))))
    lo, hi = (-180, 180) if band > 150 or lat + r > 89 else (lon - band, lon + band)
    window = box(lo, max(-90, lat - r), hi, min(90, lat + r))
    out = []
    for f in json.loads((src / f"ne_10m_{name}.geojson").read_text())["features"]:
        g = shapely.make_valid(shape(f["geometry"]))
        if not g.intersects(window):
            continue
        g = shapely.segmentize(g.intersection(window), 0.25)
        g = shapely.transform(g, lambda a: np.column_stack(project(place, a[:, 0], a[:, 1])))
        out.append(shapely.make_valid(g))
    # en gnutta svällning stänger snittet längs 180:e längdgraden
    u = shapely.union_all([g.buffer(0.03) for g in out]) if out else shapely.Polygon()
    return u.intersection(box(-HALF_NM, -HALF_NM, HALF_NM, HALF_NM))


def signed(poly, gx, gy):
    """Avståndet till stranden i sjömil: under noll på land."""
    import shapely
    pts = shapely.points(gx.ravel(), gy.ravel())
    shapely.prepare(poly)
    line = poly.boundary
    shapely.prepare(line)
    d = shapely.distance(line, pts) if not line.is_empty else np.full(pts.shape, 99.0)
    return np.where(shapely.contains(poly, pts), -d, d).reshape(gx.shape)


def below(xs, z):
    """Ytan där z < 0 på rutnätet (kvadratiskt, `xs` åt båda hållen)."""
    import shapely
    from contourpy import FillType, contour_generator
    polys, offs = contour_generator(xs, xs, z, fill_type=FillType.OuterOffset).filled(-1e9, 0.0)
    return shapely.union_all([shapely.make_valid(shapely.Polygon(p[o[0]:o[1]], [p[a:b] for a, b in zip(o[1:], o[2:])]))
                              for p, o in zip(polys, offs)])


def seam(land, chart, half):
    """Landet med spelets kust vid ramen (`half` från mitten) och den riktiga `BAND_NM` utanför."""
    from shapely.geometry import box
    edge = half + BAND_NM
    xs = np.arange(-edge - 1.0, edge + 1.0 + 0.1, 0.2)
    gx, gy = np.meshgrid(xs, xs)
    game = below(xs, chart.depths(gx + half, gy + half))
    near = land.intersection(box(-edge - 25, -edge - 25, edge + 25, edge + 25))
    w = np.clip((np.maximum(np.abs(gx), np.abs(gy)) - half) / BAND_NM, 0, 1)
    w = w * w * (3 - 2 * w)
    f = (1 - w) * signed(game, gx, gy) + w * signed(near, gx, gy)
    ring = box(-edge, -edge, edge, edge)
    return land.difference(ring).union(below(xs, f).intersection(ring)).buffer(0.01)


def coded(poly, tol, smallest):
    """Ringarna som heltal: första punkten, sedan skillnaderna. Ytterringar och hål lika (fylls evenodd)."""
    out = []
    for p in getattr(poly.simplify(tol), "geoms", [poly.simplify(tol)]):
        if p.geom_type != "Polygon" or p.area < smallest:
            continue
        for ring in (p.exterior, *(h for h in p.interiors if abs(_area(h)) > smallest)):
            q = np.round(np.asarray(ring.coords)[:-1] * UNIT).astype(int)
            q = q[np.r_[True, np.any(np.diff(q, axis=0) != 0, axis=1)]]
            if len(q) >= 3:
                out.append(np.vstack([q[:1], np.diff(q, axis=0)]).ravel().tolist())
    return sorted(out, key=len, reverse=True)


def _area(ring) -> float:
    x, y = np.asarray(ring.coords).T
    return 0.5 * float(np.dot(x[:-1], y[1:]) - np.dot(x[1:], y[:-1]))


def rings(rows) -> list[np.ndarray]:
    """Filens ringar i sjömil från havets mitt."""
    return [np.cumsum(np.array(r, float).reshape(-1, 2), axis=0) / UNIT for r in rows]


def decoded(rows):
    """Filens ytor (evenodd) som en yta."""
    import shapely
    u = shapely.Polygon()
    for r in sorted((shapely.make_valid(shapely.Polygon(q)) for q in rings(rows)), key=lambda g: -g.area):
        u = u.symmetric_difference(r)
    return u


def unsurveyed(real, drawn, chart, half: float) -> list[list[int]]:
    """Riktigt vatten som kortet visar som land: i ramen spelets kort, i skarven `drawn`. Ringar som `land`."""
    import shapely
    from shapely.geometry import box
    xs = np.linspace(-half, half, round(half * 2 / 0.1) + 1)
    game = below(xs, chart.depths(*np.meshgrid(xs + half, xs + half)))
    edge = half + BAND_NM
    ground = shapely.union_all([game, drawn.intersection(box(-edge, -edge, edge, edge)).difference(box(-half, -half, half, half))])
    # aldrig ut i vattnet, och aldrig ända fram till spelets strand
    wet = ground.buffer(0.02).buffer(-0.17).difference(real)
    wet = shapely.make_valid(wet.buffer(-OPEN_NM).buffer(OPEN_NM * 0.95).intersection(ground))
    # en remsa längs en strand, eller en hel liten ö, är bara spelets kust som ligger en bit från den riktiga
    main = shapely.union_all([g for g in getattr(ground, "geoms", [ground]) if g.area > ISLAND_NM2])
    shore = ground.boundary.buffer(0.35)
    sounds = [g for g in getattr(wet, "geoms", [wet]) if g.within(main) and g.boundary.intersection(shore).length < SHORE_SHARE * g.boundary.length]
    return coded(shapely.MultiPolygon(sounds), LAND_TOL, OMATT_MIN)


def soundings(data: dict) -> list[int]:
    """Lodningarna på ett rutnät över bladet, rad för rad norrut, i hundratal meter: 0 är inget, minus är "över"."""
    import shapely
    levels = sorted((int(d), decoded(r)) for d, r in data["djup"].items())
    land = decoded(data["land"])
    n = round(2 * data["halv"] / LOD_STEP) + 1
    at = np.linspace(-data["halv"], data["halv"], n)
    gx, gy = (a.ravel() for a in np.meshgrid(at, at))
    pts = shapely.points(gx, gy)
    out = np.zeros(gx.shape, int)
    near = data["storlek"] / 2 + LOD_FRAME_NM
    for k, (level, poly) in enumerate(levels):
        shapely.prepare(poly)
        hit = shapely.contains(poly, pts)
        if k + 1 == len(levels):
            out[hit] = -level // 100
            continue
        deeper, lower = levels[k + 1][0], levels[k + 1][1]
        a, b = shapely.distance(poly.boundary, pts[hit]), shapely.distance(lower, pts[hit])
        d = np.round((level + (deeper - level) * a / np.maximum(a + b, 1e-6)) / 100).astype(int)
        out[hit] = np.clip(d, level // 100 + 1, deeper // 100 - 1)
    out[(np.maximum(abs(gx), abs(gy)) < near) | (shapely.distance(land, pts) < 1.0)] = 0
    return out.tolist()


def topojson_land(path: Path, place):
    """Den riktiga kusten runt `place` ur `world-atlas` `land-10m.json`, som `layer`."""
    import shapely
    from shapely.geometry import box
    d = json.loads(path.read_text())
    scale, shift = (np.array(d["transform"][k]) for k in ("scale", "translate"))
    arcs = [np.cumsum(np.array(a), axis=0) * scale + shift for a in d["arcs"]]

    def ring(refs):
        return np.vstack([p if i == 0 else p[1:] for i, p in enumerate(arcs[r] if r >= 0 else arcs[~r][::-1] for r in refs)])
    out = []
    for poly in d["objects"]["land"]["geometries"][0]["arcs"]:
        shell = ring(poly[0])
        if abs(shell[:, 1] - place[0]).min() > 10 or abs(shell[:, 0] - place[1]).min() > 25:
            continue
        # bara det som ligger nära: projektionen går inte att vända på andra sidan jorden
        clip = box(place[1] - 25, place[0] - 9, place[1] + 25, place[0] + 9)
        g = shapely.make_valid(shapely.Polygon(shell, [ring(h) for h in poly[1:]])).intersection(clip)
        out.append(shapely.make_valid(shapely.transform(g, lambda a: np.column_stack(project(place, a[:, 0], a[:, 1])))))
    return shapely.union_all(out).intersection(box(-HALF_NM, -HALF_NM, HALF_NM, HALF_NM))


def additions(data: dict, key: str, real) -> dict:
    """Utdraget med lodningarna och det som inte är sjömätt. real: den riktiga kusten (bara där havet har land)."""
    from sim.chartfile import fixed_chart
    chart = fixed_chart(key).chart
    data.pop("omatt", None)
    if chart.has_land:
        data["omatt"] = unsurveyed(real, decoded(data["land"]), chart, data["storlek"] / 2)
    data["lodsteg"], data["lod"] = LOD_STEP, soundings(data)
    return data


def extract(src: Path, key: str) -> dict:
    import shapely
    from shapely.geometry import box

    from sim.area import AREAS as ALL
    from sim.chartfile import fixed_chart
    area = ALL[key]
    half = area.size_nm / 2
    real = land = layer(src, "land", area.place).union(layer(src, "minor_islands", area.place))
    fixed = fixed_chart(key)
    if fixed is not None and fixed.chart.has_land:
        land = seam(land, fixed.chart, half)
    land = shapely.make_valid(land.difference(box(-half + 0.5, -half + 0.5, half - 0.5, half - 0.5)))
    deep = {str(d): coded(shapely.make_valid(layer(src, f"bathymetry_{n}", area.place)), DEPTH_TOL, DEPTH_MIN)
            for d, n in DEPTHS.items()}
    return additions({"mitt": list(area.place), "storlek": area.size_nm, "halv": HALF_NM, "enhet": UNIT,
                      "land": coded(land, LAND_TOL, LAND_MIN), "djup": {d: r for d, r in deep.items() if r}}, key, real)


def added(atlas: Path, key: str) -> dict:
    """`--tillagg`: det nya till utdraget som redan finns."""
    data = json.loads((OUT / f"{key}.json").read_text(encoding="utf-8"))
    return additions(data, key, topojson_land(atlas, data["mitt"]))


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    args = sys.argv[1:]
    extra = args[0] == "--tillagg"
    source = Path(args[1 if extra else 0])
    for k in args[2 if extra else 1:] or AREAS:
        text = json.dumps((added if extra else extract)(source, k), separators=(",", ":"))
        (OUT / f"{k}.json").write_text(text + "\n", encoding="utf-8")
        print(k, len(text))
