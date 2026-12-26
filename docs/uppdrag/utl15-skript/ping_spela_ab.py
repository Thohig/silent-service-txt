"""Spelar in alla pingar sonaren hör, med sanningens källa, tills spelet eller tiden är slut. spela_in.py UTNAMN min bot (snap FIL | sc NYCKEL FRÖ | hav KEY FRÖ)"""
import sys, json, math, random, time
import os; W=os.environ["TRAD"]
sys.path[:0]=[W, W+"/kalibrering"]
sys.path.append("ARBETE/ut6kopia/kalibrering")
from pathlib import Path
from sim.game import Game
from sim.enemy import DestroyerAI
from sim.events import ReportDelivered
from sim.scenario import build_scenario
from sim.stations.sonar_room import SonarRoom
from sim.sonar import TransientHeard
import sim.enemy as E
import varld
def spela(name, minutes, bot, g):
    if bot.startswith("klok"):
        import ut6_kapten as K; cap=K.Klok(bot)
    else: cap=varld.Captain(bot)
    cap.begin(g); w=g.world; son=g.station(SonarRoom); rows=[]; al=[]; sann=[]
    fired=[]
    op=w.emit
    def emit(tr):
        if tr.kind=="ping": fired.append((w.time,tr.source_id,tr.x,tr.y,tr.level,tr.depth))
        return op(tr)
    w.emit=emit
    real=son._on_sound
    def on(ev):
        if ev.kind=="ping":
            s=g.boat.state; c=[f for f in fired if f[0]>=w.time-2]
            def bad(f):
                b=math.degrees(math.atan2(f[2]-s.x,f[3]-s.y))%360; d=abs((b-ev.bearing+180)%360-180)
                rl=f[4]-w.tl_to_own(f[2],f[3],f[5],boat=g.boat); return d/2+abs(rl-ev.rl)*5
            src=min(c,key=bad) if c else None
            ai=next((a for a in w.ais if src and a.vessel.id==src[1]),None)
            n,u=son._ping_near(ev.rl)
            rows.append(dict(t=w.time,b=ev.bearing,se=ev.se,rl=ev.rl,des=ev.designation,src=src and src[1],near=n,sure=u,world=son._in_world(),niva=son._ping_level(ev.rl),
              st=ai and ai.state, har=bool(ai and w._hunting_us(ai,boat=g.boat)), r=src and round(math.dist((s.x,s.y),src[2:4]),2)))
        real(ev)
    son._on_sound=on
    def rep(e):
        r=e.report
        if r.type.startswith("sonar.ping"): al.append((g.now,r.type,r.data.get("bearing"),r.data.get("designation")))
        cap.feed(g,e)
    g.bus.subscribe(ReportDelivered,rep); prev=set()
    t0=g.now; J=0
    for _ in range(minutes*60):
        if g.over: break
        g.tick(); cap.step(g)
        J+=bool(g.knowledge.hunted(g.now))
        now={a.vessel.id for a in w.ais if isinstance(a,DestroyerAI) and w._hunting_us(a,boat=g.boat)}
        if now!=prev: sann.append((g.now,sorted(now))); prev=now
        fired[:]=[f for f in fired if f[0]>=w.time-2]
    Path(__file__).parent.joinpath(os.environ["UT"],name+".json").write_text(json.dumps(dict(name=name,bot=bot,t0=t0,end=g.now,rows=rows,al=al,sann=sann,out=((w.outcome or {}).get("outcome") or (w.boat_outcome(g.boat.id) or {}).get("outcome")),jagad=J,skrov=g.boat.sys.hull,sunk=bool(g.boat.sunk),mission={k:v for k,v in w.mission.items() if isinstance(v,(int,float))})))
if __name__=="__main__":
    for job in sys.argv[1:]:
        a=time.time(); bot,m,kind,*r=job.split(":")
        n=f"{bot}-{'-'.join(x.split('/')[-1].replace('.json','') for x in r)}"
        if (Path(__file__).parent/__import__("os").environ["UT"]/(n+".json")).exists(): continue
        while __import__("os").getloadavg()[0]>7: time.sleep(10)
        if kind=="snap": g=Game.from_state(json.loads(Path(r[0]).read_text()))
        elif kind=="sc": g=Game(build_scenario(r[0],random.Random(int(r[1]))),seed=int(r[1]))
        else: g=varld.epoch_game(varld.WORLD_SCENARIOS[r[0]],int(r[1]),phase=varld.WAR)
        spela(n,int(m),bot,g); print(n,round(time.time()-a),"s",flush=True)
