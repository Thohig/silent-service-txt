"""Fartygen i utsikten som modeller i Blender, en per typ (README.md). Körs av `gor.py` i en egen bakgrundsprocess:

    Blender --background --factory-startup --python fartyg.py -- trianglar.json

x förut, y styrbord, z upp från vattenlinjen, meter; mitten av längden i origo. Alla är lika på båda sidor (`kontur.py`
prövar det): babord är styrbord speglat. Längden, bredden, skrovets och mastens höjd är spelets (`ui/silhouettes.py`
PROFILES, `sim/periscope.py` HEIGHTS och för dem som saknas där `web/client/src/siluettmatt.json`); formen däremellan är ritad efter förebilden vid varje modell. Inget är hämtat.

Varje del har ett lager: "kropp" (skrov, överbyggnader, skorstenar) eller "mast" (master, bommar, eldrör, antenner: det
tunna, som klienten ger en minsta tjocklek).
"""
import json
import math
import sys

import bpy
from mathutils import Vector

N = 12                                                          # sidor på runda delar


def mesh(lager, v, f):
    m = bpy.data.meshes.new(lager)
    m.from_pydata(v, [], f)
    m.validate()
    m.update()
    o = bpy.data.objects.new(lager, m)
    bpy.context.scene.collection.objects.link(o)
    o["lager"] = lager
    return o


def loft(lager, ringar):
    """En kropp genom ringar med lika många hörn, stängd i båda ändarna."""
    k, v = len(ringar[0]), [p for r in ringar for p in r]
    f = [(a * k + i, a * k + (i + 1) % k, (a + 1) * k + (i + 1) % k, (a + 1) * k + i)
         for a in range(len(ringar) - 1) for i in range(k)]
    f += [tuple(range(k))[::-1], tuple(range(len(v) - k, len(v)))]
    return mesh(lager, v, f)


def skrov(L, B, mitt, for_, akter, stav=5.0, spegel=0.55, back=None, poop=None, hack=0.0, n=40):
    """Skrovet i skivor: däcket med språng (mitt, for_, akter: höjden midskepps och i ändarna), förstäven som lutar
    `stav` m, aktern `spegel` av bredden, inskuren `hack` m i vattenlinjen. back/poop: (läge 0–1, höjd) för ett upphöjt däck."""
    us = [i / n for i in range(n + 1)]
    steg = [(u, 0) for u in us]
    for d in (back, poop):
        if d:
            steg += [(d[0], -1), (d[0], 1)]                      # två skivor på samma plats: däcket gör ett steg
    ringar = []
    for u, sida in sorted(steg):
        x = (u - 0.5) * L
        if u < .25:
            w = B / 2 * (spegel + (1 - spegel) * (u / .25) ** .7)
        else:
            w = B / 2 * (1 if u < .55 else max(.02, 1 - ((u - .55) / .45) ** 2.1))
        z = mitt + (for_ - mitt) * max(0, (u - .35) / .65) ** 2 + (akter - mitt) * max(0, (.35 - u) / .35) ** 2
        if back and (u > back[0] or (u == back[0] and sida > 0)):
            z = max(z, back[1] + (for_ - back[1]) * (u - back[0]) / (1 - back[0]))
        if poop and (u < poop[0] or (u == poop[0] and sida < 0)):
            z = max(z, poop[1])
        lut = stav * max(0, (u - .85) / .15) ** 2 - hack * max(0, (.1 - u) / .1)
        ringar.append([(x, -w, z), (x, w, z), (x - lut, w * .86, 0), (x - lut, -w * .86, 0)])
    return loft("kropp", ringar)


def ubatsskrov(L, B, hojd, nos, akter):
    """En ubåt i ytläge: valryggen över vattnet, rundad för (`nos` m) och sluttande mot aktern (`akter` m)."""
    ringar = []
    for i in range(61):
        x = -L / 2 + L * i / 60
        f = min(1, (L / 2 - x) / nos)
        a = min(1, (x + L / 2) / akter)
        h = hojd * min(math.sqrt(max(0, 1 - (1 - f) ** 2)), a ** .6)
        w = B / 2 * min(math.sqrt(max(0, 1 - (1 - f) ** 2)), a ** .5)
        ringar.append([(x, max(w, .02) * math.cos(t), max(h, .02) * math.sin(t)) for t in (math.pi * k / 10 for k in range(11))])
    return loft("kropp", ringar)


