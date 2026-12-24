"""Vems är uppdraget? Kaptenen på B1 har stabens anfallsuppdrag. En annan båt (`vem=kapten|medbat`) sänker målen medan B1 ligger långt
borta och aldrig skjutit. Vad säger uppdraget, nyheterna och slutrapporten?
    … delar_kredit.py [hav=karibien] [fro=1] [vem=kapten|medbat] [skede=krig]
"""
import sys
import gemensamt as G  # noqa: F401
from varld import epoch_game
from sim.geo import bearing_to
from sim.ownship import boat_name
from sim.weapons import TORPEDO_TYPES, launch_torpedo

a = dict(x.split("=") for x in sys.argv[1:])
hav, fro, vem, skede = a.get("hav", "karibien"), int(a.get("fro", 1)), a.get("vem", "kapten"), a.get("skede", "krig")
g = epoch_game(hav, fro, 3, skede)
w, th, me = g.world, g.scenario.theatre, g.boat
a1 = th.assignment(me)
tele = []
from sim.events import ReportDelivered
g.bus.subscribe(ReportDelivered, lambda e: tele.append((e.t, e.report.text)) if "telegram" in (e.report.type or "") or "radio" in (e.report.type or "") else None)


def tick(n):
    for _ in range(n):
        for x in g.sea.games:
            if not x.over and x.number not in g.sea.resting:
                x.tick()


want = a.get("slag", "anfall")
for k in range(200):                # tills en konvoj ligger ute; staben ger den åt oss (samma fält som `WorldTheatre.deliver` sätter)
    tick(60)
    t = next((t for t in th.tasks if t.kind == want and t.result is None and t.targets and not any(v.sunk for v in t.targets)), None)
    if t is not None:
        a1.queue = [i for i in a1.queue if i is not a1.task]
        a1.n += 1
        a1.task, a1.told_t = t, w.time
        import math
        v = t.targets[0].state               # vi ligger 12 nm för om den: den har inte gått förbi
        me.state.x, me.state.y = v.x + 12 * math.sin(math.radians(v.course)), v.y + 12 * math.cos(math.radians(v.course))
        break
print(f"[{hav} frö {fro} {skede}] t={w.time} {boat_name(me.id)} har uppdraget:", a1.task and (a1.n, a1.task.kind, a1.task.name, [v.id for v in a1.task.targets]))
task = a1.task
if vem == "medbat":
    w.mission.setdefault("staff_boats", []).append(g.sea.games[1].boat.id)
g.sea.wake(1, fresh=True)
him = g.sea.games[1].boat
if a.get("vila"):          # vi loggar ut strax efter ordern och kommer tillbaka efter så många sekunder
    tick(60)
    g.sea.rest(0)
    print("   vilar från t =", w.time, "uppdraget:", a1.task is task, a1.done[-1:])
    tick(int(a["vila"]))
    g.sea.wake(0)
    tick(30)
    print("   vaknar vid t =", w.time, "uppdraget kvar:", a1.task is task, a1.done[-1:])
    sys.exit()
for v in task.targets:
    x, y = him.state.x, him.state.y
    him.state.x, him.state.y = v.state.x + 0.6, v.state.y
    t = launch_torpedo(w, TORPEDO_TYPES["53-61"], 270.0, boat=him)
    t.dud, t.premature_nm = False, None
    him.state.x, him.state.y = x, y
    for _ in range(120):
        t.state.x += (v.state.x - t.state.x) * .05
        t.state.y += (v.state.y - t.state.y) * .05
        if t.done:
            break
        tick(1)
    print("  ", boat_name(him.id), "torped mot", v.id, "sänkt:", v.sunk, "sunk_by:", boat_name(w.mission.get("sunk_by", {}).get(v.id, "?")), "| vi är", round(((v.state.x - me.state.x) ** 2 + (v.state.y - me.state.y) ** 2) ** .5, 1), "nm bort, skjutna torpeder av oss:", w.mission.get("by_boat", {}).get(me.id, {}).get("torpedoes_fired", 0))
tick(60)
for k in range(40):
    if a1.task is not task:
        break
    tick(300)
print("  a.done:", a1.done[-1:])
r = w.mission
print("  unsaid:", th.unsaid, "nyheter:", [(d.boat, d.what if hasattr(d, 'what') else d) for d in th.deeds])
r.setdefault("report_truth", []).append({"t": w.time, "boat": me.id, "contacts": [], "own_err_nm": 1.0})
tick(60)
print("  efter vår nästa rapport, nyheter:", [str(d) for d in th.deeds])
if not g.over:
    g.command("avbryt uppdraget bekräftat") if a.get("slut") == "avbryt" else w.end("epoch_over", boat=me.id)
    tick(2)
e = g.ending or {}
print("  slutrapporten:", {k: v for k, v in (e.get("war") or {}).items()})
print("  facit ledde:", (e.get("facit") or {}).get("ledde"))
print("  fleet:", e.get("fleet"))
