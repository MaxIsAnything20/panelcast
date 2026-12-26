"""Source-preserving quality profile; content-addressed, lossless enhanced crops."""
from pathlib import Path
import hashlib, json, os, time, subprocess
from functools import lru_cache
from PIL import Image

VERSION='quality-v3-readme-cugan-normalized-zoom'
from quality_color import settings, preprocess

@lru_cache(maxsize=1)
def backend():
    mode=os.environ.get('RECAP_UPSCALER','cugan')
    if mode=='cugan':
        from cugan import model_path
        weights=model_path().resolve()
        return 'cugan',weights,hashlib.sha256(weights.read_bytes()).hexdigest()
    if mode not in ('av3','blend'):raise ValueError('RECAP_UPSCALER must be cugan, blend or av3')
    if mode=='blend':
        weights=Path(os.environ.get('SR_MODELS','models')).resolve()
        return 'blend',weights,hashlib.sha256((weights/'realesr-animevideov3.pth').read_bytes()+(weights/'RealESRGAN_x4plus_anime_6B.pth').read_bytes()).hexdigest()
    runtime=Path(os.environ.get('RECAP_VULKAN_DIR','models/realesrgan')).resolve()
    if (runtime/'realesrgan-ncnn-vulkan.exe').is_file():
        weights=runtime/'models/realesr-animevideov3-x4.bin'
        param=runtime/'models/realesr-animevideov3-x4.param'
        digest=hashlib.sha256(weights.read_bytes()+param.read_bytes()).hexdigest()
        return 'vulkan',runtime,digest
    weights=Path(os.environ.get('SR_MODELS','models'))/'realesr-animevideov3.pth'
    return 'torch',weights.parent.resolve(),hashlib.sha256(weights.read_bytes()).hexdigest()

def source_crop(ch, n):
    entries=json.loads(Path(f'script/ch{ch}.json').read_text(encoding='utf-8'))
    e=entries[n-1]
    im=Image.open(f"stage0/ch{ch}/panels/panel_{e['p']}.png").convert('RGB')
    y0,y1=e.get('c') or [0,1];x0,x1=e.get('cx') or [0,1]
    return im.crop((int(im.width*x0),int(im.height*y0),int(im.width*x1),int(im.height*y1)))

def prepare(ch,n,scale,peak_zoom=1.2):
    im=source_crop(ch,n)
    # Include the weight digest, dimensions and pixels. A new model/crop never
    # silently inherits output from another processing profile.
    engine,runtime,digest=backend()
    cfg=settings()
    prep_cfg={k:cfg[k] for k in ('denoise','presharp')}
    key=hashlib.sha256(im.tobytes()+repr((im.size,VERSION,engine,digest,prep_cfg)).encode()).hexdigest()[:24]
    cache=Path('work2/quality-v3/art');cache.mkdir(parents=True,exist_ok=True)
    path=cache/f'{key}.png'
    if scale*peak_zoom > 1.0:
        if not path.exists():
            start=time.monotonic()
            im=preprocess(im)
            if engine=='cugan':
                from cugan import upscale
                big=upscale(im)
            elif engine=='blend':
                from upscale import _up
                import torch
                torch.set_num_threads(4)
                big=Image.blend(_up(im,'anime6b',tile=192,pad=16),_up(im,'av3',tile=192,pad=16),.4)
            elif engine=='vulkan':
                inp=cache/f'{key}-input.png';tmpbig=cache/f'{key}-4x.png'
                im.save(inp)
                result=subprocess.run([str(runtime/'realesrgan-ncnn-vulkan.exe'),'-i',str(inp.resolve()),'-o',str(tmpbig.resolve()),'-m',str(runtime/'models'),'-n','realesr-animevideov3','-s','4','-t','128','-j','1:1:1'],capture_output=True,text=True)
                if result.returncode:raise RuntimeError(result.stderr[-2500:])
                big=Image.open(tmpbig).convert('RGB')
            else:
                from upscale import _up
                import torch
                torch.set_num_threads(4)
                big=_up(im,'av3',tile=192,pad=16)
            factor=3 if engine=='cugan' else 4
            assert big.size==(im.width*factor,im.height*factor)
            # Keep the full enhanced raster for the largest motion scale.
            tmp=path.with_suffix('.tmp.png');big.save(tmp);os.replace(tmp,path)
            if engine=='vulkan':inp.unlink();tmpbig.unlink()
            print(f'Enhanced ch{ch} shot {n}: {im.width}x{im.height}, {time.monotonic()-start:.1f}s',flush=True)
        big=Image.open(path).convert('RGB')
        return big,scale*im.width/big.width
    return preprocess(im),scale