def lada(x0, x1, b, z0, z1, for_=0.0, akter=0.0, y=0.0, lager="kropp"):
    """En låda (däckshus) med lutande för- och akterkant (m); y ≠ 0: en på var sida."""
    for s in ((1, -1) if y else (1,)):
        y0, y1 = s * y - b / 2, s * y + b / 2
        loft(lager, [[(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)],
                     [(x0 + akter, y0, z1), (x1 - for_, y0, z1), (x1 - for_, y1, z1), (x0 + akter, y1, z1)]])


def stang(p, q, r0, r1=None, lager="mast"):
    """En rund stång från p till q; ligger den vid sidan (y ≠ 0) får den sin spegelbild."""
    r1 = r0 if r1 is None else r1
    for s in ((1, -1) if (p[1] or q[1]) and p[1] != -q[1] else (1,)):
        a, b = Vector((p[0], s * p[1], p[2])), Vector((q[0], s * q[1], q[2]))
        d = (b - a).normalized()
        e = d.cross(Vector((0, 1, 0)) if abs(d.y) < .9 else Vector((1, 0, 0))).normalized()
        g = d.cross(e)
        loft(lager, [[tuple(c + r * (math.cos(t) * e + math.sin(t) * g)) for t in (2 * math.pi * k / N for k in range(N))]
                     for c, r in ((a, r0), (b, r1))])


def oval(x, z0, z1, l, b, lut=0.0, topp=1.0, lager="kropp", y=0.0):
    """En oval pelare (skorsten, torn): `lut` m bakåt i toppen, som är `topp` gånger så stor."""
    for s in ((1, -1) if y else (1,)):
        loft(lager, [[(x - dx + k * l / 2 * math.cos(t), s * y + k * b / 2 * math.sin(t), z)
                      for t in (2 * math.pi * i / 20 for i in range(20))] for z, dx, k in ((z0, 0, 1), (z1, lut, topp))])


def kanon(x, z, riktn, l=5.2, b=4.4, h=2.7, ror=6.0):
    """Ett kanontorn med eldröret, riktat förut (1) eller akterut (−1)."""
    lada(x - l / 2, x + l / 2, b, z, z + h, l * (.17 if riktn > 0 else .06), l * (.06 if riktn > 0 else .17))
    stang((x + riktn * l * .25, 0, z + h * .6), (x + riktn * (l * .25 + ror), 0, z + h * .6 + ror * .14), .15, .11)


def bommar(x, z, topp, r, langd, y=2.2, res=5.6):
    """Ett par lastbommar från vinschhuset, vilande snett ut åt håll r (1 förut, −1 akterut)."""
    stang((x + r * 1.0, y, z), (x + r * langd, y * 1.3, min(z + res, topp)), .2, .13)


def mast(x, z0, z1, r0=.35, r1=.14, y=0.0, ra=None):
    """En mast (y ≠ 0: en på var sida); ra: (halva bredden, höjden) för en rå."""
    stang((x, y, z0), (x, y, z1), r0, r1)
    if ra:
        stang((x, -ra[0], ra[1]), (x, ra[0], ra[1]), .15)


def relingsbatar(x0, x1, antal, y, z, l=7.0, davertar=True):
    """Livbåtar i rad på var sida på däcket z, i sina dävertar."""
    for i in range(antal):
        x = x0 + (x1 - x0) * (i + .5) / antal
        lada(x - l / 2, x + l / 2, 2.2, z, z + 1.9, .8, .8, y)
        for dx in (-l * .32, l * .32) if davertar else ():
            stang((x + dx, y - .6, z), (x + dx, y, z + 2.7), .12)


