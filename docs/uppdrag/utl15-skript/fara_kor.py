import sys, os, json, time
D="ARBETE/fara_ur"
R=os.environ.get("SPEL", D+"/spel")
sys.path[:0]=[R, R+"/kalibrering"]
import pathlib
import orakel, skytt
TAG=sys.argv[-1]
skytt.OUT=pathlib.Path(D+"/ut/logs-"+TAG)
from orakel import HavsOrakel
from sim.geo import distance
from sim.events import ReportDelivered, OrderIssued
N=[0]
i0,t0,f0=HavsOrakel.__init__,HavsOrakel.tick,HavsOrakel.flag
from sim.stations.sonar_room import SonarRoom
def w(s,x): print(x,file=s.L)
def init(s,*a,**k):
    N[0]+=1
    i0(s,*a,**k)
    s.L=open(f"{D}/ut/{TAG}-{N[0]}-{s.g.boat.id}.txt","w")
    s.g.bus.subscribe(ReportDelivered, lambda e: w(s,f"{s.g.now} {s.g.clock_str()} {'RÅD ' if e.report.kind=='suggest' else ''}{e.report.type}: {e.report.text}"))
    s.g.bus.subscribe(OrderIssued, lambda e: w(s,f"{s.g.now} {s.g.clock_str()} ORDER {e.by}: {e.text}"))
def tick(s):
    t0(s)
    g=s.g;o=g.boat.state;k=g.knowledge
    if g.now%10==0:
        sn=g.station(SonarRoom); out=[]
        for v in g.world.contacts:
            r=distance(o.x,o.y,v.state.x,v.state.y)
            if v.side=="enemy" and not v.sunk and r<6 or type(v).__name__.lower().startswith("helo"):
                d=sn.sensor.designation_of(v.id); tr=k.track(d) if d else None
                q=tr.solution.quality.name if tr and tr.solution else None
                est=None
                if tr and tr.solution:
                    S=tr.solution;h=(g.now-S.t)/3600;est=round(distance(*g.own_position_estimate(),S.x+S.state[2]*h,S.y+S.state[3]*h),1)
                out.append(f"{v.id}/{v.kind}/{d} r{r:.2f} f{v.state.speed:.0f} {getattr(getattr(v,'mode',None),'name',getattr(v,'mode',''))} {q} est{est} held{tr.held if tr else None}")
        w(s,f"   {g.now} # djup {o.depth:.0f}/{o.ordered_depth:.0f} fart {o.speed:.1f}/{o.ordered_speed:.0f} kurs {o.course:.0f} {g.boat.sys.propulsion} max{g.boat.max_speed():.0f} hunted{int(k.hunted(g.now))} torp{int(k.torpedo_alarm(g.now))} yes{int(s.says_yes)} fara{s.danger} call{sn.evade_call} sugg{g.active_suggestion()} | "+"; ".join(out))
def flag(s,kind,text,**k):
    w(s,f"{s.g.now} *** LARM {kind}: {text}"); s.L.flush()
    return f0(s,kind,text,**k)
HavsOrakel.__init__,HavsOrakel.tick,HavsOrakel.flag=init,tick,flag
if __name__=="__main__":
    j=sys.argv[1:-1]; t=time.time()
    if j[0]=="par": rows=[skytt.run_pair((j[1],j[2],"ja",int(j[3]),4.0))]
    else:
        import overgangar
        rows=overgangar.run((j[1],j[2],j[3],int(j[4]),tuple(j[5].split(",")),tuple(j[6].split(",")),True))
    for r in rows: print(r["key"],r["seed"],r["out"],[ (a["typ"],a["klocka"],a["text"]) for a in r["larm"]])
    print(round(time.time()-t),"s")
