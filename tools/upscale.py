# AI x4 upscaler for manhwa panels: 60% RealESRGAN_x4plus_anime_6B (RRDBNet, 6 blocks, crisp line art)
# blended with 40% realesr-animevideov3 (keeps painted texture). Plain PyTorch CPU.
import os, sys, torch, torch.nn as nn, torch.nn.functional as F, numpy as np
from PIL import Image
torch.set_num_threads(max(1, os.cpu_count() or 2))
MODELS = os.environ.get("SR_MODELS", "models")

class RDB(nn.Module):
    def __init__(s, nf=64, gc=32):
        super().__init__()
        s.conv1 = nn.Conv2d(nf, gc, 3, 1, 1); s.conv2 = nn.Conv2d(nf + gc, gc, 3, 1, 1)
        s.conv3 = nn.Conv2d(nf + 2 * gc, gc, 3, 1, 1); s.conv4 = nn.Conv2d(nf + 3 * gc, gc, 3, 1, 1)
        s.conv5 = nn.Conv2d(nf + 4 * gc, nf, 3, 1, 1); s.l = nn.LeakyReLU(0.2, True)
    def forward(s, x):
        x1 = s.l(s.conv1(x)); x2 = s.l(s.conv2(torch.cat((x, x1), 1)))
        x3 = s.l(s.conv3(torch.cat((x, x1, x2), 1))); x4 = s.l(s.conv4(torch.cat((x, x1, x2, x3), 1)))
        return s.conv5(torch.cat((x, x1, x2, x3, x4), 1)) * 0.2 + x
class RRDB(nn.Module):
    def __init__(s, nf, gc=32):
        super().__init__(); s.rdb1, s.rdb2, s.rdb3 = RDB(nf, gc), RDB(nf, gc), RDB(nf, gc)
    def forward(s, x): return s.rdb3(s.rdb2(s.rdb1(x))) * 0.2 + x
class RRDBNet(nn.Module):
    def __init__(s, nb=6, nf=64):
        super().__init__()
        s.conv_first = nn.Conv2d(3, nf, 3, 1, 1); s.body = nn.Sequential(*[RRDB(nf) for _ in range(nb)])
        s.conv_body = nn.Conv2d(nf, nf, 3, 1, 1); s.conv_up1 = nn.Conv2d(nf, nf, 3, 1, 1)
        s.conv_up2 = nn.Conv2d(nf, nf, 3, 1, 1); s.conv_hr = nn.Conv2d(nf, nf, 3, 1, 1)
        s.conv_last = nn.Conv2d(nf, 3, 3, 1, 1); s.l = nn.LeakyReLU(0.2, True)
    def forward(s, x):
        f = s.conv_first(x); f = f + s.conv_body(s.body(f))
        f = s.l(s.conv_up1(F.interpolate(f, scale_factor=2, mode="nearest")))
        f = s.l(s.conv_up2(F.interpolate(f, scale_factor=2, mode="nearest")))
        return s.conv_last(s.l(s.conv_hr(f)))
class SRVGG(nn.Module):  # realesr-animevideov3 (texture half of the blend, and the fast fallback)
    def __init__(s, nf=64, nc=16):
        super().__init__()
        b = [nn.Conv2d(3, nf, 3, 1, 1), nn.PReLU(nf)]
        for _ in range(nc): b += [nn.Conv2d(nf, nf, 3, 1, 1), nn.PReLU(nf)]
        b += [nn.Conv2d(nf, 48, 3, 1, 1)]; s.body = nn.ModuleList(b); s.up = nn.PixelShuffle(4)
    def forward(s, x):
        o = x
        for m in s.body: o = m(o)
        return s.up(o) + F.interpolate(x, scale_factor=4, mode="nearest")
_m = {}
def model(name="anime6b"):
    if name not in _m:
        if name == "anime6b": m, f = RRDBNet(), "RealESRGAN_x4plus_anime_6B.pth"
        else: m, f = SRVGG(), "realesr-animevideov3.pth"
        sd = torch.load(f"{MODELS}/{f}", map_location="cpu", weights_only=True)
        m.load_state_dict(sd.get("params_ema", sd.get("params", sd))); m.eval(); _m[name] = m
    return _m[name]
def upscale(im, name="blend", **kw):
    """blend (default): 60% anime_6B (clean, crisp line art) + 40% animevideov3 (keeps painted texture
    such as grass/hair strands that 6B smooths into an oil-paint look). 'av3' = fast legacy mode."""
    if name == "blend":
        return Image.blend(_up(im, "anime6b", **kw), _up(im, "av3", **kw), 0.4)
    return _up(im, name, **kw)
@torch.no_grad()
def _up(im, name="anime6b", tile=256, pad=12):
    a = torch.from_numpy(np.asarray(im.convert("RGB"), dtype=np.float32) / 255).permute(2, 0, 1)[None]
    _, _, h, w = a.shape; out = torch.zeros(1, 3, h * 4, w * 4); net = model(name)
    for y in range(0, h, tile):
        for x in range(0, w, tile):
            y0, x0 = max(0, y - pad), max(0, x - pad); y1, x1 = min(h, y + tile + pad), min(w, x + tile + pad)
            o = net(a[:, :, y0:y1, x0:x1]); ty, tx = min(h, y + tile), min(w, x + tile)
            out[:, :, y*4:ty*4, x*4:tx*4] = o[:, :, (y-y0)*4:(ty-y0)*4, (x-x0)*4:(tx-x0)*4]
    return Image.fromarray((out[0].clamp(0, 1).permute(1, 2, 0).numpy() * 255 + 0.5).astype(np.uint8))
if __name__ == "__main__":
    upscale(Image.open(sys.argv[1]), *(sys.argv[3:4] or [])).save(sys.argv[2])
