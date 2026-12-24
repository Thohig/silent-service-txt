from bas import *
from test_ovningstorpeder import _drill,_plot,_load,_count,OURS,DRILL
from sim.stations.torpedo_room import TorpedoRoom
from sim.weapons import Torpedo, TORPEDO_TYPES
from sim.duellen import EXERCISE
from sim.reports import Quality
import sys
def shots(w): return [(c.owner_id,c.spec.key,"SKARP" if not c.spec.exercise else "övn") for c in w.contacts if isinstance(c,Torpedo)]
def tubes(g): return [(t.n,t.load or (t.loading and "→"+t.loading)) for t in g.station(TorpedoRoom).tubes]
def run(gs,s):
    for _ in range(s):
        for g in gs:
            if not g.over: g.tick()
print("=== O1 eld i lutning, övningen tar slut under väntan")
sea,gs,th,h=_drill(); g,o=gs; w=sea.world
log(g,"A",only=["torp.","message"])
_plot(g,o.boat); print("  ",tubes(g))
g.command("djup 100, fart 10"); 
for i in range(60):
    run(gs,1)
    if abs(g.boat.pitch)>7.5: break
print("   lutning",g.boat.pitch); g.command("eld S-9"); run(gs,2)
th._exercise_over(w,th.assignment(g.boat),"förlorad","ÖVNINGEN ÄR FÖRLORAD."); th._exercise_over(w,th.assignment(o.boat),"vunnen","ÖVNINGEN ÄR VUNNEN.")
run(gs,150); print("  ",shots(w),tubes(g))
print("=== O2 fråga om skarp, sent ja (70 s) och ja efter övningens slut")
for wait,end in ((20,False),(70,False),(20,True)):
    sea,gs,th,h=_drill(); g,o=gs; w=sea.world; print(f"  -- väntar {wait}, slut {end}")
    log(g,"A",only=["torp."])
    _plot(g,o.boat); live=next(x.n for x in g.station(TorpedoRoom).tubes if x.load=="53-61")
    g.command(f"eld tub {live} S-9") if False else g.command(f"skjut tub {live} mot S-9"); run(gs,4)
    if end: th._exercise_over(w,th.assignment(g.boat),"oavgjord","X"); th._exercise_over(w,th.assignment(o.boat),"oavgjord","X")
    run(gs,wait); g.command("ja"); run(gs,10); print("  ",shots(w))
print("=== O3 nej på frågan, övningen slut inom en minut, eld S-9")
sea,gs,th,h=_drill(); g,o=gs; w=sea.world; log(g,"A",only=["torp."])
_plot(g,o.boat); live=next(x.n for x in g.station(TorpedoRoom).tubes if x.load=="53-61")
g.command(f"skjut tub {live} mot S-9"); run(gs,5); g.command("nej"); run(gs,3)
g.command(f"skjut tub {live} kurs 000"); run(gs,5); print("  ",shots(w))
print("=== O4 salva med blandade tuber")
sea,gs,th,h=_drill(); g,o=gs; w=sea.world; log(g,"A",only=["torp."])
_plot(g,o.boat); d=[t.n for t in g.station(TorpedoRoom).tubes if t.load==DRILL]; l=[t.n for t in g.station(TorpedoRoom).tubes if t.load=="53-61"]
print("  ",tubes(g)); 
for c in (f"salva S-9 tub {d[0]} {l[0]}", f"salva tub {d[0]},{l[0]} S-9", f"salva {d[0]} {l[0]} mot S-9"): print("  tolkas",c,g.registry.parse(c))
from sim.stations.torpedo_room.common import FireSalvo
t=g.station(TorpedoRoom); t._salvo(FireSalvo("S-9",(d[0],l[0]))) ; run(gs,6); print("  ",shots(w)); t._salvo(FireSalvo("S-9",(d[0],l[0]))); run(gs,6); print("  ",shots(w))
print("=== O5 övningstorpeden går när övningen är slut (rapporten vann först)")
sea,gs,th,h=_drill(); g,o=gs; w=sea.world; log(g,"A",only=["torp.","message"]); log(o,"B",only=["torp.","message","sonar.torpedo","incoming","torpedo"])
_plot(g,o.boat); g.command("eld S-9"); run(gs,10)
a,b=th.assignment(g.boat),th.assignment(o.boat)
th._exercise_over(w,b,"vunnen","NI FANN FÖRST."); th._exercise_over(w,a,"förlorad","B RAPPORTERADE.")
run(gs,420); print("  ",shots(w),[x.boat.sys.hull for x in gs],[x.done for x in (a,b)])
