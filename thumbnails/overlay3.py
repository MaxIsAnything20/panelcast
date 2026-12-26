# Thumbnail text: big yellow labels (multi-line ok), smooth curved no-outline arrows, tiny white reactions + thought dots.
# usage: BIGPX=125 python3 overlay3.py IN.png OUT 'big:PATRIARCH|x,y' 'arrow:x0,y0,x1,y1,bend' 'small:HOW?!|x,y' 'dots:x0,y0,x1,y1'  (fractions)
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
            # smooth uniform-width curved arrow (like the reference): x0,y0 tail -> x1,y1 tip, bend = sideways bulge (fraction of length)
            v = [float(q) for q in rest.split(",")]; x0, y0, x1, y1 = v[:4]; bend = v[4] if len(v) > 4 else 0.25
            p0, p1 = (x0 * W, y0 * H), (x1 * W, y1 * H)
            L = math.hypot(p1[0] - p0[0], p1[1] - p0[1]); ux, uy = (p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L; nx, ny = -uy, ux
            c = ((p0[0] + p1[0]) / 2 + nx * bend * L, (p0[1] + p1[1]) / 2 + ny * bend * L)
            S = H / 720.0; sw = float(os.environ.get("ARW", "17")) * S; hw = sw * 1.75; hl = sw * 2.6
            bez = lambda t: ((1-t)**2*p0[0]+2*(1-t)*t*c[0]+t*t*p1[0], (1-t)**2*p0[1]+2*(1-t)*t*c[1]+t*t*p1[1])
            pts = [bez(i / 2000) for i in range(2001)]; acc = 0; tb = 2000
            for i in range(2000, 0, -1):
                acc += math.hypot(pts[i][0]-pts[i-1][0], pts[i][1]-pts[i-1][1])
                if acc >= hl: tb = i; break
            bp = pts[tb]; q = pts[tb - 5]; dx, dy = bp[0] - q[0], bp[1] - q[1]; m = math.hypot(dx, dy); dx, dy = dx / m, dy / m
            tip = (bp[0] + dx * hl, bp[1] + dy * hl); px, py = -dy, dx
            head = [(bp[0] + px * hw, bp[1] + py * hw), tip, (bp[0] - px * hw, bp[1] - py * hw)]
            shaft = pts[:tb + 1]
            def stroke(width, col):
                r = width / 2
                for p in shaft[::2]: d.ellipse((p[0]-r, p[1]-r, p[0]+r, p[1]+r), fill=col)
            stroke(sw, YEL + (255,))  # no outline (user, Dec 1 2026): the drop shadow alone separates it
            d.polygon(head, fill=YEL + (255,))
            continue
        if kind == "dots":
            x0, y0, x1, y1 = [float(v) for v in rest.split(",")]
            for i, r in enumerate((14, 10, 7)):
                t_ = (i + 1) / 4; cx, cy = (x0 + (x1 - x0) * t_) * W, (y0 + (y1 - y0) * t_) * H; r *= K
                d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 255, 255, 255), outline=(0, 0, 0, 255), width=int(3 * K))
            continue
        t, pos = rest.split("|"); x, y = [float(v) for v in pos.split(",")]
        sz = int(os.environ.get("BIGPX", "150")); f = ImageFont.truetype(FA, int((sz if kind == "big" else 64) * K))
        bb = d.multiline_textbbox((0, 0), t, font=f, align="center", spacing=0); tw, th = bb[2] - bb[0], bb[3] - bb[1]
        d.multiline_text((x * W - tw / 2 - bb[0], y * H - th / 2 - bb[1]), t, align="center", spacing=0, font=f, fill=(YEL + (255,)) if kind == "big" else (255, 255, 255, 255), stroke_width=int((5 if kind == "big" else 3.5) * K), stroke_fill=(0, 0, 0, 255))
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
