import json,sys
sys.path[:0]=["tests","."]
import tests.test_pingtakt as T, sim.stations.sonar_room as SR
S="ARBETE/an2/strom/klok3-snap-norska-"
new=SR.SonarRoom._pace_up
old=lambda self,p,rl: self.now-p["last"]<=13
def go(v,rule):
    SR.SonarRoom._pace_up=rule; g,s,h,_=T._game(layer=True); T._hear(g,s,[(t,b,rl,n) for t,b,rl,_,n in v]); return sorted(set(h))[:4]
for n,Tt in (("5-13",2389),("5-13",22),("11-10",1294),("14-10",1140)):
    d=json.load(open(S+n+".json")); t0=d["t0"]; b0=next(r["b"] for r in d["rows"] if r["t"]-t0==Tt and r["near"])
    for W in (60,130,200,300,400,600):
      for lim in (100,112,130):
        v=[(r["t"]-t0-Tt+W,round(r["b"],1),round(r["rl"],1),r["src"],r["des"]) for r in d["rows"] if -W<=r["t"]-t0-Tt<=60 and abs((r["b"]-b0+180)%360-180)<25 and r["rl"]>lim]
        print(n,Tt,"W",W,lim,len(v),"gammal",go(v,old),"ny",go(v,new))
