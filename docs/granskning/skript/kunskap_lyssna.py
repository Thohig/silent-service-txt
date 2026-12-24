"""Punkt 4: allt en klient får (varje ram `o` och `e`) under långa spel med flera kaptener och medbåtar, sökt mot sanningen:
fartygens och båtarnas id:n, exakta lägen (talet självt, och par x, y inom 0,001 nm), sanna bäringar och avstånd, kurser och
farter, spelarnas nycklar och hashar, platsernas nycklar och havets frö.

    cd <main>; K114_KOD=$PWD python <granskning>/skript/kunskap_lyssna.py hav=karibien skede=krig frö=1 minuter=120 kaptener=3 staben=3 [ut=FIL]
"""
import hashlib
import json
import math
import random
import re
import sys
import time
from collections import Counter

import gemensamt as G
import orderfuzz as F

opt = dict(a.split("=", 1) for a in sys.argv[1:])
KEY, PHASE, SEED = opt.get("hav", "karibien"), opt.get("skede", "krig"), int(opt.get("frö", 1))
MIN, N, STAFF = float(opt.get("minuter", 60)), int(opt.get("kaptener", 3)), int(opt.get("staben", 3))
FUZZ = float(opt.get("fuzz", .02))
rng = random.Random(f"lyssna{KEY}{PHASE}{SEED}")
found, samples, shapes = Counter(), {}, {}


def hit(kind, what, sample):
    k = (kind, what)
    found[k] += 1
    samples.setdefault(k, sample)


class Truth:
    def __init__(self, h):
        self.h, self.ids, self.vals, self.pos, self.secret = h, set(), {}, {}, {}

    def see(self):
        """Varje sekund: sanningen nu. Talen står kvar i 120 s."""
        w = self.h.area.room.games[0].world
        t = w.time
        boats = list(w.all_boats)
        for v in [*w.contacts, *boats]:
            if v.id not in self.ids:
                self.ids.add(v.id)
                self.rx = re.compile(r"(?<![A-Za-z0-9ÅÄÖåäö-])(" + "|".join(sorted(map(re.escape, self.ids), key=len, reverse=True)) + r")(?![A-Za-z0-9åäö])")
            s = v.state
            for name in ("x", "y", "course", "speed", "depth"):
                x = getattr(s, name, None)
                if isinstance(x, float) and x != round(x, 3):
                    self.vals[x] = (v.id, name, t)
            self.pos[v.id] = (s.x, s.y)
            for b in boats:
                if b.id != v.id:
                    dx, dy = s.x - b.state.x, s.y - b.state.y
                    self.vals[math.hypot(dx, dy)] = (v.id, "avstånd från " + b.id, t)
                    br = math.degrees(math.atan2(dx, dy)) % 360
                    self.vals[br] = (v.id, "bäring från " + b.id, t)
        if t % 60 == 0:
            self.vals = {k: x for k, x in self.vals.items() if t - x[2] < 120}
            r = self.h.area.room
            for o in r.seats:
                self.secret[o.token] = "platsens nyckel"
            for o in self.h.area.owners:
                if o:
                    self.secret[o] = "ägarens hash"
                    self.secret[o[:12]] = "ägarens hash (kort)"


def walk(o, path=""):
    if isinstance(o, dict):
        if "__c" in o:
            path += "/" + o["__c"].split(":")[1]
            if o["__c"].endswith(":Report"):
                path += "[" + str(o["f"].get("type")) + "]"
            o = o["f"]
        for k, v in o.items():
            if k in ("__t", "__fs", "__s"):
                yield from walk(v, path)
            else:
                yield path + "." + str(k), k, True
                yield from walk(v, path + "." + str(k))
    elif isinstance(o, list):
        for v in o:
            yield from walk(v, path)
        if len(o) == 2 and all(isinstance(v, float) for v in o):
            yield path, tuple(o), False
    else:
        yield path, o, False


