import json, sys, os, shutil
from PIL import Image
def run(ch):
    ents=json.load(open(f"script/ch{ch}.json", encoding="utf-8"))
    out=f"final/ch{ch}"; shutil.rmtree(out,ignore_errors=True); os.makedirs(out)
    res=[]
    for i,e in enumerate(ents,1):
        im=Image.open(f"stage0/ch{ch}/panels/panel_{e['p']}.png").convert("RGB")
        y0,y1=e.get("c") or [0,1]; x0,x1=e.get("cx") or [0,1]
        im=im.crop((int(im.width*x0),int(im.height*y0),int(im.width*x1),int(im.height*y1)))
        name=f"{i:03d}.png"; im.save(f"{out}/{name}")
        res.append({"n":i,"file":name,"src":e["p"],"w":im.width,"h":im.height,"t":e["t"]})
        for option in ('camera','color'):
            if option in e:res[-1][option]=e[option]
    json.dump(res,open(f"{out}/panels.json","w", encoding="utf-8"),indent=1)
    print(ch,len(res),"panels; words",sum(len(r['t'].split()) for r in res))
for c in sys.argv[1:]: run(int(c))
