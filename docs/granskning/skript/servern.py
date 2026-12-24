from bas import *
import asyncio, json, re, random, signal, tempfile, time, threading, collections
from pathlib import Path
import sparprov as SP
from server.omrade import Area, area_path
from server.varldslaget import WorldState
from server.overfarter import Crossings
from server.spelare import new_key
from websockets.asyncio.client import connect
KEY=sys.argv[1] if len(sys.argv)>1 else "norska"; REAL=float(sys.argv[2]) if len(sys.argv)>2 else 70
IDR=re.compile(r"\b(OWN\d+|DD\d+|SSN-\d+|B36-\d+|PD\d+)\b")
root=Path(tempfile.mkdtemp(prefix=f"granska-{KEY}-",dir="/tmp"))
ws0=WorldState(root,SP.old_areas(),crossings=Crossings(root))
area=Area(KEY,area_path(root,KEY),seed=int(sys.argv[3]) if len(sys.argv)>3 else 5,now=0.0,world=ws0.message())
keys=[new_key() for _ in range(4)]
for c,k in enumerate(keys): area.enter(c,k)
caps=SP.Captains(area); caps.play(120)
gs=[area.room.games[area.conns[c].n] for c in range(4)]; w=gs[0].world
th=next(sp for sp in w.spawners if hasattr(sp,"pairs"))
def quest(i,j):
    A,B=(th.assignment(gs[n].boat) for n in (i,j)); a,b=gs[i].boat,gs[j].boat
    b.state.x,b.state.y=next((x,y) for r in range(300) for x,y in [(a.state.x+random.uniform(-14,14),a.state.y+random.uniform(-14,14))] if th._inside(x,y,-3) and th._deep(w,x,y,120.) and abs(x-a.state.x)+abs(y-a.state.y)>7)
    for X,z in ((A,a),(B,b)):
        X.task=None;X.told_t=None;X.queue=[];X.entry=False;X.n=max(1,X.n);X.known=(z.state.x,z.state.y,.3,w.time)
    if not th._coop_possible(w,GUARD,a,A,b,B): return False
    p=Pair(len(th.pairs)+1,GUARD,[a.id,b.id],w.time); th.pairs.append(p)
    for n in (i,j): th.assignment(gs[n].boat).queue.append(CoopAsk(p.n)); hear(None or type("S",(),{"world":w}),th,gs[n])
    return True
print("frågor:",any(quest(0,1) for _ in range(20)), any(quest(2,3) for _ in range(20)))
caps2=caps; names=[boat_name(g.boat.id) for g in gs]; print(names)
for _ in range(20): area.frame(caps.now); caps.now+=.1
for c in range(4): area.leave(c,grace=False)
area.save()
try: ws0.save()
except Exception as e: print("ws0.save",e)
leaks=collections.Counter(); reps=collections.Counter(); errs=[]; texts=[]
async def cap(n,port,stop,script):
    rng=random.Random(n)
    while time.monotonic()<stop:
        try:
            async with connect(f"ws://127.0.0.1:{port}/k114",max_size=None,additional_headers={"X-Forwarded-For":f"10.9.0.{n+1}"}) as ws:
                await ws.send(json.dumps({"op":"enter","area":KEY,"player":keys[n]}))
                async def send():
                    await asyncio.sleep(1)
                    await ws.send(json.dumps({"op":"command","a":["tid 10"]}))
                    for d,o in script:
                        await asyncio.sleep(d)
                        if o=="LOSS": await ws.close(); return
                        await ws.send(json.dumps({"op":"command","a":[o]}))
                    while True:
                        await asyncio.sleep(rng.uniform(.3,1.2)); v=rng.choice(["signal","signalera","signal till"])
                        t=rng.choice(names+["B-999","S-1","S-2","S-3"]); s=rng.choice(list(signaler.SIGNALS)+["av","på","hej",""])
                        await ws.send(json.dumps({"op":"command","a":[rng.choice([f"{v} {t} {s}","periskopdjup","ytläge","ja","tid 10","sänd rapport","staben ja om uppdraget"])]}))
                t=asyncio.create_task(send())
                async for m in ws:
                    if m if isinstance(m,str) else True:
                        s=m if isinstance(m,str) else m.decode("utf8","replace")
                        for x in IDR.findall(s): leaks[x]+=1; len(errs)<3 and errs.append(("ID",n,s[max(0,s.find(x)-200):s.find(x)+100]))
                        for x in re.findall(r'"type": ?"((?:radio\.coop|radio\.signal|radio\.sent|radio\.refused|bridge\.lamp|radio\.suggest\.coop)[^"]*)"',s): reps[x]+=1
                        for x in re.findall(r"FRÅN HUVUDSTABEN[^\"]*",s): texts.append((n,x[:220]))
                        if time.monotonic()>stop: break
                        if '"error"' in s[:60]: errs.append((n,s[:200]))
                t.cancel()
        except Exception as e:
            if time.monotonic()<stop: errs.append((n,type(e).__name__,str(e)[:100])); await asyncio.sleep(1.0)
        script=[]
async def main(port,secs):
    stop=time.monotonic()+secs
    sc=[[(1,"staben ja om uppdraget")],[(2,"staben ja"),(8,"LOSS")],[(1,"staben ja"),(6,"gå hytten")],[(3,"staben nej")]]
    try: await asyncio.wait_for(asyncio.gather(*(cap(n,port,stop,sc[n]) for n in range(4))),secs+6)
    except asyncio.TimeoutError: pass
for round_,how in enumerate((signal.SIGTERM,signal.SIGKILL,signal.SIGTERM)):
    L=SP.Lobby(root); 
    if not L.wait_up(): print("startade inte",L.lines[-10:]); break
    t=time.monotonic(); asyncio.run(main(L.port,REAL/3))
    print("omgång",round_,"hälsa",json.dumps(L.get("halsa"),ensure_ascii=False)[:300], "slut", how.name, "poll", L.proc.poll())
    os.killpg(L.proc.pid,how); L.proc.wait(20); time.sleep(1)
    for l in L.lines: 
        if SP.ERROR_LINE.search(l) or "stäng" in l or "började" in l: print("  LOGG",l[:300])
print("id:",dict(leaks)); print(dict(reps)); print("fel:",errs[:12]); 
for n,x in list(dict.fromkeys(texts)): 
    if "GEMENSAM" in x or "TILLSAMMANS" in x or "SPÄRR" in x or "SIGNAL" in x: print("  ",n,x)
