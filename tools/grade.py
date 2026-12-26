import numpy as np, cv2
from PIL import Image

def correct(im, strength=0.65):
    """Conservative global correction; no tiled contrast or forced saturation target.

    Retains intentional lighting and hues. Near-neutral highlight balancing is
    limited to two percent; skin and highlights receive less vibrance.
    """
    strength=float(np.clip(strength,0,1))
    if strength==0:return im.copy()
    a=np.asarray(im.convert('RGB'),dtype=np.float32)/255
    lum=a @ np.array([.299,.587,.114],np.float32)
    neutral=(lum>.82)&((a.max(2)-a.min(2))<.06)
    if neutral.sum()>200:
        mean=a[neutral].mean(0)
        gains=np.clip(mean.mean()/np.maximum(mean,1e-5),.98,1.02)
        a=np.clip(a*(1+(gains-1)*strength),0,1)
    lab=cv2.cvtColor(a,cv2.COLOR_RGB2LAB)
    l,ca,cb=cv2.split(lab)
    x=np.clip(l/100,0,1)
    # Small global S curve, anchoring black and white exactly.
    l=100*(x+.18*strength*x*(1-x)*(2*x-1))
    c=np.sqrt(ca*ca+cb*cb)
    hue=(np.degrees(np.arctan2(cb,ca))+360)%360
    skin=np.exp(-((hue-55)/30)**2)*(c<50)
    highlights=1-np.clip((x-.75)/.25,0,1)
    boost=1+.12*strength*(1-np.clip(c/65,0,1))*(1-.7*skin)*highlights
    out=cv2.cvtColor(cv2.merge([l.astype(np.float32),(ca*boost).astype(np.float32),(cb*boost).astype(np.float32)]),cv2.COLOR_LAB2RGB)
    return Image.fromarray((np.clip(out,0,1)*255+.5).astype(np.uint8))

def grade(im, strength=1.0, warmth=1.5):
    a = np.asarray(im.convert("RGB")).astype(np.float32) / 255
    # 1) Levels: black/white point from luminance percentiles (fixes greyed-out, hazy scans)
    L = a @ np.array([0.299, 0.587, 0.114], np.float32)
    lo, hi = np.percentile(L, 0.4), np.percentile(L, 99.6)
    lo = min(lo, 0.10) * strength; hi = 1 - (1 - max(hi, 0.85)) * strength
    a = np.clip((a - lo) / max(hi - lo, 1e-3), 0, 1)
    # 1b) White balance: pull a colour cast out of near-neutral highlights (paper/bubble white)
    m = (L > np.percentile(L, 97)) & ((a.max(2) - a.min(2)) < 0.12)
    if m.sum() > 200:
        g = a[m].mean(0); g = g.mean() / np.maximum(g, 1e-3)
        a = np.clip(a * (1 + (g - 1) * 0.7 * strength), 0, 1)
    lab = cv2.cvtColor(a, cv2.COLOR_RGB2LAB)
    l, ca, cb = cv2.split(lab)
    # 2) Clarity: CLAHE on lightness, blended in, brings out shading/detail without halos
    l8 = np.clip(l * 2.55, 0, 255).astype(np.uint8)
    cl = cv2.createCLAHE(clipLimit=1.8, tileGridSize=(8, 8)).apply(l8).astype(np.float32) / 2.55
    l = l + (cl - l) * 0.45 * strength
    # 3) Gentle S-curve on lightness
    x = np.clip(l / 100, 0, 1); l = 100 * (x + 0.40 * strength * x * (1 - x) * (2 * x - 1))
    # 4) Vibrance: boost low-chroma colour more than saturated colour; protect skin tones
    C = np.sqrt(ca**2 + cb**2); H = (np.degrees(np.arctan2(cb, ca)) + 360) % 360
    skin = np.exp(-(((H - 55) / 25) ** 2)) * (C < 45)
    meanC = float(np.median(C[C > 4])) if (C > 4).any() else 0
    amt = np.clip((48 - meanC) / 40, 0.12, 0.9) * strength
    boost = 1 + amt * (1 - np.clip(C / 80, 0, 1)) * (1 - 0.6 * skin)
    ca, cb = ca * boost, cb * boost
    # 5) Very slight warmth in the mids only
    cb = cb + warmth * strength * np.exp(-((l - 55) / 30) ** 2)
    out = cv2.cvtColor(cv2.merge([np.clip(l, 0, 100).astype(np.float32), ca.astype(np.float32), cb.astype(np.float32)]), cv2.COLOR_LAB2RGB)
    return Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8))

def restore(im, target=50, max_gain=1.9):
    """Adaptive colour restore for washed-out / sepia scans. Scales Lab chroma so the mid-tone (L 25-65)
    median reaches `target`, luminance-weighted (full in mids, 0 in near-whites). Hue untouched.
    No-op on vivid or B&W panels. Use as crisp(grade(restore(x)))."""
    a = np.asarray(im.convert("RGB")).astype(np.float32) / 255
    lab = cv2.cvtColor(a, cv2.COLOR_RGB2LAB); l, ca, cb = cv2.split(lab)
    C = np.sqrt(ca**2 + cb**2); mid = (l > 25) & (l < 65) & (C > 6)
    if mid.mean() < 0.03: return im
    g = float(np.clip(target / max(np.median(C[mid]), 1), 1.0, max_gain))
    if g < 1.05: return im
    w = np.interp(l, [0, 10, 30, 70, 88, 96, 100], [0.15, 0.3, 1, 1, 0.45, 0.0, 0.0])
    Cn = 90 * np.tanh(C * (1 + (g - 1) * w) / 90); s = (Cn / np.maximum(C, 1e-3)).astype(np.float32)
    out = cv2.cvtColor(cv2.merge([l, ca * s, cb * s]), cv2.COLOR_LAB2RGB)
    return Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8))

def crisp(im, amount=0.55, radius=0.9, thresh=3):
    """Edge-aware unsharp after the final resize: sharpens line art, leaves flat colour/gradients alone."""
    a = np.asarray(im.convert("RGB")).astype(np.float32)
    bl = cv2.GaussianBlur(a, (0, 0), radius); d = a - bl
    d[np.abs(d) < thresh] = 0
    return Image.fromarray(np.clip(a + amount * d, 0, 255).astype(np.uint8))
