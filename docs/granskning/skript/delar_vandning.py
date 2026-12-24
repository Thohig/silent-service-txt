"""Kriget (eller överenskommelsen) kommer medan båten är i olika lägen: vad får kaptenen veta, när, och i vilken takt går tiden?
    … delar_vandning.py [hav=karibien] [fro=1] [fran=kris] [till=krig|avtal] [lage=central,hytt,fara,rum1,rundtur,manöverprov,vila] [s=900]
"""
import sys
import gemensamt as G

a = dict(x.split("=") for x in sys.argv[1:])
hav, fro, fran, till = a.get("hav", "karibien"), int(a.get("fro", 1)), a.get("fran", "kris"), a.get("till", "krig")
START = {"central": [], "hytt": ["starpom har befälet", "gå hytten"],
         "fara": ["starpom har befälet", "gå hytten", "direktiv ring fara", "tid till kontakt"],
         "tid": ["starpom har befälet", "gå hytten", "tid till kontakt"],
         "målfara": ["kurs mot vrak 1, fart 6", "starpom har befälet", "gå hytten", "direktiv ring fara", "tid till målet"],
         "målpost": ["starpom har befälet", "gå hytten", "direktiv posten", "direktiv ring fara", "tid till målet"],
         "undan": ["starpom har befälet", "gå hytten", "direktiv håll undan", "direktiv ring fara", "tid till kontakt"],
         "rum1": ["starpom har befälet", "gå 1"], "rundtur": ["rundtur"], "manöverprov": ["manöverprov"], "vila": []}


def run(lage):
    h = G.Hav(hav, fro, fran)
    h.enter(1, "a" * 32, offers=["rundtur", "manöverprov"], captain="K1")
    h.enter(2, "b" * 32, captain="K2")
    g = h.game(1)
    from sim.events import ReportDelivered
    rep = []
    g.bus.subscribe(ReportDelivered, lambda e: rep.append((e.t, e.report.type, e.report.kind, e.report.alarm, e.report.text)))
    for _ in range(40):
        h.frame(1.0)
    for o in START[lage]:
        h.order(1, o)
        for _ in range(20):
            h.frame(1.0)
    if lage == "vila":
        h.area.room.rest(g.number)
    t0, n0 = g.now, len(rep) - (len(rep) if a.get("allt") else 0)
    print(f"--- {lage} [{hav} frö {fro} {fran} -> {till}] vid t={t0} rum={g.status().captain_at} takt={g.time_scale} telefon={g.status().phone} vila={g.number in g.sea.resting}")
    msg = G.world_message(till, rev=2)
    base = g.world.epoch.base_s
    msg["w"] = base + g.world.time
    msg["steg"] = [{"lage": "kris", "w": base - 7200, "batar": [], "skott": 0, "sankt": 0}] * (till == "krig") + \
        [{"lage": till, "w": base + g.world.time, "batar": [["clyde", "B-9"]] if till == "krig" else [], "skott": 4, "sankt": 2}]
    h.area.world_state(msg)
    ring = None
    for k in range(int(a.get("s", 900))):
        h.frame(1.0)
        if ring is None and g.status().phone:
            ring = (g.now - t0, g.status().phone)
        if g.over:
            break
    if lage == "vila":
        g.sea.wake(g.number)
        for _ in range(60):
            h.frame(1.0)
    b = g.boat.state
    print("  båten: kurs %.0f fart %.0f djup %.0f plats %.1f %.1f" % (b.ordered_course, b.ordered_speed, b.depth, b.x, b.y), "direktiv:", g.status().directives, "hemkallad:", g.recalled(), "mål:", list(g.knowledge.waypoints)[:6])
    print("  läget i havet:", g.world.epoch.phase, "| gått", g.now - t0, "s i spelet | telefon först:", ring, "| takt nu:", g.time_scale, "| slut:", g.over, "| spool:", g.status().spool)
    keys = [r for r in rep[n0:] if a.get("allt") or any(x in r[1] for x in ("telegram", "message", "war", "crisis", "xo.", "cabin", "phone", "radio", "tour", "trial"))]
    for r in keys[:int(a.get("n", 14))]:
        print("   +%4d" % (r[0] - t0), r[1], r[2], "LARM" if r[3] else "", "|", r[4][:230].replace("\n", " / "))
    print("  lappar:", g.status().notes[-3:])
    print("  kartans läge ombord:", g.knowledge.fleet.phase, "| telegram:", [e.text[:60].replace("\n", " ") for e in g.knowledge.telegrams][-2:])


for l in a.get("lage", "central,hytt,fara,tid,rum1").split(","):
    run(l)
