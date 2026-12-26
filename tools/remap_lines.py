# Carry existing narration onto a NEW shot list for the same chapter (after re-cropping).
# usage: python3 tools/remap_lines.py NEWAUTODIR CH...  -> /tmp/newCH.json (+ prints shots needing a line)
# Each old line goes to the new shot of the same panel it overlaps most (else the previous new shot);
# lines landing on one shot are joined. New shots with no line are marked __NEEDS_LINE__.
import json,sys
def iv(c): return c or [0,1]
def ov(a,b): a,b=iv(a),iv(b); return max(0,min(a[1],b[1])-max(a[0],b[0]))
d=sys.argv[1]
for ch in [int(x) for x in sys.argv[2:]]:
    O=json.load(open(f'script/ch{ch}.orig.json')); N=json.load(open(f'{d}/ch{ch}.json'))
    N=sorted(N,key=lambda e:(e['p'],iv(e['c'])[0])); T=[[] for _ in N]
    for o in O:
        if not o['t']: continue
        cand=[(ov(o['c'],n['c']),j) for j,n in enumerate(N) if n['p']==o['p'] and ov(o['c'],n['c'])>0]
        if cand: j=max(cand)[1]
        else:
            prev=[j for j,n in enumerate(N) if (n['p'],iv(n['c'])[0])<=(o['p'],iv(o['c'])[0])]
            j=prev[-1] if prev else 0
        T[j].append(o['t'])
    out=[{'p':n['p'],'c':n['c'],'cx':n['cx'],'t':' '.join(T[j]) if T[j] else '__NEEDS_LINE__'} for j,n in enumerate(N)]
    json.dump(out,open(f'/tmp/new{ch}.json','w'),indent=1)
    print(ch,len(O),'->',len(out),'needs line:',[j+1 for j,e in enumerate(out) if e['t']=='__NEEDS_LINE__'])
