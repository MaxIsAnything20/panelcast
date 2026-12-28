"""Fast-paced cold-open renderer.
- each narration line can show several panels; panel time = line audio split evenly
- panels fill the screen height, sit on a blurred copy of themselves with a soft drop shadow
- energetic camera (quick ease-out push/pull), entry 'pop' on every new panel
- mixed transitions: hard cut, slide/push, zoom-blur, white flash, glitch
- synced SFX: whoosh (slide/zoom), impact boom (+flash, shake), glitch zap
usage: INTRO=intro_<name> python3 tools/render_intro_hr.py [--frames]  -> out/$INTRO.mp4
"""
import os, sys, json, math, random, subprocess
import numpy as np, soundfile as sf
from PIL import Image, ImageFilter, ImageEnhance, ImageChops
sys.path.insert(0, 'tools'); sys.path.insert(0, 'script')
import importlib; NAME=os.environ.get('INTRO','intro2'); S=importlib.import_module(NAME).S
from grade import grade, crisp, restore
from runtime import voice_files, VOICE, SPEED, LANG
import cv2

W, H, FPS = 1920, 1080, 30
STILLS = '--frames' in sys.argv
rng = random.Random(7)
work = 'work3_'+NAME; os.makedirs(work, exist_ok=True); os.makedirs('out', exist_ok=True); os.makedirs('tts', exist_ok=True)


# ------------------------------------------------------------------ voice
def wav_for(text):
    import hashlib
    p = 'tts/c_' + hashlib.md5((text + '|' + str(SPEED)).encode()).hexdigest()[:12] + '.wav'
    if not os.path.exists(p):
        from kokoro_onnx import Kokoro
        k = Kokoro(*voice_files())  # voices/ in the project, or $RECAP_VOICES
        a, r = k.create(text, voice=VOICE, speed=SPEED, lang=LANG)
        sf.write(p, a, r)
    return sf.read(p, dtype='float32')

def trim(a, sr, thr=0.006, keep=0.05):
    i = np.where(np.abs(a) > thr)[0]
    return a if not len(i) else a[max(0, i[0] - int(keep * sr)): i[-1] + int(keep * sr)]

# sentence chunks read in one go, then cut back into lines at the quietest point
lines = [t for _, t in S]
chunks, cur = [], []
for i, t in enumerate(lines):
    cur.append(i)
    if t.rstrip()[-1:] in '.!?' or sum(len(lines[j].split()) for j in cur) > 40:
        chunks.append(cur); cur = []
if cur: chunks.append(cur)
LINE_AUDIO = {}
for c in chunks:
    a, sr = wav_for(' '.join(lines[i] for i in c)); a = trim(a, sr).copy()
    a[:int(.008 * sr)] *= np.linspace(0, 1, int(.008 * sr)); a[-int(.03 * sr):] *= np.linspace(1, 0, int(.03 * sr))
    env = np.convolve(np.abs(a), np.ones(int(.02 * sr)) / int(.02 * sr), 'same')
    lens = [len(lines[i]) + 1 for i in c]; tot = sum(lens); cuts = [0]; acc = 0
    for L in lens[:-1]:
        acc += L; tg = int(len(a) * acc / tot); w = int(.35 * sr)
        lo, hi = max(cuts[-1] + int(.3 * sr), tg - w), min(len(a) - int(.3 * sr), tg + w)
        cuts.append(lo + int(np.argmin(env[lo:hi])) if hi > lo else tg)
    cuts.append(len(a))
    for j, i in enumerate(c):
        seg = a[cuts[j]:cuts[j + 1]]
        if j == len(c) - 1:
            seg = np.concatenate([seg, np.zeros(int((0.14 if lines[i].rstrip()[-1:] in '.!?' else 0.03) * sr), 'float32')])
        LINE_AUDIO[i] = seg
SR = sr

