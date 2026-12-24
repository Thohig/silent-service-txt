"""Kaptenen beordrar eld, salva och anfall på kontakten som är kamraten (krig, 2 sjömil): frågar någon först?"""
from bas import *
import sys
import roller as Ro
from test_signaler import _desig
from concurrent.futures import ProcessPoolExecutor
def one(j):
    key,seed,order=j; Ro.shots.clear(); out=[]
    sea,games,th=_pair_sea(key,phase=WAR,seed=seed); w=sea.world; g,o=games[:2]
    p=samarbete.Pair(1,GUARD,[g.boat.id,o.boat.id],w.time); th.pairs.append(p); th._coop_begin(w,p,g.boat,o.boat); hear(sea,th,g); hear(sea,th,o)
    a,b=g.boat.state,o.boat.state; b.x,b.y=a.x+(1.6 if seed%2 else -1.6),a.y+1.2; b.depth=b.ordered_depth=80; a.depth=a.ordered_depth=80; b.speed=b.ordered_speed=12; b.course=b.ordered_course=0; a.course=a.ordered_course=0; a.speed=a.ordered_speed=4
    from sim.stations.sonar_room import SonarRoom
    d=None
    for _ in range(900):
        _run((g,o),1); d=g.station(SonarRoom).sensor.designation_of(o.boat.id)
        tr=g.knowledge.track(d) if d else None
        if tr is not None and tr.solution is not None and g.now>420: break
    if d is None: return j,"ingen kontakt",[],[]
    log(g,"A",out=out,pr=False)
    n0=len(out); g.command(order.format(d=d)); _run((g,o),45); first=len(Ro.shots)
    tr=g.knowledge.track(d)
    r=[(t,y,x[:170]) for t,y,x in out[n0:] if y.startswith(("torp.","nav.attack","nav.ref","nav.anf","off.","plot.maybe"))][:4]
    g.command(order.format(d=d)); _run((g,o),30)
    return j,f"{d} {tr.classification if tr else None} skott efter första ordern {first}, efter andra {len(Ro.shots)}",r,Ro.shots[:2]
if __name__=="__main__":
    js=[(k,s,q) for q in ("eld {d}","salva {d}","anfall {d}") for k in ("karibien",) for s in (51,52,53)]
    with ProcessPoolExecutor(3) as ex:
        for r in ex.map(one,js):
            print(r[0],r[1],r[3]); [print("     ",x) for x in r[2]]
