
import json,statistics as S,collections
res=json.load(open("../strid/a2.json"))+json.load(open("../strid/b2.json"))
h=sum(r[2] for r in res); print("timmar",round(h))
A=[(r,x) for r in res for x in r[4] if x["e"]=="anfall"]; print("anfall",collections.Counter(x["why"] for _,x in A))
for e in ("larm","A6","B10","C10alla"):
    L=[(r,x) for r in res for x in r[4] if x["e"]==e]
    f=[any(y["e"]=="anfall" and -60<=y["t"]-x["t"]<=2700 for y in r[4]) for r,x in L]
    d=[x["n"]["d"] for _,x in L if x["n"]]
    print("==",e,"n",len(L),"per h",round(len(L)/h,2),"följt av anfall inom 45 min",sum(f),"avst median",S.median(d),"max",max(d))
    for why in ("sjunkbomb","torped"):
        w=[]
        for r,x in A:
            if x["why"]!=why: continue
            p=[x["t"]-y["t"] for y in r[4] if y["e"]==e and y["t"]<=x["t"]+60 and x["t"]-y["t"]<5400]; w.append(max(p) if p else None)
        q=sorted(a for a in w if a is not None)
        if w: print("   ",why,"n",len(w),"utan",w.count(None),"förvarning s median",q and S.median(q),"under 2 min",sum(a<120 for a in q),"under 5 min",sum(a<300 for a in q))
    print("    skäl",collections.Counter(x["why"] for _,x in L).most_common(7))
    print("    per scenario",dict(collections.Counter(r[0] for r,_ in L)))
