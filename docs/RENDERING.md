# Rendering

`tools/render2.py CH [flags]` turns `final/chN/panels.json` plus cached narration into `out/chN.mp4` (or `out/quality-v3/chN.mp4` with `--quality`).

## Flags

| Flag | Effect |
| --- | --- |
| `--quality` | Source-preserving profile: Real-CUGAN upscale of the original PNG crops, adaptive color, resumable manifest |
| `--native` | Single-panel shots are rendered by an ffmpeg expression path (`native_motion.py`), much faster |
| `--native-pairs` | Same for two-panel shots |
| `--resume` | Continue a chapter; refused if any input changed since it started |
| `--frames` | Write test stills only |
| `--shots N` | Render only the first N shots |
| `--no-pair` | Never put two panels on screen together |

## Environment variables

| Variable | Default | Meaning |
| --- | --- | --- |
| `RECAP_VOICE`, `RECAP_SPEED`, `RECAP_LANG` | `am_liam`, `1.2`, `en-us` | Kokoro voice settings |
| `RECAP_VOICES`, `RECAP_FONTS`, `SR_MODELS` | `voices`, `fonts`, `models` | Asset folders |
| `RECAP_UPSCALER` | `cugan` | Upscaler backend |
| `CUGAN_MODEL` | `models/pro-conservative-up3x.onnx` | Real-CUGAN model path |
| `RECAP_COLOR_PROFILE`, `RECAP_COLOR_STRENGTH` | `adaptive`, `0.6` | Color grade |
| `DENOISE`, `PRESHARP`, `FINCRISP` | `5`, `0.4`, `0.2` | Clean-look tuning |

## How a frame is made

1. **Upscale once, up front.** Each crop is enlarged to the size it will reach at the shot's highest zoom, so the camera only ever shrinks pixels. Re-stretching an already-resized panel during a zoom made line art soft, which is why this order matters. Real-CUGAN runs in about 192 px tiles with padding so it fits in memory on a 2-core machine.
2. **Grade** (`grade.py`, `quality_color.py`): levels from the 0.4/99.6% brightness percentiles, color-cast removal from near-white highlights, CLAHE clarity blended at 45%, a gentle S-curve, and vibrance that lifts dull colors more than saturated ones while protecting skin tones. Washed-out sources get a `restore()` pass first. An edge-only sharpen ignores differences under 3 levels, so flat color and gradients stay clean.
3. **Compose**: the panel sits about 880 px wide over a blurred, darkened copy of itself, with a faint drop shadow.
4. **Camera**: each shot gets one move (pan down or up, zoom in or out, zoom-and-pan, sideways drift) with sub-pixel easing. The same move or move family never repeats twice in a row. A panel that fits on screen stays centered and only zooms in place.
5. **Pairs**: two compatible short shots from the same panel can share the screen, each moving opposite to the other.
6. **Name cards**: on a character's first appearance, a card glitches in at the bottom-left, holds about 3 seconds and fades.
7. **Transitions**: 8-frame crossfade into each shot.
8. **Audio**: narration chunks have their built-in silence trimmed so shots join without dead air, and loudness is normalized.

## Verification

`check_export.py CH [--quality]` fails the chapter unless it is 1920x1080 at 30 fps with 48 kHz audio and audio/video lengths within 0.15 s, then saves a frame sheet for a quick look.
