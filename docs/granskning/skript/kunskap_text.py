"""Punkt 5: spelarnas text (docs/SERVER.md § 3). Ett unikt ord i varje slags order, i flera lägen; var står det i filerna, efter en sekund,
efter minuter, efter en omstart och i arkivet?

    cd <main>; K114_KOD=$PWD python <granskning>/skript/kunskap_text.py [hav=karibien] [skede=kris] [frö=1]
"""
import contextlib
import gzip
import io
import json
import re
import sys

import gemensamt as G
import orderfuzz as F

opt = dict(a.split("=", 1) for a in sys.argv[1:])
KEY, PHASE, SEED = opt.get("hav", "karibien"), opt.get("skede", "kris"), int(opt.get("frö", 1))
MALLAR = ("kurs mot {w}", "kurs mott {w}", "kusr mot {w}", "kurs mot {w}, fart 5", "begär {w}", "begär uppdrag {w}", "begär omplacering {w}", "begärr {w}",
          "begär order {w}", "förslag {w}", "hjälp {w}", "hjälp vapen {w}", "{w}", "fart {w}", "djup {w}", "kurs 090 {w}", "kurs 090, {w}", "{w}, kurs 090",
          "kurs 100; begär {w}; djup 60", "tid till {w}", "tid {w}", "tid till 1 {w}", "anfall {w}", "eld {w}", "eld tub 1 mot {w}", "ladda tub 7 {w}",
          "ladda {w}", "periskop {w}", "sänd {w}", "sänd rapport {w}", "rapport {w}", "direktiv {w}", "direktiv håll undan {w}", "gå {w}", "gå till {w}", "väck mig {w}",
          "väck mig vid {w}", "följ {w}", "spela in {w}", "märk {w}", "klassa {w}", "logg {w}", "telegram {w}", "foto {w}", "vad är {w}", "status {w}", "förhåll {w}",
          "ja {w}", "nej {w}", "tid ja {w}", "be om tid {w}", "staben ja {w}", "staben {w}", "avbryt {w}", "avbryt uppdraget {w}", "sök {w}", "sök råk {w}",
          "vänta {w}", "väntläget {w}", "starpom {w}", "starpom har befälet {w}", "stridslarm {w}", "reparera {w}", "länsa {w}", "tal {w}", "fix {w}",
          "fix på {w}", "utvik {w}", "lyssna {w}", "ping {w}", "överfart {w}", "överfart {w} djupt", "fel {w}", "FEL  {w}", "fel: {w}", "namn {w}", "kurs mot vrak {w}",
          "kurs mot S-{w}", "salva {w}", "torped {w} mot S-1", "kurs mot {w} och begär {w}", "nästa {w}", "varför {w}", "ångra {w}", "lapp {w}", "beslut {w}")


def paths(o, w, at=""):
    if isinstance(o, dict):
        for k, v in o.items():
            if w in str(k).lower():
                yield at + "/" + str(k)
            yield from paths(v, w, f"{at}/{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from paths(v, w, f"{at}[{i if len(at) < 8 else ''}]")
    elif isinstance(o, str) and w in o.lower():
        yield at


def files(root):
    for p in root.rglob("*"):
        if p.is_file():
            d = p.read_bytes()
            yield p, (gzip.decompress(d) if d[:2] == b"\x1f\x8b" else d).decode()


def scan(h, words, when, seen):
    for p, text in files(h.dir):
        if "zq" not in text.lower():
            continue
        rel = re.sub(r"\d{6,}T?\d*Z?", "#", str(p.relative_to(h.dir)))
        for w, mall in words.items():
            if w in text.lower():
                try:
                    where = {re.sub(r"\d+", "#", x) for x in paths(json.loads(text), w)}
                except ValueError:
                    where = {"rad"}
                for x in where:
                    kind = x
                    if x.startswith("/journal"):
                        kind = "journalen"
                    seen.setdefault((when, rel, kind), []).append(mall)


def main():
    err, seen, words, n = io.StringIO(), {}, {}, 0
    with contextlib.redirect_stderr(err):
        h = G.Hav(KEY, SEED, PHASE)
        h.enter(1, "a" * 32, captain="K1")
        for _ in range(60):
            h.frame(1)
        for mode in ("vanligt", "hytten", "starpom", "rundtur", "larm", "yta"):
            import random
            for o in F.setup(mode, h, random.Random(1)):
                h.order(1, o)
                h.frame(5)
            for m in MALLAR:
                n += 1
                w = "zq" + "".join("abcdefghij"[int(c)] for c in f"{n:04d}") + "x"
                words[w] = f"{mode}: {m}"
                got = h.order(1, m.format(w=w))
                assert not any(k == "e" for _, k, _ in got), (m, got)
                if n % 7 == 0:
                    h.area.save()
                    scan(h, {w: words[w]}, "genast", seen)
                h.frame(1)
                if n % 7 == 0:
                    h.area.save()
                    scan(h, {w: words[w]}, "efter 1 s", seen)
                h.frame(4)
            for _ in range(120):
                h.frame(2)
            h.area.save()
            sea = json.loads(json.dumps(h.area.room.games[0].sea.to_state(), ensure_ascii=False))
            for w, m in words.items():
                for x in paths(sea, w):
                    seen.setdefault(("efter 4 min i havet", "sea", re.sub(r"\d+", "#", x)), []).append(m)
            g = h.game(1)
            print(mode, "klart", g.clock_str() if g else "-", "slut" if g is None or g.over else "", file=sys.stdout)
            if g is None or g.over:
                h.area.leave(1, grace=False)
                h.enter(1, "a" * 32, captain="K1")
        h.area.save()
        scan(h, words, "sist", seen)
        h.area.leave(1)
        h.area.save()
        # omstart, och sedan en ny värld: arkivet
        h2 = G.Hav(KEY, SEED, PHASE, root=str(h.dir), world={**h.world, "nummer": 2, "rev": 2})
        h2.enter(1, "b" * 32, captain="K1")
        h2.area.save()
        scan(h2, words, "arkivet", seen)
    for w, m in words.items():
        if w in err.getvalue().lower():
            seen.setdefault(("alltid", "stderr", ""), []).append(m)
    for k, v in sorted(seen.items()):
        u = sorted(set(v))
        print(k, len(u), u[:200] if k[2] != "journalen" else sorted({x.split(": ", 1)[1] for x in u}))
    print(n, "order; stderr:", err.getvalue()[-600:])


main()
