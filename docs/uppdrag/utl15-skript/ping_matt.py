"""Jämför: gammal regel (git HEAD-kopian i GAMMAL) mot arbetsträdet. matt.py [mönster] – kör med SONAR=gammal|ny"""
import sys, json, glob, os
from pathlib import Path
import uppspel as U
import sim.stations.sonar_room as SR
if 'LAGE' in os.environ: SR.PACE_MODE=int(os.environ['LAGE'])
if 'DB' in os.environ: SR.PACE_DB=float(os.environ['DB'])
from sim.events import HuntSigns
def ep(d, gap=300):
    """sanna kontakter: [start, slut]"""
    e=[]; s=None
    for t,ids in d["sann"]+[[d["end"],[]]]:
        if ids and s is None: s=t
        if not ids and s is not None:
            if e and s-e[-1][1]<gap: e[-1][1]=t
            else: e.append([s,t])
            s=None
    return e
def run(f):
    d=json.loads(Path(f).read_text()); hunts=[]
    pub=U.Game.__init__
    al,out=None,None
    import sim.events as EV
    org=EV.EventBus.publish
    def p(self,e):
        if isinstance(e,HuntSigns): hunts.append(e.t); return
        return org(self,e)
    EV.EventBus.publish=p
    try: al,out=U.upp(d)
    finally: EV.EventBus.publish=org
    E=ep(d); inne=lambda t: any(a-30<=t<=b+300 for a,b in E)
    # bevis: första gången samma sändare, med oss i kontakt, pingar två gånger inom 13 s (>=6) och nära; ny jakt efter 15 min utan
    bev=[]; last={}; sen=-10**9
    for r in d["rows"]:
        q=last.get(r["src"]); last[r["src"]]=r
        if q and r["near"] and r["har"] and 6<=r["t"]-q["t"]<=13:
            if r["t"]-sen>900: bev.append(r["t"])
            sen=r["t"]
    return dict(bevis=[(t-d["t0"],next((h-t for h in hunts if h>=t-60),None)) for t in bev],name=d["name"],n=len(d["rows"]),larm=[(t-d["t0"],inne(t)) for t,*_ in al],
      forst=[(a-d["t0"],next((h-a for h in hunts if a-30<=h<=b+60),None)) for a,b in E], falskjakt=sum(not inne(h) for h in hunts),
      langsam=sum(t=="sonar.ping.slow" for _,t,_ in out), ny=sum(t=="sonar.ping.first" for _,t,_ in out), far=sum(t=="sonar.ping.fast_far" for _,t,_ in out))
if __name__=="__main__":
    ut=sys.argv[1]; fs=sorted(glob.glob(str(U.H/"strom/*.json"))); R=[run(f) for f in fs]
    Path(ut).write_text(json.dumps(R)); L=[x for r in R for x in r["larm"]]; F=[x[1] for r in R for x in r["forst"]]
    print(len(R),"strömmar, larm sanna",sum(b for _,b in L),"falska",sum(not b for _,b in L),"strömmar med falskt",sum(any(not b for _,b in r["larm"]) for r in R),"falska jakttecken",sum(r["falskjakt"] for r in R),
      "episoder",len(F),"hörda",sum(x is not None for x in F),"långsam",sum(r["langsam"] for r in R),"ny",sum(r["ny"] for r in R),"far",sum(r["far"] for r in R)); B=[x[1] for r in R for x in r["bevis"]]; print("   efter beviset:",len(B),"aldrig",sum(x is None for x in B),"fördröjda",sorted(x for x in B if x and x>0))
