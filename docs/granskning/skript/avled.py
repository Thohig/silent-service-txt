"""Varför blir avledningen inte av i Norska havet, och vad ligger kvar efteråt?"""
from bas import *
from collections import Counter
from sim.geo import distance
c=Counter()
for ph in (PEACE,WAR):
  for s in range(31,37):
    sea,games,th=_pair_sea("norska",phase=ph,seed=s,nm=14.0); g,o=games[:2]; w=sea.world; a,b=th.assignment(g.boat),th.assignment(o.boat)
    if not th._coop_possible(w,DIVERT,g.boat,a,o.boat,b): print(ph,s,"frågas inte"); continue
    k=("spaning","foto"); t0=th._coop_target(w,k,g.boat,a,o.boat,b)
    nt,nc,su=len(th.tasks),len(w.contacts),dict(th.setup_t)
    p=samarbete.Pair(1,DIVERT,[g.boat.id,o.boat.id],w.time); th.pairs.append(p)
    ok=th._coop_begin(w,p,g.boat,o.boat)
    new=th.tasks[nt:]; t=t0 or (new[0] if new else None); pl=th._plan(t) if t else None
    print(ph,s,"blir av" if ok else "INGET MÅL","| ur kalendern" if t0 else "| upplägg",getattr(t,"kind",None),getattr(t,"setup",None),
      "| målet från avledaren",round(distance(pl[0],pl[1],o.boat.state.x,o.boat.state.y),1) if pl else None,"från huvudbåten",round(distance(pl[0],pl[1],g.boat.state.x,g.boat.state.y),1) if pl else None,
      "| nya uppgifter",len(new),"nya fartyg",len(w.contacts)-nc,"setup_t",{x:v for x,v in th.setup_t.items() if su.get(x)!=v})
