"""Slutet mot det som hände: tvinga fram ett slut och skriv rubrik, text, orsak och facit bredvid.

    … delar_slutet.py [hav=clyde] [fro=1] [skede=fred] [fall=alla|hem_funnen,kanon,krock,egen,tid,djup,grund,krig]
"""
import sys
import gemensamt as G  # noqa: F401
import varld
from varld import epoch_game
from sim.epok import AGREEMENT_W
varld.PHASE_W.setdefault("avtal", AGREEMENT_W + 3600)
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
    if hav in ("bjorno", "giuk"):
        from passet import pass_game
        g = pass_game(hav, fro, "ut", skede)
    else:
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


def bevakning():
    "I ytläge framför passets bevakningsbåt (en patrullbåt): vem säger orsaken att det var?"
    g = new()
    pv = next(v for v in g.world.contacts if v.kind == "patrol")
    print("  bevakningen:", [(v.id, v.kind) for v in g.world.enemy_ships])
    for v in list(g.world.enemy_ships):
        if v is not pv:
            v.sunk = True
    b = g.boat
    b.state.x, b.state.y, b.state.depth, b.state.ordered_depth, b.state.speed = pv.state.x + 2, pv.state.y, 0, 0, 0
    b.state.ordered_speed = 0
    b.sys.hull = .08
    loop(g, 5400)
    show("ytläge framför en patrullbåt i krig", g)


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


def skjut(g, mal, spec="53-61", agare=None):
    "En skarp torped ur båten, förd fram till målet (banan är inte det som prövas)."
    from sim.weapons import TORPEDO_TYPES, launch_torpedo
    w, b = g.world, agare or g.boat
    x, y, d = b.state.x, b.state.y, b.state.depth
    m = mal.state
    b.state.x, b.state.y = m.x + 0.6, m.y
    t = launch_torpedo(w, TORPEDO_TYPES[spec], 270.0, boat=b)
    b.state.x, b.state.y = x, y
    t.dud, t.premature_nm = False, None
    for _ in range(150):
        if t.done or g.over:
            break
        t.state.x += (m.x - t.state.x) * .05
        t.state.y += (m.y - t.state.y) * .05
        if spec != "53-61" or m.depth > 20:
            t.state.depth = m.depth
        for x_ in g.sea.games:
            if not x_.over and x_.number not in g.sea.resting:
                x_.tick()
    return t


def other(g):
    g.sea.wake(1, fresh=True)
    return g.sea.games[1]


def mal(g, slag):
    from sim.entities import Vessel  # noqa: F401
    lg = Lage(g.sea.games)
    print("  läge:", lg.apply(parse_change(f"+{slag} ZZ9 = 5 nm 270 från B1, kurs 0, fart 5, passiv")))
    return next(v for v in g.world.contacts if v.id == "ZZ9")


def loop(g, s):
    for _ in range(s):
        if g.over:
            break
        for x_ in g.sea.games:
            if not x_.over and x_.number not in g.sea.resting:
                x_.tick()


def skott_i_fred():
    g = new()
    t = skjut(g, mal(g, "jagare"))
    loop(g, 300)
    show("sänkt en jagare i fred utan att vara angripen", g)


def bom_i_fred():
    g = new()
    v = mal(g, "jagare")
    from sim.weapons import TORPEDO_TYPES, launch_torpedo
    launch_torpedo(g.world, TORPEDO_TYPES["53-61"], 90.0, boat=g.boat)
    loop(g, 1200)
    show("bommat skott i fred", g)


def bom_sedan_krig():
    g = new()
    from sim.weapons import TORPEDO_TYPES, launch_torpedo
    launch_torpedo(g.world, TORPEDO_TYPES["53-61"], 90.0, boat=g.boat)
    loop(g, 40)
    ep = g.world.epoch
    ep._begin(g.world, g.scenario.theatre, "krig", list(ep.incidents))
    loop(g, 1500)
    show("bommat skott 40 s före kriget", g)


def neutral():
    g = new()
    skjut(g, mal(g, "handel"))
    loop(g, 300)
    show("neutralt fartyg sänkt", g)


def karn():
    g = new()
    from sim.weapons import TORPEDO_TYPES, launch_torpedo
    mal(g, "jagare")
    launch_torpedo(g.world, TORPEDO_TYPES["T-5"], 270.0, 4.5, boat=g.boat)
    loop(g, 900)
    show("kärnladdning", g)


def egen_bat():
    g = new()
    o = other(g)
    skjut(g, o.boat)
    loop(g, 200)
    show("skytten som sänkte en annan spelares båt", g)
    show("... och den sänkta", o)


def sjalvforsvar():
    g = new()
    v = mal(g, "jagare")
    g.world.epoch.hit(g.boat.id, g.world.time)
    skjut(g, v)
    loop(g, 600)
    print("  händelser:", g.world.epoch.incidents, "peace_shots:", g.world.epoch.peace_shots)
    show("jagare sänkt i självförsvar", g)


def bomber():
    g = new()
    lg = hunted(g, ", skarp")
    g.boat.sys.hull = .2
    loop(g, 5400)
    show("sjunkbomber", g)


def egna_krock():
    g = new()
    o = other(g)
    for x_ in (g, o):
        x_.boat.sys.hull = .1
        x_.boat.state.speed = x_.boat.state.ordered_speed = 14
    for _ in range(200):
        if g.over:
            break
        o.boat.state.x, o.boat.state.y, o.boat.state.depth = g.boat.state.x + .3 * (1 - _ / 60), g.boat.state.y, g.boat.state.depth
        o.boat.state.speed = 14
        loop(g, 1)
    show("två egna båtar stöter ihop", g)
    show("... den andra", o)


def grund():
    g = new()
    b = g.boat
    env = g.world.env
    best = min(((env.bottom_at(x, y), x, y) for x in range(1, int(g.world.size_nm)) for y in range(1, int(g.world.size_nm))
                if env.bottom_at(x, y) > 45), default=None)
    print("  grundast:", best)
    b.state.x, b.state.y = best[1:]
    b.state.depth = b.state.ordered_depth = best[0] + 30
    b.state.speed = b.state.ordered_speed = 20
    b.sys.hull = .1
    loop(g, 60)
    show("grundstötning", g)


def slutet():
    g = new()
    g.world.end("epoch_over", boat=g.boat.id)
    loop(g, 3)
    show("världens slut", g)


def avbruten():
    g = new()
    g.command("avbryt uppdraget bekräftat")
    show("avbruten", g)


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