# ------------------------------------------------------------------ shots
def _old_grade(im):
    a = np.asarray(im, dtype=np.float32) / 255
    a = a + 0.12 * (a - .5) * (1 - np.abs(2 * a - 1))
    l = (.299 * a[..., 0] + .587 * a[..., 1] + .114 * a[..., 2])[..., None]
    a = l + (a - l) * (1.25 - .12 * l); a[..., 0] *= 1.02
    return Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8))

SHADOW_PAD = 80
def make_shadow(w, h):
    sh = Image.new('L', (w + 2 * SHADOW_PAD, h + 2 * SHADOW_PAD), 0)
    sh.paste(240, (SHADOW_PAD, SHADOW_PAD + 12, SHADOW_PAD + w, SHADOW_PAD + h + 12))
    return sh.filter(ImageFilter.GaussianBlur(28))

shots = []
for li, (imgs, t) in enumerate(S):
    nfr_line = max(len(imgs) * 12, math.ceil(len(LINE_AUDIO[li]) / SR * FPS))
    base, extra = divmod(nfr_line, len(imgs))
    for k, key in enumerate(imgs):
        imp = key.endswith('!'); key = key.rstrip('!'); c, n = key.split('@')[0].split('/')
        im = Image.open(f'{work}/up/{c}_{n}.png').convert('RGB')
        s = min(W / im.width, H / im.height)
        if im.width * s < W * 0.62 and im.height / im.width < 0.9:  # landscape-ish: fill width
            s = W / im.width
        im = Image.fromarray(cv2.cvtColor(cv2.fastNlMeansDenoisingColored(cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR), None, 5, 5, 5, 15), cv2.COLOR_BGR2RGB))
        im = crisp(im, amount=0.4, radius=0.8, thresh=2)
        fg = crisp(grade(restore(im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)), strength=0.6), amount=0.2, thresh=4).convert('RGB')
        cs = max(W / im.width, H / im.height)
        bg = im.resize((int(im.width * cs) + 2, int(im.height * cs) + 2), Image.BILINEAR)
        bx, by = (bg.width - W) // 2, (bg.height - H) // 2
        bg = ImageEnhance.Brightness(bg.crop((bx, by, bx + W, by + H)).filter(ImageFilter.GaussianBlur(36))).enhance(0.5)
        shots.append(dict(key=key, imp=imp, fg=fg, sh=make_shadow(fg.width, fg.height), bg=bg,
                          nfr=base + (1 if k < extra else 0), line=li, first=(k == 0)))

# camera move per shot (zoom in place; vertical travel only inside panels taller than the screen)
MOVES = ['push', 'pull', 'push_up', 'push_down']
last = None
for s in shots:
    m = rng.choice([x for x in MOVES if x != last]); s['move'] = m; last = m

# transitions INTO each shot (index 0 has none)
POOL = ['cut', 'cut', 'slide', 'zoomblur', 'glitch', 'flash', 'slide_v']
lastt = None
for i, s in enumerate(shots):
    if i == 0: s['tr'] = 'none'; continue
    if s['imp']: s['tr'] = 'flash'
    else:
        tr = rng.choice([x for x in POOL if x != lastt or x == 'cut']); s['tr'] = tr
    s['dir'] = rng.choice([-1, 1]); lastt = s['tr']
TLEN = {'none': 0, 'cut': 0, 'slide': 7, 'slide_v': 7, 'zoomblur': 8, 'glitch': 5, 'flash': 5}


def ease_out(u):
    u = min(max(u, 0), 1); return 1 - (1 - u) ** 3

def cam(s, f):
    u = f / max(1, s['nfr'] - 1); e = ease_out(u)
    m = s['move']; fw, fh = s['fg'].size
    if m == 'push': z = 1.0 + 0.10 * e
    elif m == 'pull': z = 1.12 - 0.10 * e
    else: z = 1.12 + 0.04 * e
    fx, fy = fw / 2, fh / 2
    if m in ('push_up', 'push_down'):
        room = max(0, fh - H / z) / 2
        fy = fh / 2 + (room * (1 - 2 * e) if m == 'push_up' else -room * (1 - 2 * e)) * 0.8
    if s['tr'] == 'cut' and f < 6:           # entry pop on hard cuts
        z *= 1 + 0.05 * (1 - f / 6) ** 2
    if s['imp']:
        t = f / FPS; amp = 18 * max(0, 1 - t / 0.5)
        fx += amp * math.sin(t * 73) / z; fy += amp * math.cos(t * 59) / z
        z *= 1 + 0.06 * max(0, 1 - f / 5)
    return z, fx, fy

