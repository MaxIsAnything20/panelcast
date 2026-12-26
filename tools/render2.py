from runtime import VOICE, LANG, voice_files, font_path, concat_line
"""Recap renderer v2: every frame drawn in Python with sub-pixel camera moves.

- Each shot gets one camera move (pan down/up, zoom in/out, zoom-and-pan, drift),
  chosen so moves are mixed and no move repeats more than twice in a row.
- Short crossfade into each shot so cuts don't feel abrupt.
- Character name cards (glitch in, hold, fade out) at the bottom-left on first appearance.

Usage: python3 render2.py <ch>        -> out/chN.mp4
       python3 render2.py <ch> --frames  -> only writes test stills to work/chN/stills/
"""
import hashlib, json, math, os, random, subprocess, sys, wave
import numpy as np, soundfile as sf
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance, ImageFont

W, H, FPS = 1920, 1080, 30
FG_W = 880
MAX_S = 4.0   # panels are AI-upscaled first, so larger scaling stays sharp
PAD = 0.35
XFADE = 8                      # frames of crossfade into each new shot
FONT_B = font_path("Poppins-Bold.ttf")
FONT_M = font_path("Poppins-Medium.ttf")

ch = int(sys.argv[1])
STILLS = "--frames" in sys.argv
AUDIO_ONLY = "--audio" in sys.argv
ENHANCE = "--no-enhance" not in sys.argv
QUALITY = '--quality' in sys.argv
if QUALITY and '--no-enhance' in sys.argv:raise ValueError('--quality includes enhancement; omit --no-enhance.')
if ENHANCE and not QUALITY:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from upscale import upscale, _up   # remix narration + sfx onto the existing video
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from grade import grade, crisp, restore
from quality_color import finish, settings as color_settings
COLOR_STRENGTH=float(os.environ.get('RECAP_COLOR_STRENGTH','0.6'))
P = json.load(open(f"final/ch{ch}/panels.json", encoding="utf-8"))
if "--shots" in sys.argv: P = P[:int(sys.argv[sys.argv.index("--shots") + 1])]
TAGS = json.load(open("script/name_tags.json", encoding="utf-8")).get(str(ch), {}) if os.path.exists("script/name_tags.json") else {}
if not P or any(not p.get("t", "").strip() or "__NEEDS_LINE__" in p["t"] for p in P):
    raise ValueError("Every chapter needs complete, nonempty narration before rendering")
work = f"work2/quality-v3/ch{ch}" if QUALITY else f"work2/ch{ch}"
outdir = 'out/quality-v3' if QUALITY else 'out'
os.makedirs(work, exist_ok=True); os.makedirs(outdir, exist_ok=True); os.makedirs("tts", exist_ok=True)
if QUALITY:
    from quality_art import backend
    from runtime import voice_cache_key
    _sources = [Path(f"stage0/ch{ch}/panels/panel_{e['p']}.png") for e in json.load(open(f'script/ch{ch}.json',encoding='utf-8'))]
    _sources += [Path(__file__),Path(__file__).with_name('quality_art.py'),Path(__file__).with_name('native_motion.py'),Path(__file__).with_name('grade.py'),Path(__file__).with_name('quality_color.py'),Path(__file__).with_name('cugan.py'),Path(f'script/ch{ch}.json'),Path(FONT_B),Path(FONT_M)]
    _sig = hashlib.sha256(json.dumps(P,sort_keys=True).encode()+b''.join(hashlib.sha256(p.read_bytes()).digest() for p in _sources)+repr((VOICE,LANG,os.environ.get('RECAP_SPEED','1.2'),TAGS,color_settings(),'--native' in sys.argv,'--native-pairs' in sys.argv,'--no-pair' in sys.argv)).encode()).hexdigest()
    _sig = hashlib.sha256((_sig+repr(backend())+voice_cache_key()).encode()).hexdigest()
    _manifest = Path(work)/('stills_manifest.json' if STILLS else 'render_manifest.json')
    if '--resume' in sys.argv:
        if not _manifest.exists() or json.loads(_manifest.read_text()).get('signature') != _sig:
            raise ValueError('Resume refused: quality renderer, sources or narration changed.')
    _manifest.write_text(json.dumps({'signature':_sig,'complete':False,'shots':len(P),'profile':'quality-v3','enhancer':backend()[0],'source':'original PNG crops','color':color_settings()},indent=2))


