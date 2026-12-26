import json,sys,statistics as st
from collections import defaultdict
rows=[json.loads(l) for f in sys.argv[1:] for l in open(f)]
G=defaultdict(dict)
for r in rows: G[(r["kapt"],r["skede"],r["hav"],r["start"],r["seed"])][r["arm"]]=r
G={k:v for k,v in G.items() if len(v)==4}
def show(name,ks):
    print("==",name,len(ks),"spel")
    for a in("nu","10","15","20"):
        R=[G[k][a] for k in ks]; B=[G[k]["nu"] for k in ks]
        def d(f):
            x=[f(r)-f(b) for r,b in zip(R,B)]; return f"{st.mean(x):+.1f}±{st.stdev(x)/len(x)**.5:.1f}" if len(x)>1 else ""
        J=lambda r:100*r["hunted"]/r["h"]; T=lambda r:100*r["has"]/r["h"]; A=lambda r:60*r["above"]
        print(f'  {a:3} förl {sum(r["lost"] for r in R):2} jagad {st.mean(map(J,R)):5.1f}% ({d(J)}) sann {st.mean(map(T,R)):5.1f}% ({d(T)}) ovan {st.mean(map(A,R)):5.1f} min ({d(A)}) andra spel {sum("samma" not in r for r in R)} H0 {sorted(set(str(r["H0"]) for r in R))} moved {sum(r["sug"].get("sonar.suggest.layer_moved",0) for r in R)} down {sum(r["sug"].get("off.suggest.down",0) for r in R)}')
by=defaultdict(list)
for k in G: by[k[:4]].append(k)
for n,ks in sorted(by.items()): show(n,ks)
for kp in sorted({k[0] for k in G}): show(kp+" ALLA",[k for k in G if k[0]==kp])
S=defaultdict(list)
for k,v in G.items():
    for s in v["nu"]["segs"]:
        if s["fram"] and s["d"]>=s["son"]: S[(k[0],s["typ"],)].append(s)
print("följda råd till djup under det mätta skiktet, nu-regeln: antal, hamnade över, marginal vid rådet")
for n,x in sorted(S.items()): print("  ",n,len(x),sum(s["over"]>30 for s in x), "tid över/tid h %.1f/%.1f"%(sum(s["over"] for s in x)/3600,sum(s["s"] for s in x)/3600), "min marg",min(s["d"]-s["lag"] for s in x))
