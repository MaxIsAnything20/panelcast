# Split a stacked page column into stage0 panels at flat gutter rows (memory-light).
import sys,glob,os,numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS=None
GAP=int(os.environ.get("GAP","12"))
def rowstats(a):
    std=np.empty(len(a),np.float32); rng=np.empty(len(a),np.float32)
    for i in range(0,len(a),4000):
        b=a[i:i+4000].astype(np.int16); g=b.mean(2)
        std[i:i+4000]=g.std(1); rng[i:i+4000]=(b.max(2)-b.min(2)).mean(1)
    return std,rng
for c in sys.argv[1:]:
    a=np.asarray(Image.open(f'raw/ch{c}col/col.png').convert('RGB')); H,W=a.shape[:2]
    std,rng=rowstats(a); flat=(std<5)&(rng<14)
    runs=[];i=0
    while i<H:
        if flat[i]: i+=1; continue
        j=i;gap=0
        while j<H:
            if flat[j]:
                gap+=1
                if gap>=GAP: break
            else: gap=0
            j+=1
        runs.append([i,j-gap+1]); i=j
    runs=[r for r in runs if r[1]-r[0]>=80]
    out=f'stage0/ch{c}/panels'; import shutil; shutil.rmtree(out,ignore_errors=True); os.makedirs(out,exist_ok=True)
    for f in glob.glob(out+'/*.png'): os.remove(f)
    for k,(y0,y1) in enumerate(runs,1):
        seg=a[y0:y1]; s=seg.astype(np.int16); g=s.mean(2)
        cols=np.where((g.std(0)>5)|((s.max(2)-s.min(2)).mean(0)>14))[0]
        x0,x1=(int(cols[0]),int(cols[-1])+1) if len(cols) else (0,W)
        Image.fromarray(seg[:,max(0,x0-2):min(W,x1+2)]).save(f'{out}/panel_{k:03d}.png')
    hs=[r[1]-r[0] for r in runs]
    print(c,'panels',len(runs),'>1800:',sum(h>1800 for h in hs),'max',max(hs))
