"""Kortbilden: ett områdes kort som PNG, ur sanningen (utvecklarverktyg, 7.2–7.4).

Ritar havsområdet som det står i `sim/area.py` och som världen byggs ur det (`scenario.varld.world_patrol_scenario`):
land och botten (djupet i färg, djupkurvorna efter bottnens nivåer, kusten svart), vraken, isen (om havet har is),
trafikens leder (grå, med pil), konvojernas och styrkornas rutter (röda), ankarplatserna, fiskelägena och trålrutorna
(gröna), ubåtspatrullerna (lila), krisens linjer (orange), fartygen på fasta vägar (magenta, Polarisbåtarna),
patrullernas baser och rutor och den fasta bevakningen (hydrofonlinjen streckad), hamnarna och platserna, de förtöjda,
inträdets ruta (gul), fyrarna med lysvidden och flygets inträde. Sist fartygen och båtarna där de är vid start, eller
med `--tid`/`--dygn` där de är vid den tiden ur kalendern (spelet körs fram utan kapten), med id.

Användning (från repots rot):
  uv run python kalibrering/kortbild.py [OMRÅDE|alla] [--seed N] [--storlek PX] [--tid 6h|2h30m|HH:MM] [--dygn N]
                                        [--scenario NYCKEL] [--sjokort] [--utan-fartyg] [--ut FIL.png|KATALOG]

OMRÅDE är en nyckel i `sim.area.AREAS` (`karibien`, `clyde`, `karibien-krig`; `alla` ritar alla) eller världspatrullens
nyckel (`clyde-varld`); `--scenario` ritar ett scenarios hav i stället (`kuba`, `arktis`, `clyde` …: botten, isen, fyrarna
och fartygen som scenariot lägger ut). `--tid` räknas från områdets start (`HH:MM` är nästa sådant klockslag), `--dygn N`
är N dygn. `--sjokort` ritar sjökortets botten (kunskapen, med kortets fel) i stället för sanningens. Bilderna hamnar i
`logs/kortbild/` (`--ut` för en annan fil eller katalog); kalenderns händelser till tiden skrivs ut.

Inga nya beroenden: bilden ritas med numpy och skrivs som PNG med zlib (`Canvas`, `write_png`), texten med ett eget
typsnitt på 5 × 7 punkter (`FONT`).
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # repots rot

import argparse
import math
import random
import re
import struct
import sys
import zlib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "logs" / "kortbild"
PAD_NM = 6.0                # så mycket utanför området syns (lederna börjar 4 nm utanför)

# ------------------------------------------------------------------ PNG och ritning

def write_png(path: str | Path, img: np.ndarray) -> None:
    """RGB-bilden (h × b × 3, uint8) som PNG, utan andra bibliotek än zlib."""
    h, w, _ = img.shape
    raw = b"".join(b"\x00" + img[y].tobytes() for y in range(h))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                           + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


# 5 × 7 punkter, en rad per tal (de fem låga bitarna, vänster högst)
FONT = {
    "A": (14, 17, 17, 31, 17, 17, 17), "B": (30, 17, 17, 30, 17, 17, 30), "C": (14, 17, 16, 16, 16, 17, 14),
    "D": (28, 18, 17, 17, 17, 18, 28), "E": (31, 16, 16, 30, 16, 16, 31), "F": (31, 16, 16, 30, 16, 16, 16),
    "G": (14, 17, 16, 23, 17, 17, 15), "H": (17, 17, 17, 31, 17, 17, 17), "I": (14, 4, 4, 4, 4, 4, 14),
    "J": (7, 2, 2, 2, 2, 18, 12), "K": (17, 18, 20, 24, 20, 18, 17), "L": (16, 16, 16, 16, 16, 16, 31),
    "M": (17, 27, 21, 21, 17, 17, 17), "N": (17, 17, 25, 21, 19, 17, 17), "O": (14, 17, 17, 17, 17, 17, 14),
    "P": (30, 17, 17, 30, 16, 16, 16), "Q": (14, 17, 17, 17, 21, 18, 13), "R": (30, 17, 17, 30, 20, 18, 17),
    "S": (15, 16, 16, 14, 1, 1, 30), "T": (31, 4, 4, 4, 4, 4, 4), "U": (17, 17, 17, 17, 17, 17, 14),
    "V": (17, 17, 17, 17, 17, 10, 4), "W": (17, 17, 17, 21, 21, 21, 10), "X": (17, 17, 10, 4, 10, 17, 17),
    "Y": (17, 17, 17, 10, 4, 4, 4), "Z": (31, 1, 2, 4, 8, 16, 31), "Å": (4, 0, 14, 17, 31, 17, 17),
    "Ä": (10, 0, 14, 17, 31, 17, 17), "Ö": (10, 0, 14, 17, 17, 17, 14), "0": (14, 17, 19, 21, 25, 17, 14),
    "1": (4, 12, 4, 4, 4, 4, 14), "2": (14, 17, 1, 2, 4, 8, 31), "3": (31, 2, 4, 2, 1, 17, 14),
    "4": (2, 6, 10, 18, 31, 2, 2), "5": (31, 16, 30, 1, 1, 17, 14), "6": (6, 8, 16, 30, 17, 17, 14),
    "7": (31, 1, 2, 4, 8, 8, 8), "8": (14, 17, 17, 14, 17, 17, 14), "9": (14, 17, 17, 15, 1, 2, 12),
    " ": (0, 0, 0, 0, 0, 0, 0), ".": (0, 0, 0, 0, 0, 12, 12), ",": (0, 0, 0, 0, 12, 4, 8),
    ":": (0, 12, 12, 0, 12, 12, 0), "-": (0, 0, 0, 31, 0, 0, 0), "/": (0, 1, 2, 4, 8, 16, 0),
    "(": (2, 4, 8, 8, 8, 4, 2), ")": (8, 4, 2, 2, 2, 4, 8), "%": (24, 25, 2, 4, 8, 19, 3),
    "+": (0, 4, 4, 31, 4, 4, 0), "=": (0, 0, 31, 0, 31, 0, 0), ">": (8, 4, 2, 1, 2, 4, 8),
    "<": (2, 4, 8, 16, 8, 4, 2), "?": (14, 17, 1, 2, 4, 0, 4), "×": (0, 17, 10, 4, 10, 17, 0),
    "'": (4, 4, 8, 0, 0, 0, 0), "_": (0, 0, 0, 0, 0, 0, 31), "#": (10, 10, 31, 10, 31, 10, 10),
}
_FONT_ALIAS = {"–": "-", "—": "-", "É": "E", "Ü": "U", "°": " "}


def _glyph(ch: str) -> tuple[int, ...]:
    ch = ch.upper()
    return FONT.get(_FONT_ALIAS.get(ch, ch), FONT["?"])


class Canvas:
    """En RGB-bild att rita på i punkter (x åt höger, y nedåt)."""

    def __init__(self, w: int, h: int, bg=(255, 255, 255)):
        self.w, self.h = w, h
        self.img = np.empty((h, w, 3), dtype=np.uint8)
        self.img[:] = bg

    def _stamp(self, xs: np.ndarray, ys: np.ndarray, color, width: int = 1) -> None:
        r0 = -(width // 2)
        for dx in range(r0, r0 + width):
            for dy in range(r0, r0 + width):
                px, py = np.round(xs).astype(int) + dx, np.round(ys).astype(int) + dy
                ok = (px >= 0) & (px < self.w) & (py >= 0) & (py < self.h)
                self.img[py[ok], px[ok]] = color

    def line(self, x0, y0, x1, y1, color, width: int = 1, dash: tuple[float, float] | None = None) -> None:
        n = max(2, int(math.hypot(x1 - x0, y1 - y0) * 2) + 1)
        s = np.linspace(0.0, 1.0, n)
        xs, ys = x0 + (x1 - x0) * s, y0 + (y1 - y0) * s
        if dash is not None:
            along = s * math.hypot(x1 - x0, y1 - y0)
            keep = (along % (dash[0] + dash[1])) < dash[0]
            xs, ys = xs[keep], ys[keep]
        self._stamp(xs, ys, color, width)

    def polyline(self, pts, color, width: int = 1, dash=None) -> None:
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            self.line(x0, y0, x1, y1, color, width, dash)

    def rect(self, x0, y0, x1, y1, color, width: int = 1, dash=None) -> None:
        self.polyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)], color, width, dash)

    def fill_rect(self, x0, y0, x1, y1, color, alpha: float = 1.0) -> None:
        xa, xb = sorted((int(round(x0)), int(round(x1))))
        ya, yb = sorted((int(round(y0)), int(round(y1))))
        xa, ya, xb, yb = max(xa, 0), max(ya, 0), min(xb, self.w), min(yb, self.h)
        if xa >= xb or ya >= yb:
            return
        part = self.img[ya:yb, xa:xb].astype(float)
        self.img[ya:yb, xa:xb] = (part * (1 - alpha) + np.array(color, float) * alpha).astype(np.uint8)

    def circle(self, cx, cy, r, color, width: int = 1, fill: bool = False, dash=None) -> None:
        if fill:
            ri = int(math.ceil(r))
            yy, xx = np.mgrid[-ri:ri + 1, -ri:ri + 1]
            m = xx * xx + yy * yy <= r * r
            self._stamp(cx + xx[m], cy + yy[m], color)
            return
        n = max(12, int(2 * math.pi * r * 1.5))
        a = np.linspace(0, 2 * math.pi, n)
        xs, ys = cx + r * np.cos(a), cy + r * np.sin(a)
        if dash is not None:
            keep = ((a * r) % (dash[0] + dash[1])) < dash[0]
            xs, ys = xs[keep], ys[keep]
        self._stamp(xs, ys, color, width)

    def text(self, x, y, s: str, color=(0, 0, 0), scale: int = 1, halo=(255, 255, 255)) -> tuple[int, int]:
        """Texten med övre vänstra hörnet i (x, y), med en ljus kant runt (`halo`, None: ingen). Ger bredd och höjd."""
        x, y = int(round(x)), int(round(y))
        pts = []
        for i, ch in enumerate(s):
            g = _glyph(ch)
            for row, bits in enumerate(g):
                for col in range(5):
                    if bits & (16 >> col):
                        pts.append((x + (i * 6 + col) * scale, y + row * scale))
        if pts:
            arr = np.array(pts, dtype=float)
            if halo is not None:
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        if dx or dy:
                            self._stamp(arr[:, 0] + dx, arr[:, 1] + dy, halo, scale)
            self._stamp(arr[:, 0] + (scale - 1) / 2, arr[:, 1] + (scale - 1) / 2, color, scale)
        return len(s) * 6 * scale, 7 * scale

    def arrow(self, x0, y0, x1, y1, color, width: int = 1, head: float = 8.0, dash=None) -> None:
        self.line(x0, y0, x1, y1, color, width, dash)
        a = math.atan2(y1 - y0, x1 - x0)
        for da in (2.6, -2.6):
            self.line(x1, y1, x1 + head * math.cos(a + da), y1 + head * math.sin(a + da), color, width)


# ------------------------------------------------------------------ färgerna
LAND = (214, 200, 160)
COAST = (60, 50, 40)
GRID = (150, 170, 190)
LANE = (110, 110, 110)
ROUTE = (200, 30, 30)
ANCHOR = (150, 20, 20)
FISH = (20, 130, 40)
SUB = (120, 40, 170)
CRISIS = (235, 120, 0)
TRANSIT = (210, 0, 160)
PATROL = (230, 110, 30)
GUARD = (0, 150, 170)
PLACE = (0, 0, 0)
START = (240, 200, 0)
LIGHT = (250, 210, 0)
AIR = (70, 70, 200)
SIDE = {"enemy": (210, 20, 20), "neutral": (40, 140, 40), "own": (20, 60, 220), "friend": (20, 60, 220)}
OWN_BOAT = (255, 215, 0)


def depth_colors(d: np.ndarray) -> np.ndarray:
    """Djupet i färg: grunt ljust, djupt mörkt (logaritmiskt till 4000 m); land (≤ 0 m) i landfärg."""
    f = np.clip(np.log10(np.maximum(d, 1.0)) / math.log10(4000.0), 0.0, 1.0)[..., None]
    shallow, deep = np.array([205, 232, 248], float), np.array([40, 85, 150], float)
    img = (shallow * (1 - f) + deep * f).astype(np.uint8)
    img[d <= 0] = LAND
    return img


# ------------------------------------------------------------------ kortet

class Chart:
    """Avbildningen nm → punkter: området [−PAD, storlek + PAD] i en kvadrat på `px` punkter."""

    def __init__(self, size_nm: float, px: int):
        self.lo, self.hi = -PAD_NM, size_nm + PAD_NM
        self.px = px
        self.k = px / (self.hi - self.lo)
        self.c = Canvas(px, px)

    def p(self, x: float, y: float) -> tuple[float, float]:
        return (x - self.lo) * self.k, (self.hi - y) * self.k

    def pts(self, xy) -> list[tuple[float, float]]:
        return [self.p(x, y) for x, y in xy]

    def nm(self, d: float) -> float:
        return d * self.k

    def label(self, x: float, y: float, s: str, color, dx: int = 6, dy: int = -3) -> None:
        px, py = self.p(x, y)
        w = len(s) * 6
        px = min(max(px + dx, 2), self.px - w - 2)
        py = min(max(py + dy, 2), self.px - 9)
        self.c.text(px, py, s, color)


def draw_bottom(ch: Chart, seabed, ice=None) -> None:
    """Botten: djupet i färg, djupkurvorna och kusten; vraken; isen ovanpå."""
    n = ch.px
    xs = ch.lo + (np.arange(n) + 0.5) / ch.k
    ys = ch.hi - (np.arange(n) + 0.5) / ch.k
    X, Y = np.meshgrid(xs, ys)
    if seabed is not None:
        D = np.asarray(seabed.depths(X, Y), float)
        img = depth_colors(D)
        land = D <= 0
        levels = [lv for lv in seabed.contour_levels if lv > 0]
        for lv in levels:
            above = D >= lv
            edge = np.zeros_like(above)
            edge[:, 1:] |= above[:, 1:] != above[:, :-1]
            edge[1:, :] |= above[1:, :] != above[:-1, :]
            img[edge & ~land] = (np.array(img[edge & ~land], float) * 0.55).astype(np.uint8)
        coast = np.zeros_like(land)
        coast[:, 1:] |= land[:, 1:] != land[:, :-1]
        coast[1:, :] |= land[1:, :] != land[:-1, :]
        img[coast] = COAST
        ch.c.img[:n, :n] = img
    else:
        ch.c.img[:n, :n] = depth_colors(np.full((n, n), 1000.0))
    if ice is not None:
        from sim.ice import CELL_NM, OPEN_M
        i = np.floor((Y - ice.oy) / CELL_NM).astype(int) % ice.n
        j = np.floor((X - ice.ox) / CELL_NM).astype(int) % ice.n
        th = ice.thickness[i, j]
        inside = (X >= 0) & (X <= ice.size_nm) & (Y >= 0) & (Y <= ice.size_nm)
        a = np.clip(th / 4.0, 0.0, 1.0)[..., None] * 0.85
        sub = ch.c.img[:n, :n].astype(float)
        iced = sub * (1 - a) + 250.0 * a
        iced[th < OPEN_M] = (20, 40, 70)
        ch.c.img[:n, :n] = np.where(inside[..., None], iced, sub).astype(np.uint8)
    if seabed is not None:
        for w in getattr(seabed, "wrecks", ()):
            px, py = ch.p(w.x, w.y)
            ch.c.line(px - 3, py - 3, px + 3, py + 3, (0, 0, 0))
            ch.c.line(px - 3, py + 3, px + 3, py - 3, (0, 0, 0))


def draw_grid(ch: Chart, size: float) -> None:
    step = 10.0 if size > 30 else 5.0
    v = 0.0
    while v <= size + 1e-9:
        x0, y0 = ch.p(v, 0)
        x1, y1 = ch.p(v, size)
        ch.c.line(x0, y0, x1, y1, GRID, dash=(2, 6))
        x0, y0 = ch.p(0, v)
        x1, y1 = ch.p(size, v)
        ch.c.line(x0, y0, x1, y1, GRID, dash=(2, 6))
        ch.label(v, 0, f"{v:g}", (60, 60, 60), dx=-4, dy=4)
        ch.label(0, v, f"{v:g}", (60, 60, 60), dx=-22, dy=-3)
        v += step
    x0, y0 = ch.p(0, size)
    x1, y1 = ch.p(size, 0)
    ch.c.rect(x0, y0, x1, y1, (30, 30, 30), width=2)


def _box(ch: Chart, box, color, width=1, dash=None, fill: float = 0.0) -> None:
    x0, y0 = ch.p(box[0], box[3])
    x1, y1 = ch.p(box[2], box[1])
    if fill:
        ch.c.fill_rect(x0, y0, x1, y1, color, fill)
    ch.c.rect(x0, y0, x1, y1, color, width, dash)


def draw_area(ch: Chart, adef, legend: list[tuple[tuple, str]]) -> None:
    """Det områdets definition säger: lederna, rutterna, platserna, rutorna och linjerna."""
    def once(color, text):
        if (color, text) not in legend:
            legend.append((color, text))
    for lane in adef.traffic.lanes:
        pts = ch.pts([lane.start, *lane.via, lane.end])
        ch.c.polyline(pts[:-1], LANE, dash=(6, 4))
        ch.c.arrow(*pts[-2], *pts[-1], LANE, dash=(6, 4))
        mx, my = lane.start if not lane.via else lane.via[len(lane.via) // 2]
        if not lane.via:
            mx, my = (lane.start[0] + 2 * lane.end[0]) / 3, (lane.start[1] + 2 * lane.end[1]) / 3
        sov = f" ({100 * lane.soviet:.0f} % sovj.)" if lane.soviet else ""
        ch.label(mx, my, f"{lane.name} {lane.per_hour:g}/h{sov}", (70, 70, 70))
        if lane.moor:
            px, py = ch.p(*lane.end)
            ch.c.rect(px - 4, py - 4, px + 4, py + 4, PLACE, 2)
        once(LANE, "leder (fartyg/h), fyrkant: hamn")
    for r in adef.routes:
        a, b = ch.p(*r.start), ch.p(*r.end)
        ch.c.arrow(*a, *b, ROUTE, width=3, head=12)
        what = "konvoj" if r.kind == "anfall" else "styrka"
        lo, hi = r.every_s
        ch.label(*r.start, f"{what} {r.name} var {lo / 3600:g}-{hi / 3600:g} h", ROUTE, dx=-40, dy=8)
        once(ROUTE, "konvojernas och styrkornas rutter")
    for an in adef.anchorages:
        px, py = ch.p(*an.at)
        ch.c.circle(px, py, ch.nm(4.0), ANCHOR, 2, dash=(5, 4))       # stabens REACH_NM
        ch.c.circle(px, py, 5, ANCHOR, fill=True)
        ch.label(*an.at, f"ankarplats {an.name}", ANCHOR)
        once(ANCHOR, "ankarplatsen (4 nm: stabens räckvidd)")
    for gr in adef.grounds:
        _box(ch, gr.box, FISH, 2, fill=0.12)
        hx, hy = ch.p(*gr.home)
        cx, cy = ch.p((gr.box[0] + gr.box[2]) / 2, (gr.box[1] + gr.box[3]) / 2)
        ch.c.line(hx, hy, cx, cy, FISH, dash=(3, 5))
        ch.label(gr.box[0], gr.box[3], f"{gr.name} natt {gr.night[0]}-{gr.night[1]} dag {gr.day[0]}-{gr.day[1]}",
                 FISH, dx=2, dy=2)
        once(FISH, "fiskelägen och trålrutor (streck: hemmahamnen)")
    for tw in getattr(adef, "trawls", ()):
        _box(ch, tw.box, FISH, 2, dash=(4, 3), fill=0.12)
        ch.label(tw.box[0], tw.box[3], f"trålare {tw.n}", FISH, dx=2, dy=2)
        once(FISH, "fiskelägen och trålrutor (streck: hemmahamnen)")
    for sp in adef.subs:
        _box(ch, sp.box, SUB, 2, dash=(8, 4))
        ex, ey = ch.p(*sp.entry)
        cx, cy = ch.p((sp.box[0] + sp.box[2]) / 2, (sp.box[1] + sp.box[3]) / 2)
        ch.c.arrow(ex, ey, cx, cy, SUB, dash=(3, 5))
        ch.label(sp.box[2], sp.box[1], f"{sp.name} ({sp.kind})", SUB, dx=-90, dy=-12)
        once(SUB, "ubåtarnas patrullrutor")
    for c in adef.crisis:
        if c.kind == "linje" and c.line is not None:
            x0, y0, x1, y1 = c.line
            ch.c.line(*ch.p(x0, y0), *ch.p(x1, y1), CRISIS, width=3, dash=(10, 5))
            ch.label(x0, y0, f"{c.name} {c.day}/10 {c.clock // 3600:02d}.{c.clock % 3600 // 60:02d}", CRISIS,
                     dx=2, dy=4)
            once(CRISIS, "krisens linjer (dag och klockslag)")
    for tr in getattr(adef, "transits", ()):
        pts = ch.pts(tr.route)
        ch.c.polyline(pts[:-1], TRANSIT, 2)
        ch.c.arrow(*pts[-2], *pts[-1], TRANSIT, 2)
        mid = tr.route[len(tr.route) // 2]
        ch.label(*mid, f"{tr.kind} {tr.name} {tr.speed_kn:g} kn", TRANSIT, dx=6 if tr.name == "ut" else -80)
        once(TRANSIT, "fartyg på fasta vägar (Polaris)")
    pd = getattr(adef, "patrol", None)
    if pd is not None:
        for box in pd.boxes:
            _box(ch, box, PATROL, 2, dash=(6, 3))
        for bx, by in pd.bases:
            px, py = ch.p(bx, by)
            ch.c.fill_rect(px - 5, py - 5, px + 5, py + 5, PATROL)
            ch.label(bx, by, "bas", PATROL)
        once(PATROL, f"patrullerna ({pd.kind} {pd.base}-{pd.max}, en per {pd.step:g} i beredskap): baser och rutor")
    elif adef.routes or adef.crisis:
        once(PATROL, "jagarpatruller kommer söderifrån till rutor på 30 nm, 1-4 efter beredskapen (campaign)")
    gd = getattr(adef, "guard", None)
    if gd is not None:
        if gd.phones is not None:
            x0, x1, y, spacing = gd.phones
            ch.c.line(*ch.p(x0, y), *ch.p(x1, y), GUARD, 3, dash=(4, 3))
            ch.label(x1, y, f"hydrofonlinjen ({spacing:g} nm)", GUARD)
        for box in gd.boxes:
            _box(ch, box, GUARD, 2)
        once(GUARD, "fasta bevakningen: hydrofoner och patrullbåtarnas rutor")
    for mx, my, _ in getattr(adef, "moored", ()):
        px, py = ch.p(mx, my)
        ch.c.fill_rect(px - 3, py - 3, px + 3, py + 3, (0, 0, 0))
    for name, x, y in getattr(adef, "places", ()):
        px, py = ch.p(x, y)
        ch.c.circle(px, py, 4, PLACE, 2)
        ch.label(x, y, name, PLACE)
    for e in getattr(adef, "entries", ()):
        _box(ch, (e.x - e.half_nm, e.y - e.half_nm, e.x + e.half_nm, e.y + e.half_nm), START, 2, fill=0.15)
        ch.label(e.x, e.y, "in", (150, 120, 0), dx=6, dy=4)
        once(START, "där båtarna går in")
    if adef.air is not None:
        ex, ey = adef.air.entry
        ch.label(ex, ey, "flyget in", AIR, dx=4, dy=-10)
        px, py = ch.p(ex, ey)
        ch.c.circle(px, py, 4, AIR, fill=True)
        once(AIR, "flygets inträde")


def draw_lights(ch: Chart, lights, legend) -> None:
    for li in lights:
        px, py = ch.p(li.x, li.y)
        ch.c.circle(px, py, ch.nm(li.range_nm), LIGHT, dash=(3, 6))
        ch.c.circle(px, py, 4, LIGHT, fill=True)
        ch.c.circle(px, py, 5, (90, 70, 0))
        ch.label(li.x, li.y, li.name, (120, 90, 0))
    if lights:
        legend.append((LIGHT, "fyrarna (cirkel: lysvidden)"))


def draw_vessels(ch: Chart, world, legend) -> None:
    """Fartygen och båtarna i världen (sanningen) med kursstreck och id."""
    for v in world.contacts:
        if getattr(v, "sunk", False) or v.kind in ("torpedo", "decoy"):
            continue
        st = v.state
        px, py = ch.p(st.x, st.y)
        col = SIDE.get(v.side, (0, 0, 0))
        a = math.radians(st.course)
        ch.c.line(px, py, px + 10 * math.sin(a), py - 10 * math.cos(a), col, 2)
        if v.kind in ("submarine", "foxtrot", "ssbn", "ssn"):
            ch.c.circle(px, py, 4, col, 2)
        else:
            ch.c.circle(px, py, 3, col, fill=True)
        ch.label(st.x, st.y, v.id, col, dx=5, dy=2)
    for b in world.all_boats:
        st = b.state
        px, py = ch.p(st.x, st.y)
        a = math.radians(st.course)
        ch.c.line(px, py, px + 14 * math.sin(a), py - 14 * math.cos(a), (0, 0, 0), 2)
        ch.c.circle(px, py, 6, OWN_BOAT, fill=True)
        ch.c.circle(px, py, 6, (0, 0, 0))
        ch.label(st.x, st.y, b.id, (0, 0, 0), dx=8, dy=2)
    legend.append((SIDE["enemy"], "fientliga fartyg (kursstreck), ring: ubåt"))
    legend.append((SIDE["neutral"], "neutrala"))
    legend.append((OWN_BOAT, "våra båtar"))


# ------------------------------------------------------------------ världen och tiden

def parse_time(spec: str | None, start_clock: int) -> int:
    """`6h`, `90m`, `2h30m`, `3600` (s) eller `HH:MM` (nästa sådant klockslag efter start) ⇒ sekunder från start."""
    if not spec:
        return 0
    m = re.fullmatch(r"(\d{1,2})[:.](\d{2})", spec)
    if m:
        c = int(m.group(1)) * 3600 + int(m.group(2)) * 60
        return (c - start_clock) % 86400
    if spec.isdigit():
        return int(spec)
    parts = re.findall(r"(\d+(?:\.\d+)?)([hms])", spec)
    if not parts or "".join(a + b for a, b in parts) != spec:
        raise SystemExit(f"okänd tid: {spec} (6h, 90m, 2h30m, 3600 eller HH:MM)")
    return int(sum(float(a) * {"h": 3600, "m": 60, "s": 1}[b] for a, b in parts))


def build(area: str | None, scenario: str | None, seed: int):
    """(scenariot, områdets definition eller None, namnet): världspatrullen i området, eller ett scenario."""
    from sim.area import AREAS
    from sim.scenario.varld import WORLD_SCENARIOS, world_patrol_scenario
    rng = random.Random(seed)
    if scenario:
        from sim.scenario import build_scenario
        scen = build_scenario(scenario, rng)
        th = scen.theatre
        return scen, getattr(th, "adef", None) if th is not None else None, scenario
    key = WORLD_SCENARIOS.get(area, area)
    if key not in AREAS:
        raise SystemExit(f"okänt område: {area} ({', '.join(AREAS)}, alla)")
    return world_patrol_scenario(rng, AREAS[key]), AREAS[key], key


def _clock(c: int) -> str:
    c %= 86400
    return f"{c // 3600:02d}.{c % 3600 // 60:02d}"


def calendar_lines(theatre, start_clock: int, until_s: int, limit: int = 40) -> list[str]:
    """Kalenderns händelser till `until_s` (sekunder från start): tid, klockslag, slag och var."""
    cal = getattr(theatre, "calendar", None)
    if cal is None:
        return []
    evs = [e for e in cal.events if e.t <= until_s]
    out = []
    for e in evs[:limit]:
        stay = f", {e.stay_s / 3600:.1f} h" if e.stay_s else ""
        sign = "-" if e.t < 0 else ""
        out.append(f"  {sign}{abs(e.t) / 3600:5.1f} h  kl {_clock(start_clock + e.t)}  {e.kind:8s} {e.where}{stay}")
    if len(evs) > limit:
        out.append(f"  … och {len(evs) - limit} till")
    return out


def legend_image(width: int, title: str, legend: list[tuple[tuple, str]]) -> np.ndarray:
    """Förklaringen under kortet: rubriken och en rad per slag (två spalter när texten får plats)."""
    half = width // 2
    rows, row = [], []
    for item in legend:
        if len(item[1]) * 6 + 20 > half:
            if row:
                rows.append(row)
                row = []
            rows.append([item])
            continue
        row.append(item)
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    c = Canvas(width, 24 + 12 * len(rows))
    c.text(6, 5, title, (0, 0, 0), halo=None)
    for i, r in enumerate(rows):
        y = 20 + 12 * i
        for k, (color, text) in enumerate(r):
            x = 6 + k * half
            c.fill_rect(x, y + 1, x + 10, y + 7, color)
            c.text(x + 14, y, text, (0, 0, 0), halo=None)
    return c.img


def draw(area: str | None = None, scenario: str | None = None, seed: int = 1, size: int = 900,
         at_s: int = 0, chart: bool = False, vessels: bool = True, out: str | Path | None = None,
         quiet: bool = False) -> Path:
    """Rita kortet och skriv PNG-filen; ger sökvägen."""
    from sim.game import Game
    scen, adef, name = build(area, scenario, seed)
    world = scen.world
    start_clock = scen.start_clock if hasattr(scen, "start_clock") else 0
    game = None
    if at_s > 0:
        game = Game(scen, seed=seed)
        t_end = game.now + at_s
        while game.now < t_end and not game.over:
            game.tick()
        world = game.world
    seabed = scen.chart_seabed if chart and scen.chart_seabed is not None else world.env.seabed
    legend: list[tuple[tuple, str]] = []
    size_nm = world.size_nm
    ch = Chart(size_nm, size)
    draw_bottom(ch, seabed, world.env.ice)
    if world.env.ice is not None:
        legend.append(((235, 235, 235), "isen (vitare: tjockare, mörk: råk/vak)"))
    draw_grid(ch, size_nm)
    if adef is not None:
        draw_area(ch, adef, legend)
    draw_lights(ch, getattr(world.env, "lights", ()) or (adef.lights if adef is not None else ()), legend)
    if vessels:
        draw_vessels(ch, world, legend)
    clock = _clock(start_clock + at_s)
    title = (f"{name}  frö {seed}  {size_nm:g} x {size_nm:g} nm  kl {clock}"
             + (f" (+{at_s / 3600:g} h)" if at_s else " (start)") + ("  sjökortet" if chart else "  sanningen"))
    img = np.vstack([ch.c.img, legend_image(ch.px, title, legend)])
    if out is None:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        tag = f"-t{at_s // 60}m" if at_s else ""
        out = OUT_DIR / f"{name}-{seed}{tag}{'-sjokort' if chart else ''}.png"
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    write_png(out, img)
    if not quiet:
        print(f"{out}  ({name}, frö {seed}, kl {clock})")
        th = scen.theatre
        lines = calendar_lines(th, start_clock, max(at_s, 24 * 3600))
        if lines:
            print(f"kalendern till {max(at_s, 24 * 3600) / 3600:g} h:")
            print("\n".join(lines))
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Ett områdes kort som PNG (sanningen).")
    ap.add_argument("omrade", nargs="?", default="karibien", help="områdets nyckel (sim.area.AREAS) eller 'alla'")
    ap.add_argument("--scenario", help="ett scenarios hav i stället för områdets värld")
    ap.add_argument("--seed", "--frö", type=int, default=1)
    ap.add_argument("--storlek", type=int, default=900, help="kartans sida i punkter")
    ap.add_argument("--tid", help="tid från start: 6h, 90m, 2h30m eller HH:MM")
    ap.add_argument("--dygn", type=float, help="tid från start i dygn")
    ap.add_argument("--sjokort", action="store_true", help="sjökortets botten i stället för sanningens")
    ap.add_argument("--utan-fartyg", action="store_true")
    ap.add_argument("--ut", help="PNG-fil eller katalog (standard logs/kortbild/)")
    a = ap.parse_args(argv)
    from sim.area import AREAS
    areas = [None] if a.scenario else (list(AREAS) if a.omrade == "alla" else [a.omrade])
    for area in areas:
        start = AREAS[area].start_clock if area in AREAS else 0
        at = parse_time(a.tid, start) + int((a.dygn or 0) * 86400)
        out = a.ut
        if out is not None and (len(areas) > 1 or Path(out).is_dir() or not out.endswith(".png")):
            Path(out).mkdir(parents=True, exist_ok=True)
            tag = area or a.scenario
            out = Path(out) / f"{tag}-{a.seed}{f'-t{at // 60}m' if at else ''}.png"
        draw(area, a.scenario, a.seed, a.storlek, at, a.sjokort, not a.utan_fartyg, out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
