# usage: python3 tools/mkedits.py CH '{"k":[top,bot,(left,right),("cut"),([[top,bot,(left,right)],...])]}'
import json,sys
ch=sys.argv[1]; R=json.loads(sys.argv[2]); S={}
for k,v in R.items():
    e={"top":v[0],"bot":v[1],"left":0,"right":1,"cut":False,"x":[]}
    rest=v[2:]
    if len(rest)>=2 and all(isinstance(z,(int,float)) for z in rest[:2]): e["left"],e["right"]=rest[0],rest[1]; rest=rest[2:]
    for z in rest:
        if z=="cut": e["cut"]=True
        elif isinstance(z,list):
            for p in z:
                d={"top":p[0],"bot":p[1],"left":0,"right":1,"t":""}
                if len(p)>=4: d["left"],d["right"]=p[2],p[3]
                e["x"].append(d)
    S[k]=e
d={"approved":True,"shots":S}
json.dump(d,open(f'edits/ch{ch}.json','w')); json.dump({ch:d},open(f'/tmp/e{ch}.json','w'))
