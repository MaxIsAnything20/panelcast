# Pipeline, stage by stage

Every command runs from inside a project folder made by `recap.py init`. Folder names are fixed because the tools find each other's outputs by path.

| Folder | Holds |
| --- | --- |
| `pages/chN/` | Source page images for chapter N, named so they sort in reading order (`q001.jpg`, `q002.webp`, ...) |
| `raw/chNcol/` | The chapter stacked into one tall column (temporary) |
| `stage0/chN/panels/` | `panel_001.png` ... cut at the gutters |
| `auto/` | Cropper shot lists, `chN.json` |
| `script/` | Narration scripts `chN.json`, the untouched copy `chN.orig.json`, and `name_tags.json` |
| `rv/` | Review-page data |
| `final/chN/` | Finalized crops `001.png`... and `panels.json` |
| `tts/` | Cached narration audio |
| `work2/`, `out/` | Render scratch and finished MP4s |

## 1. Source audit (`recap.py audit`)

`source_quality.py` checks each chapter's page widths, file size per megapixel, and the 8-pixel JPEG block-boundary ratio. Re-uploaded pages that were recompressed show up as narrower pages or a higher block ratio, and no upscaler can fully repair that, so get a cleaner copy before cropping.

## 2. Panels (`recap.py panels`)

- `stack.py` stacks a chapter's pages at their native width. It never upscales a narrower page to match, because that blurs it; enlargement happens later with the AI upscaler.
- `split_col.py` finds flat gutter rows (low row variance, `GAP` rows in a row) and saves each art run as a panel, trimmed to its content columns.

## 3. Shot list (`recap.py crop`)

`autocrop2.py` runs the learned row cropper (see [CROPPER.md](CROPPER.md)) and writes `auto/chN.json`:

```json
[{"p": "004", "c": [0.12, 0.88], "cx": [0.0, 0.94]}]
```

`p` is the panel number, `c` the kept vertical range and `cx` the kept horizontal range, both as fractions. One panel can produce several shots.

## 4. Narration (`script/chN.json`)

Each shot gets one line `t`. `tools/mkscript.py` builds the script from the auto list: `mk(ch, {shot_number: line})`, which drops shots you don't narrate and saves `chN.orig.json` for later review edits. Optional per-shot keys: `camera: "fit_zoom"` (show the whole panel with a gentle zoom) and `color` (per-shot color override).

`script/name_tags.json` maps chapters to name cards, keyed by source panel number: `{"1": {"007": ["Kael", "the exiled prince"]}}` shows the card on the first shot cut from panel 007 of chapter 1.

Write the chapter as a flowing story first and then split it across shots; the rules are in [NARRATION_GUIDE.md](NARRATION_GUIDE.md). Then run `recap.py check N`, which needs `ocr_chN.json` (`{panel: text}`, from `tools/ocr.py`) and fails a chapter that copies the speech bubbles.

## 5. Review (`recap.py review`, `recap.py edits`)

`build_rv.py` writes `rv/chN.json`: every shot with its crop box, its line and a small copy of the source panel. A review page shows each shot so a person can drag the crop edges, split a panel into several shots, cut a shot, or fix a line. The page exports an edits file:

```json
{"1": {"shots": {"5": {"top": 0.1, "bot": 0.9}, "9": {"cut": true}}}}
```

`apply_edits.py` rebuilds `script/chN.json` from `chN.orig.json`; a cut shot's line is folded into the previous shot so no narration is lost. `acc.py` then reports how many shots the cropper got right, which tells you when to retrain.

## 6. Finalize, voice, render

- `finalize.py` cuts each approved crop out of its panel at full resolution into `final/chN/`.
- `tts_chunks.py` groups shots into sentence-level chunks (`chunks.py`) and synthesizes each once with Kokoro. File names are a hash of the text plus the voice settings, so changing one line only re-voices one chunk.
- `render2.py` builds the video (see [RENDERING.md](RENDERING.md)).
- `check_export.py` asserts 1920x1080 at 30 fps, 48 kHz audio and audio/video duration within 0.15 s, then saves a sheet of frames from the start, middle and end.

## 7. Intro and full video

- `intro_up_hr.py` and `render_intro_hr.py` render a short cold-open from a list of shots and lines (`script/intro_<name>.py`, `S = [(["3/12", "5/7!"], "line"), ...]`, where `!` marks an impact shot).
- `examples/run_watcher.py` renders every chapter that has a script, skips finished ones, and runs concat jobs to join the intro and chapters with `ffmpeg -c copy`.
