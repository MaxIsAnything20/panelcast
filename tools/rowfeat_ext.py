# v2 row features: v1 + letter-like small-component density (text detector) + per-third stats
import numpy as np, cv2
from scipy.ndimage import uniform_filter1d
from rowfeat import load, row_features as rf1
def letters(a):
    H,W=a.shape[:2]; g=cv2.cvtColor(a,cv2.COLOR_RGB2GRAY)
    out=np.zeros((H,2),np.float32)
    lo,hi=max(2,int(W*0.012)),max(6,int(W*0.075))
    for j,b in enumerate([(g<90).astype(np.uint8),(g>200).astype(np.uint8)]):
        n,lab,st,_=cv2.connectedComponentsWithStats(b,8)
        for x,y,w,h,ar in st[1:]:
            if lo<=h<=hi and w<=hi*1.6 and ar>=0.15*w*h and ar<=0.75*w*h:
                out[y:y+h,j]+=w/W
    return out
def row_features(a):
    H,W=a.shape[:2]; F1=rf1(a)
    L=letters(a)
    a16=a.astype(np.int16); g=a16.mean(2); sat=a16.max(2)-a16.min(2)
    th=[]
    for x0,x1 in [(0,W//3),(W//3,2*W//3),(2*W//3,W)]:
        gg=g[:,x0:x1]; ss=sat[:,x0:x1]
        th+= [((gg>222)&(ss<28)).mean(1),(gg<30).mean(1),gg.std(1)/128]
    base=np.concatenate([L,np.stack(th,1)],1).astype(np.float32)
    feats=[F1,base]
    for wf in (0.03,0.1,0.25):
        k=max(1,int(W*wf)); feats.append(uniform_filter1d(base,k,axis=0,mode='nearest'))
    return np.concatenate(feats,1)
