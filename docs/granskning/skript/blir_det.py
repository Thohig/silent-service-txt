"""Stabens fråga ställs (`_coop_possible`), båda säger ja genast: blir det något (`_coop_begin`)? blir_det.py <frön> <processer>"""
from bas import *
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
def one(j):
    key,phase,kind,seed,nm=j
    try: sea,games,th=_pair_sea(key,phase=phase,seed=seed,nm=nm)
    except (AssertionError,StopIteration,ValueError,IndexError,TypeError) as e: return j,"ingen plats"
    g,o=games[:2]; w=sea.world; a,b=th.assignment(g.boat),th.assignment(o.boat)
    if not th._coop_possible(w,kind,g.boat,a,o.boat,b): return j,"frågas inte"
    p=samarbete.Pair(len(th.pairs)+1,kind,[g.boat.id,o.boat.id],w.time); th.pairs.append(p)
    return j,"blir av" if th._coop_begin(w,p,g.boat,o.boat) else "INGET MÅL"
if __name__=="__main__":
    lo,hi=map(int,sys.argv[1].split("-"))
    js=[(k,ph,kd,s,nm) for k in ("karibien","norska","clyde","nord3") for ph in (PEACE,WAR) for kd in (CONVOY,DIVERT,GUARD) for nm in (8.0,14.0) for s in range(lo,hi+1)]
    d=defaultdict(Counter)
    with ProcessPoolExecutor(int(sys.argv[2])) as ex:
        for j,r in ex.map(one,js,chunksize=8): d[j[:3]][r]+=1
    for k,v in d.items(): print(k,dict(v))
