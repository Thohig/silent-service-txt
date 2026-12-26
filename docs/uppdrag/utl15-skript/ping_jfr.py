import json,sys
a,b=[json.load(open(x)) for x in sys.argv[1:3]]; b={r["name"]:r for r in b}; D=[]
for r in a:
    q=b.get(r["name"]); 
    if q is None: continue
    for (s,x),(s2,y) in zip(r["forst"],q["forst"]):
        if x is None and y is None: continue
        D.append((None if x is None or y is None else y-x,r["name"],s,x,y))
v=[d[0] for d in D if d[0] is not None]
print("par",len(v),"samma",sum(x==0 for x in v),"senare",sorted(x for x in v if x>0),"tidigare",sorted(x for x in v if x<0))
for d in D:
    if d[0] is None or abs(d[0])>15: print("  ",d)
