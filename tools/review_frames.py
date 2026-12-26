from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import sys
ch=int(sys.argv[1]);root=Path(__file__).resolve().parents[1]/f'work2/ch{ch}'
if '--quality' in sys.argv:root=Path(__file__).resolve().parents[1]/f'work2/quality-v3/ch{ch}'
groups={}
for f in sorted((root/'stills').glob('*.jpg')):groups.setdefault(f.name[:3],[]).append(f)
files=[fs[len(fs)//2] for fs in groups.values()]
try: font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',20)
except OSError:
    try: font=ImageFont.truetype('DejaVuSans.ttf',20)
    except OSError: font=ImageFont.load_default()
for start in range(0,len(files),12):
    canvas=Image.new('RGB',(1920,1200),'#dddddd');d=ImageDraw.Draw(canvas)
    for k,f in enumerate(files[start:start+12]):
        im=Image.open(f);im.thumbnail((480,270));x=k%4*480;y=k//4*400
        canvas.paste(im,(x,y+30));d.text((x+5,y+3),f.name,font=font,fill='black')
    canvas.save(root/f'frame_review_{start//12+1:02d}.jpg',quality=90)
print(len(files),'shots reviewed as contact sheets')
