"""Havsbotten: djup över operationsområdet (sanning) och det gamla sjökortets bild av den.

Botten är en analytisk funktion av (x, y) i sjömil: ett grunddjup med svag
lutning, några former och småskalig ojämnhet. Formerna:
  Bank      grund platå längs en sida, sluttar ned mot djupet (tanh-profil),
  Seamount  undervattensberg, gaussisk kägla upp mot en topp,
  Ridge     rygg längs en linje, toppdjupet varierar längs den,
  Canyon    ränna längs en linje, djupare än omgivningen.

Samma klass beskriver sjökortets bild (`chart_copy`): formerna flyttade och
utjämnade, utan ojämnhet, ibland utan ett berg. Sjökortet hör till
kunskapen (`Knowledge.bathymetry`) och har ingen referens till sanningen.

Bara ekolodet (navigation/bottom.py) och bottenkontakten (`bottom_contact`, anropas
av World efter förflyttningen) läser sanningens botten:
  - i låg fart (≤ TOUCH_MAX_KN) sätter sig kölen lätt i botten; trimmen tar
    oss upp igen, inga skador,
  - i högre fart går vi på grund: ubåten stannar, skrov och sonar/roder tar
    skada efter farten, över LEAK_KN blir det läckor.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field, replace
from functools import cached_property, lru_cache

from typing import TYPE_CHECKING

import numpy as np

from .geo import NM_IN_M

if TYPE_CHECKING:
    from .world import World

CONTOUR_LEVELS = (200, 500, 1000, 2000, 3000)
CONTOUR_STEP_NM = 0.2
HULL_HALF_NM = 50.0 / NM_IN_M   # för- och akterskeppet från tornet
TOUCH_MAX_KN = 2.0              # så sakta: kölen sätter sig, inga skador
LEAK_KN = 5.0                   # fortare: läckor
CLEAR_M = 2.0                   # så här långt över botten räknas kontakten som släppt
TOUCH_REPEAT_S = 60             # kölen skrapar av och på: samma rapport högst så här ofta
PRESSED_REPEAT_S = 120          # står båten kvar mot land säger maskin till igen så här ofta
BACKOFF_M = 15.0                # trimmen tar oss upp så här mycket efter kontakt
ROCK_SLOPE_M_PER_NM = 450.0     # brantare än så: klippa
SAND_DEPTH_M = 400.0            # grundare än så (och inte klippa): sand, annars lera
CLUTTER_M = 20.0                # så nära botten drunknar ekot i bottenekot
BOTTOM_CLUTTER_DB = 10.0        # i rörelse nära botten
RESTING_CLUTTER_DB = 25.0       # stilla på botten: inget dopplerskift, ekot är en del av botten
ROCK_HULL_DAMAGE = 0.03         # att sätta sig på klippbotten
SURFACE_DRAFT_M = 7.0           # djupgående i ytläge: kölen så här djupt


def _line_coords(x, y, px: float, py: float, bearing: float):
    """(längs, tvärs) linjen genom (px, py) med riktningen bearing, i nm."""
    b = math.radians(bearing)
    ux, uy = math.sin(b), math.cos(b)
    dx, dy = x - px, y - py
    return dx * ux + dy * uy, dx * uy - dy * ux


@dataclass(frozen=True)
class Bank:
    """Grund platå. bearing pekar från banken mot djupet; edge är kantens läge längs den."""
    bearing: float
    edge: float                 # nm från origo längs bearing
    width: float                # sluttningens bredd, nm
    depth: float                # bankens djup, m

    def apply(self, x, y, d):
        b = math.radians(self.bearing)
        s = x * math.sin(b) + y * math.cos(b) - self.edge
        f = 0.5 * (1 + np.tanh(2 * s / self.width))
        return np.where(d > self.depth, self.depth + (d - self.depth) * f, d)

    def shifted(self, dx: float, dy: float) -> Bank:
        """Samma bank sedd från en origo flyttad (dx, dy) nm (ett utsnitt, `Seabed.window`)."""
        b = math.radians(self.bearing)
        return replace(self, edge=self.edge - dx * math.sin(b) - dy * math.cos(b))

    def moved(self, rng: random.Random, err_nm: float) -> Bank:
        return replace(self, edge=self.edge + rng.gauss(0, err_nm),
                       depth=self.depth + rng.gauss(0, 15))


@dataclass(frozen=True)
class Seamount:
    x: float
    y: float
    peak: float                 # toppens djup, m
    radius: float               # nm (gaussisk)

    def apply(self, x, y, d):
        r2 = ((x - self.x) ** 2 + (y - self.y) ** 2) / self.radius ** 2
        return np.where(d > self.peak, d - (d - self.peak) * np.exp(-r2), d)

    def shifted(self, dx: float, dy: float) -> Seamount:
        return replace(self, x=self.x - dx, y=self.y - dy)

    def moved(self, rng: random.Random, err_nm: float) -> Seamount:
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(0.5, 1.0) * err_nm * 1.6
        return replace(self, x=self.x + r * math.sin(a), y=self.y + r * math.cos(a),
                       peak=max(50.0, self.peak + rng.gauss(0, 40)),
                       radius=self.radius * rng.uniform(1.0, 1.3))


@dataclass(frozen=True)
class Ridge:
    x: float                    # en punkt på ryggen
    y: float
    bearing: float              # ryggens riktning
    crest: float                # medeldjup på krönet, m
    half_width: float           # nm (gaussisk)
    wave_amp: float = 0.0       # krönets variation längs ryggen, m
    wave_nm: float = 6.0
    wave_phase: float = 0.0

    def apply(self, x, y, d):
        along, across = _line_coords(x, y, self.x, self.y, self.bearing)
        crest = self.crest + self.wave_amp * np.sin(2 * math.pi * along / self.wave_nm
                                                    + self.wave_phase)
        w = np.exp(-(across / self.half_width) ** 2)
        return np.where(d > crest, d - (d - crest) * w, d)

    def shifted(self, dx: float, dy: float) -> Ridge:
        return replace(self, x=self.x - dx, y=self.y - dy)

    def moved(self, rng: random.Random, err_nm: float) -> Ridge:
        b = math.radians(self.bearing + 90)
        off = rng.gauss(0, err_nm)
        return replace(self, x=self.x + off * math.sin(b), y=self.y + off * math.cos(b),
                       crest=self.crest + rng.gauss(0, 60), wave_amp=self.wave_amp * 0.5)


@dataclass(frozen=True)
class Canyon:
    x: float
    y: float
    bearing: float
    deepen: float               # m djupare i mitten
    half_width: float           # nm

    def apply(self, x, y, d):
        _, across = _line_coords(x, y, self.x, self.y, self.bearing)
        return d + self.deepen * np.exp(-(across / self.half_width) ** 2) * np.clip(d / 600, 0, 1)

    def shifted(self, dx: float, dy: float) -> Canyon:
        return replace(self, x=self.x - dx, y=self.y - dy)

    def moved(self, rng: random.Random, err_nm: float) -> Canyon:
        b = math.radians(self.bearing + 90)
        off = rng.gauss(0, err_nm)
        return replace(self, x=self.x + off * math.sin(b), y=self.y + off * math.cos(b),
                       half_width=self.half_width * 1.5, deepen=self.deepen * 0.7)


@dataclass(frozen=True)
class Coast:
    """Kust: land norr om en vågig strandlinje, en farled genom landet och en bukt innanför.

    Djupet utanför stranden växer snabbt (kustbank som stupar mot djuphavet). Land får
    negativt djup; Seabed måste då ha min_depth under noll."""
    shore_y: float              # strandlinjens medelläge (nm norrut)
    wave_amp: float
    wave_nm: float
    wave_phase: float
    channel_x: float            # farledens mitt (nm österut), går rakt norrut
    channel_w: float            # bredd, nm
    channel_depth: float        # m
    bay_x: float
    bay_y: float
    bay_rx: float
    bay_ry: float
    bay_depth: float            # mitt i bukten, m
    shelf_m_per_nm: float = 60.0
    land_m: float = -10.0

    def shore(self, x):
        return self.shore_y + self.wave_amp * np.sin(2 * np.pi * x / self.wave_nm + self.wave_phase)

    def apply(self, x, y, d):
        s = self.shore(x) - y                       # nm till havs från stranden
        shelf = 8.0 + self.shelf_m_per_nm * s + 300.0 * s * s
        out = np.where(s > 0, np.minimum(d, shelf), self.land_m)
        chan = (np.abs(x - self.channel_x) < self.channel_w / 2) & \
            (y > self.shore(x) - 0.6) & (y < self.bay_y)
        out = np.where(chan, np.maximum(out, self.channel_depth), out)
        e = ((x - self.bay_x) / self.bay_rx) ** 2 + ((y - self.bay_y) / self.bay_ry) ** 2
        out = np.where(e < 1, np.maximum(out, self.bay_depth * (1 - 0.45 * e)), out)
        return out

    def moved(self, rng: random.Random, err_nm: float) -> Coast:
        """Kusten är bättre kartlagd än djuphavet: små fel i läge och djup."""
        f = 0.3 * err_nm
        return replace(self, shore_y=self.shore_y + rng.gauss(0, f),
                       channel_x=self.channel_x + rng.gauss(0, f),
                       channel_depth=self.channel_depth * rng.uniform(0.9, 1.1),
                       bay_depth=self.bay_depth * rng.uniform(0.9, 1.1))


def _polyline_coords(x, y, path: tuple[tuple[float, float], ...], open_ends: bool = True):
    """(index, andel, avstånd) till närmaste segment av en linje; första och sista segmentet
    förlängs ut i det oändliga (fjorden fortsätter utanför kortet och ut i mynningen), utom
    med open_ends=False (en vik som tar slut)."""
    best_d = best_i = best_t = None
    n = len(path) - 1
    for i in range(n):
        (ax, ay), (bx, by) = path[i], path[i + 1]
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        t = ((x - ax) * dx + (y - ay) * dy) / L2
        lo = -np.inf if i == 0 and open_ends else 0.0
        hi = np.inf if i == n - 1 and open_ends else 1.0
        t = np.clip(t, lo, hi)
        d = np.hypot(x - (ax + t * dx), y - (ay + t * dy))
        if best_d is None:
            best_d, best_i, best_t = d, np.zeros_like(d, dtype=int), t
        else:
            closer = d < best_d
            best_d = np.where(closer, d, best_d)
            best_i = np.where(closer, i, best_i)
            best_t = np.where(closer, t, best_t)
    return best_i, best_t, best_d


@dataclass(frozen=True)
class Fjord:
    """Fjordkust: hav norr om en vågig strandlinje, land söder om den utom längs en fjord.

    Fjorden följer `path` (söder → norr, sista punkten ute i mynningen) med halva bredden
    och mittdjupet i varje punkt; väggarna stupar brant. Holmar (x, y, radie) är land med
    brant strand. Land får negativt djup; Seabed måste då ha min_depth under noll."""
    shore_y: float              # strandlinjens medelläge mot havet (nm norrut)
    wave_amp: float
    wave_nm: float
    wave_phase: float
    path: tuple[tuple[float, float], ...]
    half_w: tuple[float, ...]   # nm, per punkt
    depth: tuple[float, ...]    # m mitt i fjorden, per punkt
    islands: tuple[tuple[float, float, float], ...] = ()
    shelf_m_per_nm: float = 120.0
    land_m: float = -10.0

    def shore(self, x):
        return self.shore_y + self.wave_amp * np.sin(2 * np.pi * x / self.wave_nm + self.wave_phase)

    def _along(self, x, y):
        """Halva bredden, mittdjupet och avståndet från mittlinjen på platsen."""
        i, t, d = _polyline_coords(x, y, self.path)
        hw, dp = np.asarray(self.half_w), np.asarray(self.depth)
        j = np.minimum(i + 1, len(self.path) - 1)
        tc = np.clip(t, 0.0, 1.0)
        return hw[i] + (hw[j] - hw[i]) * tc, dp[i] + (dp[j] - dp[i]) * tc, d

    def in_fjord(self, x, y, margin: float = 0.0):
        """Innanför mynningen (söder om strandlinjen + margin nm) och i fjorden."""
        hw, _, d = self._along(x, y)
        return (y < self.shore(x) + margin) & (d < hw + max(margin, 0.0))

    def apply(self, x, y, d):
        s = y - self.shore(x)                       # nm till havs från stranden
        shelf = 8.0 + self.shelf_m_per_nm * s + 300.0 * s * s
        out = np.where(s > 0, np.minimum(d, shelf), self.land_m)
        hw, dp, a = self._along(x, y)
        u = np.clip(a / hw, 0.0, 1.0)
        fj = np.where(a < hw, np.minimum(dp * (1 - u ** 4), d), self.land_m)
        out = np.maximum(out, fj)
        for ix, iy, r in self.islands:
            di = np.hypot(x - ix, y - iy) - r
            out = np.where(di < 0, self.land_m, np.minimum(out, 8.0 + 1000.0 * di))
        return out

    def moved(self, rng: random.Random, err_nm: float) -> Fjord:
        """Hemmavattnen är väl kartlagda: små fel i läge och djup."""
        f = 0.3 * err_nm
        path = tuple((px + rng.gauss(0, f), py + rng.gauss(0, f)) for px, py in self.path)
        isl = tuple((ix + rng.gauss(0, f), iy + rng.gauss(0, f), r) for ix, iy, r in self.islands)
        return replace(self, shore_y=self.shore_y + rng.gauss(0, f), path=path, islands=isl,
                       depth=tuple(dp * rng.uniform(0.9, 1.1) for dp in self.depth))


FIRTH_GRID_NM = 0.05            # Firth: rutnätets steg (bilinjärt däremellan)
FIRTH_GRID_LO, FIRTH_GRID_HI = -2.0, 42.0


@dataclass(frozen=True)
class Firth:
    """Innanhav med öar (Firth of Clyde): vatten bara i bassängerna, land runt om.

    Varje bassäng är en mittlinje (söder → norr) med halva bredden och mittdjupet i varje punkt;
    väggarna stupar brant (djup · (1 − u⁴)). Första bassängens södra ände går ut ur kortet (havet),
    de andra är vikar som tar slut. Öarna är ellipser (x, y, rx, ry, vridning i grader) med brant
    strand. Land får negativt djup; Seabed måste då ha min_depth under noll."""
    basins: tuple[tuple[tuple[tuple[float, float], ...], tuple[float, ...], tuple[float, ...]], ...]
    islands: tuple[tuple[float, float, float, float, float], ...] = ()
    land_m: float = -10.0
    beach_m_per_nm: float = 400.0       # öarnas strand: så brant ned från 8 m

    def _along(self, k: int, x, y):
        path, half_w, depth = self.basins[k]
        # havet: första bassängens södra ände fortsätter ut ur kortet; vikarna tar slut
        i, t, d = _polyline_south_open(x, y, path) if k == 0 else \
            _polyline_coords(x, y, path, open_ends=False)
        hw, dp = np.asarray(half_w), np.asarray(depth)
        j = np.minimum(i + 1, len(path) - 1)
        tc = np.clip(t, 0.0, 1.0)
        return hw[i] + (hw[j] - hw[i]) * tc, dp[i] + (dp[j] - dp[i]) * tc, d

    def water(self, x, y):
        """Vattendjupet enligt bassängerna (land där ingen bassäng når)."""
        out = np.full(np.broadcast(np.asarray(x, dtype=float), np.asarray(y, dtype=float)).shape,
                      self.land_m)
        for k in range(len(self.basins)):
            hw, dp, a = self._along(k, x, y)
            u = np.clip(a / hw, 0.0, 1.0)
            out = np.maximum(out, np.where(a < hw, dp * (1 - u ** 4), self.land_m))
        return out

    def apply(self, x, y, d):
        return np.minimum(np.maximum(d, self.land_m), self._field(x, y))

    def _exact(self, x, y):
        """Bassängerna och öarna utan grunddjupet (det minsta av dem gäller)."""
        out = self.water(x, y)
        for ix, iy, rx, ry, rot in self.islands:
            c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
            dx, dy = x - ix, y - iy
            u, v = (dx * c - dy * s) / rx, (dx * s + dy * c) / ry
            di = (np.hypot(u, v) - 1.0) * min(rx, ry)       # nm utanför stranden (ungefär)
            out = np.where(di < 0, self.land_m, np.minimum(out, 8.0 + self.beach_m_per_nm * di))
        return out

    @cached_property
    def _grid(self):
        """_exact på ett rutnät (FIRTH_GRID_NM) över kortet, en gång: bilinjärt mellan punkterna.
        Utanför rutnätet räknas det exakt. Lika bassänger och öar delar rutnätet (`_firth_grid`)."""
        return _firth_grid(self)

    def _field(self, x, y):
        x = np.asarray(x, dtype=float)
        y = np.asarray(y, dtype=float)
        xs, z = self._grid
        n = len(xs) - 1
        fx = (x - FIRTH_GRID_LO) / FIRTH_GRID_NM
        fy = (y - FIRTH_GRID_LO) / FIRTH_GRID_NM
        inside = (fx >= 0) & (fx <= n) & (fy >= 0) & (fy <= n)
        i = np.clip(np.floor(fx).astype(int), 0, n - 1)
        j = np.clip(np.floor(fy).astype(int), 0, n - 1)
        tx, ty = np.clip(fx - i, 0.0, 1.0), np.clip(fy - j, 0.0, 1.0)
        v = (z[j, i] * (1 - tx) * (1 - ty) + z[j, i + 1] * tx * (1 - ty)
             + z[j + 1, i] * (1 - tx) * ty + z[j + 1, i + 1] * tx * ty)
        if np.all(inside):
            return v
        return np.where(inside, v, self._exact(x, y))

    def moved(self, rng: random.Random, err_nm: float) -> Firth:
        """Det brittiska kortet är noggrant: stränder och öar flyttade lite, djupen ±5 %."""
        f = err_nm
        basins = tuple((tuple((px + rng.gauss(0, f), py + rng.gauss(0, f)) for px, py in path),
                        hw, tuple(dp * rng.uniform(0.95, 1.05) for dp in depth))
                       for path, hw, depth in self.basins)
        isl = tuple((ix + rng.gauss(0, f), iy + rng.gauss(0, f), rx, ry, rot)
                    for ix, iy, rx, ry, rot in self.islands)
        return replace(self, basins=basins, islands=isl)


@lru_cache(maxsize=2)
def _firth_grid(firth: Firth) -> tuple[np.ndarray, np.ndarray]:
    """Rutnätet (6 MB), ett per innehåll i processen: botten och kortet ur sparfilen är andra objekt än områdets (UT3)."""
    xs = np.arange(FIRTH_GRID_LO, FIRTH_GRID_HI + FIRTH_GRID_NM / 2, FIRTH_GRID_NM)
    gx, gy = np.meshgrid(xs, xs)                    # [rad=y, kolumn=x]
    z = firth._exact(gx, gy)
    xs.flags.writeable = z.flags.writeable = False
    return xs, z


def _polyline_south_open(x, y, path):
    """Som _polyline_coords, men bara första segmentet förlängs (söderut ut ur kortet)."""
    i, t, d = _polyline_coords(x, y, path, open_ends=False)
    (ax, ay), (bx, by) = path[0], path[1]
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t0 = np.minimum(((x - ax) * dx + (y - ay) * dy) / L2, 1.0)
    d0 = np.hypot(x - (ax + t0 * dx), y - (ay + t0 * dy))
    use = d0 < d
    return np.where(use, 0, i), np.where(use, t0, t), np.where(use, d0, d)


Feature = Bank | Seamount | Ridge | Canyon | Coast | Fjord | Firth


# Vrak (förslag 3, 2026-11-25): ett skrov på botten som reser sig några meter. Ekolodet ser det när vi går
# rakt över (WRECK_ECHO_NM), och ett vrak som står på kortet ger då en fix. En ubåt som ligger på botten
# bredvid ett vrak smälter ihop med dess eko (WRECK_CLUTTER_DB mer i jagarens aktiva sonar).
WRECK_ECHO_NM = 0.04
WRECK_UNCHARTED_P = 0.25    # så stor andel av vraken saknas på kortet
WRECKS_KUBA = ("tankfartyg, sänkt 1942", "fraktfartyg, sänkt 1942", "okänt vrak")
WRECKS_COAST = ("fiskebåt", "fraktfartyg", "okänt vrak")
WRECKS_CLYDE = ("eskorthangarfartyg, sänkt 1943", "fraktfartyg", "okänt vrak")
WRECK_CLUTTER_NM = 0.1
WRECK_CLUTTER_DB = 8.0


@dataclass(frozen=True)
class Wreck:
    x: float
    y: float
    height_m: float             # så högt reser det sig över botten
    what: str                   # vad kortet (eller ekolodet) säger: "vrak", "tankfartyg, sänkt 1942" …


def wreck_near(seabed: Seabed | None, x: float, y: float, r_nm: float) -> Wreck | None:
    if seabed is None:
        return None
    best = min(seabed.wrecks, key=lambda w: math.dist((x, y), (w.x, w.y)), default=None)
    return best if best is not None and math.dist((x, y), (best.x, best.y)) <= r_nm else None


def place_wrecks(seabed: Seabed, seed: float, n: int, x_range: tuple[float, float],
                 y_range: tuple[float, float], whats: tuple[str, ...], max_depth: float = 400.0) -> Seabed:
    """Lägg n vrak på botten i rutan (inte djupare än max_depth). Egen slump ur seed: vraken flyttar
    inte resten av scenariots dragningar."""
    rng = random.Random(seed)
    out = []
    for _ in range(n * 20):
        if len(out) >= n:
            break
        x, y = rng.uniform(*x_range), rng.uniform(*y_range)
        if 30.0 < seabed.depth_at(x, y) <= max_depth:
            out.append(Wreck(x, y, rng.uniform(6.0, 16.0), rng.choice(whats)))
    return replace(seabed, wrecks=tuple(out))


@dataclass(frozen=True)
class Seabed:
    base: float                                     # djup i origo, m
    gradient: tuple[float, float] = (0.0, 0.0)      # m per nm österut, norrut
    features: tuple[Feature, ...] = ()
    # ojämnhet: (kx, ky, fas, andel av djupet) – summan av några vågor
    rough: tuple[tuple[float, float, float, float], ...] = field(default_factory=tuple)
    accuracy_nm: float = 0.0                        # sjökort: angiven lägesnoggrannhet
    min_depth: float = 20.0                         # under noll: land (kust)
    contour_levels: tuple[int, ...] = CONTOUR_LEVELS
    wrecks: tuple[Wreck, ...] = ()                  # vrak på botten (sjökortet: de kartlagda)

    def depths(self, x, y):
        """Djupet (m) för skalärer eller numpy-matriser i nm."""
        x = np.asarray(x, dtype=float)
        y = np.asarray(y, dtype=float)
        d = self.base + self.gradient[0] * x + self.gradient[1] * y + 0 * x * y
        for f in self.features:
            if not isinstance(f, Canyon):
                d = f.apply(x, y, d)
        for f in self.features:
            if isinstance(f, Canyon):
                d = f.apply(x, y, d)
        if self.rough:
            n = sum(a * np.sin(kx * x + ky * y + ph) for kx, ky, ph, a in self.rough)
            d = d * (1 + n)
        return np.maximum(d, self.min_depth)

    def depth_at(self, x: float, y: float) -> float:
        return float(self.depths(x, y))

    def slope(self, x: float, y: float, h: float = 0.05) -> float:
        """Lutning i m per nm."""
        dx = (self.depth_at(x + h, y) - self.depth_at(x - h, y)) / (2 * h)
        dy = (self.depth_at(x, y + h) - self.depth_at(x, y - h)) / (2 * h)
        return math.hypot(dx, dy)

    def bottom_type(self, x: float, y: float) -> str:
        """lera, sand eller klippa: berg, ryggkrön och branta sluttningar är klippa."""
        for f in self.features:
            if isinstance(f, Seamount) and math.dist((x, y), (f.x, f.y)) < f.radius * 1.2:
                return "klippa"
            if isinstance(f, Ridge) and abs(_line_coords(x, y, f.x, f.y, f.bearing)[1]) \
                    < f.half_width * 0.8:
                return "klippa"
        if self.slope(x, y) > ROCK_SLOPE_M_PER_NM:
            return "klippa"
        return "sand" if self.depth_at(x, y) < SAND_DEPTH_M else "lera"

    def chart_copy(self, rng: random.Random, err_nm: float, miss_p: float = 0.25) -> Seabed:
        """Det gamla sjökortets bild: formerna flyttade, utjämnade, ibland ett berg som saknas."""
        feats = []
        for f in self.features:
            if isinstance(f, Seamount) and rng.random() < miss_p:
                continue
            feats.append(f.moved(rng, err_nm))
        # vraken: de flesta står på kortet (lite fel i läget), något saknas; egen slump ur läget, så att
        # kortets övriga dragningar inte flyttas
        wr = random.Random(round(sum(w.x * 7 + w.y for w in self.wrecks) * 1000))
        wrecks = tuple(replace(w, x=w.x + wr.gauss(0, err_nm * 0.3), y=w.y + wr.gauss(0, err_nm * 0.3))
                       for w in self.wrecks if wr.random() >= WRECK_UNCHARTED_P)
        return Seabed(self.base + rng.gauss(0, 40), self.gradient, tuple(feats),
                      accuracy_nm=err_nm, min_depth=self.min_depth,
                      contour_levels=self.contour_levels, wrecks=wrecks)

    def window(self, x0: float, y0: float) -> Seabed:
        """Utsnittet med origo i (x0, y0) (7.3: en kvadrat ur Karibiens kort): samma djup, `window(x0, y0).depths(x, y)
        == depths(x0 + x, y0 + y)`. Bara djuphavets former (bank, berg, rygg, ränna), inte kust eller fjord."""
        g = self.gradient
        rough = tuple((kx, ky, ph + kx * x0 + ky * y0, a) for kx, ky, ph, a in self.rough)
        wrecks = tuple(replace(w, x=w.x - x0, y=w.y - y0) for w in self.wrecks)
        return replace(self, base=self.base + g[0] * x0 + g[1] * y0,
                       features=tuple(f.shifted(x0, y0) for f in self.features), rough=rough, wrecks=wrecks)

    @property
    def has_land(self) -> bool:
        return self.min_depth < 0


def _rough(rng: random.Random, n: int, amp: float) -> tuple:
    out = []
    for _ in range(n):
        k = rng.uniform(0.6, 3.0)                   # våglängd ~2–10 nm
        a = rng.uniform(0, 2 * math.pi)
        out.append((k * math.sin(a), k * math.cos(a), rng.uniform(0, 2 * math.pi),
                    amp * rng.uniform(0.4, 1.0) / math.sqrt(n)))
    return tuple(out)


def kuba_seabed(rng: random.Random, start: tuple[float, float], size: float = 20.0) -> Seabed:
    """Kvadrat 7: djuphav med en bank längs västra eller östra sidan, ett berg och en ränna."""
    deep = rng.uniform(2000, 2500)
    west = rng.random() < 0.5
    bank_depth = rng.uniform(120, 200)
    edge_in = rng.uniform(4.5, 5.5)                 # kantens avstånd från sidan, nm
    bank = Bank(bearing=90.0 if west else 270.0,
                edge=edge_in if west else -(size - edge_in),
                width=rng.uniform(2.0, 3.0), depth=bank_depth)
    bank_x = 0.0 if west else size
    for _ in range(100):
        mx, my = rng.uniform(3, size - 3), rng.uniform(4, size - 2)
        if math.dist((mx, my), start) > 4 and abs(mx - bank_x) > 9:
            break
    mount = Seamount(mx, my, peak=rng.uniform(250, 400), radius=rng.uniform(1.0, 1.6))
    canyon = Canyon(x=edge_in if west else size - edge_in, y=rng.uniform(6, size - 4),
                    bearing=(90.0 if west else 270.0) + rng.uniform(-35, 35),
                    deepen=rng.uniform(250, 450), half_width=rng.uniform(0.25, 0.4))
    sb = Seabed(base=deep - 150, gradient=(0.0, 15.0), features=(bank, mount, canyon),
                rough=_rough(rng, 6, 0.06))
    # vrak från kriget på banken (tyska ubåtar sänkte tankfartyg i Karibien 1942)
    bx = (0.5, edge_in - 0.5) if west else (size - edge_in + 0.5, size - 0.5)
    return place_wrecks(sb, deep, 2, bx, (2.0, size - 2.0), WRECKS_KUBA)


KARIBIEN_SIZE_NM = 60.0


def karibien_seabed(rng: random.Random, size: float = KARIBIEN_SIZE_NM) -> Seabed:
    """Kvadraterna norr om Kuba (7.3, världspatrullens 60 × 60 nm; scenariernas kvadrater är utsnitt ur den): djuphav
    som djupnar norrut, västra banken (fiskeläget och ankarplatsen vid kanten) och bankkanten i nordostra hörnet, en ränna
    genom västra banken, mittgrundet och ett berg i varje kvadrat som scenarierna spelar i, och vrak från kriget på
    bankerna. Djupt längs Kuba (Gamla Bahamakanalen).

    Bankerna är smala (mätt 2026-12-21): över en bank på 150–250 m kommer båten inte under jagarnas laddningar. Med
    västra banken 16 nm bred och en kustbank 10 nm längs Kuba förlorade verktygsboten 2 ⇒ 5 av 8 i världen, alla över
    bankerna (och 5 av 8 med 11 och 5 nm). Förut var det en bank 5 nm bred längs ena sidan."""
    deep = rng.uniform(1900, 2200)
    west = Bank(bearing=90.0, edge=rng.uniform(6.5, 7.5), width=rng.uniform(2.0, 3.0), depth=rng.uniform(130, 180))
    ne_edge = rng.uniform(110.0, 113.0) / math.sqrt(2)          # x + y ≈ 111: nordostra hörnet
    northeast = Bank(bearing=225.0, edge=-ne_edge, width=rng.uniform(2.0, 3.0), depth=rng.uniform(140, 200))
    mounts = (
        Seamount(30.0 + rng.uniform(-1, 1), 30.0 + rng.uniform(-1, 1), peak=rng.uniform(150, 220),
                 radius=rng.uniform(1.8, 2.4)),                                          # mittgrundet
        Seamount(47.0 + rng.uniform(-1, 1), 54.0 + rng.uniform(-1, 1), peak=rng.uniform(250, 400),
                 radius=rng.uniform(1.0, 1.6)),                                          # i kvadrat 7
        Seamount(26.0 + rng.uniform(-1, 1), 50.0 + rng.uniform(-1, 1), peak=rng.uniform(250, 400),
                 radius=rng.uniform(1.0, 1.6)),                                          # i kvadrat 12
        Seamount(50.0 + rng.uniform(-1, 1), 22.0 + rng.uniform(-1, 1), peak=rng.uniform(250, 400),
                 radius=rng.uniform(1.0, 1.6)),                                          # i kvadrat 14
    )
    canyon = Canyon(x=west.edge, y=rng.uniform(24, 36), bearing=90.0 + rng.uniform(-35, 35),
                    deepen=rng.uniform(250, 450), half_width=rng.uniform(0.25, 0.4))
    sb = Seabed(base=deep - 150, gradient=(0.0, 12.0), features=(west, northeast, *mounts, canyon),
                rough=_rough(rng, 8, 0.06))
    wrecks = []
    for n, xr, yr in ((3, (0.5, west.edge - 0.5), (4.0, size - 2.0)),
                      (1, (50.0, size - 0.5), (50.0, size - 0.5))):
        wrecks += place_wrecks(sb, rng.random(), n, xr, yr, WRECKS_KUBA).wrecks
    return replace(sb, wrecks=tuple(wrecks))


COAST_CONTOUR_LEVELS = (0, 20, 50, 200, 1000)


def strait_seabed(rng: random.Random, size: float = 14.0) -> Seabed:
    """Inloppet: djuphav i söder, kustbank, land i norr med farled in till en grund bukt."""
    cx = size / 2 + rng.uniform(-1.0, 1.0)
    coast = Coast(shore_y=size * 0.64 + rng.uniform(-0.3, 0.3), wave_amp=rng.uniform(0.2, 0.4),
                  wave_nm=rng.uniform(4.0, 7.0), wave_phase=rng.uniform(0, 2 * math.pi),
                  channel_x=cx, channel_w=rng.uniform(0.6, 0.8),
                  channel_depth=rng.uniform(35, 45),
                  bay_x=cx + rng.uniform(-0.5, 0.5), bay_y=size * 0.87, bay_rx=rng.uniform(2.2, 2.8),
                  bay_ry=rng.uniform(1.1, 1.4), bay_depth=rng.uniform(24, 30))
    sb = Seabed(base=rng.uniform(1600, 2000), gradient=(0.0, 0.0), features=(coast,),
                rough=_rough(rng, 4, 0.04), min_depth=-30.0,
                contour_levels=COAST_CONTOUR_LEVELS)
    return place_wrecks(sb, coast.shore_y, 2, (1.0, size - 1.0), (size * 0.3, coast.shore_y), WRECKS_COAST,
                        max_depth=300.0)


FJORD_CONTOUR_LEVELS = (0, 20, 50, 100, 200)
ISLAND_CLEAR_NM = 0.5           # holmarnas insida minst så långt från fjordens mitt


def kola_seabed(rng: random.Random, size: float = 16.0) -> Seabed:
    """Kolafjorden från Poljarnyj ut till Barents hav (stiliserad): fjorden går från
    södra kanten norrut med en böj åt öster, ett par holmar, mynningen ungefär 7 nm norrut
    och sedan kustbanken som stupar mot 350–420 m (provdjup 300 m går)."""
    x0 = size * 0.4 + rng.uniform(-0.5, 0.5)
    mouth_y = 8.0 + rng.uniform(-0.4, 0.4)
    bend = rng.uniform(0.8, 1.6)                    # så långt åt öster vid mynningen
    path = ((x0, -2.0), (x0 + rng.uniform(-0.2, 0.2), 2.5),
            (x0 + bend * 0.5, 5.0 + rng.uniform(-0.3, 0.3)),
            (x0 + bend, mouth_y), (x0 + bend + rng.uniform(-0.3, 0.3), mouth_y + 1.5))
    half_w = (0.55, rng.uniform(0.6, 0.75), rng.uniform(0.65, 0.85), rng.uniform(0.8, 1.0), 1.4)
    depth = (rng.uniform(110, 150), rng.uniform(130, 180), rng.uniform(160, 220),
             rng.uniform(180, 240), 240.0)
    islands = []
    for k in (1, 2):                                # en holme vid var sida av mittenbenen
        (ax, ay), (bx, by) = path[k], path[k + 1]
        f = rng.uniform(0.3, 0.7)
        cx, cy = ax + (bx - ax) * f, ay + (by - ay) * f
        L = math.hypot(bx - ax, by - ay)
        nx, ny = (by - ay) / L, -(bx - ax) / L      # åt höger längs leden
        side = rng.choice((-1.0, 1.0))
        w = half_w[k] + (half_w[k + 1] - half_w[k]) * f
        r = rng.uniform(0.12, 0.2)
        # nära stranden: farleden (0,15–0,2 nm åt sidorna) går fritt innanför holmen
        off = side * max(w * 0.95, ISLAND_CLEAR_NM + r)
        islands.append((cx + nx * off, cy + ny * off, r))
    fjord = Fjord(shore_y=mouth_y - 0.3, wave_amp=rng.uniform(0.2, 0.4),
                  wave_nm=rng.uniform(4.0, 7.0), wave_phase=rng.uniform(0, 2 * math.pi),
                  path=path, half_w=half_w, depth=depth, islands=tuple(islands))
    return Seabed(base=rng.uniform(330, 370), gradient=(0.0, 4.0), features=(fjord,),
                  rough=_rough(rng, 4, 0.04), min_depth=-30.0,
                  contour_levels=FJORD_CONTOUR_LEVELS)


def arctic_seabed(rng: random.Random, size: float = 20.0) -> Seabed:
    """Nord-3: djuphavsslätt med en rygg som korsar området."""
    ridge = Ridge(x=rng.uniform(6, size - 6), y=rng.uniform(6, size - 6),
                  bearing=rng.uniform(20, 160), crest=rng.uniform(900, 1200),
                  half_width=rng.uniform(1.2, 2.0), wave_amp=rng.uniform(100, 200),
                  wave_nm=rng.uniform(5, 9), wave_phase=rng.uniform(0, 2 * math.pi))
    return Seabed(base=rng.uniform(3300, 3800), gradient=(rng.uniform(-10, 10), 0.0),
                  features=(ridge,), rough=_rough(rng, 6, 0.03))


def bjorno_seabed(rng: random.Random, size: float = 24.0) -> Seabed:
    """Björnöpassagen (V4): Björnöbanken i norr, och rännan i öst–västlig riktning i söder, djup nog för 200 meter."""
    bank = Bank(bearing=180.0, edge=-(size - rng.uniform(5.0, 6.0)), width=rng.uniform(4.0, 5.0), depth=rng.uniform(90, 120))
    channel = Canyon(x=size / 2, y=rng.uniform(8.0, 10.0), bearing=rng.uniform(85, 95), deepen=rng.uniform(110, 140),
                     half_width=rng.uniform(3.5, 4.5))
    knoll = Seamount(rng.uniform(5, 8), rng.uniform(1.5, 3.0), peak=rng.uniform(230, 260), radius=rng.uniform(1.0, 1.6))
    return Seabed(base=rng.uniform(340, 370), gradient=(rng.uniform(-3, 0), 0.0), features=(channel, bank, knoll),
                  rough=_rough(rng, 6, 0.05))


def giuk_seabed(rng: random.Random, size: float = 24.0) -> Seabed:
    """Passet mellan Island och Färöarna (V4): ryggen tvärs i öst–väst, och en bred ränna genom den, djup nog för 200 meter."""
    ridge = Ridge(x=size / 2, y=size / 2 + rng.uniform(-1.0, 1.0), bearing=rng.uniform(84, 96), crest=rng.uniform(205, 225),
                  half_width=rng.uniform(2.5, 3.5), wave_amp=rng.uniform(8, 15), wave_nm=rng.uniform(6, 9),
                  wave_phase=rng.uniform(0, 2 * math.pi))
    channel = Canyon(x=rng.uniform(11.0, 13.0), y=size / 2, bearing=rng.uniform(-5, 5), deepen=rng.uniform(260, 320),
                     half_width=rng.uniform(5.0, 6.0))
    return Seabed(base=rng.uniform(480, 540), gradient=(0.0, rng.uniform(-3, 3)), features=(ridge, channel), rough=_rough(rng, 6, 0.04))


SHORE_STEP_DEG = 3          # stranden: en riktning var 3:e grad
SHORE_STEP_NM = 0.1


def shore_ranges(seabed: Seabed | None, x: float, y: float,
                 reach: float) -> list[tuple[float, float]]:
    """Avståndet till närmaste land i varje riktning ut till reach (sanning; bryggan och
    periskopet ser det med ögat). Landet är högre än horisonten, så ögonhöjden spelar ingen roll."""
    if seabed is None or not seabed.has_land:
        return []
    bearings = np.arange(0, 360, SHORE_STEP_DEG, dtype=float)
    dists = np.arange(SHORE_STEP_NM, reach + SHORE_STEP_NM / 2, SHORE_STEP_NM)
    if dists.size == 0:
        return []
    rad = np.radians(bearings)[:, None]
    xs = x + dists[None, :] * np.sin(rad)
    ys = y + dists[None, :] * np.cos(rad)
    land = seabed.depths(xs, ys) <= 0
    out = []
    for i, b in enumerate(bearings):
        hits = np.nonzero(land[i])[0]
        if hits.size:
            out.append((float(b), float(dists[hits[0]])))
    return out


# --- djupkurvor ---------------------------------------------------------------------
Segment = tuple[tuple[float, float], tuple[float, float]]


def contours(seabed: Seabed, x0: float, y0: float, x1: float, y1: float,
             levels=CONTOUR_LEVELS, step: float = CONTOUR_STEP_NM) -> dict[int, list[Segment]]:
    """Djupkurvor (marching squares) som linjestycken per nivå."""
    xs = np.arange(x0, x1 + step / 2, step)
    ys = np.arange(y0, y1 + step / 2, step)
    gx, gy = np.meshgrid(xs, ys)
    z = seabed.depths(gx, gy)
    out: dict[int, list[Segment]] = {}
    for lv in levels:
        segs: list[Segment] = []
        above = z > lv
        for j in range(len(ys) - 1):
            for i in range(len(xs) - 1):
                corners = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
                flags = [above[cj, ci] for ci, cj in corners]
                if all(flags) or not any(flags):
                    continue
                pts = []
                for k in range(4):
                    (ai, aj), (bi, bj) = corners[k], corners[(k + 1) % 4]
                    if flags[k] != flags[(k + 1) % 4]:
                        za, zb = z[aj, ai], z[bj, bi]
                        f = (lv - za) / (zb - za)
                        pts.append((float(xs[ai] + (xs[bi] - xs[ai]) * f),
                                    float(ys[aj] + (ys[bj] - ys[aj]) * f)))
                for k in range(0, len(pts) - 1, 2):
                    segs.append((pts[k], pts[k + 1]))
        if segs:
            out[lv] = segs
    return out


# --- bottenkontakt (sanning) --------------------------------------------------------
def keel_points(x: float, y: float, course: float) -> list[tuple[str, float, float]]:
    dx = math.sin(math.radians(course)) * HULL_HALF_NM
    dy = math.cos(math.radians(course)) * HULL_HALF_NM
    return [("midskepps", x, y), ("förskeppet", x + dx, y + dy), ("akterskeppet", x - dx, y - dy)]


def keel_clearance(seabed: Seabed, x: float, y: float, course: float, depth: float) -> float:
    """Minsta frigång (m) mellan kölen och botten. < 0 = kontakt."""
    return min(seabed.depth_at(px, py) - depth for _, px, py in keel_points(x, y, course))


SHALLOW_REVERB_M = 100.0        # grundare: efterklang från botten och ytan stör aktiv sonar
SHALLOW_REVERB_DB = 15.0        # vid noll meter; linjärt mot SHALLOW_REVERB_M


def shallow_reverb(world: World, x: float, y: float) -> float:
    """Avdrag (dB) för aktiv sonar mot ett mål på grunt vatten: efterklangen dränker ekot."""
    seabed = world.env.seabed
    if seabed is None:
        return 0.0
    d = seabed.depth_at(x, y)
    if d >= SHALLOW_REVERB_M:
        return 0.0
    return SHALLOW_REVERB_DB * (SHALLOW_REVERB_M - max(d, 0.0)) / SHALLOW_REVERB_M


def bottom_clutter(world: World, vessel) -> float:
    """Ekot från en ubåt som ligger på eller strax över botten drunknar i bottenekot (dB)."""
    seabed = world.env.seabed
    if seabed is None or not any(vessel is b for b in world.boats):
        return 0.0
    st = vessel.state
    wreck = WRECK_CLUTTER_DB if wreck_near(seabed, st.x, st.y, WRECK_CLUTTER_NM) is not None else 0.0
    if vessel.sys.on_bottom:
        return RESTING_CLUTTER_DB + wreck
    if seabed.depth_at(st.x, st.y) - st.depth < CLUTTER_M:
        return BOTTOM_CLUTTER_DB + wreck
    return 0.0


def bottom_contact(world: World, own, prev: tuple[float, float, float]) -> None:
    """Båten `own` (en av `World.boats`) mot botten efter förflyttningen."""
    seabed = world.env.seabed
    if seabed is None or own.sunk:
        return
    st, sys = own.state, own.sys
    if sys.on_bottom:
        return
    gap = keel_clearance(seabed, st.x, st.y, st.course, max(st.depth, SURFACE_DRAFT_M))
    if gap >= 0:
        if gap > CLEAR_M:
            sys.bottom_contact = False
        return
    px, py, pdepth = prev[:3]
    if sys.bottom_contact and not sys.settle and len(prev) > 3:
        # redan i kontakt: ett steg som inte gör det värre får gälla, så att båten kommer loss.
        # Gör giren det värre gäller förflyttningen med förra kursen.
        before = keel_clearance(seabed, px, py, prev[3], max(pdepth, SURFACE_DRAFT_M)) - 0.01
        if gap >= before:
            return
        if keel_clearance(seabed, st.x, st.y, prev[3], max(st.depth, SURFACE_DRAFT_M)) >= before:
            st.course = prev[3]
            return
    where = min(keel_points(st.x, st.y, st.course),
                key=lambda p: seabed.depth_at(p[1], p[2]))[0]
    speed = st.speed
    # tillbaka till förra läget, men aldrig under botten
    st.x, st.y = px, py

    def floor_at(course: float) -> float:
        return min(seabed.depth_at(p[1], p[2]) for p in keel_points(px, py, course))

    floor = floor_at(st.course)
    if len(prev) > 3 and floor < pdepth + 0.5 and floor_at(prev[3]) > floor:
        # det var giren som förde in fören i land: tillbaka till förra kursen också, annars
        # lyfts båten upp till det grundaste under den nya kursen (vid en brant strand ytan)
        st.course = prev[3]
        floor = floor_at(st.course)
    st.depth = max(0.0, min(pdepth, floor - 0.5))
    st.ordered_depth = min(st.ordered_depth, max(0.0, round(floor - BACKOFF_M)))
    if sys.settle and speed <= TOUCH_MAX_KN:
        # avsiktligt: vi lägger oss på botten och ligger kvar
        st.depth = st.ordered_depth = floor
        st.halt()
        sys.on_bottom = sys.bottom_contact = True
        kind = seabed.bottom_type(st.x, st.y)
        if kind == "klippa":
            sys.hull -= ROCK_HULL_DAMAGE
        own.alert("bottom.settled", depth=round(floor), kind=kind)
        return
    if sys.bottom_contact:
        # båten trycker mot land: den står still, loggen visar ingen fart genom vattnet
        st.speed = 0.0
        sys.hull_stop = (world.time, st.ordered_astern, "pressed")
        if world.time - sys.bottom_touch_t >= PRESSED_REPEAT_S:
            sys.bottom_touch_t = world.time
            own.alert("bottom.pressed", where=where, **({"astern": True} if st.ordered_astern else {}))
        return
    sys.bottom_contact = True
    if speed <= TOUCH_MAX_KN:
        if world.time - sys.bottom_touch_t >= TOUCH_REPEAT_S or not sys.bottom_touch_t:
            own.alert("bottom.touch", where=where, back_to=round(st.ordered_depth))
        sys.bottom_touch_t = world.time
        return
    sys.bottom_touch_t = world.time
    astern = st.astern
    st.halt()
    sys.hull_stop = (world.time, astern, "bottom")
    world.mission.setdefault("grounded_t", world.time)
    sys.hull -= 0.015 * speed
    if astern:
        hit = ["propulsion", "planes"]      # backat på grund: propellern och akterrodren
    else:
        hit = ["sonar"] if where == "förskeppet" else ["planes"] if where == "akterskeppet" \
            else [world.rng.choice(["sonar", "planes"])]
    if speed > 8:
        hit.append(world.rng.choice(["propulsion", "tubes"]))
    for c in hit:
        sys.health[c] = max(0.0, sys.health[c] - 0.05 * speed)
    leak = speed > LEAK_KN
    where_n = 9 if astern or where == "akterskeppet" else 1
    if leak:
        own.add_leak(where_n, "svetsfog" if speed > 8 else "rör", speed / 8.0)
    data = {"astern": True, "compartment": where_n} if astern else {"compartment": where_n}
    own.alert("bottom.collision", severity="svåra" if speed > 8 else "lätta", where=where,
              components=hit, leak=leak, back_to=round(st.ordered_depth), **data)


# --- fix mot botten (kunskap: kortet mot egna lodningar) ------------------------------
MATCH_STEP_NM = 0.05
MATCH_MIN_RANGE_NM = 0.5
MATCH_MAX_RANGE_NM = 3.0
MATCH_FIT_MAX = 4.0             # chi² per lodning på bästa läget: sämre = kortet stämmer inte


@dataclass(frozen=True)
class BottomMatch:
    dx: float                   # bästa förskjutning av besticket, nm
    dy: float
    sigma: float                # matchningens osäkerhet (utan kortets fel), nm, rms av axlarna
    prior_sigma: float          # bestickets osäkerhet före fixen
    sigma_minor: float = 0.0    # bäst bestämda riktningen
    sigma_major: float = 0.0    # sämst bestämda riktningen
    minor_bearing: float = 0.0  # kurs (0–180) längs vilken läget är bäst bestämt
    fit: float = 0.0            # chi² per lodning på bästa läget (utan besticket)

    @property
    def consistent(self) -> bool:
        """Passar lodningarna kortet någonstans i närheten?"""
        return self.fit <= MATCH_FIT_MAX

    @property
    def line_of_position(self) -> bool:
        """Bara en led bestämd: läget tvärs djupkurvorna men inte längs dem."""
        return self.sigma_minor < 0.5 * self.sigma_major


def sounding_error(depth):
    """Förväntad skillnad (m) mellan en lodning och kortets djup: lod, ojämnhet, kortfel."""
    return 0.08 * np.asarray(depth) + 20.0


def match_soundings(chart: Seabed, points: list[tuple[float, float]], depths: list[float],
                    prior_sigma: float) -> BottomMatch:
    """Var på kortet passar lodningarna bäst? points är besticket vid varje lodning.

    Fördelning över förskjutningar (dx, dy) av hela serien: likelihood ur
    skillnaden mot kortets djup gånger bestickets osäkerhet som förhandsantagande.
    Platt botten ger en bred fördelning (sigma nära prior_sigma).
    """
    r = min(MATCH_MAX_RANGE_NM, max(MATCH_MIN_RANGE_NM, 3 * prior_sigma))
    off = np.arange(-r, r + MATCH_STEP_NM / 2, MATCH_STEP_NM)
    ox, oy = np.meshgrid(off, off)
    px = np.array([p[0] for p in points])[:, None, None]
    py = np.array([p[1] for p in points])[:, None, None]
    d = np.array(depths)[:, None, None]
    z = chart.depths(px + ox, py + oy)
    chi2 = (((z - d) / sounding_error(d)) ** 2).sum(axis=0)
    fit = float(chi2.min()) / len(depths)
    cost = chi2 + (ox ** 2 + oy ** 2) / max(prior_sigma, 0.05) ** 2
    w = np.exp(-(cost - cost.min()) / 2)
    w /= w.sum()
    mx, my = float((w * ox).sum()), float((w * oy).sum())
    cxx = float((w * (ox - mx) ** 2).sum())
    cyy = float((w * (oy - my) ** 2).sum())
    cxy = float((w * (ox - mx) * (oy - my)).sum())
    vals, vecs = np.linalg.eigh(np.array([[cxx, cxy], [cxy, cyy]]))
    minor = max(MATCH_STEP_NM, math.sqrt(max(vals[0], 0.0)))
    major = max(MATCH_STEP_NM, math.sqrt(max(vals[1], 0.0)))
    vx, vy = vecs[:, 0]
    bearing = math.degrees(math.atan2(vx, vy)) % 180
    rms = math.sqrt((minor ** 2 + major ** 2) / 2)
    return BottomMatch(mx, my, rms, prior_sigma, minor, major, bearing, fit)


# --- Firth of Clyde (Clyde-scenariot) --------------------------------------------------------
@dataclass(frozen=True)
class Lighthouse:
    """En fyr i fyrlistan: läge (nm) och lysvidd (nm).
    Samma post är sanningen (fyren lyser där) och kunskapen (navigatörens fyrlista)."""
    name: str
    x: float
    y: float
    range_nm: float


# Koordinater: nm österut och norrut från en punkt sydväst om Arran; Pladda ligger i (14, 4).
# Ungefär som kortet (Admiralty 2131/2220), förenklat: Arran och Cumbraeöarna som ellipser,
# Bute och Cowal som bassängens västra strand.
CLYDE_SIZE_NM = 40.0
CLYDE_LIGHTS = (
    Lighthouse("Pladda", 14.1, 3.85, 17.0),   # tre blixtar var 30:e sekund
    Lighthouse("Holy Isle", 15.95, 9.25, 18.0),   # två blixtar var 20:e sekund
    Lighthouse("Lady Isle", 28.55, 9.95, 11.0),   # fyra blixtar var 30:e sekund
    Lighthouse("Little Cumbrae", 18.55, 17.25, 14.0),   # blixt var 6:e sekund
    Lighthouse("Toward Point", 18.4, 25.8, 18.0),   # blixt var 10:e sekund
    Lighthouse("Cloch Point", 23.75, 30.8, 8.0),   # blixt var 3:e sekund
)
CLYDE_HOLY_LOCH = (20.4, 33.15)          # ankarplatsen vid depåfartyget
CLYDE_PLADDA = (14.1, 3.85)


def clyde_seabed(rng: random.Random, size: float = CLYDE_SIZE_NM) -> Seabed:
    """Firth of Clyde från Pladda till Holy Loch (stiliserad): breda farvattnet mellan Arran och
    Ayrshire (Arrandjupet ~150 m), förträngningen vid Cumbraeöarna (västra rännan ~3,5 nm,
    Largs-rännan under 1 nm), sedan 3 nm brett förbi Toward och Dunoon, Holy Loch en grund vik
    västerut. Djupen varierar lite med `rng`; området har ett fast kort (`area.CLYDE.chart_seed`, 7.1)."""
    v = lambda d: d * rng.uniform(0.92, 1.08)          # noqa: E731
    main = (((16.0, -8.0), (17.0, 4.0), (18.5, 10.6), (18.3, 16.6), (20.0, 21.6), (20.1, 25.8),
             (22.3, 31.2), (23.6, 34.0)),
            (15.0, 13.7, 11.2, 6.0, 2.6, 1.75, 1.55, 1.1),
            (v(120), v(110), v(150), v(90), v(60), v(70), v(65), v(35)))
    holy_loch = (((21.7, 32.25), (20.4, 33.15), (19.1, 33.75)), (0.35, 0.3, 0.2),
                 (v(28), v(20), v(12)))
    islands = (
        (9.5, 12.5, 5.3, 8.6, 0.0),            # Arran
        (14.1, 3.95, 0.12, 0.2, 0.0),          # Pladda
        (15.6, 9.55, 0.45, 0.75, 10.0),        # Holy Isle
        (28.6, 10.0, 0.12, 0.12, 0.0),         # Lady Isle
        (19.0, 17.4, 0.45, 0.7, 20.0),         # Little Cumbrae
        (20.9, 20.3, 0.85, 1.5, 0.0),          # Great Cumbrae
    )
    firth = Firth(basins=(main, holy_loch), islands=islands)
    sb = Seabed(base=400.0, features=(firth,), rough=_rough(rng, 4, 0.03), min_depth=-30.0,
                contour_levels=FJORD_CONTOUR_LEVELS)
    return place_wrecks(sb, 1943.0, 3, (2.0, CLYDE_SIZE_NM - 2.0), (2.0, CLYDE_SIZE_NM - 2.0), WRECKS_CLYDE,
                        max_depth=200.0)


def light_visible(seabed: Seabed, light: Lighthouse, x: float, y: float) -> bool:
    """Syns fyren härifrån: inom lysvidden och inget land emellan (strandkanten vid fyren
    räknas inte)? Sanning när sanningens botten frågas, navigatörens bedömning med kortets."""
    d = math.hypot(x - light.x, y - light.y)
    if d > light.range_nm:
        return False
    if d < 0.5:
        return True
    n = max(4, int(d / 0.1))
    f = np.linspace(0.4 / d, 1.0 - 0.05 / d, n)
    xs, ys = light.x + (x - light.x) * f, light.y + (y - light.y) * f
    return bool((seabed.depths(xs, ys) > 0).all())


def _kuba_area(rng: random.Random, size: float, start: tuple[float, float] = (10.0, 3.0)) -> Seabed:
    """Karibiens kvadrater (7.3): `kuba_seabed` med havets storlek först, som de andra områdenas bottnar."""
    return kuba_seabed(rng, start, size)


# Områdenas bottnar (`area.AreaDef.seabed`, 7.1–7.3): byggs ur fröet och havets storlek
AREA_SEABEDS = {"clyde": clyde_seabed, "kola": kola_seabed, "bjorno": bjorno_seabed, "giuk": giuk_seabed, "arctic": arctic_seabed, "kuba": _kuba_area,
                "karibien": karibien_seabed}
