"""Punkt 5: spara mitt i varje läge genom områdets riktiga väg (`Area.save` ⇒ en ny `Area` ur filen), spela båda vidare lika länge med samma order,
och jämför varje rapport (tid, typ, text) och hela havets tillstånd.

    cd <main>; K114_KOD=$PWD python <granskning>/skript/kunskap_spara.py [läge=hytten,…|alla] [hav=…] [minuter=20] [frö=1] [skede=kris]
"""
import json
import random
import shutil
import sys
import tempfile
import time
import traceback
from pathlib import Path

import gemensamt as G
import orderfuzz as F
from sim.events import ReportDelivered

opt = dict(a.split("=", 1) for a in sys.argv[1:])
MIN, SEED = float(opt.get("minuter", 20)), int(opt.get("frö", 1))


def go(h, s, dt=1.0):
    t0 = h.area.room.games[0].world.time
    while h.area.room.games[0].world.time - t0 < s:
        a = h.area.room.games[0].world.time
        here(h)
        h.frame(dt)
        if h.area.room.games[0].world.time == a:
            h.stilla = getattr(h, "stilla", 0) + 1
            if h.stilla > 400:
                return
        else:
            h.stilla = 0


def here(h):
    """Kaptenerna är vid konsolen: annars lämnar de efter 20 min utan ett tecken (A3)."""
    for c in list(h.area.conns):
        h.area.touch(c)


def give(kind):
    """Ett uppdrag av slaget `kind` till båten 1, som staben ger det, och telegrammet genast."""
    def f(h, rng):
        g = h.game(1)
        w, th = g.world, g.scenario.theatre
        a, b = th.assignment(g.boat), g.boat
        th.setup_t.pop(b.id, None)
        for o in th.assignments.values():
            o.entry, o.task, o.told_t = False, None, None
        make = {"frakt": lambda: th._freight_task(w, b, a), "linjen": lambda: th._line_task(w, b, a), "jagad": lambda: th._hunted_task(w, b),
                "inspelning": lambda: th._record_task(w, b, a, now=True), "fyrar": lambda: th._lights_task(w, b, a), "råken": lambda: th._ice_task(w, b, a),
                "svansen": lambda: th._tail_task(w, b), "duell": lambda: th._duel_task(w, b), "övningsduell": lambda: th._exercise_task(w, b, a),
                "följ": lambda: th._follow_task(w, b, a), "bevakning": lambda: th._post_task(w, b, a),
                "upplägg": lambda: th._setup_task(w, b, ("spaning", "foto"), asked=True)}[kind]
        t = make()
        if t is None:
            raise RuntimeError("inget sådant uppdrag här nu")
        th._give(a, t)
        from sim.stations.radio import RadioStation
        for m in th.deliver(w, b):
            g.station(RadioStation).relayed(m)
        go(h, 90)
        return ["ja"]
    return f


def lage(*changes):
    def f(h, rng):
        from lage import parse_change
        L = F.lage(h.game(1))
        for c in changes:
            L.apply(parse_change(c.format(u=F.boat_unit(h.game(1)))))
        return []
    return f


def staff_fight(h, rng):
    """En jagare på medbåten."""
    for _ in range(200):
        go(h, 20)
        r = h.area.room
        n = next((n for n in r.bots if not r.games[n].over and not r.seats[n].resting), None)
        if n is not None:
            break
    else:
        raise RuntimeError("ingen medbåt kom")
    from lage import parse_change
    F.lage(h.game(1)).apply(parse_change(f"+jagare FZ1 = 1 nm 045 från B{n + 1}, mot B{n + 1}, fart 14, jakt B{n + 1}, skarp"))
    go(h, 120)
    return []


def two(h):
    h.enter(2, "b" * 32, captain="K2")


def orders(*texts, wait=20):
    def f(h, rng):
        for t in texts:
            if isinstance(t, (int, float)):
                go(h, t)
            else:
                h.order(1, t)
                go(h, wait)
        return []
    return f


def seq(*fs):
    def f(h, rng):
        for x in fs:
            x(h, rng)
        return []
    return f


def near(h):
    """Staben tror att de två båtarna är tio sjömil isär i djupt vatten."""
    th, w = h.game(1).scenario.theatre, h.game(1).world
    a, b = th.assignment(h.game(1).boat), th.assignment(h.game(2).boat)
    x0, y0, x1, y1 = w.scenario_box if hasattr(w, "scenario_box") else (0, 0, 60, 60)
    for x in range(3, 60, 3):
        for y in range(3, 60, 3):
            if th._inside(x, y + 5, -2.0) and th._deep(w, x, y + 5, 300):
                a.known, b.known = (x, y, 0.0, w.time), (x, y + 10, 0.0, w.time)
                return
    raise RuntimeError("inget djupt vatten")