def trim_silence(a, sr, thr=0.012, keep=0.03):
    """Cut the TTS engine's built-in lead/tail silence so shots join without dead air."""
    idx = np.where(np.abs(a) > thr)[0]
    if not len(idx): return a
    k = int(keep * sr)
    return a[max(0, idx[0] - k): min(len(a), idx[-1] + k)]


def ease(t):
    t = min(max(t, 0.0), 1.0)
    s = (1 - math.cos(math.pi * t)) / 2           # ease in-out
    return 0.3 * t + 0.7 * s                       # keep a little constant drift so it never "stops"


# ---------------------------------------------------------------- camera moves
TALL_MOVES = ["pan_down", "pan_up", "zoom_in", "zoom_out", "zoom_pan"]
FIT_MOVES = ["zoom_in", "zoom_out", "drift_lr", "drift_rl", "drift_up", "drift_down", "push_drift"]


FAMILY = {"pan_down": "vert", "pan_up": "vert", "zoom_pan": "vert", "drift_up": "vert", "drift_down": "vert",
          "zoom_in": "zin", "push_drift": "zin", "zoom_out": "zout", "drift_lr": "horiz", "drift_rl": "horiz"}
WEIGHT = {"pan_down": 0.7, "pan_up": 0.6, "zoom_pan": 0.5, "drift_up": 0.5, "drift_down": 0.5,
          "zoom_in": 1.2, "zoom_out": 1.2, "push_drift": 0.9, "drift_lr": 1.0, "drift_rl": 1.0}


def pick_moves(shapes):
    """Mixed moves: never the same move twice in a row, never two of the same family
    (e.g. two vertical scrolls) back to back."""
    rng = random.Random(1000 + ch)
    out = []
    for tall in shapes:
        pool = list(TALL_MOVES if tall else FIT_MOVES)
        weights = [WEIGHT[m] for m in pool]
        m = pool[0]
        for _ in range(80):
            m = rng.choices(pool, weights)[0]
            if out and (m == out[-1] or FAMILY[m] == FAMILY[out[-1]]):
                continue
            break
        out.append(m)
    return out


def camera(move, fw, fh, u):
    """Return (zoom, focus_x, focus_y) in base-image pixels at progress u (0..1)."""
    e = ease(u)
    cx, cy = fw / 2, fh / 2
    fit = min(H * 0.94 / fh, W * 0.9 / fw)        # whole panel visible
    if move == 'fit_zoom':
        return fit * (1 + .035 * e), cx, cy

    def clamp_y(z, fy):
        half = H / (2 * z)
        return cy if fh * z <= H else min(max(fy, half), fh - half)   # fits on screen: stay centred, never slide around

    def clamp_x(z, fx):
        half = W / (2 * z)
        return cx if fw * z <= W else min(max(fx, half), fw - half)

    if move == "pan_down":
        z = 1.0; fy = H / 2 + (fh - H) * e
    elif move == "pan_up":
        z = 1.0; fy = fh - H / 2 - (fh - H) * e
    elif move == "zoom_in":
        if fh > H:   # start on the whole panel, push in to its upper-middle
            z = fit + (1.0 - fit) * e; fy = cy     # zoom about a fixed point: no drift
        else:
            z = 1.0 + 0.14 * e; fy = cy
    elif move == "zoom_out":
        if fh > H:
            z = 1.0 + (fit - 1.0) * e; fy = cy
        else:
            z = 1.14 - 0.14 * e; fy = cy
    elif move == "zoom_pan":   # slightly tight, travelling down
        z = 1.06 + 0.06 * e; fy = H / (2 * z) + (fh - H / z) * e
    elif move == "drift_lr":
        z = 1.08 + 0.08 * e; return z, clamp_x(z, cx - fw * 0.05 + fw * 0.10 * e), clamp_y(z, cy)
    elif move == "drift_rl":
        z = 1.08 + 0.08 * e; return z, clamp_x(z, cx + fw * 0.05 - fw * 0.10 * e), clamp_y(z, cy)
    elif move == "drift_up":
        z = 1.08 + 0.08 * e; fy = cy + fh * 0.06 - fh * 0.12 * e
    elif move == "drift_down":
        z = 1.08 + 0.08 * e; fy = cy - fh * 0.06 + fh * 0.12 * e
    elif move == "push_drift":
        z = 1.0 + 0.12 * e; return z, clamp_x(z, cx - fw * 0.04 + fw * 0.08 * e), clamp_y(z, cy)
    else:
        z, fy = 1.0, cy
    return z, clamp_x(z, cx), clamp_y(z, fy)


