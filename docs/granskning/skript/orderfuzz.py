"""Varje order i varje läge (punkt 1): order dragna ur registrets egna mönster, rätt, med orimliga tal och felstavade, genom
områdets riktiga väg (`Area.message`, `Area.frame`). Ett undantag i `frame` är klockan som faller: havet stänger för alla.

    … orderfuzz.py [läge=alla|hytten,larm,…] [hav=alla] [skede=fred,kris,krig,avtal] [frön=1-2] [order=400] [nproc=4]
"""
import json
import random
import re
import sys
import time
import traceback
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

import gemensamt as G

try:
    from re import _parser as sre
    from re import _constants as K
except ImportError:
    import sre_parse as sre
    import sre_constants as K

NUMS = ["0", "1", "2", "3", "5", "9", "12", "45", "90", "180", "359", "360", "361", "999", "4,5", "0,1", "100", "250", "299", "450", "9999"]
PLACES = ["hemmahamnen", "s-1", "S-99", "vrak 1", "vraket", "råken", "posten", "kanten", "fyrplatsen 1", "norr", "utgången", "platsen",
          "överfarten", "mötesplatsen", "väntläget", "botten", "x", "samband", "lasten", "poljarnyj", "…", "%s", "{0}"]


def draw(rng, pattern):
    """En text som mönstret känner igen."""
    def seq(p):
        return "".join(node(op, av) for op, av in p)

    def node(op, av):
        if op is K.LITERAL:
            return chr(av)
        if op is K.NOT_LITERAL:
            return "x"
        if op is K.ANY:
            return rng.choice("abc 12åä")
        if op is K.BRANCH:
            return seq(rng.choice(av[1]))
        if op is K.SUBPATTERN:
            return seq(av[-1])
        if op in (K.MAX_REPEAT, K.MIN_REPEAT):
            lo, hi, p = av
            if len(p) == 1 and p[0][0] is K.IN and p[0][1] == [(K.CATEGORY, K.CATEGORY_DIGIT)] and hi > 3:
                return rng.choice(["0", "1", "2", "3", "7", "12", "45", "090", "180", "359", "360", "999", "100", "60", "9999", "9" * 40,
                                   "9" * 170]) if rng.random() < .97 else "٣"
            if len(p) == 1 and p[0][0] is K.ANY:
                return rng.choice(PLACES)
            n = rng.randint(lo, min(int(hi), lo + 1))
            return "".join(seq(p) for _ in range(n))
        if op is K.IN:
            op2, av2 = rng.choice(av)
            if op2 is K.LITERAL:
                return chr(av2)
            if op2 is K.RANGE:
                return chr(rng.randint(*av2))
            if op2 is K.CATEGORY:
                return {K.CATEGORY_DIGIT: rng.choice("0123456789"), K.CATEGORY_SPACE: " "}.get(av2, "x")
            if op2 is K.NEGATE:
                return "q"
        if op is K.AT or op is K.ASSERT or op is K.ASSERT_NOT:
            return ""
        return ""
    return seq(sre.parse(pattern))


def misspell(rng, t):
    if len(t) < 4:
        return t + "q"
    i = rng.randrange(1, len(t) - 1)
    return rng.choice([t[:i] + t[i + 1:], t[:i] + t[i] + t[i:], t[:i] + t[i + 1] + t[i] + t[i + 2:], t[:i] + "x" + t[i + 1:], t[:i] + " " + t[i:]])


ENDS = re.compile(r"(avsluta|avbryt|sluta).*bek", re.I)


def orders(rng, registry, contacts):
    specs = [s.pattern for s in registry._specs]
    rng.shuffle(specs)
    while True:
        for p in specs:
            t = draw(rng, p)
            if contacts and re.search(r"s\s*-?\s*\d+", t, re.I) and rng.random() < .8:
                c = contacts()
                if c:
                    t = re.sub(r"s\s*-?\s*\d+", rng.choice(c), t, flags=re.I)
            r = rng.random()
            if r < .25:
                t = misspell(rng, t)
            elif r < .3:
                t = t + rng.choice([", ", " och ", "; "]) + draw(rng, rng.choice(specs))
            if not ENDS.search(t):
                yield t[:200]


