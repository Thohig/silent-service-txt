"""Efter två ja: vad blev det, och ligger fartyg kvar i havet från upplägget som ingen fick? kvar.py <frön>"""
from bas import *
import sys
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor
def one(j):
    key,phase,kind,seed,nm=j
    sea,games,th=_pair_sea(key,phase=phase,seed=seed,nm=nm); g,o=games[:2]; w=sea.world; a,b=th.assignment(g.boat),th.assignment(o.boat)
    if not th._coop_possible(w,kind,g.boat,a,o.boat,b): return j,"frågas inte",0
    p=samarbete.Pair(1,kind,[g.boat.id,o.boat.id],w.time); th.pairs.append(p); nc=len(w.contacts); ok=th._coop_begin(w,p,g.boat,o.boat)
    mine={v.id for x in (a,b) if x.task for v in (*x.task.targets,*x.task.vessels)}; left=[v.kind for v in w.contacts[nc:] if v.id not in mine]
    return j,(p.kind if ok else "INGET"),len(left)
if __name__=="__main__":
    lo,hi=map(int,sys.argv[1].split("-")); d=defaultdict(Counter)
    with ProcessPoolExecutor(3) as ex:
        for j,r,n in ex.map(one,[(k,ph,kd,s,nm) for k in ("karibien","norska") for ph in (PEACE,WAR) for kd in (CONVOY,DIVERT) for s in range(lo,hi+1) for nm in (8.0,14.0)],chunksize=4): d[j[:3]][f"{r}, {n} fartyg kvar"]+=1
    for k,v in d.items(): print(k,dict(v))
