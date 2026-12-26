"""Portable README clean-look profile; settings are included in render signatures."""
import os
import cv2
import numpy as np
from PIL import Image
from grade import crisp, restore, grade, correct

def settings():
    cfg=dict(profile=os.environ.get('RECAP_COLOR_PROFILE','adaptive'),
             strength=float(os.environ.get('RECAP_COLOR_STRENGTH','0.6')),
             restore=os.environ.get('RECAP_RESTORE','auto'),
             denoise=float(os.environ.get('DENOISE','5')),
             presharp=float(os.environ.get('PRESHARP','0.4')),
             fincrisp=float(os.environ.get('FINCRISP','0.2')))
    if cfg['profile'] not in ('adaptive','readme','restrained','none'):raise ValueError('Unknown color profile')
    if cfg['restore'] not in ('auto','off'):raise ValueError('RECAP_RESTORE must be auto or off')
    if not 0<=cfg['strength']<=1:raise ValueError('Color strength must be 0..1')
    if not 0<=cfg['denoise']<=10 or not 0<=cfg['presharp']<=1 or not 0<=cfg['fincrisp']<=1:raise ValueError('Enhancement setting out of range')
    return cfg

def preprocess(im):
    cfg=settings();im=im.convert('RGB')
    if cfg['denoise']:
        cv2.setNumThreads(2)
        a=cv2.cvtColor(np.asarray(im),cv2.COLOR_RGB2BGR)
        a=cv2.fastNlMeansDenoisingColored(a,None,cfg['denoise'],cfg['denoise'],5,15)
        im=Image.fromarray(cv2.cvtColor(a,cv2.COLOR_BGR2RGB))
    return crisp(im,amount=cfg['presharp'],radius=.8,thresh=2) if cfg['presharp'] else im

def adaptive_recipe(im, strength):
    """Measure this shot once, avoiding frame-to-frame pumping or a shared palette."""
    a=np.asarray(im.convert('RGB'),dtype=np.float32)/255
    lab=cv2.cvtColor(a,cv2.COLOR_RGB2LAB);l,ca,cb=cv2.split(lab)
    chroma=np.hypot(ca,cb);mid=(l>25)&(l<65)&(chroma>6)
    median=float(np.median(chroma[mid])) if mid.mean()>=.03 else 0.
    spread=float(np.percentile(l,95)-np.percentile(l,5))/100
    # Faded colors receive more restoration; already vivid art receives less.
    gain=1+.45*max(0,1-median/50) if median else 1.
    # Strong existing contrast/vibrance needs less extra grading.
    adjusted=strength*float(np.clip(1.15-.25*spread-.2*min(median/60,1),.65,1))
    return dict(strength=adjusted,target=median*gain,max_gain=gain,warmth=0.)

def finish(im, overrides=None):
    cfg=settings();im=im.convert('RGB')
    if overrides:
        if set(overrides)-{'profile','strength','restore'}:raise ValueError('Unknown shot color override')
        cfg.update(overrides)
        if cfg['profile'] not in ('adaptive','readme','restrained','none') or cfg['restore'] not in ('auto','off') or not 0<=cfg['strength']<=1:
            raise ValueError('Invalid shot color override')
    if cfg['profile']=='adaptive' and cfg['strength']:
        recipe=adaptive_recipe(im,cfg['strength'])
        if cfg['restore']=='auto' and recipe['target']:
            im=restore(im,target=recipe['target'],max_gain=recipe['max_gain'])
        im=grade(im,strength=recipe['strength'],warmth=0.)
    elif cfg['profile']=='readme' and cfg['strength']:
        if cfg['restore']=='auto':im=restore(im,target=50,max_gain=1.9)
        im=grade(im,strength=cfg['strength'])
    elif cfg['profile']=='restrained':im=correct(im,strength=cfg['strength'])
    return crisp(im,amount=cfg['fincrisp'],radius=.9,thresh=4) if cfg['fincrisp'] else im
