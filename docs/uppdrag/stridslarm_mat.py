"""När går stridslarmet, och hur nära är fienden? mat.py scenarier frön timmar bot"""
import sys, random, json, math
R="/private/tmp/claude-501/s/135091048014/scratchpad/prio-gren"
sys.path.insert(0, R)
from concurrent.futures import ProcessPoolExecutor
from sim.game import Game
from sim.events import ReportDelivered, HuntSigns
from sim.scenario import build_scenario
def run(a):
    key, seed, hours = a
    try: sc = build_scenario(key, random.Random(seed))
    except KeyError:
        from sim.scenario.varld import build_world
        sc = build_world(key, random.Random(seed))
    g = Game(sc, seed=seed); w, b = g.world, g.boat
    due, rows, skal, keep, attack_t = [], [], ["?"], [], -10**9; last = {}
    def dist(v): return math.hypot(v.state.x - b.state.x, v.state.y - b.state.y)
    def near():
        L = sorted(((dist(v), v) for v in w.contacts if v.side == "enemy" and not v.sunk), key=lambda t: t[0])[:1]
        if not L: return None
        d, v = L[0]
        s, o = v.state, b.state
        rx, ry = (o.x - s.x) / max(d, .01), (o.y - s.y) / max(d, .01)
        cl = (s.speed * (math.sin(math.radians(s.course)) * rx + math.cos(math.radians(s.course)) * ry)
              - o.speed * (math.sin(math.radians(o.course)) * rx + math.cos(math.radians(o.course)) * ry))
        k = g.knowledge
        tr = min((t.solution.range_nm for t in k.tracks.values() if t.held and t.threat and t.solution), default=None)
        return dict(d=round(d, 2), kind=str(v.kind), ship=bool(v.is_ship), kn=round(s.speed, 1), closing=round(cl, 1),
                    held=sum(1 for t in k.tracks.values() if t.held and t.threat), plott=tr and round(tr, 1), djup=round(o.depth))
    g.bus.subscribe(HuntSigns, lambda e: skal.__setitem__(0, e.reason))
    def on(e):
        r = e.report
        if r.type == "off.battle_stations": rows.append(dict(e="larm", t=g.now, why=skal[0], n=near()))
        if r.kind == "suggest" and r.data.get("order"): due.append((g.now + 20, r.data["order"]))
    g.bus.subscribe(ReportDelivered, on)
    t0 = g.now
    for _ in range(int(hours * 3600)):
        if g.over: break
        g.tick()
        if g.now % 10 == 0:
            k = g.knowledge; o = b.state
            for namn, minq, mins, sub in (("A6", 2, 6, 3.0), ("B10", 2, 10, 4.0), ("C10alla", 1, 10, 4.0)):
                hit = None
                for t in k.tracks.values():
                    if not t.threat or t.solution is None or int(t.solution.quality) < minq: continue
                    c = t.classification.lower(); sol = t.solution
                    ub = "ubåt" in c
                    if not ub and not any(q in c for q in ("jagare", "patrull", "örlog", "krigs", "eskort", "bevak")): continue
                    dt = (g.now - sol.t) / 3600
                    r = sol.range_nm
                    if ub: ok = r <= sub
                    else:
                        th = math.radians(sol.bearing)
                        cl = -(sol.speed * math.cos(math.radians(sol.course) - th)) + o.speed * math.cos(math.radians(o.course) - th)
                        ok = r <= 1.5 or (cl > 4 and (r - 1.5) / cl * 60 <= mins)
                    if ok: hit = (t.classification, round(r, 1)); break
                if k.hunt_t == g.now or k.hunt_t > last.get(namn + "h", -10**9): hit = hit or ("hört", None); last[namn + "h"] = k.hunt_t
                if hit:
                    if g.now - last.get(namn, -10**9) > 1800: rows.append(dict(e=namn, t=g.now, why=hit[0], plr=hit[1], n=near()))
                    last[namn] = g.now
        while due and g.now >= due[0][0]:
            _, o = due.pop(0)
            if (s := g.active_suggestion()) and s[0] == o: g.command("ja")
        for kind, L in (("sjunkbomb", getattr(w, "charges", ())), ("torped", [v for v in w.contacts if type(v).__name__ == "Torpedo"])):
            for x in L:
                if x in keep: continue
                keep.append(x)
                if kind == "torped" and getattr(x, "side", "") != "enemy": continue
                dx = math.hypot((x.state.x if hasattr(x, "state") else x.x) - b.state.x, (x.state.y if hasattr(x, "state") else x.y) - b.state.y)
                if dx > 6: continue
                if g.now - attack_t > 1800: rows.append(dict(e="anfall", t=g.now, why=kind, dx=round(dx, 2), n=near()))
                attack_t = g.now
    return key, seed, (g.now - t0) / 3600, (w.outcome or {}).get("outcome"), rows
if __name__ == "__main__":
    keys, seeds, hours = sys.argv[1].split(","), range(int(sys.argv[2])), float(sys.argv[3])
    with ProcessPoolExecutor(3) as ex: res = list(ex.map(run, [(k, s, hours) for k in keys for s in seeds]))
    json.dump(res, open(sys.argv[4], "w"), ensure_ascii=False)
    print(len(res), sum(len(r[4]) for r in res))
