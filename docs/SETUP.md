# Setup

## Software

- Python 3.10 or newer: `pip install -r requirements.txt`
- ffmpeg and ffprobe on your PATH
- Tesseract OCR (only for the narration copy check)

## Assets (not included in the repo)

Put these in each project, or point the environment variables in [RENDERING.md](RENDERING.md) at a shared folder.

| Folder | Files | Source |
| --- | --- | --- |
| `voices/` | `kokoro.onnx`, `voices.bin` | Kokoro ONNX release (github.com/thewh1teagle/kokoro-onnx) |
| `fonts/` | `Poppins-Bold.ttf`, `Poppins-Medium.ttf` | Google Fonts (OFL) |
| `models/` | `pro-conservative-up3x.onnx` | Real-CUGAN ONNX weights (Hugging Face: Hoshino-Yumetsuki/Real-CUGAN-ONNX) |
| `models/` (optional) | `realesr-animevideov3.pth`, `RealESRGAN_x4plus_anime_6B.pth` | Real-ESRGAN releases, used by the fallback upscaler |
| `models/` | a cropper `.pkl` | Train your own with `recap.py train` after reviewing a few chapters |

The cropper starts without a model: review the first chapters by hand on the review page (start from full panels), then train on them.

## Check everything

```bash
python tools/preflight.py --project . --enhance quality
```

It reports missing packages, assets and tools without changing anything.

## Windows

`examples/RUN_WATCHER.bat` starts the resumable watcher in a console window. Leave it open; it renders chapters as their scripts appear and can be stopped with a `STOP` file.
