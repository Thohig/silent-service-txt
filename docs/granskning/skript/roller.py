"""Rollerna i de gemensamma uppdragen med alla skott, id:n och undantag antecknade: roller.py <uppdrag> <hav> <skede> <med> <bot> <frö>-<frö>"""
from bas import *
import sys, re, traceback
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import kalibrering.samarbete as K
from sim import weapons
from sim.geo import bearing_to, distance
import sim.stations.torpedo_room.firing as F, sim.stations.torpedo_room.station as T
from sim.game import Game
IDR=re.compile(r"\b(OWN\d*|DD\d+|T\d+|SSN-\d+|B36-\d+|PD\d+|SS\d+|M\d+|CV\d+)\b")
shots=[]; ids=[]; cnt=Counter(); tel=[]
_l=weapons.launch_torpedo
def launch(world, spec, course, *a, **k):
    t=_l(world,spec,course,*a,**k)
    me=world.boat_by_id(t.owner_id); s=[]
    for v in [b for b in world.boats if b.id!=t.owner_id]+[v for v in world.contacts if not v.sunk]:
        r=distance(me.state.x,me.state.y,v.state.x,v.state.y); off=abs((bearing_to(me.state.x,me.state.y,v.state.x,v.state.y)-course+180)%360-180)
        if r<8 and (off<25 or v in world.boats): s.append((v.id,round(r,1),round(off)))
    th=world.theatre if hasattr(world,"theatre") else None
    shots.append((world.time,t.owner_id,getattr(spec,"name","?"),bool(getattr(t,"practice",False) or getattr(spec,"practice",False)),sorted(s,key=lambda q:q[1])[:5])); return t
for m in (weapons,F,T):
    if hasattr(m,"launch_torpedo"): m.launch_torpedo=launch
_i=Game.__init__
def init(self,*a,**k):
    _i(self,*a,**k)
    def f(e):
        r=e.report; cnt[r.type]+=1
        if m:=IDR.search(r.text+" "+str(r.data)): ids.append((r.type,m[0]))
        tx=r.data.get("text","") if isinstance(r.data,dict) else ""
        if r.type=="radio.message" and ("GEMENSAM" in tx or "TILLSAMMANS" in tx or "AVLED" in tx or "SPANAR" in tx or "KONVOJEN" in tx): tel.append((self.now,self.boat.id,tx[:260]))
    self.bus.subscribe(ReportDelivered,f)
Game.__init__=init
def one(j):
    shots.clear(); ids.clear(); cnt.clear(); tel.clear()
    try: return K.run(j), list(shots), list(ids), {k:v for k,v in cnt.items() if "own_" in k or "neutral" in k or "coop" in k or "friend" in k}, list(tel)
    except Exception: return traceback.format_exc()[-900:],list(shots),list(ids),{},list(tel)
if __name__=="__main__":
    kind,area,phase,mate,bot,fr=sys.argv[1:7]; lo,hi=map(int,fr.split("-"))
    with ProcessPoolExecutor(2) as ex:
        for r in ex.map(one,[(kind,phase,area,mate,bot,s,False) for s in range(lo,hi+1)]):
            print(kind,area,phase,mate,bot,r[0],"ID",r[2][:4],r[3])
            for s in r[1]: print("    skott",s)
            for s in r[4]: print("    ",s)
