"""Hela vägen: båda svarar ja på avledningen i Norska havet. Vad får kaptenerna, och vad ligger kvar?"""
from bas import *
for s in (31,35):
    sea,games,th=_pair_sea("norska",phase=PEACE,seed=s,nm=14.0); g,o=games[:2]; w=sea.world
    p=samarbete.Pair(1,DIVERT,[g.boat.id,o.boat.id],w.time); th.pairs.append(p); nc=len(w.contacts)
    print("frö",s)
    for x,t in ((g,"A"),(o,"B")):
        th.assignment(x.boat).queue.append(CoopAsk(1)); log(x,t,only=["radio.message","coop"]); hear(sea,th,x)
    _run((g,o),20); g.command("staben ja"); o.command("staben ja"); _run((g,o),90)
    print("  ",w.mission.get("coop"),"nya fartyg",[(v.id,v.name if hasattr(v,'name') else v.kind) for v in w.contacts[nc:]][:6]); 
    for x in (g,o):
        a=th.assignment(x.boat); print("   uppgift:",a.task and (a.task.kind,a.task.setup,a.task.n))
    print("   lediga upplägg:",[(t.n,t.kind,t.setup,t.boat) for t in th.tasks if t.setup and t.result is None and all(th.assignment(x.boat).task is not t for x in (g,o))])
