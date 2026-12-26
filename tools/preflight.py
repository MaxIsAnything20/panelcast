"""Read-only checks: python preflight.py [--project PATH] [--enhance blend|av3|none]."""
import argparse
import importlib
import json
import os
import shutil
from pathlib import Path

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--project', type=Path, default=Path.cwd())
    p.add_argument('--enhance', choices=['quality', 'blend', 'av3', 'none'], default='none')
    args = p.parse_args()
    os.chdir(args.project)
    problems = []
    modules = ['numpy', 'PIL', 'scipy', 'cv2', 'soundfile', 'kokoro_onnx', 'onnxruntime']
    gpu=Path(os.environ.get('RECAP_VULKAN_DIR','models/realesrgan'))
    use_gpu=args.enhance=='quality' and (gpu/'realesrgan-ncnn-vulkan.exe').is_file()
    if args.enhance not in ('none','quality') and not use_gpu: modules.append('torch')
    for name in modules:
        try: importlib.import_module(name)
        except Exception as exc: problems.append(f'{name}: {type(exc).__name__}: {exc}')
    for name in ['ffmpeg', 'ffprobe']:
        if not shutil.which(name): problems.append(f'{name} is not on PATH')
    from runtime import voice_files, font_path
    try: voice_files()
    except FileNotFoundError as exc: problems.append(str(exc))
    for name in ['Poppins-Bold.ttf', 'Poppins-Medium.ttf']:
        if not Path(font_path(name)).is_file(): problems.append(f'Missing font: {font_path(name)}')
    models = Path(os.environ.get('SR_MODELS', 'models'))
    required = [] if args.enhance in ('none','quality') or use_gpu else ['realesr-animevideov3.pth']
    if args.enhance=='quality':
        try:
            from quality_art import backend
            from quality_color import settings
            engine,_,_=backend();settings()
            if engine=='cugan':
                from cugan import session
                session()
            elif engine in ('blend','torch'):importlib.import_module('torch')
        except Exception as exc:problems.append(f'Quality backend: {exc}')
    if use_gpu and os.environ.get('RECAP_UPSCALER','cugan')=='av3':
        for name in ['realesr-animevideov3-x4.bin','realesr-animevideov3-x4.param']:
            if not (gpu/'models'/name).is_file():problems.append(f'Missing Vulkan model: {gpu/"models"/name}')
    if args.enhance == 'blend': required.append('RealESRGAN_x4plus_anime_6B.pth')
    for name in required:
        if not (models/name).is_file(): problems.append(f'Missing model: {models/name}')
    print(json.dumps({'ok': not problems, 'project': str(Path.cwd()), 'enhance': args.enhance, 'problems': problems}, indent=2))
    return int(bool(problems))

if __name__ == '__main__':
    raise SystemExit(main())