def ask_tempo(h, rng):
    two(h)
    go(h, 30)
    h.order(1, "tid 5")
    h.order(2, "tid 1")
    h.frame(1)
    h.order(1, "be om tid")
    assert h.area.room.tempo.asked is not None, "ingen fråga"
    return []


def vote(started):
    def f(h, rng):
        """Tre andra kaptener. started: omröstningen är igång, annars väntar begäran i radion på sambandstiden."""
        two(h)
        h.enter(3, "c" * 32, captain="K3")
        h.enter(4, "d" * 32, captain="K4")
        go(h, 30)
        m = h.area.moves
        m.since = {}
        name = h.game(3).scenario.boat_name
        if started:
            m._start(m.area.owners[h.area.conns[1].n], name, "adr1")
            go(h, 20)
            assert m.vote is not None
        else:
            h.order(1, f"begär omplacering {name}")
            go(h, 20)
            from sim.stations.radio import RadioStation
            assert h.game(1).station(RadioStation)._move == name
        return []
    return f


def ended(h, rng):
    two(h)
    go(h, 30)
    h.order(1, "avbryt uppdraget bekräftat")
    h.order(1, "ja")
    go(h, 30)
    assert h.game(1).over
    h.area.leave(1, grace=False)        # han går från slutrapporten; annars får han en ny båt i den ena och inte i den andra
    go(h, 5)
    return []


LAGEN = {
    "vanligt": ("karibien", orders("fart 6", "djup 100")),
    "hytten": ("karibien", orders("starpom har befälet", "gå hytten", "tid till samband")),
    "direktiv": ("norska", orders("direktiv håll undan", "starpom har befälet", "gå hytten")),
    "rundtur": ("clyde", orders("rundtur", "nästa")),
    "manöverprov": ("karibien", orders("manöverprov", "ja", 60)),
    "larm": ("karibien", seq(lage("+jagare FZ1 = 1.5 nm 040 från {u}, mot {u}, fart 14, jakt {u}, skarp", "+jagare FZ2 = 5 nm 200 från {u}, mot {u}, fart 18"),
                             orders("djup 150", 120))),
    "larmhytt": ("norska", seq(orders("starpom har befälet", "gå hytten"), lage("+jagare FZ1 = 2 nm 040 från {u}, mot {u}, fart 14, jakt {u}, skarp"), orders("ja", 60))),
    "torped": ("karibien", seq(lage("+handel FM1 = 1.5 nm 020 från {u}, kurs 100, fart 8"), orders("periskopdjup", 60, "periskop", 60, "eld tub 1 mot S-1", "ja", "ja", 20))),
    "botten": ("clyde", orders("fart 2, botten", "ja", 400)),
    "is": ("nord3", orders("djup 80", "fart 5", 200)),
    "råk": ("nord3", orders("fart 4", "vak", "ja", 200)),
    "yta": ("clyde", orders("ytläge", 200, "radar", 20)),
    "samband": ("karibien", orders("periskopdjup", 120, "sänd kort rapport", "ja", 3)),
    "pass_bjorno": ("bjorno", orders("fart 6", 200)),
    "pass_giuk": ("giuk", orders("fart 6", 200)),
    "överfart": ("norska", orders("begär karibien", "ja", 60, "periskopdjup", "begär karibien", 120)),
    "medbåt": ("karibien", staff_fight),
    "taktfråga": ("norska", ask_tempo),
    "omplacering": ("karibien", vote(False)), "omröstning": ("karibien", vote(True)),
    "slut": ("karibien", ended),
    "frakt": ("karibien", give("frakt")), "linjen": ("karibien", give("linjen")), "jagad": ("karibien", give("jagad")),
    "följ": ("karibien", seq(lage("+jagare FZ1 = 7 nm 040 från {u}, fart 12, kurs 200"), give("följ"))), "bevakning": ("karibien", give("bevakning")), "upplägg": ("karibien", give("upplägg")),
    "inspelning": ("clyde", give("inspelning")), "fyrar": ("clyde", give("fyrar")), "råken": ("nord3", give("råken")),
    "svansen": ("norska", give("svansen")), "duell": ("norska", give("duell")),
    "övningsduell": ("norska", seq(lambda h, r: two(h), lambda h, r: go(h, 30), lambda h, r: near(h), give("övningsduell"))),
}


