from bas import *
import random, traceback, json, re, math, sys, time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from test_uppdrag import _sea
from kaos import ORDERS
from sim.botkapten import Botkapten
from sim.game import Game
from sim.sea import Sea
from sim.stations.sonar_room import SonarRoom
from sim.stations.torpedo_room import TorpedoRoom
IDR=re.compile(r"\b(OWN\d*|DD\d+|T\d+|SSN-\d+|B36-\d+|PD\d+|SS\d+|M\d+|CV\d+)\b")
SIG=list(signaler.SIGNALS)+["av","på","tyst","","hej","jagad jagad","JAGAD","  tack ","?","%s","klart!","{x}","ö"*50]
def words(rng,g,games):
    names=[boat_name(x.boat.id) for x in games]+["B-999","B-0","b 59","K-19","S-0","S-999","b59","B-"]
    ds=list(g.knowledge.tracks)[-8:]+["S-1"]
    v=rng.choice(["signal","signalera","signaler","signal till","SIGNAL"])
    return rng.choice([lambda:f"{v} {rng.choice(names)} {rng.choice(SIG)}", lambda:f"{v} {rng.choice(ds)} {rng.choice(SIG)}", lambda:f"{v} {rng.choice(ds)}",
        lambda:"staben ja", lambda:"staben nej", lambda:"staben ja", lambda:"ja", lambda:"ja", lambda:"nej", lambda:f"eld {rng.choice(ds)}", lambda:f"salva {rng.choice(ds)}",
        lambda:f"anfall {rng.choice(ds)}", lambda:"ladda tub 1 övning", lambda:f"eld tub {rng.randint(0,9)} kurs {rng.randint(0,359):03d}", lambda:"ytläge", lambda:"periskopdjup",
        lambda:"sänd rapport", lambda:"gå hytten", lambda:"starpom har befälet", lambda:"jag har befälet", lambda:"begär uppdrag", lambda:rng.choice(ORDERS)])()