# --- fartygen -----------------------------------------------------------------------------------------------------
def destroyer():
    """Jagare efter Fletcherklassen: slätdäckad, fem torn, två skorstenar, bryggan i trappsteg, radarmasten."""
    skrov(115, 12, 4.3, 6.0, 3.8, 6)
    lada(-36, 27, 7.2, 3.6, 6.8)                                # däckshuset
    lada(10, 25, 8.0, 6.6, 9.6, 1.0, .5)                        # bryggan
    lada(13, 23, 7.0, 9.4, 11.8, .8, .4)
    lada(15.5, 19.5, 3.6, 11.6, 14.0, .5, .5)                   # eldledningen
    kanon(38, 4.8, 1)
    lada(25, 32.5, 5.5, 4, 7.0)
    kanon(29.5, 6.8, 1)
    kanon(-43, 3.7, -1), kanon(-31.5, 6.6, -1), kanon(-20, 6.6, -1)
    oval(4.5, 6.5, 13.8, 5.2, 3.0, .9), oval(-10, 6.5, 13.0, 5.2, 3.0, .9)
    lada(-4.5, -1.5, 5.6, 6.6, 8.2), lada(-16.8, -14.2, 5.0, 6.6, 8.0)     # torpedtuberna, luftvärnet
    stang((9.0, 0, 6.6), (8.2, 0, 30), .32, .12)
    stang((6.0, 1.8, 6.6), (8.6, 0, 19), .16)                   # trebensmasten
    stang((8.4, -4.2, 24.5), (8.4, 4.2, 24.5), .13)             # rån
    lada(7.6, 8.8, 5.4, 26.0, 27.6, lager="mast")               # luftspaningsradarn
    stang((-15, 0, 6.6), (-15.4, 0, 17), .16, .08)
    lada(-56, -53, 3.5, 3.4, 4.9)                               # sjunkbombsrälsen
    return {"skorstenar": [[3.8, 13.8], [-10.7, 13.0]], "brygga": [18, 4.0, 11.8], "topp": [8.2, 30]}


def lastfartyg(lossar):
    """Lastfartyg efter Victorytypen: backen, huset midskepps, skorstenen, två master med bommar, ventilatorstolpar.
    Till ankars (`lossar`) står bommarna uppe och svängda ut över sidan."""
    skrov(140, 18, 5.2, 7.0, 5.8, 7, .5, back=(.87, 6.9), poop=(.12, 6.8))
    lada(-12, 12, 16, 5.0, 8.6)                                 # huset midskepps
    lada(-10, 11, 14.5, 8.4, 11.4), lada(-7, 10.8, 12.5, 11.2, 13.8)
    lada(2, 10.5, 16.5, 13.6, 16.0, .3, .2)                     # styrhytten med vingarna
    oval(-3.5, 13.6, 20.5, 5.4, 4.2, .7)
    lada(-66, -57, 10, 6.5, 9.2)                                # poopens hus
    for x, h in ((40, 28), (-35, 24)):
        mast(x, 5, h, .42, .16, ra=(3.6, h * .7))
        lada(x - 2.4, x + 2.4, 6, 5, 8.2)                       # vinschhuset
        for r in (1, -1):
            if lossar:
                stang((x + r * 1.0, 2.2, 8.0), (x + r * 8.5, 8.2, h * .74), .2, .13)
            else:
                bommar(x, 8.0, h, r, 13.5)
    mast(20, 5, 16, .38, .3, 4.5)                               # ventilatorstolparna
    stang((20.2, 4.5, 6.4), (25, 8.0, 15.0) if lossar else (31, 4.5, 11.5), .18, .12)
    for x in (53, 27, -20, -48):
        lada(x - 5, x + 5, 7.5, 5, 6.8 if x != 53 else 7.6)     # lastluckorna
    relingsbatar(-7, 1, 1, 6.2, 11.3)
    mast(-69, 5.6, 9.6, .1, .07)                                # flaggstången
    return {"skorstenar": [[-4.2, 20.5]], "brygga": [6, 8.2, 16.0], "topp": [40, 28]}


def merchant():
    return lastfartyg(False)


def moored():
    return lastfartyg(True)