def diff(a, b, at="", out=None, most=25):
    out = [] if out is None else out
    if len(out) >= most:
        return out
    if type(a) is not type(b):
        out.append((at, a, b))
    elif isinstance(a, dict):
        for k in [*a, *(k for k in b if k not in a)]:
            if k not in a or k not in b:
                out.append((f"{at}/{k}", str(a.get(k, "—"))[:80], str(b.get(k, "—"))[:80]))
            else:
                diff(a[k], b[k], f"{at}/{k}", out, most)
    elif isinstance(a, list):
        if len(a) != len(b):
            out.append((at + "#", len(a), len(b)))
        for i, (x, y) in enumerate(zip(a, b)):
            diff(x, y, f"{at}[{i}]", out, most)
    elif a != b:
        out.append((at, a, b))
    return out[:most]


def listen(h):
    rows = []
    for n, g in enumerate(h.area.room.games):
        g.bus.subscribe(ReportDelivered, lambda e, n=n: rows.append((e.t, n, e.report.type, e.report.text)))
    return rows


def names(state):
    """Objektens klass för läsbara skillnader."""
    return [str(o.get("c") or o.get("__c") or "?") if isinstance(o, dict) else "?" for o in state.get("objects", [])]


def run(name):
    key, make = LAGEN[name]
    key = opt.get("hav", key)
    phase = opt.get("skede", {"övningsduell": "fred", "linjen": "krig"}.get(name, "kris"))
    rng = random.Random(f"{name}{SEED}")
    h = G.Hav(key, SEED, phase, staff=3 if name == "medbåt" else 0)
    kw = {"crossing": F.crossing(key, phase, 1, rng)} if key in ("bjorno", "giuk") else {}
    h.enter(1, "a" * 32, captain="K1", offers=["rundtur", "manöverprov"], **kw)
    assert 1 in h.area.conns, h.out
    h.now = h.area.clock.last = 0.0             # hela sekunder: annars skiljer klockornas avrundning
    go(h, 60)
    make(h, rng)
    h.area.save()
    d2 = Path(tempfile.mkdtemp(prefix="k114-gr-sp-"))
    shutil.copytree(h.dir / "omraden", d2 / "omraden")
    h2 = G.Hav(key, SEED, phase, root=str(d2), world=h.world, staff=3 if name == "medbåt" else 0)
    h2.now = h2.area.clock.last = h.now = h.area.clock.last = 0.0
    h.area.room._acc = 0.0
    for c, s in h.area.conns.items():
        h2.enter(c, "abcd"[c - 1] * 32, captain=f"K{c}")
        assert h2.area.conns[c].n == s.n
    for x in (h, h2):                           # räknat från samma order: tyst i fem minuter räknas kaptenen inte i takten
        for seat in x.area.conns.values():
            seat.order_real = x.area.room.real_s
    if name == "medbåt":                        # nya medbåtar är serverns, inte havets (`Crew`, sparas inte): inga nya i någondera
        for x in (h, h2):
            x.area.crew.next_in = 10 ** 9
    a, b = (json.loads(json.dumps(x.area.room.games[0].sea.to_state())) for x in (h, h2))
    first = diff(a, b)
    ra, rb = listen(h), listen(h2)
    t0 = h.area.room.games[0].world.time
    pend, step = None, 0
    while h.area.room.games[0].world.time - t0 < MIN * 60 and step < 5000:
        step += 1
        for x in (h, h2):
            here(x)
            x.frame(1.0)
        c = min(h.area.conns)
        g = h.game(c)
        if g is not None and g.suggestion is not None and step % 25 == 0:
            for x in (h, h2):
                x.order(c, "ja")
        if step % 200 == 100:
            for x in (h, h2):
                x.order(c, ("status", "djup 70", "fart 5", "periskopdjup")[step // 200 % 4])
        if h.area.room.games[0].world.time != h2.area.room.games[0].world.time:
            print("   tiden skiljer", step, h.area.room.games[0].world.time, h2.area.room.games[0].world.time)
            break
    a, b = (json.loads(json.dumps(x.area.room.games[0].sea.to_state())) for x in (h, h2))
    last = diff(a, b)
    dr = next(((x, y) for x, y in zip(ra, rb) if x != y), None) or (("antal", len(ra), len(rb)) if len(ra) != len(rb) else None)
    ok = not first and not last and dr is None
    print(f"{'LIKA ' if ok else 'SKILJER'} {name} ({key} {phase}): {len(ra)} rapporter, {(h.area.room.games[0].world.time - t0) / 60:.0f} min")
    if not ok:
        print("   rapport:", dr)
        print("   genast :", first[:6])
        print("   sedan  :", last[:6])
    sys.stdout.flush()


for name in (LAGEN if opt.get("läge", "alla") == "alla" else opt["läge"].split(",")):
    try:
        run(name)
    except Exception as e:
        print("FEL", name, type(e).__name__, e, traceback.format_exc()[-500:] if not isinstance(e, RuntimeError) else "")
        sys.stdout.flush()
