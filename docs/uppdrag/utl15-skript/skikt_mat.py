"""mat.py ROT ut.jsonl kapten(ja|sänder|hall) hav,.. skede start_h,.. frön(a-b) timmar armar(nu,10,15,20)
Parat: spelet körs med nu, och de andra armarna bara om deras råd hade blivit ett annat djup någon gång (annars samma spel)."""
import sys, os, json, time, math
ROOT, UT, KAPT, HAV, SKEDE, START, FRON, TIM, ARMS = sys.argv[1:10]
sys.path[:0] = [ROOT, ROOT + "/kalibrering"]
from varld import Captain, Hunts, HUNT_SAMPLE_S, epoch_game, hunt_sample
from skytt import sea_bot
from sim import skiktet
from sim.events import ReportDelivered
from sim.stations import layer as L
from sim.stations.officer import OfficerStation
from sim.stations.sonar_room import SonarRoom

def rule(m):
    if m == "nu":
        return lambda layer, want: want if want >= layer + 3.0 else max(want, 10 * math.ceil((layer + 20.0) / 10))
    m = float(m)
    return lambda layer, want: want if want >= layer + m else max(want, 10 * math.ceil((layer + m) / 10))

def play(area, seed, start_h, hours, arm):
    while os.getloadavg()[0] > 7: time.sleep(15)
    t0 = time.time(); calls = set(); f = rule(arm)
    def below(layer, want):
        calls.add((layer, want)); return f(layer, want)
    L.below = below
    g = epoch_game(area, seed, 4, SKEDE); env = g.world.env
    env.clock_start = int(start_h * 3600 - g.now) % 86400
    cap = Captain("ja") if KAPT == "hall" else sea_bot(KAPT, seed)
    cap.begin(g); segs = []; cur = [None]; hold = [None]; n_sug = {}
    def fd(e):
        cap.feed(g, e); r = e.report
        if r.kind == "suggest" and str(r.data.get("order") or "").startswith("djup "):
            n_sug[r.type] = n_sug.get(r.type, 0) + 1
            if KAPT == "hall" and r.type in ("off.suggest.down", "bridge.suggest.dive", "sonar.suggest.layer_moved"):
                hold[0] = int(r.data["order"].split()[1].rstrip(","))
    g.bus.subscribe(ReportDelivered, fd)
    sonar = g.station(SonarRoom); real = g.command
    types = {}
    def last_type(order):
        return types.get(order, "?")
    def fd2(e):
        r = e.report
        if r.kind == "suggest" and r.data.get("order"): types[r.data["order"]] = r.type
    g.bus.subscribe(ReportDelivered, fd2)
    def close():
        if cur[0]: segs.append(cur[0]); cur[0] = None
    def command(text):
        sug = g.active_suggestion() if text == "ja" else None
        old = g.boat.state.ordered_depth
        out = real(text)
        d = g.boat.state.ordered_depth
        if d != old:
            close()
            if sug and d > 25:
                cur[0] = dict(typ=last_type(sug[0]), t=g.now, d=d, lag=g.world.env.layer_depth, son=sonar.layer_depth(), fram=False, s=0, over=0, minm=999.0, forst=None)
        return out
    g.command = command
    skiktet.step(g.world, area)         # klockan är flyttad: skiktet dit den säger, och sonar har nyss mätt det
    sonar._layer_m, sonar._layer_bound, sonar._layer_side = env.profile.layer_depth, False, None
    calls.clear()
    if KAPT == "hall":
        hold[0] = g.station(OfficerStation).hiding_depth(60) or 60
        g.command(f"djup {hold[0]}")
    h = Hunts(); st = g.now; hs = n = up = above = 0; H0 = hold[0]
    for _ in range(int(hours * 3600)):
        if g.over: break
        g.tick(); cap.step(g)
        t = g.now - st; s = g.boat.state; lay = env.profile.layer_depth
        if KAPT == "hall" and t % 60 == 0 and s.ordered_depth > 19.5 and abs(s.ordered_depth - hold[0]) > .5 and not g.knowledge.hunted(g.now):
            g.command(f"djup {hold[0]}")
        c = cur[0]
        if c:
            if s.ordered_depth != c["d"]: close()
            else:
                c["fram"] = c["fram"] or abs(s.depth - c["d"]) < 2
                if c["fram"]:
                    c["s"] += 1; c["minm"] = min(c["minm"], round(s.depth - lay, 1))
                    if s.depth < lay:
                        c["over"] += 1
                        if c["forst"] is None: c["forst"] = c["s"]
        if t % HUNT_SAMPLE_S == 0: h.step(t, *hunt_sample(g))
        if t % 60 == 0:
            n += 1; hs += bool(g.knowledge.hunted(g.now)); up += s.depth <= 20; above += 20 < s.depth < lay
    close(); end = g.now - st; lost = bool(g.boat.sunk)
    ch = h.finish(end, lost)
    return dict(arm=arm, kapt=KAPT, hav=area, skede=SKEDE, start=start_h, seed=seed, h=end / 3600, lost=lost, hunted=hs / 60, has=sum(c[1] for c in ch) / 3600,
                njakt=len(ch), up=up / 60, above=above / 60, segs=segs, sug=n_sug, H0=H0, H=hold[0], calls=sorted(calls), wall=round(time.time() - t0, 1))

a, b = map(int, FRON.split("-"))
with open(UT, "a") as ut:
    for start in map(float, START.split(",")):
        for area in HAV.split(","):
            for seed in range(a, b + 1):
                done = []
                for arm in ARMS.split(","):
                    f = rule(arm); same = next((r for r in done if all(rule(r["arm"])(*c) == f(*c) for c in r["calls"])), None)
                    r = {**same, "arm": arm, "samma": same["arm"]} if same else play(area, seed, start, float(TIM), arm)
                    if not same: done.append(r)
                    ut.write(json.dumps(r, ensure_ascii=False) + "\n"); ut.flush()
