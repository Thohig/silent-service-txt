"""Vad räknas som en händelse, och vad tippar? Skott i kris av en båt, två båtar, en medbåt, övning, självförsvar, före angreppet, i avtal.
    … delar_tippning.py [hav=karibien] [fro=1]
"""
import sys
import gemensamt as G  # noqa: F401
import varld
from sim.epok import AGREEMENT_W
varld.PHASE_W.setdefault("avtal", AGREEMENT_W + 3600)
from sim.weapons import TORPEDO_TYPES, launch_torpedo

a = dict(x.split("=") for x in sys.argv[1:])
hav, fro = a.get("hav", "karibien"), int(a.get("fro", 1))


def run(namn, skede, plan):
    g = varld.epoch_game(hav, fro, 4, skede)
    g.world.epoch.led = False
    sea, w, ep = g.sea, g.world, g.world.epoch
    for n in (1, 2):
        sea.wake(n, fresh=True)
    if "medbåt" in namn:
        for n in (1, 2):
            w.mission.setdefault("staff_boats", []).append(sea.games[n].boat.id)

    def go(s):
        for _ in range(s):
            for x in sea.games:
                if not x.over and x.number not in sea.resting:
                    x.tick()
    go(31)
    for steg in plan:
        k = steg[0]
        if k == "skott":
            launch_torpedo(w, TORPEDO_TYPES[steg[2]], 90.0, boat=sea.games[steg[1]].boat)
        elif k == "angripen":
            ep.hit(sea.games[steg[1]].boat.id, w.time)
        elif k == "lämnar":
            sea.games[steg[1]].command("avbryt uppdraget bekräftat")
        else:
            go(steg[1])
    print(f"{namn:42s} [{hav} frö {fro} {skede}] -> {ep.phase:6s} händelser={[(i.boat, i.shots, i.weight) for i in ep.incidents]} mot ordern={list(ep.peace_shots)} utfall={ {b: o['outcome'] for b, o in w.boat_outcomes.items()} }")


R = "53-61"
run("ett skott", "kris", [("skott", 0, R), ("vänta", 1500)])
run("salva: tre skott på en minut", "kris", [("skott", 0, R), ("vänta", 20), ("skott", 0, R), ("vänta", 20), ("skott", 0, R), ("vänta", 1500)])
run("två kaptener, ett skott var", "kris", [("skott", 0, R), ("skott", 1, R), ("vänta", 60)])
run("två kaptener, den ene lämnar genast", "kris", [("skott", 0, R), ("vänta", 1), ("lämnar", 0), ("vänta", 60), ("skott", 1, R), ("vänta", 60)])
run("övningstorpeder av två", "kris", [("skott", 0, "övning"), ("skott", 1, "övning"), ("vänta", 60)])
run("självförsvar av två", "kris", [("angripen", 0), ("angripen", 1), ("vänta", 5), ("skott", 0, R), ("skott", 1, R), ("vänta", 60)])
run("skottet FÖRE angreppet, samma tio sekunder", "kris", [("skott", 0, R), ("vänta", 3), ("angripen", 0), ("vänta", 1500)])
run("två medbåtar skjuter", "kris", [("skott", 1, R), ("skott", 2, R), ("vänta", 60)])
run("kärnladdning av en", "kris", [("skott", 0, "T-5"), ("vänta", 400)])
run("två kaptener i avtalet", "avtal", [("skott", 0, R), ("skott", 1, R), ("vänta", 1500)])
run("två kaptener i fred", "fred", [("skott", 0, R), ("skott", 1, R), ("vänta", 60)])
