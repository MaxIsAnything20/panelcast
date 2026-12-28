# Learned auto-cropper (v3): a row classifier trained on the user's own review-page crops decides
# which rows of each panel to keep; kept runs become shots. Side trims reuse the v2 column rule.
# usage: python3 tools/autocrop.py MODEL.pkl OUTDIR CH...   -> OUTDIR/chN.json
import sys, os, glob, json, pickle, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rowfeat_ext import load, row_features
from scipy.ndimage import uniform_filter1d
P=dict(thr=0.45, smooth=0.05, min_len=0.30, gap=0.05)
def runs(mask):
    r=[];i=0;n=len(mask)
    while i<n:
        if mask[i]:
            j=i
            while j<n and mask[j]: j+=1
            r.append([i,j]); i=j
        else: i+=1
    return r
def side(a,y0,y1):
    g=a[y0:y1].astype(np.int16).mean(2); s=a[y0:y1].max(2).astype(int)-a[y0:y1].min(2)
    art=~(((g>222)&(s<28))|(g<28)); W=a.shape[1]
    colf=np.convolve(art.mean(0),np.ones(5)/5,mode='same'); cols=np.where(colf>0.15)[0]
    if not len(cols): return None
    x0,x1=int(cols[0]),int(cols[-1])+1
    if x0<=W*0.03 and x1>=W*0.97: return None
    if (x1-x0)<W*0.35: return None
    return [round(x0/W,3),round(x1/W,3)]
def shots(model,path,p=P,prob=None):
    if prob is None or p.get('cx',True):
        a=load(path); H,W=a.shape[:2]
    else:
        H,W=p['HW']
    if prob is None: prob=model.predict_proba(row_features(a))[:,1]
    pr=uniform_filter1d(prob,max(1,int(W*p['smooth'])),mode='nearest')
    rs=runs(pr>p['thr'])
    m=[]
    for y0,y1 in rs:
        if m and y0-m[-1][1]<=W*p['gap']: m[-1][1]=y1
        else: m.append([y0,y1])
    out=[]
    for y0,y1 in m:
        if y1-y0<W*p['min_len']: continue
        if y0<=H*0.01: y0=0
        if y1>=H*0.99: y1=H
        c=None if (y0==0 and y1==H) else [round(y0/H,3),round(y1/H,3)]
        out.append({'c':c,'cx':side(a,y0,y1) if p.get('cx',True) else None})
    return out,prob
if __name__=='__main__':
    model=pickle.load(open(sys.argv[1],'rb')); od=sys.argv[2]; os.makedirs(od,exist_ok=True)
    for ch in [int(x) for x in sys.argv[3:]]:
        res=[]
        for f in sorted(glob.glob(f'stage0/ch{ch}/panels/panel_*.png')):
            p=os.path.basename(f)[6:9]
            for s in shots(model,f)[0]: res.append({'p':p,**s})
        json.dump(res,open(f'{od}/ch{ch}.json','w'),indent=0)
        print(ch,len(res),'shots')