def patrol():
    """Patrullbåt efter kustbevakningens 95-fotare: hög back, styrhytt förom mitten, masten bakom den, kanon förut."""
    skrov(35, 6, 1.6, 2.5, 1.5, 2.4, .8)
    lada(-6, 7, 4.2, 1.3, 3.3, .3, .2)                          # ruffen
    lada(.5, 5.5, 3.6, 3.2, 5.0, .7, .2)                        # styrhytten
    kanon(10.8, 1.8, 1, 1.5, 1.3, 1.1, 2.2)
    stang((-.3, 0, 3), (-.7, 0, 9.0), .13, .06)
    stang((-2.2, .7, 3), (-.6, 0, 6.6), .07)
    stang((-.5, -1.3, 7.2), (-.5, 1.3, 7.2), .06)
    lada(-1.0, -.1, 1.7, 6.3, 6.7, lager="mast")                # radarn
    lada(-10.5, -7.5, 1.8, 1.3, 2.6, .3, .3)                    # jollen på akterdäck
    mast(-17, 1.4, 3.6, .05, .04)
    return {"skorstenar": [], "brygga": [3, 1.8, 5.0], "topp": [-.7, 9.0]}


def transport():
    """Trupptransport efter Haskell- och General-klasserna: däck på däck nästan hela vägen, livbåtar i rader, en hög
    skorsten, stolpmaster med bommar för och akter."""
    skrov(160, 21, 7.4, 9.0, 7.8, 8, .5)
    lada(-42, 46, 19, 7, 10.4)
    lada(-38, 42, 18, 10.2, 13.2, .4, .4), lada(-34, 38, 16.5, 13.0, 16.0, .5, .5)
    lada(8, 28, 15.5, 15.8, 19.0, .6, .4), lada(12, 26, 17.5, 18.8, 22.0, .8, .4)   # bryggan med vingarna
    lada(-20, 6, 11, 15.8, 18.4, 0, .5)
    oval(-3, 18, 30, 8.4, 5.6, 1.4)
    relingsbatar(-32, 6, 4, 8.2, 15.9, 7.6, False)
    for x, h, b in ((61, 34, 16), (-59, 30, 15)):
        mast(x, 7, h, .5, .18, ra=(4.2, h * .72))
        lada(x - 2.8, x + 2.8, 7, 7, 11)
        for r in (1, -1):
            stang((x + r * 1.2, 2.6, 10.8), (x + r * (b - 1.5), 3.4, 17.5), .22, .14)
    stang((17, 0, 21.8), (16.6, 0, 29), .2, .1), stang((16.8, -3, 26.5), (16.8, 3, 26.5), .12)
    for x in (52, -50):
        mast(x, 7, 17, .4, .32, 5.2)
        stang((x, -5.2, 16.6), (x, 5.2, 16.6), .25)
    lada(-76, -70, 6, 7, 9.6)
    mast(-79, 7.5, 12, .1, .07)
    return {"skorstenar": [[-4.4, 30]], "brygga": [19, 8.7, 22.0], "topp": [61, 34]}


def tanker():
    """Tankfartyg efter T2: lågt skrov, bryggan för sig midskepps, gångbryggan över däcket, maskin och skorsten akter."""
    skrov(170, 22, 3.3, 5.0, 3.9, 7, .5, back=(.9, 4.8), poop=(.2, 5.0))
    lada(10, 24, 18, 3, 6.4), lada(11, 23, 16, 6.2, 9.0), lada(12.5, 22, 14, 8.8, 11.2)
    lada(14.5, 21.5, 19, 11.0, 13.0, .3, .2)                    # styrhytten
    lada(-80, -53, 17, 4.6, 7.8), lada(-78, -56, 14, 7.6, 10.2), lada(-74, -60, 11, 10.0, 12.0)
    oval(-68, 11.5, 19.0, 6.0, 5.0, .9)
    relingsbatar(-76, -58, 2, 6.8, 7.7, 6.4), relingsbatar(12, 22, 1, 6.9, 8.9, 6.4)
    lada(-54, 68, 1.6, 5.0, 5.5)                                # gångbryggan på sina stolpar
    for x in range(-46, 67, 14):
        lada(x - .35, x + .35, 1.4, 3, 5.2)
    mast(17, 12.5, 26, .35, .14, ra=(3.4, 21.5))
    mast(59, 3.5, 20, .35, .14, ra=(2.6, 16))
    for x in (-14, -11):                                        # slangbommarnas stolpar akter om bryggan
        mast(x, 3, 12.5, .35, .28, 4.4)
    stang((-12.5, 4.4, 4.5), (-23, 5.2, 9.5), .18, .12), stang((-12.5, 4.4, 4.5), (-2, 5.2, 9.5), .18, .12)
    stang((-60, 0, 11.5), (-60, 0, 19.5), .2, .1)
    mast(-83, 4.8, 9, .1, .07)
    return {"skorstenar": [[-68.9, 19.0]], "brygga": [18, 9.5, 13.0], "topp": [17, 26]}


