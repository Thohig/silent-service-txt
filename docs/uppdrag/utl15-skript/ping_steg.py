import json,glob
A=[];Fs=[]
for f in glob.glob("strom/*.json"):
    d=json.load(open(f)); last={}
    for r in d["rows"]:
        q=last.get(r["src"]); last[r["src"]]=r
        if q and r["near"] and q["near"] and r["har"]:
            g=r["t"]-q["t"]; 
            if g<=13: A.append((abs(r["rl"]-q["rl"]),r["r"],g))
        if q: Fs.append(r["t"]-q["t"])
from collections import Counter
print("gap",sorted(Counter(Fs).items())[:32])
for lo,hi in ((0,.3),(.3,.6),(.6,1),(1,2),(2,4),(4,9)):
    v=sorted(a for a,r,g in A if lo<=r<hi)
    if v: print(lo,hi,len(v),[round(v[int(len(v)*p)],2) for p in (.5,.8,.9,.95,.98)],round(v[-1],1))
