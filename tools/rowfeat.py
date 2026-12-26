# per-row features for the learned auto-cropper
import numpy as np, cv2
from scipy.ndimage import uniform_filter1d, shift as _sh
from PIL import Image
WINS=(0.02,0.08,0.25)
def load(path):
    return np.asarray(Image.open(path).convert('RGB'))
def row_features(a):
    H,W=a.shape[:2]; a16=a.astype(np.int16)
    g=a16.mean(2); sat=a16.max(2)-a16.min(2)
    gx=np.abs(cv2.Sobel(g.astype(np.float32),cv2.CV_32F,1,0,ksize=3))
    gy=np.abs(cv2.Sobel(g.astype(np.float32),cv2.CV_32F,0,1,ksize=3))
    white=(g>222)&(sat<28); black=g<30
    bw=(g>128)
    trans=np.abs(np.diff(bw.astype(np.int8),axis=1)).sum(1)/W        # text makes many b/w flips
    c0,c1=int(W*.2),int(W*.8)
    base=[white.mean(1),black.mean(1),g.mean(1)/255,g.std(1)/128,sat.mean(1)/255,(sat>60).mean(1),
          (gx>60).mean(1),(gy>60).mean(1),trans,white[:,c0:c1].mean(1),black[:,c0:c1].mean(1),g[:,c0:c1].std(1)/128,
          (white[:,:int(W*.1)].mean(1)+white[:,-int(W*.1):].mean(1))/2]
    base=np.stack(base,1).astype(np.float32)
    feats=[base]
    for wf in WINS:
        k=max(1,int(W*wf))
        sm=uniform_filter1d(base,k,axis=0,mode='nearest')
        feats.append(sm)
        sel=sm[:,[0,1,3,8]]
        up=_sh(sel,(k//2+1,0),mode='nearest',order=0); dn=_sh(sel,(-(k//2+1),0),mode='nearest',order=0)
        feats+= [up,dn]
    y=np.arange(H)
    pos=np.stack([y/H,y/W,(H-y)/W,np.full(H,H/W)],1).astype(np.float32)
    feats.append(pos)
    return np.concatenate(feats,1)
