import json, sys, os
from PIL import Image, ImageDraw, ImageFont
Image.MAX_IMAGE_PIXELS=None
F=ImageFont.truetype("/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf",22)
CW,CH,COLS,ROWS=250,330,6,4
for ch in [int(c) for c in sys.argv[1:]]:
    S=json.load(open(f'auto/ch{ch}.json')); os.makedirs('sheets',exist_ok=True)
    per=COLS*ROWS
    for si in range(0,len(S),per):
        sh=Image.new('RGB',(COLS*CW,ROWS*CH),(40,40,40)); d=ImageDraw.Draw(sh)
        for k,e in enumerate(S[si:si+per]):
            im=Image.open(f"stage0/ch{ch}/panels/panel_{e['p']}.png").convert('RGB'); W,H=im.size
            c=e.get('c') or [0,1]; cx=e.get('cx') or [0,1]
            im=im.crop((int(cx[0]*W),int(c[0]*H),int(cx[1]*W),int(c[1]*H)))
            im.thumbnail((CW-10,CH-34)); x=(k%COLS)*CW; y=(k//COLS)*CH
            sh.paste(im,(x+5,y+30)); d.text((x+6,y+2),f"#{si+k+1} p{e['p']}",font=F,fill=(255,220,0))
        sh.save(f'sheets/ch{ch}_{si//per+1}.jpg',quality=80)
    print(ch,len(S),'shots ->',(len(S)+per-1)//per,'sheets')
