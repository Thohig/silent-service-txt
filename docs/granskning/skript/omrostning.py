from bas import *
import sys
from test_uppdrag import _sea
from sim.stations.officer import *
print("=== G3 omröstning och gemensamt uppdrag samtidigt")
sea,games,th,p=_ask(GUARD); g,o,c=games; w=sea.world
log(g,"A",only=["radio."])
r=g.station(RadioStation)


_run((g,o),30)
r.staff_asks("B-75")
_run((g,o),30)
print("   förslaget:",g.active_suggestion())
g.command("ja"); _run((g,o),10); print("   svaret om B-75:", {k:v for k,v in w.mission.items() if "vote" in k or "answer" in k or "move" in k}, getattr(r,"_coop",None), getattr(r,"_staff_ask",None))
print("=== G4 kartan mot radions båtar")
for hav in sys.argv[1:]:
    sea,games,th=_sea(hav,seed=5,boats=4,phase=PEACE,awake=1); g=games[0]
    for _ in range(30): g.tick()
    for n in (1,2,3): sea.wake(n,fresh=True)
    seen=[]
    last=None
    for s in range(5400):
        for x in games:
            if not x.over: x.tick()
        if s%60==0:
            m=g.world_map(); mb=sorted(b.name for b in m.boats if b.area==m.area and not b.to and b.name!=m.own) if m else []
            for x in games:
                k=sorted(x.station(RadioStation)._known_boats()); m=x.world_map(); mb=sorted(b.name for b in m.boats if b.area==m.area and not b.to and b.name!=m.own)
                if x is games[3] and (mb,k)!=last: last=(mb,k); print("  ",hav,"båt 4",x.clock_str(),"kartan",mb,"radion",k)
