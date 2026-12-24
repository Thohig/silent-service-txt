"""Vilan och väckningen mitt i något: vad ligger kvar när kaptenen kommer tillbaka?
    … delar_vila.py [hav=karibien] [fro=1] [skede=krig] [fall=torped,tråd,laddning,botten,ringer,klocka,mål,reparation,fråga,leaving] [vila=3600]
"""
import sys
import gemensamt as G

a = dict(x.split("=") for x in sys.argv[1:])
hav, fro, skede, vila = a.get("hav", "karibien"), int(a.get("fro", 1)), a.get("skede", "krig"), int(a.get("vila", 3600))
HYTT = ["starpom har befälet", "gå hytten"]


def run(fall):
    h = G.Hav(hav, fro, skede)
    h.enter(1, "a" * 32, captain="K1")
    h.enter(2, "b" * 32, captain="K2")
    g, g2 = h.game(1), h.game(2)
    from sim.events import ReportDelivered
    from sim.stations.torpedo_room import TorpedoRoom
    from sim.stations import starpom
    rep = []
    g.bus.subscribe(ReportDelivered, lambda e: rep.append((e.t, e.report.type, e.report.kind, e.report.alarm, e.report.text)))

    def go(n):
        for _ in range(n):
            for x in g.sea.games:
                if not x.over and x.number not in g.sea.resting:
                    x.tick()

    def order(o, n=15):
        g.command(o)
        go(n)
    go(40)
    room = g.station(TorpedoRoom)
    st = next(s for s in g.stations if isinstance(s, starpom.FirstOfficer))

    def lage():
        s = g.status()
        b = g.boat
        print(f"     läge: kurs {b.state.course:.0f} fart {b.state.speed:.1f}/{b.state.ordered_speed:.0f} djup {b.state.depth:.0f}/{b.state.ordered_depth:.0f} botten={b.sys.on_bottom} "
              f"tuber={[(t.n, t.load, t.loading) for t in room.tubes if t.loading or t.load is None]} i vattnet={[t.id if hasattr(t, 'id') else str(t)[:60] for t in getattr(room, 'running', getattr(room, 'in_water', []))]} "
              f"rum={s.captain_at} befäl={s.command} telefon={s.phone} spool={s.spool} lagar={s.repairing} leaving={[x.leaving for x in g.stations if hasattr(x, 'leaving')]}")
    if fall == "torped":
        order("skjut tub 1 kurs 090", 5); order("ja", 25)
    elif fall == "tråd":
        order("skjut tub 5 kurs 090", 5); order("ja", 30)
    elif fall == "laddning":
        order("skjut tub 1 kurs 090", 5); order("ja", 60); order("ladda tub 1 53-61", 60)
    elif fall == "botten":
        from lage import Lage, parse_change
        env, w = g.world.env, g.world
        x, y = next((x, y) for x in range(4, int(w.size_nm) - 4) for y in range(4, int(w.size_nm) - 4) if 60 < env.bottom_at(x, y) < 190)
        lg = Lage(g.sea.games)
        print("   ", lg.apply(parse_change(f"B1 = x {x} y {y}, fart 0, djup {env.bottom_at(x, y) - 15:.0f}")))
        order("fart 0", 120)
        order("botten", 900)
        print("    på botten:", g.boat.sys.on_bottom, "djup", round(g.boat.state.depth, 1), "bottnen", round(env.bottom_at(g.boat.state.x, g.boat.state.y), 1))
        if a.get("nara"):
            print("   ", lg.apply(parse_change("+jagare FZ1 = 1 nm 090 från B1, fart 10, tyst")))
    elif fall == "klocka":
        for o in HYTT: order(o)
        order("tid till %02d:%02d" % divmod(((g.start_clock + g.now) // 60 + 40) % 1440, 60))
    elif fall == "mål":
        for o in ["kurs mot vrak 1"] + HYTT: order(o)
        order("tid till målet")
    elif fall == "ringer":
        for o in HYTT: order(o)
        st.ring_t = None
        g.game = None
        h2 = G.world_message("krig", rev=2)
        g.scenario.theatre.assignment(g.boat)
        st._ring() if hasattr(st, "_ring") else None
    elif fall == "reparation":
        g.boat.sys.health["sonar"] = .4
        order("reparera sonar", 60)
    elif fall == "fråga":
        order("avbryt uppdraget", 2)
    print(f"--- {fall} [{hav} frö {fro} {skede}] t={g.now}")
    lage()
    print('     före:', [(r[1], r[4][:90]) for r in rep[-4:]])
    # kaptenen går: starpom tar befälet, och efter 15 min vilar båten (`Room.tend`)
    h.area.room.seats[g.number].hand_over()
    go(int(a.get("bort", 5)))
    g.sea.rest(g.number)
    pos = (g.boat.state.x, g.boat.state.y)
    n1 = len(rep)
    go(vila)
    try:
        h.area.room.seats[g.number].starpom = True
        h.area.room.seats[g.number].connect()
        go(10)
        w = g.world
        if fall == "botten":
            print("    efter väckningen: på botten enligt båten:", g.boat.sys.on_bottom, "djup", round(g.boat.state.depth, 1), "bottnen där", round(w.env.bottom_at(g.boat.state.x, g.boat.state.y), 1), "flyttad", round(((g.boat.state.x - pos[0]) ** 2 + (g.boat.state.y - pos[1]) ** 2) ** .5, 2), "nm")
        print("     sanning vid väckningen: jagar oss:", [(i.vessel.id, i.vessel.kind) for i in w.ais if w._hunting_us(i, boat=g.boat)], "närmast:", sorted((round(((v.state.x - g.boat.state.x) ** 2 + (v.state.y - g.boat.state.y) ** 2) ** .5, 1), v.id, v.kind) for v in w.contacts if v.side == "enemy")[:3])
        go(int(a.get("efter", 400)))
    except Exception:
        import traceback
        traceback.print_exc()
        return
    print("     flyttad:", round(((g.boat.state.x - pos[0]) ** 2 + (g.boat.state.y - pos[1]) ** 2) ** .5, 2), "nm  slut:", g.over, (g.ending or {}).get("text"))
    lage()
    for r in rep[n1:][:int(a.get("n", 14))]:
        print("   t=%d" % r[0], r[1], r[2], "|", r[4][:200].replace("\n", " / "))


for f in a.get("fall", "torped,tråd,laddning,botten,klocka,mål,reparation,fråga").split(","):
    run(f)