def guardship():
    """Det sovjetiska vaktfartyget efter Rigaklassen (projekt 50): back till bryggan, tre enkla 100 mm, en rak skorsten,
    trebensmast med radar, torpedtuber midskepps."""
    skrov(95, 11, 3.4, 5.0, 2.9, 5.5, .6, back=(.6, 4.7))
    lada(-20, 11, 6.6, 3, 5.6)
    lada(7, 21, 7.6, 4.4, 7.8, .8, .3), lada(8.5, 18.5, 6.4, 7.6, 10.2, .9, .3)
    oval(14, 10, 12.0, 3.6, 3.6)                                # eldledningen
    kanon(31, 4.4, 1, 4.0, 3.4, 2.3, 5.0)
    lada(20, 26, 4.6, 4.2, 6.6)
    kanon(23.2, 6.4, 1, 4.0, 3.4, 2.3, 5.0)
    oval(-3, 5.4, 11.6, 5.6, 3.2, .5)
    lada(-13, -9.5, 5.4, 5.4, 6.9)                              # torpedtuberna
    lada(-26, -19, 5, 3, 5.4), oval(-21.5, 5.2, 7.2, 3.2, 3.2)  # luftvärnet
    kanon(-31, 3.0, -1, 4.0, 3.4, 2.3, 5.0)
    stang((6.0, 0, 5), (6.0, 0, 25), .3, .1)
    stang((2.8, 1.7, 5.4), (5.8, 0, 16), .15)
    stang((6, -3.4, 19), (6, 3.4, 19), .12)
    lada(5.2, 6.9, 3.0, 20.6, 21.8, lager="mast")
    stang((-17, 0, 5.4), (-17.2, 0, 13), .13, .07)
    lada(-46, -41, 5, 2.6, 3.9, 0, 0)                           # minrälsen och sjunkbomberna
    return {"skorstenar": [[-3.5, 11.6]], "brygga": [14, 3.8, 10.2], "topp": [6, 25]}


def ssbn():
    """Polarisbåt efter George Washington i ytläge: tornet förut med fenrodren, den raka puckeln över robotschakten
    akter om det, sidorodrets topp i vattnet akterut."""
    ubatsskrov(116, 10, 1.5, 9, 34)
    loft("kropp", [[(-28, -.8, .4), (-28, .8, .4), (-28, .6, .9), (-28, -.6, .9)],          # puckeln
                   [(-21, -3.6, .4), (-21, 3.6, .4), (-21, 2.9, 2.6), (-21, -2.9, 2.6)],
                   [(12, -3.6, .4), (12, 3.6, .4), (12, 2.9, 2.6), (12, -2.9, 2.6)],
                   [(16, -2.6, .4), (16, 2.6, .4), (16, 1.8, 2.4), (16, -1.8, 2.4)]])
    ringar = []
    for z, x0, x1, b in ((1.0, 15.2, 25.4, 2.7), (7.0, 15.8, 24.8, 2.3), (7.5, 16.4, 24.0, 1.8)):   # tornet, droppformat
        ringar.append([(x0 + (x1 - x0) * (.5 + .5 * math.cos(t)), b / 2 * math.sin(t) * (1.15 if math.cos(t) > 0 else .85), z)
                       for t in (2 * math.pi * k / 24 for k in range(24))])
    loft("kropp", ringar)
    loft("kropp", [[(20.6, y, 4.75), (23.0, y, 4.75), (23.0, y, 5.1), (20.6, y, 5.1)] for y in (-4.4, 4.4)])   # fenrodren
    lada(-56.5, -53, .4, -.5, 1.4, .8, .3)                      # sidorodret
    stang((20.6, 0, 7.2), (20.6, 0, 10), .16, .12), stang((19.2, 0, 7.2), (19.2, 0, 8.9), .2, .2)
    stang((22.6, 0, 7.2), (22.6, 0, 8.4), .06)
    return {"skorstenar": [], "brygga": [21, 1.3, 7.5], "topp": [20.6, 10]}