def draw_fg(frame, fg, z, fx, fy):
    """Paste fg onto frame with zoom z so that image point (fx, fy) sits at screen centre."""
    fw, fh = fg.size
    x0 = (0 - fx) * z + W / 2; y0 = (0 - fy) * z + H / 2
    x1 = x0 + fw * z;           y1 = y0 + fh * z
    bx0, by0 = max(0, math.floor(x0)), max(0, math.floor(y0))
    bx1, by1 = min(W, math.ceil(x1)), min(H, math.ceil(y1))
    if bx1 <= bx0 or by1 <= by0:
        return
    inv = 1 / z
    data = (inv, 0, (bx0 - W / 2) * inv + fx, 0, inv, (by0 - H / 2) * inv + fy)
    if fg.mode == "RGB":
        # fast path: visible box is fully covered by the panel, no alpha needed
        patch = fg.transform((bx1 - bx0, by1 - by0), Image.AFFINE, data, resample=Image.BICUBIC if QUALITY else Image.BILINEAR)
        frame.paste(patch, (bx0, by0))
    else:
        patch = fg.transform((bx1 - bx0, by1 - by0), Image.AFFINE, data, resample=Image.BICUBIC, fillcolor=(0, 0, 0, 0))
        frame.paste(patch, (bx0, by0), patch)


# ---------------------------------------------------------------- name cards
SHADOW_PAD = 80
def make_shadow(w, h, blur=28, alpha=240, dy=12):
    """Soft drop shadow behind a panel (same size as the panel plus padding)."""
    sh = Image.new("L", (w + 2 * SHADOW_PAD, h + 2 * SHADOW_PAD), 0)
    sh.paste(alpha, (SHADOW_PAD, SHADOW_PAD + dy, SHADOW_PAD + w, SHADOW_PAD + h + dy))
    return sh.filter(ImageFilter.GaussianBlur(blur))


def draw_shadow(frame, sh, z, fx, fy):
    """Darken the frame under the panel's shadow using the panel's camera transform."""
    fx, fy = fx + SHADOW_PAD, fy + SHADOW_PAD
    fw, fh = sh.size
    x0 = (0 - fx) * z + W / 2; y0 = (0 - fy) * z + H / 2
    bx0, by0 = max(0, math.floor(x0)), max(0, math.floor(y0))
    bx1, by1 = min(W, math.ceil(x0 + fw * z)), min(H, math.ceil(y0 + fh * z))
    if bx1 <= bx0 or by1 <= by0:
        return
    inv = 1 / z
    data = (inv, 0, (bx0 - W / 2) * inv + fx, 0, inv, (by0 - H / 2) * inv + fy)
    patch = sh.transform((bx1 - bx0, by1 - by0), Image.AFFINE, data, resample=Image.BILINEAR)
    frame.paste((0, 0, 0), (bx0, by0, bx1, by1), patch)


