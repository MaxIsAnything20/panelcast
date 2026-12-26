# copy hi-res final panels for an intro script (INTRO env), applying optional @y0-y1 vertical crop (fractions)
import sys, os, importlib
sys.path.insert(0,'script'); sys.path.insert(0,'tools')
from PIL import Image
NAME=os.environ.get('INTRO','intro2'); S=importlib.import_module(NAME).S
os.makedirs(f'work3_{NAME}/up',exist_ok=True)
for imgs,_ in S:
    for k in imgs:
        k=k.rstrip('!'); base,_,cr=k.partition('@'); c,n=base.split('/')
        im=Image.open(f'final/ch{c}/{int(n):03d}.jpg').convert('RGB')
        if cr:
            y0,y1=[float(v) for v in cr.split('-')]; im=im.crop((0,int(y0*im.height),im.width,int(y1*im.height)))
        if im.width<500:
            from upscale import upscale; im=upscale(im,'av3')
        im.save(f'work3_{NAME}/up/{c}_{n}.png')
print('intro up done')
