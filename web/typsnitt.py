"""Typsnittet i webbklienten: DejaVu Sans Mono, beskuret, med egna brailletecken, som woff2.

    uv run --with fonttools --with brotli python web/typsnitt.py <mapp med DejaVu-ttf>

DejaVu 2.37 (https://github.com/dejavu-fonts/dejavu-fonts/releases, dejavu-fonts-ttf-2.37) har
kyrilliska, ramtecken och block men ingen braille i Mono. Utan braille tog webbläsaren tecknen ur ett
annat typsnitt, med små punkter som inte låg i cellen: periskopbilden, kompassen och vattenfallet blev
glesa. Här ritas de 256 brailletecknen i cellen (två kolumner, fyra rader, jämnt fördelade över hela
radhöjden), så att bilderna går ihop över cellgränserna. Utfilerna (`web/client/fonts/`, klientens `stil.css`)
committas; kör om bara när tecknen eller punkterna ska ändras.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont

OUT = Path(__file__).resolve().parent / "client" / "fonts"
VARIANTS = {   # DejaVu-fil → utfil (client/src/stil.css: @font-face med vikt och stil)
    "DejaVuSansMono.ttf": "k114-mono.woff2",
    "DejaVuSansMono-Bold.ttf": "k114-mono-bold.woff2",
    "DejaVuSansMono-Oblique.ttf": "k114-mono-oblique.woff2",
    "DejaVuSansMono-BoldOblique.ttf": "k114-mono-boldoblique.woff2",
}
# Det spelet skriver: latin med svenska och tyska, grekiska (σ), kyrilliska, skiljetecken, pilar, matematik,
# ramtecken, block, geometriska former och symboler. Braille läggs till nedan.
RANGES = ((0x20, 0x7E), (0xA0, 0x17F), (0x2B0, 0x3FF), (0x400, 0x45F), (0x1D00, 0x1DBF), (0x2000, 0x2BFF))
BRAILLE = 0x2800
DOT_R = 0.62        # punktens radie i förhållande till halva det minsta avståndet mellan punkterna
# Punkternas bitar i Unicode-braille: (kolumn, rad) för bit 0..7.
DOTS = ((0, 0), (0, 1), (0, 2), (1, 0), (1, 1), (1, 2), (0, 3), (1, 3))


def _dot(pen: TTGlyphPen, cx: float, cy: float, r: float, sides: int = 12) -> None:
    pts = [(round(cx + r * math.cos(2 * math.pi * k / sides)), round(cy + r * math.sin(2 * math.pi * k / sides)))
           for k in range(sides)]
    pen.moveTo(pts[0])
    for p in pts[1:]:
        pen.lineTo(p)
    pen.closePath()


def add_braille(font: TTFont) -> None:
    width = font["hmtx"]["space"][0]
    top, bottom = font["hhea"].ascent, font["hhea"].descent      # radhöjden i xterm: ascent − descent
    height = top - bottom
    dx, dy = width / 2, height / 4
    r = DOT_R * min(dx, dy) / 2
    glyf, hmtx, cmap = font["glyf"], font["hmtx"], font["cmap"]
    order = font.getGlyphOrder()
    for n in range(256):
        name = f"uni{BRAILLE + n:04X}"
        pen = TTGlyphPen(None)
        for bit, (col, row) in enumerate(DOTS):
            if n >> bit & 1:
                _dot(pen, dx * (col + 0.5), top - dy * (row + 0.5), r)
        glyph = pen.glyph()
        if not n:
            glyph.numberOfContours = 0
        glyf[name] = glyph
        glyph.recalcBounds(glyf)
        hmtx[name] = (width, getattr(glyph, "xMin", 0))
        if name not in order:
            order.append(name)
        for table in cmap.tables:
            if table.isUnicode():
                table.cmap[BRAILLE + n] = name
    font.setGlyphOrder(order)
    font["maxp"].numGlyphs = len(order)


def build(src: Path) -> None:
    OUT.mkdir(exist_ok=True)
    for name, out in VARIANTS.items():
        font = TTFont(src / name)
        add_braille(font)
        opts = Options()
        opts.flavor = "woff2"
        opts.layout_features = ["*"]
        opts.name_IDs = ["*"]
        opts.notdef_outline = True
        sub = Subsetter(opts)
        codes = [u for a, b in RANGES for u in range(a, b + 1)] + list(range(BRAILLE, BRAILLE + 256))
        sub.populate(unicodes=codes)
        sub.subset(font)
        font.flavor = "woff2"
        font.save(OUT / out)
        print(OUT / out, (OUT / out).stat().st_size // 1024, "kB")


if __name__ == "__main__":
    build(Path(sys.argv[1]))
