# accuracy of an auto shot list vs approved script: shot acceptance (edges within tol) + mean IoU
import json,sys
def iv(c): return c or [0,1]
def iou(a,b):
    a,b=iv(a),iv(b); i=max(0,min(a[1],b[1])-max(a[0],b[0])); u=max(a[1],b[1])-min(a[0],b[0]); return i/u if u else 0
def score(A,U,tol=0.03):
    ok=0; ious=[]
    for u in U:
        c=[a for a in A if a['p']==u['p']]
        best=max(c,key=lambda a:iou(a['c'],u['c'])) if c else None
        ious.append(iou(best['c'],u['c']) if best else 0)
        if best and abs(iv(best['c'])[0]-iv(u['c'])[0])<=tol and abs(iv(best['c'])[1]-iv(u['c'])[1])<=tol: ok+=1
    extra=len(A)-len(U)
    return ok/len(U), sum(ious)/len(ious), extra
if __name__=='__main__':
    d=sys.argv[1]
    for ch in sys.argv[2:]:
        A=json.load(open(f'{d}/ch{ch}.json')); U=json.load(open(f'script/ch{ch}.json'))
        a,m,x=score(A,U); print(f'ch{ch}: shots matching your final crop {a:.1%}, mean IoU {m:.3f}, extra auto shots {x:+d}')
