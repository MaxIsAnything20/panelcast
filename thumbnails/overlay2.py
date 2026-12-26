# One big yellow keyword (+ optional short arrow) and tiny reactions.
# usage: python3 overlay2.py IN.png OUT 'big:GENIUS|x,y' 'arrow:x0,y0,x1,y1' 'small:HOW?!|x,y'   (x,y = centre, fractions)
import sys, math, os
from PIL import Image, ImageDraw, ImageFont, ImageFilter
FA = "/usr/share/fonts/truetype/google-fonts/ofl/anton/Anton-Regular.ttf"
YEL = (255, 236, 30)
def build(src, out, specs):
    im = Image.open(src).convert("RGBA"); W, H = im.size; K = W / 1920
    txt = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(txt)
    for sp in specs:
        kind, rest = sp.split(":", 1)
        if kind == "arrow":
            x0, y0, x1, y1 = [float(v) for v in rest.split(",")]
            p0, p1 = (x0 * W, y0 * H), (x1 * W, y1 * H)
            a = math.atan2(p1[1] - p0[1], p1[0] - p0[0]); w = 16 * K; hl = 46 * K
            se = (p1[0] - hl * .9 * math.cos(a), p1[1] - hl * .9 * math.sin(a))
            head = [p1, (p1[0] - hl * math.cos(a - .55), p1[1] - hl * math.sin(a - .55)), (p1[0] - hl * math.cos(a + .55), p1[1] - hl * math.sin(a + .55))]
            for col, e in (((0, 0, 0, 255), 6 * K), (YEL + (255,), 0)):
                d.line([p0, se], fill=col, width=int(w + e))
                c = (sum(p[0] for p in head) / 3, sum(p[1] for p in head) / 3)
                d.polygon([(c[0] + (x - c[0]) * (1 + e / hl * 1.6), c[1] + (y - c[1]) * (1 + e / hl * 1.6)) for x, y in head], fill=col)
            continue
        t, pos = rest.split("|"); x, y = [float(v) for v in pos.split(",")]
        sz = int(os.environ.get("BIGPX", "150")); f = ImageFont.truetype(FA, int((sz if kind == "big" else 64) * K))
        bb = d.textbbox((0, 0), t, font=f); tw, th = bb[2] - bb[0], bb[3] - bb[1]
        d.text((x * W - tw / 2 - bb[0], y * H - th / 2 - bb[1]), t, font=f, fill=YEL + (255,), stroke_width=int((5 if kind == "big" else 3.5) * K), stroke_fill=(0, 0, 0, 255))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); a = txt.split()[3].filter(ImageFilter.GaussianBlur(10 * K))
    sh.putalpha(a.point(lambda v: int(v * 0.85)))
    im = Image.alpha_composite(im, sh.transform(im.size, Image.AFFINE, (1, 0, -6 * K, 0, 1, -8 * K)))
    im = Image.alpha_composite(im, txt).convert("RGB"); q = 92
    while True:
        im.save(out + ".jpg", quality=q, optimize=True)
        if os.path.getsize(out + ".jpg") < 1_950_000 or q < 55: break
        q -= 4
    im.resize((1920, 1080), Image.LANCZOS).save(out + "_prev.jpg", quality=88)
if __name__ == "__main__": build(sys.argv[1], sys.argv[2], sys.argv[3:])