def fishing():
    """Fiskebåt, en sidotrålare: hög stäv, styrhytten akter, masten med bom förut, galgarna vid sidan, mesan akterut."""
    skrov(22, 6, 1.1, 2.0, 1.4, 1.8, .7)
    lada(-7.6, -2.6, 3.8, 1, 3.0, .1, .2)
    lada(-5.6, -2.8, 3.0, 2.9, 5.0, .25, .1)
    oval(-6.4, 2.9, 4.6, .9, .9, .1)
    mast(5.5, 1, 10, .14, .07)
    stang((5.4, 0, 2.6), (-1.6, 0, 6.2), .09, .06)              # bommen
    stang((10.6, 0, 1.8), (5.5, 0, 8.8), .035)                  # förstaget
    for x in (2.6, -8.4):                                       # galgarna
        stang((x - .7, 2.3, 1), (x, 2.3, 3.0), .1), stang((x + .7, 2.3, 1), (x, 2.3, 3.0), .1)
    mast(-8.8, 1.1, 7, .1, .05)
    lada(1.2, 3.2, 2.0, 1, 1.9)                                 # vinschen
    return {"skorstenar": [], "brygga": [-4.2, 1.5, 5.0], "topp": [5.5, 10]}


def sub627():
    """Projekt 627A i ytläge: lång rundad rygg, det låga strömlinjeformade tornet förom mitten, sluttande akterut."""
    ubatsskrov(107, 8, 1.5, 7, 40)
    ringar = []
    for z, x0, x1, b in ((1.0, 2.5, 19.0, 3.0), (3.0, 4.2, 18.6, 2.7), (5.4, 6.2, 17.8, 2.3), (6.6, 7.8, 16.6, 1.8), (7.0, 9.4, 15.0, 1.1)):
        ringar.append([(x0 + (x1 - x0) * (.5 + .5 * math.cos(t)), b / 2 * math.sin(t), z)
                       for t in (2 * math.pi * k / 24 for k in range(24))])
    loft("kropp", ringar)
    lada(-52.5, -49.5, .4, -.5, 1.1, .7, .3)                    # sidorodret
    stang((12.6, 0, 6.7), (12.6, 0, 9), .14, .1), stang((11.2, 0, 6.7), (11.2, 0, 8.1), .22, .2)
    return {"skorstenar": [], "brygga": [13, 1.1, 7.0], "topp": [12.6, 9]}


def sub627_masts():
    """Samma båt på periskopdjup: periskopet med sitt huvud och radiomasten, inget skrov."""
    stang((-.9, 0, -.5), (-.9, 0, 2.2), .09, .08), stang((-.9, 0, 2.1), (-.9, 0, 2.5), .13, .11)
    stang((.9, 0, -.5), (.9, 0, 1.5), .13, .12), stang((.9, 0, 1.4), (.9, 0, 1.8), .2, .16)
    return {"skorstenar": [], "brygga": [0, .5, 0], "topp": [-.9, 2.5]}