def make_card(name, sub):
    fb, fm = ImageFont.truetype(FONT_B, 56), ImageFont.truetype(FONT_M, 28)
    tw = max(fb.getbbox(name.upper())[2], fm.getbbox(sub)[2])
    cw, chh = tw + 90, 150
    card = Image.new("RGBA", (cw + 20, chh + 20), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle((10, 10, 10 + cw, 10 + chh), 10, fill=(8, 10, 16, 205))
    d.rectangle((10, 10, 20, 10 + chh), fill=(224, 60, 60, 255))           # red accent bar
    d.text((48, 22), name.upper(), font=fb, fill=(255, 255, 255, 255))
    d.line((48, 98, 48 + min(tw, 260), 98), fill=(224, 180, 76, 255), width=3)
    d.text((48, 106), sub, font=fm, fill=(224, 180, 76, 255))
    return card


CARD_LEN, CARD_IN, CARD_OUT = 3.4, 0.5, 0.55


def draw_card(frame, card, t, seed):
    """Glitch in (RGB split + slice jitter), hold, then fade/slide out."""
    if t < 0 or t > CARD_LEN:
        return
    rng = random.Random(seed * 1000 + int(t * FPS))
    x, y = 70, H - card.height - 70
    alpha = 1.0
    c = card
    if t < CARD_IN:
        k = 1 - t / CARD_IN                                        # glitch strength 1 -> 0
        alpha = min(1.0, t / (CARD_IN * 0.5))
        r, g, b, a = c.split()
        sh = int(18 * k)
        c = Image.merge("RGBA", (r.transform(c.size, Image.AFFINE, (1, 0, -sh, 0, 1, 0)), g,
                                 b.transform(c.size, Image.AFFINE, (1, 0, sh, 0, 1, 0)), a))
        if k > 0.15:                                               # horizontal slice tears
            c = c.copy()
            for _ in range(int(6 * k) + 1):
                sy = rng.randrange(0, c.height - 12); hgt = rng.randrange(4, 16)
                band = c.crop((0, sy, c.width, sy + hgt))
                c.paste((0, 0, 0, 0), (0, sy, c.width, sy + hgt))
                c.paste(band, (rng.randint(-30, 30) * int(k * 2 + 1) // 2, sy))
        x += int(-40 * k * k)
    elif t > CARD_LEN - CARD_OUT:
        k = (t - (CARD_LEN - CARD_OUT)) / CARD_OUT
        alpha = 1 - k
        x -= int(30 * k * k)
    if alpha < 1:
        a = c.getchannel("A").point(lambda v: int(v * alpha))
        c = c.copy(); c.putalpha(a)
    frame.paste(c, (x, y), c)



# ---------------------------------------------------------------- sound effects
SFX_GAIN = 0.10      # peak level of the glitch sound (narration peaks around 0.6-0.9) - keep it subtle


def glitch_sfx(sr, seed):
    """Short (~0.45s) digital glitch: bit-crushed noise bursts and square-wave blips, quick fade."""
    rng = np.random.default_rng(seed)
    out, total = [], int(0.45 * sr)
    while sum(len(x) for x in out) < total:
        n = int(rng.uniform(0.015, 0.05) * sr)
        kind = rng.choice(["noise", "tone", "gap"], p=[0.45, 0.4, 0.15])
        t = np.arange(n) / sr
        if kind == "noise":
            seg = rng.uniform(-1, 1, n)
            hold = int(rng.integers(3, 12))                      # sample-and-hold = crunchy
            seg = np.repeat(seg[::hold], hold)[:n]
        elif kind == "tone":
            f = rng.uniform(250, 1800)
            seg = np.sign(np.sin(2 * np.pi * f * t)) * 0.7
        else:
            seg = np.zeros(n)
        seg = np.round(seg * 6) / 6                              # bit-crush
        env = np.minimum(1, np.minimum(t / 0.003, (n / sr - t) / 0.003))
        out.append(seg * env * rng.uniform(0.5, 1.0))
    x = np.concatenate(out)[:total]
    fade = np.linspace(1, 0.15, total) ** 1.5                    # strongest at the start, tails off
    return (x * fade * SFX_GAIN).astype("float32")

# ---------------------------------------------------------------- build shots
# ---- voice: read whole sentences in one go (no restarts/glitches between shots), then cut the
# continuous audio into per-shot pieces at the quietest point near each shot's share of the text
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chunks import make_chunks, chunk_text, wav_path, SPEED
_kok = None
def chunk_audio(text):
    global _kok
    path = wav_path(text)
    if not os.path.exists(path):
        if _kok is None:
            from kokoro_onnx import Kokoro
            _kok = Kokoro(*voice_files())
        a, r = _kok.create(text, voice=VOICE, speed=SPEED, lang=LANG)
        sf.write(path + ".tmp.wav", a, r); os.replace(path + ".tmp.wav", path)
    return sf.read(path, dtype="float32")
SHOT_AUDIO = {}
for c in make_chunks(P):
    a, sr0 = chunk_audio(chunk_text(P, c))
    a = trim_silence(a, sr0, thr=0.006, keep=0.06).copy()
    # squeeze long internal pauses (Kokoro pauses at punctuation) down to MAXP seconds
    MAXP = 0.13; win = int(0.01 * sr0)
    env0 = np.convolve(np.abs(a), np.ones(win) / win, "same"); quiet = env0 < 0.004
    keep = np.ones(len(a), bool); i0 = None
    for i in range(len(a) + 1):
        q = i < len(a) and quiet[i]
        if q and i0 is None: i0 = i
        elif not q and i0 is not None:
            L = i - i0; m = int(MAXP * sr0)
            if L > m: keep[i0 + m // 2: i - m // 2] = False
            i0 = None
    a = a[keep].copy()
    fi, fo = int(0.008 * sr0), int(0.03 * sr0)
    a[:fi] *= np.linspace(0, 1, fi); a[-fo:] *= np.linspace(1, 0, fo)
    env = np.convolve(np.abs(a), np.ones(int(0.02 * sr0)) / int(0.02 * sr0), "same")
    lens = [len(P[i]["t"]) + 1 for i in c]; tot = sum(lens); cuts = [0]; acc = 0
    for L in lens[:-1]:
        acc += L; tgt = int(len(a) * acc / tot); w = int(0.4 * sr0)
        lo, hi = max(cuts[-1] + int(0.3 * sr0), tgt - w), min(len(a) - int(0.3 * sr0), tgt + w)
        cuts.append(lo + int(np.argmin(env[lo:hi])) if hi > lo else max(cuts[-1] + 1, min(tgt, len(a) - 1)))
    cuts.append(len(a))
    end_gap = 0.10 if P[c[-1]]["t"].rstrip()[-1:] in ".!?" else 0.03
    for j, i in enumerate(c):
        seg = a[cuts[j]:cuts[j + 1]]
        if j == len(c) - 1: seg = np.concatenate([seg, np.zeros(int(end_gap * sr0), "float32")])
        SHOT_AUDIO[i] = seg

shots = []
for pi, p in enumerate(P):
    a = SHOT_AUDIO[pi]; wav = None
    _c0 = sum(len(SHOT_AUDIO[k]) for k in range(pi)); _c1 = _c0 + len(a)
    nfr = max(1, math.ceil(_c1 / sr0 * FPS) - math.ceil(_c0 / sr0 * FPS))
    im = Image.open(f"final/ch{ch}/{p['file']}").convert("RGB")
    s = min(MAX_S, max(FG_W / im.width, min(1150 / im.width, 650 / im.height)))
    logical_w,logical_h=round(im.width*s),round(im.height*s)
    peak=max(1.2,min(H*.94/logical_h,W*.9/logical_w)*1.035) if p.get('camera')=='fit_zoom' else 1.2
    hr=math.ceil(peak) if QUALITY else 1
    if QUALITY:
        from quality_art import prepare
        im,s=prepare(ch,p['n'],s,peak_zoom=peak)
    _dn = 0 if QUALITY else int(os.environ.get("DENOISE", "5")); _ps = 0 if QUALITY else float(os.environ.get("PRESHARP", "0.4"))
    _prepkey = hashlib.sha256(open(f"final/ch{ch}/{p['file']}","rb").read()+f"|denoise-v1|{_dn}|{_ps}".encode()).hexdigest()[:20]
    if QUALITY: _prepkey = hashlib.sha256(im.tobytes()+repr(im.size).encode()).hexdigest()[:20]
    _preppath = f"{work}/prepared_{_prepkey}.png"
    if os.path.exists(_preppath):
        im = Image.open(_preppath).convert("RGB")
    else:
        if _dn:
            import cv2
            cv2.setNumThreads(2)
            im = Image.fromarray(cv2.cvtColor(cv2.fastNlMeansDenoisingColored(cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR), None, _dn, _dn, 5, 15), cv2.COLOR_BGR2RGB))
        if _ps: im = crisp(im, amount=_ps, radius=0.8, thresh=2)
        im.save(_preppath + ".tmp.png"); os.replace(_preppath + ".tmp.png", _preppath)
    if ENHANCE and not QUALITY and s > 1.5:   # Legacy mode; quality profile accounts for peak motion enlargement.
        key = hashlib.md5(open(f"final/ch{ch}/{p['file']}","rb").read()+f"|{_dn}|{_ps}".encode()).hexdigest()[:12]   # keyed by content, so re-crops never reuse a stale upscale
        cpath = f"{work}/upb_{key}.png"; c6 = f"{work}/up6_{key}.png"
        if os.environ.get("UPMODE") == "av3" and not os.path.exists(cpath):   # fast mode: animevideov3 only
            cpath = f"{work}/upa_{key}.png"
            if not os.path.exists(cpath): _up(im, "av3").save(cpath + ".tmp.png"); os.replace(cpath + ".tmp.png", cpath)
        if not os.path.exists(cpath):   # 60% anime_6B + 40% animevideov3 blend (reuses a cached 6B pass)
            u6 = Image.open(c6).convert("RGB") if os.path.exists(c6) else _up(im, "anime6b")
            Image.blend(u6, _up(im, "av3"), 0.4).save(cpath + ".tmp.png"); os.replace(cpath + ".tmp.png", cpath)
        big = Image.open(cpath).convert("RGB")
        s = s * im.width / big.width; im = big
    fg = im.resize((logical_w*hr,logical_h*hr),Image.Resampling.LANCZOS) if QUALITY else crisp(grade(restore(im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)), strength=float(os.environ.get("GRADE", "0.6"))), amount=float(os.environ.get("FINCRISP", "0.2")), thresh=4).convert("RGB")
    if QUALITY:fg=finish(fg,p.get('color'))
    cs = max(W / im.width, H / im.height)
    bg = im.resize((int(im.width * cs) + 2, int(im.height * cs) + 2), Image.BILINEAR)
    bx, by = (bg.width - W) // 2, (bg.height - H) // 2
    bg = ImageEnhance.Brightness(bg.crop((bx, by, bx + W, by + H)).filter(ImageFilter.GaussianBlur(40))).enhance(0.42)
    shots.append(dict(p=p, wav=wav, audio=a, nfr=nfr, fg=fg, bg=bg, tall=logical_h > H, sh=make_shadow(logical_w, logical_h),quality=QUALITY,fw=logical_w,fh=logical_h,hr=hr))
moves = pick_moves([s["tall"] for s in shots])
for i,s in enumerate(shots):
    if s['p'].get('camera') == 'fit_zoom': moves[i]='fit_zoom'

# name cards start shortly after their shot begins (global frame index)
# if a tagged panel was cut, the card moves to the next remaining shot
srcs = [s["p"]["src"] for s in shots]
TAGMAP = {}
for k, v in sorted(TAGS.items()):
    j = next((i for i, x in enumerate(srcs) if x == k), None)
    if j is None:
        j = next((i for i, x in enumerate(srcs) if x >= k), None)
    if j is not None: TAGMAP.setdefault(j, v)
cards, g = [], 0
for i, s in enumerate(shots):
    tag = TAGMAP.get(i)
    if tag and not any(c[2] == tag[0] for c in cards):
        cards.append((g + int(0.4 * FPS), make_card(*tag), tag[0], i))
    g += s["nfr"]

print("moves:", " ".join(f"{s['p']['n']}:{m}" for s, m in zip(shots, moves)), flush=True)

# ---------------------------------------------------------------- pairing
# two short/wide shots can share the screen side by side (gap between them),
# each doing the opposite move of the other while both lines are read.
SLOT_W, SLOT_H, GAP = 820, 930, 110
NO_PAIR = "--no-pair" in sys.argv
def pair_ok(a, b):
    for x in (a, b):
        ar = x["p"]["h"] / x["p"]["w"]
        if ar > 1.45 or ar < 0.33: return False
    if a["nfr"] + b["nfr"] > 10 * FPS: return False
    return a["p"]["src"] == b["p"]["src"] or (a["nfr"] < 4.5 * FPS and b["nfr"] < 4.5 * FPS)
units, i, lastpair = [], 0, -9
while i < len(shots):
    if not NO_PAIR and i + 1 < len(shots) and pair_ok(shots[i], shots[i + 1]) and len(units) - lastpair >= 3:
        units.append([i, i + 1]); lastpair = len(units) - 1; i += 2
    else:
        units.append([i]); i += 1
prng = random.Random(500 + ch)
for u in units:
    if len(u) == 2:
        for k in u:
            fg = shots[k]["fg"]; hr=shots[k]["hr"]; sc = min(SLOT_W / shots[k]["fw"], SLOT_H / shots[k]["fh"])
            shots[k]["pfg"] = fg.resize((round(fg.width * sc), round(fg.height * sc)), Image.LANCZOS).convert("RGBA")
            shots[k]["pw"],shots[k]["ph"]=shots[k]["pfg"].width/hr,shots[k]["pfg"].height/hr
            shots[k]["psh"] = make_shadow(round(shots[k]["pw"]),round(shots[k]["ph"]))
        shots[u[0]]["pmode"] = (prng.choice(["vert", "zoom"]), prng.random() < 0.5)
print("pairs:", [tuple(shots[k]["p"]["n"] for k in u) for u in units if len(u) == 2], flush=True)

def draw_at(frame, img, cx, cy, z):
    draw_fg(frame, img, z, (W / 2 - cx) / z + img.width / 2, (H / 2 - cy) / z + img.height / 2)

def unit_frame(u, f, nfr):
    s0 = shots[u[0]]
    if len(u) == 1:
        frame = s0["bg"].copy()
        z, fx, fy = camera(moves[u[0]], s0["fw"], s0["fh"], f / max(1, nfr - 1))
        draw_shadow(frame, s0["sh"], z, fx, fy)
        draw_fg(frame, s0["fg"], z/s0["hr"], fx*s0["hr"], fy*s0["hr"]); return frame
    e = ease(f / max(1, nfr - 1)); mode, flip = s0["pmode"]
    frame = s0["bg"].copy()
    for side, k in enumerate(u):
        img = shots[k]["pfg"]; cx = W / 2 + (1 if side else -1) * (GAP / 2 + SLOT_W / 2)
        sgn = 1 if (side == 0) != flip else -1
        if mode == "vert":
            z = 1.0; cy = H / 2 + sgn * 26 * (1 - 2 * e)
        else:
            z = 1.0 + 0.07 * (e if sgn > 0 else 1 - e); cy = H / 2
        draw_shadow(frame, shots[k]["psh"], z, (W / 2 - cx) / z + shots[k]["pw"] / 2, (H / 2 - cy) / z + shots[k]["ph"] / 2)
        draw_at(frame, img, cx, cy, z/shots[k]["hr"])
    return frame

# ---------------------------------------------------------------- render
clips, prev_last, gframe = [], None, 0
for u in (units if not AUDIO_ONLY else []):
    s = shots[u[0]]; n = s["p"]["n"]; nfr = sum(shots[k]["nfr"] for k in u)
    tagname = moves[u[0]] if len(u) == 1 else "pair-" + s["pmode"][0]
    clip = f"{work}/{n:03d}{'p' if len(u) == 2 else ''}.mp4"; clips.append(clip)
    if "--resume" in sys.argv and not STILLS and os.path.exists(clip):
        prev_last = unit_frame(u, nfr - 1, nfr); gframe += nfr; continue
    active_card = any(start < gframe+nfr and start+CARD_LEN*FPS > gframe for start, *_ in cards)
    if '--native-pairs' in sys.argv and not STILLS and len(u)==2 and not active_card:
        from native_motion import render_pair
        tmp=clip.replace('.mp4','.tmp.mp4')
        render_pair([shots[k] for k in u],nfr,prev_last,tmp)
        os.replace(tmp,clip)
        prev_last=unit_frame(u,nfr-1,nfr);gframe+=nfr
        print(f'#{n} native-{tagname} {nfr/FPS:.1f}s',flush=True)
        continue
    if "--native" in sys.argv and not STILLS and len(u)==1 and not active_card:
        from native_motion import render as native_render
        tmp = clip.replace(".mp4", ".tmp.mp4")
        native_render(s, moves[u[0]], nfr, prev_last, tmp)
        os.replace(tmp, clip)
        prev_last = unit_frame(u, nfr-1, nfr); gframe += nfr
        print(f"#{n} native-{tagname} {nfr / FPS:.1f}s", flush=True)
        continue
    if STILLS:
        os.makedirs(f"{work}/stills", exist_ok=True)
        targets = {0, nfr // 2, nfr - 1}
    else:
        tmp = clip.replace(".mp4", ".tmp.mp4")
        enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                                "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                                "-crf", "16", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for f in range(nfr):
        if STILLS and f not in targets:
            continue
        frame = unit_frame(u, f, nfr)
        if prev_last is not None and f < XFADE:
            frame = Image.blend(prev_last, frame, (f + 1) / (XFADE + 1))
        clean = frame
        for start, card, _, idx in cards:
            if start <= gframe + f < start + CARD_LEN * FPS:
                frame = frame.copy() if frame is clean else frame
                draw_card(frame, card, (gframe + f - start) / FPS, idx)
        if STILLS:
            frame.save(f"{work}/stills/{n:03d}_{f:04d}_{tagname}.jpg", quality=97 if QUALITY else 85, subsampling=0 if QUALITY else -1)
        else:
            enc.stdin.write(frame.tobytes())
        if f == nfr - 1:
            prev_last = clean
    if not STILLS:
        enc.stdin.close(); enc.wait()
        if enc.returncode:
            sys.exit(f"encode failed on shot {n}")
        os.replace(tmp, clip)
        print(f"#{n} {tagname} {nfr / FPS:.1f}s", flush=True)
    else:
        prev_last = unit_frame(u, nfr - 1, nfr)
    gframe += nfr

if STILLS:
    sys.exit(0)

sr = sr0   # continuous narration: no per-shot padding (it caused tiny dropouts mid-sentence)
mix = np.concatenate([s["audio"] for s in shots])
_tot = sum(s["nfr"] for s in shots) * sr // FPS
mix = np.pad(mix, (0, max(0, _tot - len(mix))))[:_tot]
for start, _, name, idx in cards:                              # glitch sound with each name card
    fx = glitch_sfx(sr, 77 + idx); a0 = start * sr // FPS
    mix[a0:a0 + len(fx)] += fx[:max(0, len(mix) - a0)]
sf.write(f"{work}/narration.wav", np.clip(mix, -1, 1), sr)
if AUDIO_ONLY:
    clips = [f"{work}/{shots[u[0]]['p']['n']:03d}{'p' if len(u) == 2 else ''}.mp4" for u in units]
    gframe = sum(s["nfr"] for s in shots)
with open(f"{work}/video.txt", "w", encoding="utf-8") as fl:
    fl.writelines(concat_line(c) for c in clips)


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stderr[-1500:])


run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", f"{work}/video.txt", "-c", "copy", f"{work}/video.mp4"])
run(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{work}/video.mp4", "-i", f"{work}/narration.wav", "-map", "0:v", "-map", "1:a",
     "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-movflags", "+faststart", "-shortest", f"{outdir}/ch{ch}.tmp.mp4"])
os.replace(f"{outdir}/ch{ch}.tmp.mp4", f"{outdir}/ch{ch}.mp4")
if QUALITY:
    _state=json.loads(_manifest.read_text());_state.update(complete=True,frames=gframe,duration=gframe/FPS)
    _manifest.write_text(json.dumps(_state,indent=2))
print(f"ch{ch} done: {gframe / FPS / 60:.1f} min", flush=True)