def lage(game):
    from lage import Lage
    return Lage(game.sea.games)


def boat_unit(g):
    return f"B{g.sea.games.index(g) + 1}"


def setup(mode, h, rng):
    """Ställ upp läget för kaptenen 1. Ger orderna som håller kvar det."""
    g = h.game(1)
    u = boat_unit(g)

    def go(s):
        for _ in range(s):
            h.frame(1.0)
    if mode == "vanligt":
        return []
    if mode == "hytten":
        return ["starpom har befälet", "gå hytten"]
    if mode == "starpom":
        return ["starpom har befälet"]
    if mode in ("rum1", "rum4", "rum5", "torn"):
        return ["starpom har befälet", {"rum1": "gå 1", "rum4": "gå 4", "rum5": "gå 5", "torn": "gå tornet"}[mode]]
    if mode == "rundtur":
        return ["rundtur"]
    if mode == "manöverprov":
        return ["manöverprov"]
    if mode in ("larm", "larmhytt"):
        from lage import parse_change
        for text in (f"+jagare FZ1 = 2 nm {rng.randrange(360):03d} från {u}, mot {u}, fart 14, jakt {u}, skarp",
                     f"+jagare FZ2 = 5 nm {rng.randrange(360):03d} från {u}, mot {u}, fart 18"):
            try:
                lage(g).apply(parse_change(text))
            except Exception as e:
                print("läge:", type(e).__name__, e)
        return ["starpom har befälet", "gå hytten"] if mode == "larmhytt" else []
    if mode == "botten":
        bottom = g.world.env.bottom_depth(g.boat.state.x, g.boat.state.y) if hasattr(g.world.env, "bottom_depth") else None
        return ["fart 2, botten", "ja"]
    if mode == "yta":
        return ["ytläge"]
    if mode == "överfart":
        from sim.stations.passage import PassageStation
        th = g.scenario.theatre
        a = th.assignment(g.boat)
        return ["begär norska havet" if h.key != "norska" else "begär karibien", "ja"]
    if mode == "skadad":
        s = g.boat.sys
        return []
    return []


MODES = ("vanligt", "hytten", "starpom", "rum1", "rum4", "rum5", "torn", "rundtur", "manöverprov", "larm", "larmhytt", "botten", "yta", "överfart",
         "slut", "omladdat")


