import json,sys
from collections import Counter
rows=[r for r in json.load(open(sys.argv[1])) if not r['none']]
c=Counter(); 
print("första jaktrådet: tid, order, målen, eskorten, djup")
for r in rows:
    f=next((o for o in r['orders'] if 'shake' in o[1] or 'close_in' in o[1]),None)
    print(r['hav'][:3],r['seed'],'skott' if r['shot_t'] else '-',r['sunk'],r['near'],f)
    seen=False
    for o in r['orders']:
        if o[3] or 'shake' in o[1]: seen=True
        import re
        m=re.search(r'djup (\d+)',o[2])
        if m and int(m[1])>100 and not o[3]: c[o[1]]+=1; print('    djupt utan jakt',o)
print(c)