def place(frame, img, z, fx, fy, mask=None):
    fw, fh = img.size
    x0 = W / 2 - fx * z; y0 = H / 2 - fy * z
    bx0, by0 = max(0, math.floor(x0)), max(0, math.floor(y0))
    bx1, by1 = min(W, math.ceil(x0 + fw * z)), min(H, math.ceil(y0 + fh * z))
    if bx1 <= bx0 or by1 <= by0: return
    inv = 1 / z
    data = (inv, 0, (bx0 - x0) * inv, 0, inv, (by0 - y0) * inv)
    patch = img.transform((bx1 - bx0, by1 - by0), Image.AFFINE, data, resample=Image.BILINEAR)
    if mask is None: frame.paste(patch, (bx0, by0))
    else: frame.paste((0, 0, 0), (bx0, by0, bx0 + patch.width, by0 + patch.height), patch)

BLACK = None
def shot_frame(s, f):
    global BLACK
    f = min(f, s['nfr'] + 10)
    z, fx, fy = cam(s, f)
    fr = s['bg'].copy()
    if BLACK is None: BLACK = Image.new('RGB', (W + 400, H + 400), (0, 0, 0))
    # drop shadow (same transform, padded)
    place(fr, s['sh'], z, fx + SHADOW_PAD, fy + SHADOW_PAD, mask=True)
    place(fr, s['fg'], z, fx, fy)
    return fr

def shift(im, dx, dy):
    out = Image.new('RGB', (W, H), (0, 0, 0)); out.paste(im, (int(dx), int(dy))); return out

