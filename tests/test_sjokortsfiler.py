"""Sjökortets omgivning och detaljer (SK1, SK2, `web/sjokortsfiler.py`): namnen ligger rätt, kusten möter spelets egen vid
ramen, djupen är sjökortets, och inget av sanningen om havet står i filerna."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
import pytest

WEB = Path(__file__).resolve().parent.parent / "web"
sys.path.insert(0, str(WEB))

import sjokortsfiler  # noqa: E402
from omgivning import AREAS as SHEETS  # noqa: E402
from omgivning import HALF_NM, project  # noqa: E402

from sim.area import AREAS  # noqa: E402
from sim.chart import Mark  # noqa: E402
from sim.chartfile import fixed_chart  # noqa: E402
from sim.overfart import LEGS  # noqa: E402

WORLD = ("karibien", "clyde", "norska", "nord3", "bjorno", "giuk")


@pytest.fixture(scope="module")
def files(tmp_path_factory):
    path = sjokortsfiler.build(tmp_path_factory.mktemp("dist"))
    return path, json.loads((path / "sjokort.json").read_text(encoding="utf-8"))


def _file(files, key: str, kind: str) -> dict:
    path, index = files
    return json.loads((path / f"{index[key][kind]}.json").read_text(encoding="utf-8"))


def _rings(rows, unit) -> list[np.ndarray]:
    return [np.cumsum(np.array(r, float).reshape(-1, 2), axis=0) / unit for r in rows]


def _inside(rings, x: float, y: float) -> bool:
    """Ligger punkten i ytan (evenodd)?"""
    hits = 0
    for p in rings:
        q = np.roll(p, -1, axis=0)
        cross = (p[:, 1] > y) != (q[:, 1] > y)
        a, b = p[cross], q[cross]
        hits += int((x < a[:, 0] + (y - a[:, 1]) / (b[:, 1] - a[:, 1]) * (b[:, 0] - a[:, 0])).sum())
    return hits % 2 == 1


def _shore_nm(rings, x: float, y: float) -> float:
    """Avståndet till närmaste strand."""
    best = 1e9
    for p in rings:
        d = np.roll(p, -1, axis=0) - p
        t = np.clip(((np.array([x, y]) - p) * d).sum(1) / np.maximum((d * d).sum(1), 1e-12), 0, 1)
        best = min(best, float(np.hypot(*(p + d * t[:, None] - [x, y]).T).min()))
    return best


@pytest.mark.parametrize("key", SHEETS)
def test_namnen_ligger_pa_land_och_i_vatten(files, key):
    d = _file(files, key, "omgivning")
    land, m = _rings(d["land"], d["enhet"]), d["storlek"] / 2
    wrong = []
    for name, x, y, kind, level, *inside in d["namn"]:
        assert level in (1, 2, 3) and kind in ("hav", "sund", "land", "o", "bank", "ort", "udde"), name
        if inside:                               # i havet gäller spelets eget kort
            assert 0 < x < d["storlek"] and 0 < y < d["storlek"], name
            depth = fixed_chart(key).chart.depth_at(x, y)
            if kind == "sund" and _inside(_rings(d.get("omatt", []), d["enhet"]), x - m, y - m):
                continue                         # ej sjömätt: ett riktigt sund som är land i spelet
            if kind in ("hav", "sund", "bank") and depth <= 0 or kind in ("land", "o") and depth > 0:
                wrong.append((name, depth))
            continue
        assert max(abs(x - m), abs(y - m)) <= HALF_NM, name
        on_land, shore = _inside(land, x - m, y - m), _shore_nm(land, x - m, y - m) if land else 1e9
        if kind in ("hav", "sund", "bank") and on_land or kind == "land" and not on_land \
                or kind in ("ort", "udde") and not on_land and shore > 3 \
                or kind == "udde" and shore > 5 or kind == "o" and name not in ("Rockall", "Nordpolen") and not on_land and shore > 8:
            wrong.append((name, kind, on_land, round(shore, 1)))
    assert not wrong


@pytest.mark.parametrize("key", ("clyde", "kola"))
def test_kusten_moter_spelets_egen_vid_ramen(files, key):
    """Strax utanför ramen är land och vatten som på spelets kort strax innanför. Faller det: kör `web/omgivning.py` igen."""
    d = _file(files, key, "omgivning")
    land, size, chart = _rings(d["land"], d["enhet"]), d["storlek"], fixed_chart(key).chart
    same = total = 0
    for s in np.arange(0.5, size, 0.5):
        for x, y in ((s, 0.05), (s, size - 0.05), (0.05, s), (size - 0.05, s)):
            near = [chart.depth_at(min(size, max(0, x + a)), min(size, max(0, y + b))) > 0 for a in (-0.4, 0, 0.4) for b in (-0.4, 0, 0.4)]
            if len(set(near)) > 1:
                continue                         # stranden själv: på en halv sjömil när
            out = (x + (0.1 if x > size - 1 else -0.1 if x < 0.1 else 0), y + (0.1 if y > size - 1 else -0.1 if y < 0.1 else 0))
            total += 1
            same += _inside(land, out[0] - size / 2, out[1] - size / 2) != near[0]
    assert total > 60 and same / total > 0.98, (same, total)


def test_projektionen_ar_en_bagminut_per_sjomil_och_gar_over_polen():
    x, y = project((67.5, 2.0), 2.0, 68.5)
    assert abs(x) < 1e-6 and abs(y - 60) < 1e-6
    x, y = project((85.0, 10.0), -170.0, 89.0)   # andra sidan polen
    assert abs(x) < 1e-6 and abs(y - 360) < 1e-6


def test_varje_hav_har_sin_omgivning_och_sina_detaljer(files):
    path, index = files
    for key in WORLD + ("kola",):
        assert {"omgivning", "detalj"} <= index[key].keys(), key
        assert index[f"{AREAS[key].name}|{AREAS[key].size_nm:g}"] is not None
        o = _file(files, key, "omgivning")
        assert o["halv"] == HALF_NM and o["mitt"] == pytest.approx(list(AREAS[key].place)) and o["storlek"] == AREAS[key].size_nm
    used = {v for e in index.values() for k, v in e.items() if k in ("omgivning", "detalj")}
    assert used == {f.stem for f in path.glob("*-*.json")}               # inget skräp, inget saknas
    assert all(f.stat().st_size < 100_000 for f in path.iterdir())


def test_kvadraterna_ligger_ratt_i_karibiens_omgivning(files):
    index = files[1]
    for key in ("kvadrat-7", "kvadrat-12"):
        sea, x0, y0 = AREAS[key].window[:3]
        assert (index[key]["omgivning"], index[key]["x0"], index[key]["y0"]) == (index[sea]["omgivning"], x0, y0)


@pytest.mark.parametrize("key", WORLD)
def test_djupen_ar_sjokortets(files, key):
    """Siffran är kortets djup (kunskapen), aldrig den sanna bottens: hela meter, hela tiotal på djupt vatten."""
    d, chart = _file(files, key, "detalj"), fixed_chart(key).chart
    n = round(d["storlek"] / d["steg"]) + 1
    depth = np.cumsum(d["djup"]).reshape(n, n)
    for j in range(0, n, 7):
        for i in range(0, n, 7):
            want = max(0.0, float(chart.depth_at(i * d["steg"], j * d["steg"])))
            assert abs(depth[j, i] - want) <= (5.6 if want >= 99 else 0.51), (i, j)
    # tonerna följer samma djup
    for level, rows in d["toner"].items():
        rings = _rings(rows, d["enhet"])
        for j in range(3, n - 3, 11):
            for i in range(3, n - 3, 11):
                want = float(chart.depth_at(i * d["steg"], j * d["steg"]))
                if abs(want - float(level)) > max(30, want * 0.15):
                    assert _inside(rings, i * d["steg"], j * d["steg"]) == (want > float(level)), (level, i, j, want)


@pytest.mark.parametrize("key", WORLD)
def test_provet_ar_kortets_egna_kurvor(files, key):
    d = _file(files, key, "detalj")
    starts = {(round(p.points[0][0], 4), round(p.points[0][1], 4)) for p in fixed_chart(key).items if hasattr(p, "points")}
    assert len(d["prov"]) == 5 and all(tuple(p) in starts for p in d["prov"])


def test_inget_av_sanningen_star_i_filerna(files):
    """Bara de här fälten, och inga ord om det som rör sig eller ligger gömt."""
    path, index = files
    around = {"mitt", "storlek", "halv", "enhet", "land", "djup", "namn", "leder", "vagar", "missvisning", "noter", "lod", "lodsteg"}
    detail = {"storlek", "enhet", "toner", "steg", "djup", "botten", "slag", "prov"}
    for f in path.glob("*-*.json"):
        text = f.read_text(encoding="utf-8")
        assert set(json.loads(text)) - {"omatt"} == (around if f.stem.startswith("omgivning") else detail), f.name
        assert not re.search(r"min(?:fält|or|erat)|hydrofon|sosus|patrull|jagare|konvoj|ubåt|vrak|\b(?:DD|SS|T|B-)\d", text, re.I), f.name


def test_kortet_som_gar_over_rummet_ar_ororat(tmp_path):
    """Detaljerna är egna filer: kortfilerna (`sim/chartfile.py`, numren servern skickar) får inga nya delar."""
    import kortfiler
    names = json.loads((kortfiler.build(tmp_path) / "kort.json").read_text(encoding="utf-8"))
    for key in WORLD:
        assert names[key] == fixed_chart(key).name
        assert not any(isinstance(i, Mark) and i.style.startswith("k-") for i in fixed_chart(key).items)


@pytest.mark.parametrize("key", WORLD)
def test_vagen_till_grannhavet_borjar_dar_baten_lamnar_havet(files, key):
    d = _file(files, key, "omgivning")
    names = [n for n, _ in d["vagar"]]
    assert names and len(set(names)) == len(names)
    for name, pts in d["vagar"]:
        x, y = pts[0]
        assert min(x, y, d["storlek"] - x, d["storlek"] - y) <= 1.0 and name.startswith("till "), name
    if key in ("karibien", "clyde", "norska", "nord3"):
        assert len(names) == sum(a == key for a, _ in LEGS)


@pytest.mark.parametrize("key", SHEETS)
def test_leder_och_vagar_gar_i_vatten(files, key):
    d = _file(files, key, "omgivning")
    land, m, s = _rings(d["land"], d["enhet"]), d["storlek"] / 2, d["storlek"]
    for name, pts in d["leder"] + d["vagar"]:
        for a, b in zip(pts, pts[1:]):
            for t in np.linspace(0, 1, 25):
                x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
                if not (0 < x < s and 0 < y < s):
                    assert not _inside(land, x - m, y - m), (name, round(x - m), round(y - m))


@pytest.mark.parametrize("key", SHEETS)
def test_havens_namn_ryms_i_havet(files, key):
    """SK4: namnet står på vatten också i den minsta skalan det syns i ("Irländska sjön" gick över Irland och England)."""
    d = _file(files, key, "omgivning")
    land, m = _rings(d["land"], d["enhet"]), d["storlek"] / 2
    wide = {"hav": 11.5, "sund": 7}                                      # en bokstavs bredd och skalan, som vyer/kortgrund.ts
    for name, x, y, kind, level, *inside in d["namn"]:
        if kind not in wide or inside or level > 2:
            continue
        half = len(name) * wide[kind] / 2 / {1: 0.75, 2: 1.7}[level]
        x = min(m + HALF_NM - half, max(m - HALF_NM + half, x))
        on = [_inside(land, x + t * half - m, y - m) for t in np.linspace(-1, 1, 21)]
        assert sum(on) <= 5, (name, sum(on))


@pytest.mark.parametrize("key", ("clyde", "kola"))
def test_det_streckade_ar_aldrig_vatten_i_spelet(files, key):
    """SK4: ej sjömätt är riktigt vatten som är land i spelet. Var det vatten också här skulle kaptenen undvika det han får gå i;
    och i Clyde ska sunden väster och norr om Arran vara streckade, så att ön syns."""
    d, chart = _file(files, key, "omgivning"), fixed_chart(key).chart
    m, land, open_ = d["storlek"] / 2, _rings(d["land"], d["enhet"]), _rings(d["omatt"], d["enhet"])
    assert open_
    for ring in open_:
        for x, y in ring:
            if abs(x) < m and abs(y) < m:
                assert chart.depth_at(x + m, y + m) <= 0, (x + m, y + m)
            elif max(abs(x), abs(y)) > m + 0.5:
                assert _inside(land, x, y) or _shore_nm(land, x, y) < 0.1, (x + m, y + m)
    if key == "clyde":
        assert all(_inside(open_, x - m, y - m) for x, y in ((4.0, 12.0), (8.0, 19.6), (9.0, 21.0)))
        assert not _inside(open_, 9.4 - m, 12.6 - m)                     # Arran själv


@pytest.mark.parametrize("key", SHEETS)
def test_lodningarna_ligger_mellan_kurvorna(files, key):
    """SK4: siffran utanför ramen är källans: mellan de två kurvor den ligger mellan, aldrig på land, intill havet eller grundare än 200."""
    d = _file(files, key, "omgivning")
    m, step = d["storlek"] / 2, d["lodsteg"]
    n = round(2 * HALF_NM / step) + 1
    lod = np.array(d["lod"]).reshape(n, n)
    land, deep = _rings(d["land"], d["enhet"]), sorted((int(k), _rings(r, d["enhet"])) for k, r in d["djup"].items())
    assert (lod != 0).sum() > 500
    for j in range(0, n, 9):
        for i in range(0, n, 9):
            x, y, v = i * step - HALF_NM, j * step - HALF_NM, int(lod[j, i])
            if not v:
                continue
            assert max(abs(x), abs(y)) > m + 5 and not _inside(land, x, y)
            level = max((k for k, r in deep if _inside(r, x, y)), default=0)
            above = min((k for k, _ in deep if k > level), default=None)
            assert (v == -level // 100) if above is None else level < v * 100 < above, (x, y, v, level)


def test_every_word_printed_on_the_chart_has_english(files):
    """Namnen, lederna, vägarna, noterna och bottens slag når inte `utan_engelska` (de står i filer, inte i koden)."""
    from sim import en
    from sim.en.ord_kortnamn import LIKA, ORD
    path, index = files
    words = set(sjokortsfiler.BOTTOM_KINDS)
    for entry in index.values():
        if "omgivning" not in entry:
            continue
        d = json.loads((path / f"{entry['omgivning']}.json").read_text(encoding="utf-8"))
        words |= {row[0] for part in ("namn", "leder", "vagar") for row in d[part]} | set(d["noter"])
    assert sorted(w for w in words if w not in LIKA and f"{w}|kort" not in ORD and en.saknas(w)) == []
    assert sorted(w for w in LIKA if w not in words) == []
