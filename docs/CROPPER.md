# The learned row cropper

## Problem

A panel cut at the gutters still carries things that should not be on screen: speech bubbles and caption boxes at the edges, sound-effect lettering, white gutter strips, publisher watermarks, and sometimes two separate pictures stacked in one strip. My first pass left 99.6% of shots as the raw panel, and I ended up re-cropping about half of them by hand on the review page.

## Approach

Treat it as a per-row decision: for each pixel row of a panel, would the reviewer keep it?

1. **Features** (`rowfeat.py`, `rowfeat_ext.py`): brightness, saturation and edge statistics for each row and its neighbourhood, distance to the panel edges, plus a letter-like small-component density that acts as a cheap text detector, and statistics per third of the row width.
2. **Model** (`train_rowcrop.py`): scikit-learn `HistGradientBoostingClassifier`. Labels come from approved scripts: a row is 1 if it lies inside any shot the reviewer kept.
3. **Decoding** (`autocrop.py`): smooth the row probabilities over 5% of the panel width, keep rows above 0.45, merge gaps up to 5% of the width, and drop runs shorter than 30% of the width. Each kept run becomes a shot, then side trims come from a column rule.

## Results

Scores are the mean vertical overlap between the tool's shots and the reviewer's final crops, per panel.

| Setting | Score |
| --- | --- |
| Rule-based cropper, 3-fold chapter cross-validation | 0.818 / 0.846 / 0.848 |
| Learned cropper, same folds | 0.878 / 0.921 / 0.950 |
| Live chapters cropped by the model, then reviewed | 0.992 (only 9% of shots changed, down from ~50%) |

What kept paying off was retraining on newly approved chapters. A new series' first few chapters are drowned out by the existing data at equal weight, so they are weighted ×25:

| Held-out test (train on chapters 1–3 of a new series, score 4–5) | Score |
| --- | --- |
| Old model, no new data | 0.924 |
| New chapters at weight 1 | 0.940 |
| Weight 10 | 0.947 |
| Weight 25 | 0.951 |

On that series, chapters 1–5 (old model) needed edits on about 25% of shots; chapters 6–18 (after one weighted retrain) needed about 16%.

## Tried and rejected

- Snapping shot edges to the panel edge when close: no gain or worse.
- Trimming past any letters found near an edge: dropped the score from 0.987 to 0.956–0.978.
- Raising the keep threshold to 0.5–0.6, or shaving a fixed inset off every shot: both worse.
- Training on more old series instead of the new one's approved chapters: not reliably better.

## Workflow that works

1. Crop and review chapters 1–5 of a new series first.
2. Retrain: `python recap.py train models/new.pkl 1 2 3 4 5 --extra old.npz --weight 25 --save-npz series.npz`
3. Crop the next batch with the new model, review, retrain every ~5 chapters.
4. Before each review, look at every shot's top and bottom edge for leftover lettering, the most common manual fix.

A pickled model only loads with the scikit-learn version it was trained with, so keep the training `.npz` files and retrain if the version changes.
