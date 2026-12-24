"""Slutet mot det som hände: tvinga fram ett slut och skriv rubrik, text, orsak och facit bredvid.

    … delar_slutet.py [hav=clyde] [fro=1] [skede=fred] [fall=alla|hem_funnen,kanon,krock,egen,tid,djup,grund,krig]
"""
import sys
import gemensamt as G  # noqa: F401
from varld import epoch_game
from lage import Lage, parse_change

a = dict(x.split("=") for x in sys.argv[1:])
hav, fro, skede = a.get("hav", "clyde"), int(a.get("fro", 1)), a.get("skede", "fred")


def show(namn, g):
    e = g.ending or {}
    f = e.get("facit") or (e.get("summary") or {}).get("facit") or {}
    print(f"--- {namn} [{hav} frö {fro} {skede}] slut={g.over} nyckel={g.outcome_key() if g.over else '-'}")
    if not g.over:
        return
    print("  utfall :", {k: v for k, v in g.world.boat_outcome(g.boat.id).items() if k != "trip"})
    print("  text   :", e.get("text"))
    print("  rubrik :", f.get("rubrik"), "| orsak:", f.get("orsak"), "| sista:", len(f.get("sista") or []))
    print("  ledde  :", f.get("ledde"))
    for r in f.get("rader", []):
        print("  rad    :", r["kl"], r["text"], "|", r["trodde"])


def new():
    g = epoch_game(hav, fro, 2, skede)
    for _ in range(30):
        g.sea.games[0].tick()
    return g


def go(g, s, stop=lambda: False):
    for _ in range(s):
        if g.over or stop():
            break
        g.tick()


def hunted(g, extra="", slag="jagare", nm="1,2"):
    lg = Lage(g.sea.games)
    print("  läge:", lg.apply(parse_change(f"+{slag} FZ1 = {nm} nm 090 från B1, mot B1, fart 14, jakt B1{extra}")))
    return lg


def recall(g):
    th = g.scenario.theatre
    a = th.assignment(g.boat)
    a.queue.append("recall")
    a.recall_queued = True
    g.boat.state.depth = g.boat.state.ordered_depth = 15.0
    th.deliver(g.world, g.boat)
    return a


def out(g):
    g.boat.state.x, g.boat.state.y = -6.0, g.world.size_nm / 2


def hem_funnen():
    "Funnen av en jagare med eko, skakar av sig den, hemkallad och ut: står det 'oupptäckta'?"
    g = new()
    hunted(g)
    go(g, 240)
    for v in list(g.world.contacts):
        if v.id == "FZ1":
            g.world.contacts.remove(v)
    g.world.ais[:] = [i for i in g.world.ais if i.vessel.id != "FZ1"]
    a = recall(g)
    go(g, 60)
    print("  recalled:", a.recalled)
    g.boat.state.depth = g.boat.state.ordered_depth = 100
    out(g)
    go(g, 60)
    show("hemkallad efter att ha varit funnen", g)


def tid():
    g = new()
    b = g.boat
    g.world.mission.setdefault("used_s", {})
    g.world.mission["boarded_t"][b.id] = g.world.time - (g.world.patrol_end or 0)
    go(g, 60)
    show("tiden ute utan att ha lämnat", g)


def kanon():
    g = new()
    b = g.boat
    lg = hunted(g, ", skarp", a.get("slag", "jagare"), "1,5")
    b.state.depth = b.state.ordered_depth = 0
    go(g, 3600)
    show("ytläge under eld", g)


def krock():
    g = new()
    b = g.boat
    b.state.depth = b.state.ordered_depth = 10
    b.state.speed = b.state.ordered_speed = 15
    b.sys.hull = .15
    lg = Lage(g.sea.games)
    print("  läge:", lg.apply(parse_change("+fiske FF9 = 0,3 nm %03d från B1, mot B1, fart 5" % b.state.course)))
    v = next(v for v in g.world.contacts if v.id == "FF9")
    for _ in range(200):
        if g.over:
            break
        v.state.x += (b.state.x - v.state.x) * .1
        v.state.y += (b.state.y - v.state.y) * .1
        b.state.depth = 5
        g.tick()
    show("båten kör på en trålare", g)


def djup():
    g = new()
    g.boat.state.depth = 460
    go(g, 5)
    show("krossdjup", g)


for namn in (a.get("fall", "alla") if a.get("fall", "alla") != "alla" else "hem_funnen,tid,djup,krock,kanon").split(","):
    try:
        globals()[namn]()
    except Exception as e:
        import traceback
        traceback.print_exc()
