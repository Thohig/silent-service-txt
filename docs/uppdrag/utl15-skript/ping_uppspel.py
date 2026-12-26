"""Spelar upp strömmarna genom SonarRoom._on_sound. Falskt larm = ingen jagare har båten i sanningen vid larmet eller inom 30 s efter."""
import sys, json, random, glob
from collections import Counter
W="REPO"
sys.path[:0]=[W]
from pathlib import Path
from sim.game import Game
from sim.scenario import build_scenario
from sim.stations.sonar_room import SonarRoom
from sim.sonar import TransientHeard
import os, sim.stations.sonar_room as SR
if "LAGE" in os.environ: SR.PACE_MODE=int(os.environ["LAGE"])
H=Path(__file__).parent
def upp(d, visa=False):
    g=Game(build_scenario("kuba",random.Random(1)),seed=1); s=g.station(SonarRoom); cur={}; out=[]
    s._pings.clear() if hasattr(s,"_pings") else None
    s._ping_near=lambda rl: (cur["near"],cur["sure"]); s._in_world=lambda: cur["world"]
    s._ping_level=lambda rl: cur.get('niva', cur['rl']+(7 if cur['near'] and cur['rl']<142 else 0))+rl-cur['rl']
    s._entry_check=lambda: False; s._entry_until=None; s._far_ping=lambda *a,**k: None
    s._suggest_layer=lambda *a,**k: True; s._call_evade=lambda *a,**k: None
    s.say=lambda typ,data=None,**k: out.append((g.world.time,typ,dict(data or {})))
    hist={}; al=[]
    for r in d["rows"]:
        cur=r; g.world.time=r["t"]; n=len(out); before={k:p["last"] for k,p in s._pings.items()}
        s._on_sound(TransientHeard("ping",r["b"],r["se"],r["des"],rl=r["rl"]))
        # nyckeln som fick pingen: den vars tid eller objekt ändrats (sist kvar vid dubbelping)
        key=getattr(s,"_last_key",None) or next((k for k,p in s._pings.items() if p["last"]==r["t"] and before.get(k)!=r["t"]),None)
        if key: hist.setdefault(key,[]).append(r)
        for t,typ,dd in out[n:]:
            if typ=="sonar.ping.fast": al.append((t,key,list(hist.get(key,[]))[-6:],r))
    return al,out
def har(d,t):
    """jagarna som har båten vid t"""
    cur=[]
    for a,ids in d["sann"]:
        if a>t: break
        cur=ids
    return cur
def domt(d,t,fram=30): return bool(har(d,t)) or any(t<a<=t+fram and ids for a,ids in d["sann"])
if __name__=="__main__":
    fs=sys.argv[1:] or sorted(glob.glob(str(H/"strom/*.json"))); c=Counter()
    for f in fs:
        d=json.loads(Path(f).read_text()); al,out=upp(d)
        print("==",d["name"],"pingar",len(d["rows"]),"inspelade larm",[(t-d["t0"],) for t,ty,*_ in d["al"] if ty=="sonar.ping.fast"])
        for t,k,h,r in al:
            ok=domt(d,t); mix=len({x["src"] for x in h[-2:]})>1
            c[(ok,mix)]+=1
            print("  ",t-d["t0"],k,"SANT" if ok else "FALSKT","BLANDAT" if mix else "en källa",[(x["t"]-t,x["src"],x["des"],round(x["b"]),round(x["rl"],1),x["st"],x["r"],x["har"]) for x in h[-4:]])
    print(c)