def job(a):
    key,phase,seed,hours=a
    rng=random.Random(f"{key}{phase}{seed}"); iss=[]; cnt=Counter(); trace=[]
    try:
        sea,games,th=_sea(key,seed=seed,boats=4,phase=phase,awake=4); w=sea.world
        bot=None
        if seed%2:
            medbatar.mark(w,games[3].boat.id); bot=Botkapten.ny(seed,games[3].boat.id); bot.ta_befal(games[3])
        def sub():
            for n,g in enumerate(sea.games):
                def f(e,g=g,n=n):
                    r=e.report; cnt[r.type]+=1
                    if m:=IDR.search(r.text+" "+str(r.data)): cnt["ID"]+=1; len(iss)<6 and iss.append(("id",n,g.now,r.type,m[0],r.text[:200]))
                    if "None" in r.text or "{" in r.text or re.search(r"\d\.\d",r.text): iss.append(("text",r.type,r.text[:200]))
                g.bus.subscribe(ReportDelivered,f)
        sub(); next_o=[0]*4; done=Counter()
        for s in range(int(hours*3600)):
            gs=sea.games
            for n,g in enumerate(gs):
                if g.over or n in sea.resting: continue
                g.tick()
                if n==3 and bot and not g.over: medbatar.step(bot,g)
            for n,g in enumerate(gs):
                if g.over or n in sea.resting or (n==3 and bot) or w.time<next_o[n]: continue
                next_o[n]=w.time+rng.randint(3,90); o=words(rng,g,gs); trace.append((w.time,n,o)); g.command(o)
            r=rng.random()
            if r<1/400:   # tvinga fram en fråga
                live=[n for n in range(4) if n not in sea.resting and not gs[n].over]
                if len(live)>1:
                    i,j=rng.sample(live,2); A,B=th.assignment(gs[i].boat),th.assignment(gs[j].boat); trace.append((w.time,i,f"FRÅGA {j}"))
                    if not(medbatar.is_staff(w,gs[i].boat.id)) and th._pair_of(gs[i].boat.id) is None and th._pair_of(gs[j].boat.id) is None:
                        for X in (A,B):
                            if X.task is not None: th._resolve_for(w,X,"inställd")
                            X.queue=[q for q in X.queue if not hasattr(q,"targets")]
                        A.n=max(A.n,1);B.n=max(B.n,1)
                        ba,bb=gs[i].boat,gs[j].boat
                        A.known=(ba.state.x,ba.state.y,.3,w.time);B.known=(bb.state.x,bb.state.y,.3,w.time)
                        k=[k for k in (CONVOY,DIVERT,GUARD) if th._coop_possible(w,k,ba,A,bb,B)]
                        if k:
                            p=Pair(len(th.pairs)+1,rng.choice(k),[ba.id,bb.id],w.time); th.pairs.append(p); done["fråga "+p.kind]+=1
                            for x in (gs[i],gs[j]):
                                if medbatar.is_staff(w,x.boat.id): p.said[x.boat.id]=True
                                else: th.assignment(x.boat).queue.append(CoopAsk(p.n)); hear(sea,th,x)
                                if rng.random()<.7 and not medbatar.is_staff(w,x.boat.id): x.command("staben ja")
            elif r<2/400: # ytläge tillsammans
                live=[n for n in range(4) if n not in sea.resting and not gs[n].over]
                if len(live)>1:
                    i,j=rng.sample(live,2); ba,bb=gs[i].boat,gs[j].boat; trace.append((w.time,i,f"MÖTE {j}"))
                    bb.state.x=ba.state.x+rng.uniform(.3,2); bb.state.y=ba.state.y+rng.uniform(.3,2); done["möte"]+=1
                    for x in (ba,bb): x.state.depth=x.state.ordered_depth=0.0; x.sys.bridge="manned"; x.state.speed=x.state.ordered_speed=3.0
            elif r<2.5/400:
                n=rng.randrange(4)
                if n in sea.resting:
                    if not gs[n].over: trace.append((w.time,n,"VAKNA")); sea.wake(n); done["vakna"]+=1
                elif len(sea.resting)<2 and not(n==3 and bot): trace.append((w.time,n,"VILA")); sea.rest(n); done["vila"]+=1
            elif r<2.6/400:
                n=rng.randrange(4)
                if not gs[n].over and n not in sea.resting: trace.append((w.time,n,"SÄNKS")); gs[n].boat.sys.hull=0.0; done["sänkt"]+=1
            elif r<2.9/400:
                t=[t for t in th.tasks if t.targets and t.result is None]
                if t: 
                    trace.append((w.time,-1,"MÅLET SÄNKS"))
                    for v in rng.choice(t).targets: v.sunk=True
                    done["mål sänkt"]+=1
            elif r<3.2/400:
                g0=next((g for g in gs if not g.over),None)
                st=json.loads(json.dumps(g0.to_state())); trace.append((w.time,-1,"SPARA/LÄS")); done["sparat"]+=1
                g1=Game.from_state(st); sea=g1.sea; w=sea.world; th=next(sp for sp in w.spawners if hasattr(sp,"pairs"))
                sub()
                if bot: bot=Botkapten.ny(seed,sea.games[3].boat.id); not sea.games[3].over and bot.ta_befal(sea.games[3])
            elif r<3.22/400 and phase!=WAR:
                phase=WAR if phase==CRISIS or rng.random()<.5 else CRISIS; trace.append((w.time,-1,"SKEDE "+phase))
                w.epoch.phase=phase; th.new_phase(w,phase,"SKEDET ÄR "+phase.upper()); done["skede"]+=1
            if s%120==0:
                for n,g in enumerate(sea.games):
                    if not g.over and n not in sea.resting:
                        for f in ("chart","sonar","systems","profile","overview","status","rooms"):
                            v=getattr(g,f)()
                            if s%1200==0 and (m:=IDR.search(repr(v))): cnt["VYID "+f+" "+m[0]]+=1
            if all(g.over for g in sea.games): break
        return a,None,iss,cnt,done,w.time,None
    except Exception:
        return a,traceback.format_exc()[-1800:],iss,cnt,done,0,trace[-12:]
if __name__=="__main__":
    lo,hi=map(int,sys.argv[1].split("-")); hrs=float(sys.argv[2])
    jobs=[(k,p,s,hrs) for s in range(lo,hi+1) for k in ("karibien","norska","clyde","nord3") for p in (PEACE,CRISIS,WAR)]
    tot,dn,txt=Counter(),Counter(),0
    with ProcessPoolExecutor(int(sys.argv[3]) if len(sys.argv)>3 else 4) as ex:
        for a,err,iss,cnt,done,t,tr in ex.map(job,jobs):
            tot+=cnt;dn+=done; print(a[:3],"FEL" if err else "ok",t,len(iss),flush=True)
            if err: print(err,tr,flush=True)
            for i in iss[:4]: print("   ",i,flush=True)
    print(dn); print({k:v for k,v in tot.items() if any(x in k for x in("coop","lamp","signal","maybe","drill","ID","decoy"))})
