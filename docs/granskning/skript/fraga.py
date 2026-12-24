from bas import *
print("=== G1: den andra säger nej; vad gör min radio?")
sea,games,th,p=_ask(GUARD); g,o=games[:2]; w=sea.world
log(g,"A",only=["coop","telegram","refused","radiogram"])
_run((g,o),30); o.command("staben nej"); _run((g,o),700)
print(p)
print("=== samma, men A svarar ja efter 5 min")
sea,games,th,p=_ask(GUARD); g,o=games[:2]
log(g,"A",only=["coop","telegram","refused","radiogram"])
_run((g,o),30); o.command("staben nej"); _run((g,o),60); g.command("staben ja"); _run((g,o),120)
print(p, th.assignment(g.boat).task and th.assignment(g.boat).task.kind)
print("=== G2: B hör frågan 9 min efter A")
sea,games,th=_pair_sea(); g,o=games[:2]; w=sea.world
for s in range(1,13):
    sea,games,th=_pair_sea(seed=s); g,o=games[:2]; w=sea.world
    if th._coop_possible(w,GUARD,g.boat,th.assignment(g.boat),o.boat,th.assignment(o.boat)): break
p=samarbete.Pair(1,GUARD,[g.boat.id,o.boat.id],w.time); th.pairs.append(p)
for x in (g,o): th.assignment(x.boat).queue.append(CoopAsk(1))
log(o,"B",only=["coop","telegram","refused","radiogram"])
hear(sea,th,g); _run((g,o),20); g.command("staben ja"); _run((g,o),520)
hear(sea,th,o); _run((g,o),120); print("   B svarar ja 2 min efter att hen hört frågan"); o.command("staben ja"); _run((g,o),60)
print(p, w.mission.get("coop"))