def look(tr, c, boat, text, keys):
    try:
        msg = json.loads(text)
    except ValueError:
        msg = text
    for s, what in {**tr.secret, **{k: "spelarens nyckel" for i, k in keys.items() if i != c}}.items():
        if s and s in text:
            hit("HEMLIGHET", what, text[max(0, text.find(s) - 120):text.find(s) + 80])
    for path, v, key in walk(msg):
        if isinstance(v, str):
            if m := tr.rx.search(v):
                hit("ID", f"{path}{' (nyckel)' if key else ''}: {m[1] if m[1].startswith('OWN') else re.sub('[0-9]+', '#', m[1])}", v[:200])
        elif isinstance(v, bool) or v is None:
            pass
        elif isinstance(v, float):
            if v in tr.vals and tr.vals[v][0] != boat and (v != round(v, 1) and tr.vals[v][1] != "depth"):
                hit("TAL", f"{path}: {tr.vals[v][1].split(' ')[0]}", (v, tr.vals[v], boat))
            elif v in tr.vals and tr.vals[v][1] in ("x", "y"):
                hit("EGET LÄGE", path, (v, tr.vals[v], boat))
            if path.startswith(".push.ev") and v != round(v, 2):
                shapes.setdefault(re.sub(r"\.\d+", ".#", path), v)
        elif isinstance(v, int):
            if v == tr.h.area.room.seed:
                hit("FRÖ", path, v)
        elif isinstance(v, tuple):
            for vid, (x, y) in tr.pos.items():
                if abs(v[0] - x) < 1e-3 and abs(v[1] - y) < 1e-3:
                    hit("LÄGE" if vid != boat else "EGET LÄGE", f"{path}: {'egen' if vid == boat else re.sub('[0-9]+', '#', vid)}", (v, vid, (x, y)))


def main():
    t0 = time.time()
    h = G.Hav(KEY, SEED + 734_001, PHASE, staff=STAFF)
    tr = Truth(h)
    tr.see()
    keys = {}

    def bring(c):
        kw = {"crossing": F.crossing(KEY, PHASE, c, rng)} if KEY in ("bjorno", "giuk") else {}
        h.area.owners = [None if g.over and not s.connected else o for o, g, s in zip(h.area.owners, h.area.room.games, h.area.room.seats)]
        keys[c] = f"{rng.getrandbits(128):032x}"
        h.enter(c, keys[c], offers=["rundtur", "manöverprov"], captain=f"K{c}", **kw)
        if c in h.area.conns:
            h.order(c, "tid 10")
    for c in range(1, N + 1):
        bring(c)
    pend, gens, types, n_msg, size, ends = {}, {}, Counter(), 0, 0, Counter()
    start = h.area.room.games[0].world.time
    nxt = N + 1
    while (now := h.area.room.games[0].world.time) - start < MIN * 60 and time.time() - t0 < float(opt.get("tak", 3000)):
        for _ in range(2):
            h.frame(.5)
            tr.see()
        for c, kind, text in h.out:
            if kind in "oe":
                n_msg += 1
                size += len(text)
                seat = h.area.conns.get(c)
                look(tr, c, h.area.room.games[seat.n].boat.id if seat else None, text, keys)
                for m in re.finditer(r'"kind":"suggest"', text):
                    pend[c] = now
                for m in re.finditer(r'"f":\{"t_due":\d+,"speaker":"[^"]*","type":"([^"]+)"', text):
                    types[m[1]] += 1
        h.out.clear()
        for c in list(h.area.conns):
            g = h.game(c)
            if g is None or g.over:
                ends[g.outcome_key() if g else None] += 1
                h.area.leave(c, grace=False)
                bring(nxt)
                nxt += 1
                continue
            if c in pend and now - pend[c] > 20:
                del pend[c]
                h.order(c, "ja" if c % 3 else "nej")
            elif rng.random() < FUZZ:
                gen = gens.setdefault((c, id(g)), F.orders(rng, g.registry, lambda g=g: list(g.knowledge.tracks)))
                h.order(c, next(gen))
            elif g.time_scale < 10 and rng.random() < .1:
                h.order(c, "tid 10")
    print(f"{KEY} {PHASE} frö {SEED}: {(now - start) / 3600:.1f} h, {n_msg} ramar, {size / 1e6:.0f} MB, {len(types)} rapporttyper, "
          f"{len(tr.ids)} sanna id:n, slut {dict(ends)}, {time.time() - t0:.0f} s")
    for (k, w), n in sorted(found.items()):
        print(f"  {k} ×{n} {w}\n      {str(samples[k, w])[:300]!r}")
    print("  långa tal i händelserna:", json.dumps(shapes, ensure_ascii=False))
    print("  typer:", " ".join(sorted(types)))


main()