def spytrawler():
    """Den sovjetiska spaningstrålaren efter Okeanklassen: trålarens skrov och hus, men tre höga master med rår,
    trådantenner mellan dem, spröt, pejlram och en radom på taket."""
    skrov(50, 9, 1.6, 2.5, 1.8, 3.2, .6, back=(.8, 2.4))
    lada(-15, 3, 6.8, 1.4, 3.9, .3, .2)                         # huset
    lada(-6, 2.4, 5.6, 3.8, 6.0, .5, .2)                        # styrhytten
    oval(-10, 3.8, 7.0, 2.4, 2.0, .3)
    lada(9, 12, 3, 1.4, 2.9)                                    # trålvinschen
    for x, h, y, r in ((14.5, 14.0, 2.4, 11.5), (-3.5, 18.0, 3.2, 13.0), (-18.5, 13.0, 2.4, 10.8)):
        mast(x, 1.4, h, .2, .07, ra=(y, r))
        stang((x - 1.7, 1.2, 1.4), (x - .1, 0, h * .6), .07)    # benen
        for dy in (y, y * .5):                                  # spröten på rån
            stang((x, dy, r - .1), (x, dy, r + 2.2), .05, .04)
    mast(-3.5, 12, 15.8, .08, .08, ra=(2.0, 15.6))
    stang((-3.5, 0, 17.2), (14.5, 0, 13.5), .035), stang((-3.5, 0, 17.2), (-18.5, 0, 12.6), .035)     # trådantennerna
    stang((-3.5, 0, 13.0), (14.5, 0, 11.4), .035), stang((-3.5, 0, 13.0), (-18.5, 0, 10.8), .035)
    loft("kropp", [[(-.2 + k * math.cos(t), k * math.sin(t), z) for t in (2 * math.pi * i / 16 for i in range(16))]
                   for z, k in ((5.9, .6), (6.4, .95), (7.0, 1.0), (7.6, .75), (7.9, .2))])                  # radomen
    for x in (-13.5, -7.5):
        stang((x, 2.2, 3.7), (x, 2.2, 8.4), .05, .04)           # spröt på hustaket
    stang((7, 0, 1.4), (14.4, 0, 6.5), .1, .07)                 # bommen
    return {"skorstenar": [[-10.3, 7.0]], "brygga": [-1.5, 2.8, 6.0], "topp": [-3.5, 18]}


def foxtrot():
    """Projekt 641 i ytläge: platt däck, sonarens kupol på fören, det höga smala tornet förom mitten med steg akterut."""
    ubatsskrov(91.3, 7.5, 1.5, 5, 26)
    oval(39.5, 1.0, 2.5, 3.4, 1.8, 0, .7)                       # kupolen
    ringar = []
    for z, x0, x1, b in ((1.0, .5, 15.0, 2.4), (4.6, 1.8, 14.6, 2.1), (4.8, 5.4, 14.4, 2.0), (6.7, 6.0, 14.0, 1.8), (7.0, 6.6, 13.4, 1.4)):
        ringar.append([(x0 + (x1 - x0) * (.5 + .5 * math.cos(t)), b / 2 * math.sin(t), z)
                       for t in (2 * math.pi * k / 24 for k in range(24))])
    loft("kropp", ringar)
    lada(-45, -42.5, .4, -.5, 1.2, .6, .3)                      # rodret
    stang((10.8, 0, 6.8), (10.8, 0, 9.5), .13, .1), stang((9.2, 0, 6.8), (9.2, 0, 8.8), .1)
    stang((7.6, 0, 6.6), (7.6, 0, 8.0), .3, .3)                 # snorkeln, halvt uppe
    return {"skorstenar": [], "brygga": [11, 1.0, 7.0], "topp": [10.8, 9.5]}


def foxtrot_snorkel():
    """Samma båt snorklande: periskopet, den tjocka snorkeln med sitt huvud och avgasmasten akter om den, inget skrov."""
    stang((1.6, 0, -.5), (1.6, 0, 2.2), .08, .07), stang((1.6, 0, 2.1), (1.6, 0, 2.5), .12, .1)
    stang((-.6, 0, -.5), (-.6, 0, 1.2), .2, .2), oval(-.6, 1.1, 1.7, .95, .6, lager="mast")
    stang((-1.9, 0, -.5), (-1.9, 0, .6), .24, .3)
    return {"skorstenar": [], "brygga": [0, .5, 0], "topp": [1.6, 2.5]}


TYPER = (destroyer, merchant, moored, patrol, transport, tanker, guardship, ssbn, fishing, sub627, sub627_masts,
         spytrawler, foxtrot, foxtrot_snorkel)

if __name__ == "__main__":
    ut = {}
    for bygg in TYPER:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        fakta = bygg()
        lager = {"kropp": [], "mast": []}
        for o in bpy.data.objects:
            o.data.calc_loop_triangles()
            lager[o["lager"]] += [[[round(c, 4) for c in o.data.vertices[i].co] for i in t.vertices] for t in o.data.loop_triangles]
        ut[bygg.__name__] = {**fakta, **lager}
    with open(sys.argv[sys.argv.index("--") + 1], "w") as f:
        json.dump(ut, f)
    print("trianglar:", {k: len(v["kropp"]) + len(v["mast"]) for k, v in ut.items()})