def run(job):
    mode, key, phase, seed, n = job
    rng = random.Random(f"{mode}{key}{phase}{seed}")
    found, done, ends, span = [], 0, 0, 0
    t0 = time.time()
    sys.stderr = open("/dev/null", "w")
    try:
        import contextlib
        import io
        from sim.stations.sonar_room import SonarRoom
        h = G.Hav(key, seed, phase, staff=2 if seed % 2 else 0)
        last, player = [], None

        def bring(c):
            kw = {}
            if key in ("bjorno", "giuk"):
                kw = {"crossing": crossing(key, phase, c, rng)}
            h.area.owners = [None if (g.over and not s.connected) else o for o, g, s in zip(h.area.owners, h.area.room.games, h.area.room.seats)]
            nonlocal player
            key_ = f"{rng.getrandbits(128):032x}"
            player = key_ if c == 1 else player
            got = h.enter(c, key_, offers=["rundtur", "manöverprov"], captain=f"K{c}", **kw)
            if c not in h.area.conns:
                raise RuntimeError(f"kom inte in: {[g for g in got if g[1] == 'e'][:1]}")
        bring(1)
        if seed % 3 == 0:
            bring(2)
        for _ in range(30):
            h.frame(1.0)
        keep = setup(mode, h, rng)
        for o in keep:
            h.order(1, o)
            for _ in range(25):
                h.frame(1.0)
        if mode == "slut":
            h.order(1, "avbryt uppdraget bekräftat")
            h.area.acks.add(1)
        g = h.game(1)
        contacts = lambda: [t for t in h.game(1).knowledge.tracks] if h.game(1) else []
        gen = orders(rng, g.registry, contacts)
        cid = 1
        while done < n and time.time() - t0 < 900:
            text = next(gen)
            last = (last + [text])[-6:]
            err = io.StringIO()
            sys.stderr = err
            got = h.order(cid, text)
            if any(k == "e" for _, k, _ in got):
                found.append(("order", err.getvalue().strip()[-300:], list(last), h.game(cid).clock_str() if h.game(cid) else ""))
            done += 1
            w0 = h.area.room.games[0].world.time
            for _ in range(rng.choice((1, 2, 4, 12, 40))):
                h.frame(1.0)
            span += h.area.room.games[0].world.time - w0
            if rng.random() < .3 and keep:
                for o in keep:
                    h.order(cid, o)
            if rng.random() < .15:
                h.order(cid, "ja")
            if mode == "omladdat" and done % 25 == 0:
                h.area.save()
                old = h
                h = G.Hav(key, seed, phase, root=str(old.dir), world=old.area.world)
                h.enter(cid, player)
                h.frame(1.0)
            gg = h.game(cid)
            if gg is None or gg.over and mode != "slut":
                ends += 1
                if gg is not None:
                    h.area.leave(cid, grace=False)
                cid = 1
                h.frame(1.0)
                bring(cid)
                for _ in range(3):
                    h.frame(1.0)
                keep = setup(mode, h, rng)
                for o in keep:
                    h.order(cid, o)
                    h.frame(20.0)
    except Exception:
        tb = traceback.format_exc()
        c = ""
        found.append(("KLOCKAN" if ".frame(" in tb else "skript", tb[-1800:], list(last), c))
    finally:
        sys.stderr = sys.__stderr__
    return job, done, ends, found, round(time.time() - t0), span


def crossing(key, phase, c, rng):
    """En båt som kommer in i ett pass: packad ur ett hav på vägen."""
    from passet import WAYS, bag_of
    way = WAYS[key][rng.choice(("ut", "in"))]
    return {"id": f"{rng.getrandbits(64):016x}", "bag": bag_of(key, *way, damaged=rng.random() < .3)}


def main():
    opt = dict(a.split("=", 1) for a in sys.argv[1:])
    modes = MODES if opt.get("läge", "alla") == "alla" else opt["läge"].split(",")
    seas = ("karibien", "clyde", "nord3", "norska", "bjorno", "giuk") if opt.get("hav", "alla") == "alla" else opt["hav"].split(",")
    phases = opt.get("skede", "fred,kris,krig,avtal").split(",")
    lo, _, hi = opt.get("frön", "1").partition("-")
    jobs = []
    for s in range(int(lo), int(hi or lo) + 1):
        for i, m in enumerate(modes):
            for j, k in enumerate(seas):
                ph = [phases[(i + j + s) % len(phases)]] if opt.get("alla") != "1" else phases
                jobs += [(m, k, p, s, int(opt.get("order", 400))) for p in ph]
    seen = Counter()
    total = 0
    with ProcessPoolExecutor(int(opt.get("nproc", 4))) as ex:
        for job, done, ends, found, s, span in ex.map(run, jobs):
            total += done
            print(f"{job}: {done} order, {ends} slut, {s} s, {span / 3600:.1f} h i spelet, {len(found)} fel", flush=True)
            for kind, tb, last, clock in found:
                key = (kind, tb.strip().splitlines()[-1] if tb.strip() else "", next((x.strip() for x in reversed(tb.splitlines()) if "File" in x and "/sim/" in x), ""))
                seen[key] += 1
                if seen[key] == 1:
                    print("  ", kind, clock, last)
                    print("     ", tb.replace("\n", "\n      "))
    print("SUMMA", total, "order")
    for k, v in seen.most_common():
        print(v, k)


if __name__ == "__main__":
    main()
