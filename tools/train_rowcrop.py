# Train the learned row cropper from the user's approved review-page crops.
# usage: python3 tools/train_rowcrop.py OUT.pkl CH [CH ...] [--extra old_train.npz] [--save-npz new_train.npz] [--weight W]
# --extra a.npz,b.npz:25 takes several row files; ':W' weights one file's rows.
# --weight W: sample weight for the listed (current-series) chapters' rows vs the --extra rows (default 1).
# Labels: a row of a stage0 panel = 1 if it lies inside any shot the user kept (script/chN.json after
# apply_edits), else 0. Only panels the auto shot list (auto/chN.json) proposed are used.
import sys, os, json, collections, pickle, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rowfeat_ext import load, row_features
from sklearn.ensemble import HistGradientBoostingClassifier
args=sys.argv[1:]; out=args.pop(0); extra=None; savez=None
if '--extra' in args: i=args.index('--extra'); extra=args[i+1]; del args[i:i+2]
W=1.0
if '--weight' in args: i=args.index('--weight'); W=float(args[i+1]); del args[i:i+2]
if '--save-npz' in args: i=args.index('--save-npz'); savez=args[i+1]; del args[i:i+2]
X=[];Y=[]
for ch in [int(a) for a in args]:
    U=collections.defaultdict(list)
    for e in json.load(open(f'script/ch{ch}.json')): U[e['p']].append(e.get('c') or [0,1])
    for p in sorted(set(e['p'] for e in json.load(open(f'auto/ch{ch}.json')))):
        F=row_features(load(f'stage0/ch{ch}/panels/panel_{p}.png')); H=len(F); lab=np.zeros(H,np.int8)
        for c in U.get(p,[]): lab[int(c[0]*H):int(c[1]*H)]=1
        X.append(F[::2]); Y.append(lab[::2])
X=np.concatenate(X).astype(np.float32) if X else np.zeros((0,124),np.float32); Y=np.concatenate(Y) if Y else np.zeros(0,np.int8)
if savez: np.savez_compressed(savez, X=X.astype(np.float16), Y=Y)   # THIS series' rows only; pass as --extra later
SW=np.full(len(Y),W,np.float32)
if extra:
    for ex in extra.split(','):   # comma-separated list; optional ':W' suffix weights that file's rows
        ex,_,ew=ex.partition(':'); d=np.load(ex); X=np.concatenate([d['X'].astype(np.float32),X]); Y=np.concatenate([d['Y'],Y]); SW=np.concatenate([np.full(len(d['Y']),float(ew or 1),np.float32),SW])

print('rows',X.shape,'kept frac',round(float(Y.mean()),3))
m=HistGradientBoostingClassifier(max_iter=300,learning_rate=0.08,max_leaf_nodes=31,l2_regularization=1.0).fit(X,Y,sample_weight=SW)
pickle.dump(m,open(out,'wb')); print('saved',out)
