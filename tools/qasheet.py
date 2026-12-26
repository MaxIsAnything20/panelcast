# QA sheet: each shot on its source panel, red crop box, ~12% context above/below
import json, sys, os
from PIL import Image, ImageDraw, ImageFont
Image.MAX_IMAGE_PIXELS=None
F=ImageFont.truetype("/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf",20)
CW,MAXH,COLS,PER=240,420,6,18
def build(ch,src='auto'):
    S=json.load(open(f'{src}/ch{ch}.json')); os.makedirs('qa',exist_ok=True); out=[]
    for si in range(0,len(S),PER):
        tiles=[]
        for k,e in enumerate(S[si:si+PER]):
            im=Image.open(f"stage0/ch{ch}/panels/panel_{e['p']}.png").convert('RGB'); W,H=im.size
            c=e.get('c') or [0,1]; cx=e.get('cx') or [0,1]; pad=0.12*(c[1]-c[0])+0.03
            y0=max(0,c[0]-pad); y1=min(1,c[1]+pad)
            sub=im.crop((0,int(y0*H),W,int(y1*H))); sc=CW/W; sub=sub.resize((CW,max(1,int(sub.height*sc))))
            d=ImageDraw.Draw(sub); f=lambda v:(v-y0)*H*sc
            d.rectangle((cx[0]*CW+1,f(c[0]),cx[1]*CW-2,f(c[1])),outline=(255,30,30),width=3)
            if sub.height>MAXH: sub=sub.resize((max(1,int(CW*MAXH/sub.height)),MAXH))
            t=Image.new('RGB',(CW,sub.height+26),(30,30,30)); t.paste(sub,(0,26)); ImageDraw.Draw(t).text((3,1),f"#{si+k+1} p{e['p']}",font=F,fill=(255,220,0)); tiles.append(t)
        rows=[tiles[i:i+COLS] for i in range(0,len(tiles),COLS)]
        Ht=sum(max(t.height for t in r)+6 for r in rows); sh=Image.new('RGB',(COLS*(CW+6),Ht),(12,12,12)); y=0
        for r in rows:
            for k,t in enumerate(r): sh.paste(t,(k*(CW+6),y))
            y+=max(t.height for t in r)+6
        p=f'qa/ch{ch}_{si//PER+1}.jpg'; sh.save(p,quality=80); out.append(p)
    return out
if __name__=='__main__':
    for ch in sys.argv[1:]: print(ch,build(int(ch)))
