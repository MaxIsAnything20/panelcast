# usage: python3 tools/eval_crop.py AUTO_DIR CH...  -> per-panel vertical coverage IoU of AUTO_DIR/chN.json vs approved script/chN.json
import json,sys
from collections import defaultdict
def ivs(L):
    d=defaultdict(list)
    for s in L: d[s['p']].append(tuple(s.get('c') or [0,1]))
    return d
def cover(iv):
    out=[]
    for a,b in sorted(iv):
        if out and a<=out[-1][1]: out[-1]=(out[-1][0],max(out[-1][1],b))
        else: out.append((a,b))
    return out
def inter(A,B): return sum(max(0,min(b,d)-max(a,c)) for a,b in A for c,d in B)
def tot(A): return sum(b-a for a,b in A)
d=sys.argv[1]; allsc=[]
for ch in sys.argv[2:]:
    F=ivs(json.load(open(f'script/ch{ch}.json'))); A=ivs(json.load(open(f'{d}/ch{ch}.json'))); sc=[]
    for p in set(F)|set(A):
        a=cover(A.get(p,[])); b=cover(F.get(p,[])); u=tot(a)+tot(b)-inter(a,b); sc.append(inter(a,b)/u if u else 1)
    allsc+=sc; print(f'ch{ch} {sum(sc)/len(sc):.3f}',end='  ')
print(f'| all {sum(allsc)/len(allsc):.3f}')
