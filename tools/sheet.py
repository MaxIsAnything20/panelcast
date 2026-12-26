# contact sheets: stage0 panels in reading order (column-major), auto shots outlined + numbered
import sys, json, glob, os
from PIL import Image, ImageDraw, ImageFont
ch=int(sys.argv[1]); src=sys.argv[2] if len(sys.argv)>2 else f"auto/ch{ch}.json"
W=int(os.environ.get("SW",200)); HMAX=int(os.environ.get("SH",1950)); COLS=int(os.environ.get("SC",7))
F=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",14)
shots=json.load(open(src)); by={}
for i,s in enumerate(shots,1): by.setdefault(s['p'],[]).append((i,s))
tiles=[]
for f in sorted(glob.glob(f"stage0/ch{ch}/panels/panel_*.png")):
    p=os.path.basename(f)[6:9]; im=Image.open(f).convert("RGB"); s=W/im.width
    im=im.resize((W,max(1,round(im.height*s)))); d=ImageDraw.Draw(im)
    for i,sh in by.get(p,[]):
        c=sh.get('c') or [0,1]; cx=sh.get('cx') or [0,1]
        box=(cx[0]*W+1,c[0]*im.height+1,cx[1]*W-2,c[1]*im.height-2); d.rectangle(box,outline=(255,0,0),width=2)
        d.rectangle((box[2]-30,box[1],box[2],box[1]+16),fill=(255,0,0)); d.text((box[2]-28,box[1]),str(i),fill="white",font=F)
    if not by.get(p): d.line((0,0,W,im.height),fill=(255,0,0),width=2)
    lab=Image.new("RGB",(W,16),(40,40,40)); ImageDraw.Draw(lab).text((2,0),f"p{p}",fill="yellow",font=F)
    t=Image.new("RGB",(W,im.height+16)); t.paste(lab,(0,0)); t.paste(im,(0,16)); 
    while t.height>HMAX:   # break very tall into pieces
        tiles.append(t.crop((0,0,W,HMAX))); t=t.crop((0,HMAX,W,t.height))
    tiles.append(t)
os.makedirs(f"sheets/ch{ch}",exist_ok=True)
for g in glob.glob(f"sheets/ch{ch}/*"): os.remove(g)
sheet=None; col=0; y=0; n=0
def flush():
    global sheet,n
    if sheet: sheet.save(f"sheets/ch{ch}/s{n:02d}.jpg",quality=80); n+=1
for t in tiles:
    if sheet is None: sheet=Image.new("RGB",(COLS*(W+6),HMAX),(20,20,20)); col=0;y=0
    if y+t.height>HMAX:
        col+=1;y=0
        if col>=COLS: flush(); sheet=Image.new("RGB",(COLS*(W+6),HMAX),(20,20,20)); col=0
    sheet.paste(t,(col*(W+6),y)); y+=t.height+6
flush(); print(ch,n,"sheets")