def hblur(im, k, vertical=False):
    if k < 2: return im
    a = np.asarray(im, dtype=np.float32); acc = np.zeros_like(a); n = 0
    for d in range(-k, k + 1, max(1, k // 3)):
        acc += np.roll(a, d, axis=0 if vertical else 1); n += 1
    return Image.fromarray((acc / n).astype(np.uint8))

def zoom_about(im, z):
    w, h = int(W * z), int(H * z); big = im.resize((w, h), Image.BILINEAR)
    return big.crop(((w - W) // 2, (h - H) // 2, (w - W) // 2 + W, (h - H) // 2 + H))

def transition(A, B, s, k):
    tr = s['tr']; T = TLEN[tr]; u = (k + 1) / (T + 1)
    if tr == 'slide' or tr == 'slide_v':
        e = 0.5 - 0.5 * math.cos(math.pi * u); d = s['dir']; v = tr == 'slide_v'
        L = H if v else W; off = e * L
        a = shift(A, 0, -d * off) if v else shift(A, -d * off, 0)
        b = shift(B, 0, d * (L - off)) if v else shift(B, d * (L - off), 0)
        m = Image.new('L', (W, H), 0)
        if v:
            y = int(L - off) if d > 0 else 0; m.paste(255, (0, y, W, y + int(off)) if d > 0 else (0, 0, W, int(off)))
        else:
            x = int(L - off) if d > 0 else 0; m.paste(255, (x, 0, x + int(off), H) if d > 0 else (0, 0, int(off), H))
        out = Image.composite(b, a, m)
        return hblur(out, int(40 * math.sin(math.pi * u)), vertical=v)
    if tr == 'zoomblur':
        za, zb = 1 + 0.35 * u, 1.35 - 0.35 * u
        a = zoom_about(A, za); b = zoom_about(B, zb); out = Image.blend(a, b, u)
        k1 = 1 + 0.04 * math.sin(math.pi * u)
        return Image.blend(out, zoom_about(out, k1), 0.5)
    if tr == 'flash':
        base = A if k < 1 else B
        return Image.blend(base, Image.new('RGB', (W, H), (255, 255, 255)), [0.55, 0.9, 0.6, 0.35, 0.15][min(k, 4)])
    if tr == 'glitch':
        base = A if k < 2 else B; r, g, b = base.split(); o = 18 * (1 - abs(2 * u - 1)) + 6
        out = Image.merge('RGB', (ImageChops.offset(r, int(o), 0), g, ImageChops.offset(b, -int(o), 0)))
        gr = random.Random(k * 31 + len(s['key']))
        for _ in range(7):
            y = gr.randrange(0, H - 40); hh = gr.randrange(10, 70); dx = gr.randint(-80, 80)
            band = (B if gr.random() < u else A).crop((0, y, W, y + hh))
            out.paste(band, (dx, y))
        return out
    return B

# ------------------------------------------------------------------ SFX (synthesised)
def whoosh(dur=0.42, up=True, seed=0):
    r = np.random.default_rng(seed); n = int(dur * SR); t = np.arange(n) / SR
    x = r.standard_normal(n).astype(np.float32)
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 2
    fc = (300 + 2600 * (t / dur if up else 1 - t / dur))
    y = np.zeros(n, np.float32); s1 = s2 = 0.0   # time-varying state-variable band-pass
    for i in range(n):
        f = 2 * math.sin(math.pi * fc[i] / SR); s1 += f * s2; s2 += f * (x[i] - s1 - 0.6 * s2); y[i] = s2
    y /= np.abs(y).max() + 1e-6
    return (y * env * 0.5).astype(np.float32)

def boom(seed=0):
    r = np.random.default_rng(seed); n = int(0.9 * SR); t = np.arange(n) / SR
    f = 95 * np.exp(-t * 4) + 38; ph = 2 * np.pi * np.cumsum(f) / SR
    sub = np.sin(ph) * np.exp(-t * 4.5)
    nz = r.standard_normal(n) * np.exp(-t * 25)
    nz = np.convolve(nz, np.ones(6) / 6, 'same')
    y = 0.9 * sub + 0.45 * nz
    return (y / np.abs(y).max() * 0.85).astype(np.float32)

def zap(seed=0):
    r = np.random.default_rng(seed); out = []; tot = int(0.22 * SR)
    while sum(len(o) for o in out) < tot:
        n = int(r.uniform(.01, .03) * SR); tt = np.arange(n) / SR
        seg = np.sign(np.sin(2 * np.pi * r.uniform(300, 2200) * tt)) if r.random() < .5 else np.repeat(r.uniform(-1, 1, n // 6 + 1), 6)[:n]
        out.append(seg * r.uniform(.4, 1))
    y = np.concatenate(out)[:tot]; return (y * np.linspace(1, .2, tot) * 0.35).astype(np.float32)

def shimmer(seed=0):
    r = np.random.default_rng(seed); n = int(0.35 * SR); t = np.arange(n) / SR
    x = r.standard_normal(n); x = x - np.convolve(x, np.ones(4) / 4, 'same')
    return (x * np.exp(-t * 9) * 0.35).astype(np.float32)

GAIN = {'whoosh': 0.32, 'boom': 0.55, 'zap': 0.30, 'shimmer': 0.22}

# ------------------------------------------------------------------ render
starts = []; g = 0
for s in shots: starts.append(g); g += s['nfr']
total = g
print(len(shots), 'shots', round(total / FPS, 1), 's', 'avg', round(total / FPS / len(shots), 2), flush=True)

if STILLS:
    os.makedirs(f'{work}/stills', exist_ok=True)
    for i, s in enumerate(shots):
        if i:
            T = TLEN[s['tr']]
            if T: transition(shot_frame(shots[i - 1], shots[i - 1]['nfr'] + T // 2), shot_frame(s, T // 2), s, T // 2).save(f'{work}/stills/{i:03d}_tr_{s["tr"]}.jpg', quality=85)
        shot_frame(s, s['nfr'] // 2).save(f'{work}/stills/{i:03d}_mid.jpg', quality=85)
    sys.exit()

enc = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                        '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', '-pix_fmt', 'yuv420p', f'{work}/video.mp4'],
                       stdin=subprocess.PIPE)
for i, s in enumerate(shots):
    T = TLEN[s['tr']]
    for f in range(s['nfr']):
        fr = shot_frame(s, f)
        if i and f < T:
            fr = transition(shot_frame(shots[i - 1], shots[i - 1]['nfr'] + f), fr, s, f)
        if i == len(shots) - 1 and f >= s['nfr'] - 10:
            fr = Image.blend(fr, Image.new('RGB', (W, H)), (f - (s['nfr'] - 10)) / 10)
        enc.stdin.write(fr.tobytes())
    if i % 10 == 0: print('shot', i, flush=True)
enc.stdin.close(); enc.wait()

# audio: narration + SFX
voice = np.concatenate([np.pad(LINE_AUDIO[li], (0, 0)) for li in range(len(S))])
mix = np.zeros(int(total / FPS * SR) + SR, np.float32)
# lay narration so each line starts at its first shot
for li in range(len(S)):
    j = next(i for i, s in enumerate(shots) if s['line'] == li)
    a0 = int(starts[j] / FPS * SR); seg = LINE_AUDIO[li]; mix[a0:a0 + len(seg)] += seg
for i, s in enumerate(shots):
    if not i: continue
    t0 = int(starts[i] / FPS * SR); tr = s['tr']
    if s['imp']: fx = [(boom(i), 'boom', -int(0.02 * SR)), (shimmer(i), 'shimmer', 0)]
    elif tr in ('slide', 'slide_v'): fx = [(whoosh(0.4, True, i), 'whoosh', -int(0.22 * SR))]
    elif tr == 'zoomblur': fx = [(whoosh(0.5, False, i), 'whoosh', -int(0.25 * SR))]
    elif tr == 'glitch': fx = [(zap(i), 'zap', 0)]
    elif tr == 'flash': fx = [(shimmer(i), 'shimmer', 0), (whoosh(0.3, True, i), 'whoosh', -int(0.15 * SR))]
    else: fx = []
    for y, kind, off in fx:
        a0 = max(0, t0 + off); mix[a0:a0 + len(y)] += y[:max(0, len(mix) - a0)] * GAIN[kind]
mix = mix[:int(total / FPS * SR)]
MUS = os.environ.get('INTRO_MUSIC')
if MUS and os.path.exists(MUS):
    subprocess.run(['ffmpeg','-y','-loglevel','error','-i',MUS,'-ac','1','-ar',str(SR),f'{work}/mus.wav'],check=True)
    m, _ = sf.read(f'{work}/mus.wav', dtype='float32'); n = len(mix)
    if len(m) < n: m = np.tile(m, n // len(m) + 1)
    m = m[:n] / (np.abs(m[:n]).max() + 1e-6)
    vo = np.zeros(n, np.float32)
    for li in range(len(S)):
        j = next(i for i, s in enumerate(shots) if s['line'] == li); a0 = int(starts[j] / FPS * SR); vo[a0:a0 + len(LINE_AUDIO[li])] = 1
    k = int(0.25 * SR); env = np.convolve(vo, np.ones(k) / k, 'same'); env = np.clip(env * 3, 0, 1)
    g = 0.30 - 0.19 * env
    fi, fo = int(0.3 * SR), int(1.5 * SR); g[:fi] *= np.linspace(0, 1, fi); g[-fo:] *= np.linspace(1, 0, fo)
    mix = mix + m * g * 0.5
sf.write(f'{work}/mix.wav', np.clip(mix, -1, 1), SR)
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{work}/video.mp4', '-i', f'{work}/mix.wav', '-map', '0:v', '-map', '1:a',
                '-c:v', 'copy', '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-shortest', f'out/{NAME}.mp4'], check=True)
print('done', round(total / FPS, 1), 's', flush=True)
