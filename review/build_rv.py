# review-page data: rv/chN.json = [{n,p,c,cx,t,img}] with the full stage0 panel as base64 jpeg
import json, sys, base64, io, os
from PIL import Image
os.makedirs("rv", exist_ok=True)
for ch in [int(c) for c in sys.argv[1:]]:
    S=json.load(open(f"script/ch{ch}.json", encoding="utf-8")); cache={}; out=[]
    for i,e in enumerate(S,1):
        p=e['p']
        if p not in cache:
            im=Image.open(f"stage0/ch{ch}/panels/panel_{p}.png").convert("RGB")
            if im.width!=360: im=im.resize((360,round(im.height*360/im.width)),Image.LANCZOS)
            b=io.BytesIO(); im.save(b,"JPEG",quality=72); cache[p]="data:image/jpeg;base64,"+base64.b64encode(b.getvalue()).decode()
        out.append({"n":i,"p":p,"c":e.get('c') or [0,1],"cx":e.get('cx') or [0,1],"t":e['t'],"img":cache[p]})
    json.dump(out,open(f"rv/ch{ch}.json","w", encoding="utf-8")); print(ch,len(out),os.path.getsize(f"rv/ch{ch}.json")//1024,"KB")
ready=sorted(int(f[2:-5]) for f in os.listdir("rv") if f[2:-5].isdigit() and f.endswith(".json"))
json.dump({"ready":ready},open("rv/chapters.json","w", encoding="utf-8"))
