# Thumbnail finishing pass: subject cut-out + white glow, blurred hazy background, bloom, punchier subject.
# usage: FXSCALE=2 python3 thumbfx.py BASE.png OUT.png [+x0,y0,x1,y1 keep-sharp boxes] [-box drop grey bits]
import sys, os, numpy as np, cv2
from PIL import Image, ImageFilter, ImageEnhance
from rembg import remove, new_session
SC = int(os.environ.get("FXSCALE", "1")); W, H = 1920 * SC, 1080 * SC
base = Image.open(sys.argv[1]).convert("RGB")
s = max(W / base.width, H / base.height)
base = base.resize((round(base.width * s), round(base.height * s)), Image.LANCZOS)
x0, y0 = (base.width - W) // 2, (base.height - H) // 2
base = base.crop((x0, y0, x0 + W, y0 + H))
m = np.asarray(remove(base, session=new_session("isnet-anime"), only_mask=True)).astype(np.float32) / 255
hsvb = cv2.cvtColor(np.asarray(base), cv2.COLOR_RGB2HSV)
binm = (m > 0.5).astype(np.uint8)
n, lab, st, _ = cv2.connectedComponentsWithStats(binm, 8)
keep = np.zeros_like(binm)
for i in range(1, n):
    if st[i, cv2.CC_STAT_AREA] > 2500 * SC * SC: keep[lab == i] = 1
inv = (1 - keep).astype(np.uint8); ff = inv.copy(); msk = np.zeros((H + 2, W + 2), np.uint8)
for x in range(0, W, 8):
    for y in (0, H - 1):
        if ff[y, x]: cv2.floodFill(ff, msk, (x, y), 0)
for y in range(0, H, 8):
    for x in (0, W - 1):
        if ff[y, x]: cv2.floodFill(ff, msk, (x, y), 0)
keep = keep | ff   # fill enclosed holes (white trousers, armour highlights)
for box in sys.argv[3:]:
    sign = box[0]; a_, b_, c_, d_ = [float(v) for v in box[1:].split(",")]
    X0, Y0, X1, Y1 = int(a_ * W), int(b_ * H), int(c_ * W), int(d_ * H)
    if sign == "+": keep[Y0:Y1, X0:X1] |= ((hsvb[Y0:Y1, X0:X1, 1] > 70) & (m[Y0:Y1, X0:X1] > 0.08)).astype(np.uint8)
    else: keep[Y0:Y1, X0:X1][hsvb[Y0:Y1, X0:X1, 1] < 45] = 0
keep = cv2.morphologyEx(keep, cv2.MORPH_CLOSE, np.ones((7 * SC, 7 * SC), np.uint8))
keep = cv2.morphologyEx(keep, cv2.MORPH_OPEN, np.ones((3 * SC, 3 * SC), np.uint8))
k = 5 * SC + (1 - (5 * SC) % 2)
alpha = cv2.GaussianBlur(keep.astype(np.float32), (k, k), 0)
bg = base.filter(ImageFilter.GaussianBlur(7 * SC))
bg = ImageEnhance.Brightness(bg).enhance(1.08); bg = ImageEnhance.Color(bg).enhance(0.85)
bg = Image.blend(bg, Image.new("RGB", (W, H), (255, 255, 255)), 0.16)
fg = ImageEnhance.Color(base).enhance(1.18); fg = ImageEnhance.Contrast(fg).enhance(1.08)
fg = fg.filter(ImageFilter.UnsharpMask(2 * SC, 90, 2))
g = cv2.dilate(keep, np.ones((15 * SC, 15 * SC), np.uint8)).astype(np.float32)
g = cv2.GaussianBlur(g, (0, 0), 9 * SC) * 0.95
glow = np.clip(g - alpha, 0, 1)[..., None]
bga = np.asarray(bg).astype(np.float32) * (1 - glow) + 255 * glow
out = bga * (1 - alpha[..., None]) + np.asarray(fg).astype(np.float32) * alpha[..., None]
hsv = cv2.cvtColor(np.asarray(base), cv2.COLOR_RGB2HSV).astype(np.float32)
bright = ((hsv[..., 2] > 225) & (hsv[..., 1] > 90)).astype(np.float32)
bl = cv2.GaussianBlur(np.asarray(base).astype(np.float32) * bright[..., None], (0, 0), 22 * SC)
out = 255 - (255 - out) * (255 - bl * 0.9) / 255
im = ImageEnhance.Contrast(Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))).enhance(1.04)
im.save(sys.argv[2]); print("ok")
