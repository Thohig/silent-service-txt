"""Kriget eller avtalet medan båten är i ett pass, i centralen och i hytten, och sedan vidare ut ur passet.
    … delar_passkrig.py [hav=giuk] [fro=1] [till=krig]
"""
import sys
import gemensamt as G  # noqa: F401
from passet import pass_game
from sim.events import ReportDelivered

a = dict(x.split("=") for x in sys.argv[1:])
hav, fro, till = a.get("hav", "giuk"), int(a.get("fro", 1)), a.get("till", "krig")
for hytt in (False, True):
    g = pass_game(hav, fro, "ut", "kris")
    rep = []
    g.bus.subscribe(ReportDelivered, lambda e: rep.append((e.t, e.report.type, e.report.text)))
    for _ in range(40):
        g.tick()
    if hytt:
        for o in ("starpom har befälet", "gå hytten", "direktiv ring fara", "tid till kontakt"):
            g.command(o)
            for _ in range(15):
                g.tick()
    ep, t0, n = g.world.epoch, g.now, len(rep)
    ep._begin(g.world, g.scenario.theatre, till, [])
    ph = None
    for _ in range(300):
        g.tick()
        ph = ph or g.status().phone
    print(f"--- [{hav} frö {fro} kris -> {till}] hytt={hytt} t0={t0} takt={g.time_scale} telefon={ph} läge={ep.phase} transfer={g.knowledge.transfer} hemkallad={g.recalled()}")
    for t, k, x in rep[n:][:9]:
        print("   +%3d" % (t - t0), k, "|", x[:220].replace("\n", " / "))
    print("   telegrammet:", [e.text for e in g.knowledge.telegrams][-1:])
    st = g.boat.state
    leg = next(s for s in g.stations if hasattr(s, "leaving"))._leg()
    st.x, st.y = {"S": (12.0, 0.4), "N": (12.0, 23.6), "W": (0.4, 9.0), "E": (23.6, 9.0)}[leg.sides[0]]
    from sim.events import Relocated
    g.command("gå vidare")
    for _ in range(60):
        g.tick()
    print("   slut:", g.over, g.world.boat_outcome(g.boat.id))
