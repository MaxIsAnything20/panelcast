# PanelCast

An end-to-end pipeline that turns illustrated page images (comics, storyboards, picture books) into finished, narrated 1080p story videos: panel cropping with a model trained on my own edits, a human review step, AI narration audio, a Python camera-motion renderer with AI upscaling and color grading, plus intro and thumbnail tools.

I built it over several months for my own video projects and kept tuning it chapter by chapter against real feedback. It has produced dozens of full-length videos, from 10-chapter stories to 112-chapter ones that run several hours.

```mermaid
flowchart LR
    A[Chapter page images] --> B[Source audit<br/>width + JPEG blockiness]
    B --> C[Stack pages + split<br/>into panels at gutters]
    C --> D[Learned row cropper<br/>keeps art, drops bubbles/SFX]
    D --> E[Narration script<br/>chN.json, one line per shot]
    E --> F{Copy check<br/>≤12% copied from bubbles}
    F -->|fail| E
    F --> G[Shot review page<br/>human trims, splits, cuts]
    G -->|edits retrain the cropper| D
    G --> H[Finalize crops]
    H --> I[Kokoro TTS<br/>sentence-level chunks]
    H --> J[Real-CUGAN upscale<br/>+ adaptive color grade]
    I --> K[Renderer<br/>camera moves, name cards,<br/>crossfades, drop shadow]
    J --> K
    K --> L[Export check<br/>1080p30, A/V sync, frame sheet]
    L --> M[Chapter MP4s → full video]
```

## What makes it interesting

- **A cropper that learns from its user.** Each panel is scored row by row by a gradient-boosted classifier trained on the crops I approved on the review page (about 1.16 million labelled rows). On held-out chapters it lifted crop agreement from 0.82–0.85 (my first rule-based cropper) to 0.88–0.95, and on live chapters only 9% of shots needed any change, down from about 50%. Weighting a new series' first approved chapters ×25 is what keeps it improving. Details in [docs/CROPPER.md](docs/CROPPER.md).
- **Narration that recaps instead of reading speech bubbles.** A 4-gram overlap check against the chapter's OCR text fails any chapter where more than 12% of the words are copied from the dialogue, so scripts stay commentary, not transcription. Style rules are in [docs/NARRATION_GUIDE.md](docs/NARRATION_GUIDE.md).
- **Seamless AI voice.** Instead of one clip per shot (which made the voice restart and sound glitchy), shots are grouped into sentence-level chunks of up to ~48 words, synthesized once with Kokoro, and timed back onto the shots. Audio is content-addressed and cached.
- **A renderer that never softens the art.** Panels are enlarged once with Real-CUGAN (tiled ONNX, works on a 2-core CPU), so the camera only ever downsamples, even at the end of a zoom. An adaptive grade (levels, cast removal, CLAHE clarity, skin-safe vibrance) and an edge-only sharpen give a clean look without grain. Moves are mixed so the same camera move never repeats more than twice in a row.
- **Built to run unattended.** Renders are resumable and verified by a signature of every input (panels, narration, voice, settings). A watcher script renders chapters as they arrive and joins them into the full video with ffmpeg stream copy.

## Quick start

```bash
pip install -r requirements.txt
python recap.py init my-story          # project folders + tools
cd my-story
# put pages in pages/ch1/q001.jpg, q002.jpg, ... and assets in voices/, fonts/, models/ (docs/SETUP.md)
python ../recap.py audit                 # source quality report
python ../recap.py panels 1              # stack pages, split into panels
python ../recap.py crop models/rowcrop.pkl 1   # learned shot list -> auto/ch1.json
# write narration into script/ch1.json (docs/NARRATION_GUIDE.md), then:
python ../recap.py review 1              # data for the shot-review page
python ../recap.py finalize 1
python ../recap.py voice 1
python ../recap.py render 1 --quality    # -> out/quality-v3/ch1.mp4
python ../recap.py verify 1 --quality
```

The full stage-by-stage walkthrough, including file formats, is in [docs/PIPELINE.md](docs/PIPELINE.md). Rendering options and the color pipeline are in [docs/RENDERING.md](docs/RENDERING.md).

## Repository layout

| Path | What it is |
| --- | --- |
| `recap.py` | Command-line entry point for every stage |
| `tools/` | The pipeline scripts. They are copied into each project, so a project keeps working even after the repo changes |
| `review/` | Shot-review data builder and the in-browser thumbnail text editor |
| `thumbnails/` | Thumbnail finishing pass (subject glow, background haze) and text/arrow overlays |
| `examples/` | A resumable render watcher and its Windows launcher |
| `docs/` | Pipeline, cropper, narration and rendering notes |

## Tech

Python · NumPy · OpenCV · scikit-learn (HistGradientBoosting) · SciPy · Pillow · ONNX Runtime (Real-CUGAN) · PyTorch (Real-ESRGAN fallback) · Kokoro TTS · ffmpeg · Tesseract OCR

## Content and copyright

This repository contains code only. It ships no artwork, panels, scripts or videos, and no trained model files. If you use it, you are responsible for having the rights to the material you process, and for following the rules of any platform you publish to. Recaps should add real commentary rather than reproduce a work.

## License

MIT. See [LICENSE](LICENSE).
