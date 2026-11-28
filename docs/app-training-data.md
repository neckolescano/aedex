# App training data format

How the app saves and exports **training examples** for Feature 1, "Fix the label" (`docs/app-feature-roadmap.md`). This is the contract between the app (Member 3) and the training pipeline (Member 1). If something here changes, both agree and update this file, and `format_version` goes up.

- **Format version:** 1 (2026-11-29)
- **Sample export:** [`docs/samples/app-export-sample/`](samples/app-export-sample/), four examples that pass the checker
- **Checker:** `python scripts/check_app_export.py <export.zip or folder>` checks every rule below

## Why it looks like this
One export works **unchanged** with all three of our tools:
- `scripts/inspect_dataset.py`: Member 1 checks it like any dataset
- **Roboflow**: Member 2 uploads it for review
- `scripts/merge_datasets.py`: it becomes the training source `app`

That is why it uses the same YOLO layout as the datasets we already use.

## When the app saves an example
Only when **all** of these are true:
1. The user switched **"Help improve Aedex"** on (off by default). Its consent text has a version number, saved with every example.
2. The user finished reviewing the scan: tapped **"All correct"**, or changed, deleted or added boxes and then saved.

Nothing is saved for scans the user did not review, and nothing at all while sharing is off. Turning sharing off later stops new saves, and the user can delete examples not yet exported.

## The export zip

```
aedex-app-export_<install>_<YYYYMMDD-HHMM>.zip
  data.yaml
  export.json
  train/images/<id>.jpg
  train/labels/<id>.txt
  meta/<id>.json
```

- **`train/`** is only a container: our inspect script and Roboflow read photos inside a split folder. The merge script decides the real split.
- **`<install>`:** 8 random letters and digits the app creates once per installation and keeps. It is **not** the phone's ID, an account, or anything that identifies a person. It only tells us which examples came from the same phone.
- **`<id>`:** `app_<install>_<YYYYMMDD>_<NNN>`, with `NNN` counting up per day (001, 002, ...). Example: `app_k7m2q9xa_20261129_003`.

### `data.yaml`
The class list, copied from the app's `labels.txt` at export time:
```yaml
nc: 7
names: ['Bottle', 'Coconut-Exocarp', 'Drain-Inlet', 'Tire', 'Vase', 'Cup', 'Plastic-Container']
```

### `export.json`
```json
{
  "format_version": 1,
  "app_version": "1.0.0+1",
  "install": "k7m2q9xa",
  "exported": "2026-11-29",
  "examples": 4
}
```

## Each photo: `train/images/<id>.jpg`
| Rule | Why |
|---|---|
| JPEG, quality 90 | Small enough to share, sharp enough to label |
| Long side **at most 1280 px** (never enlarged) | About 200 to 400 KB per photo. The model sees 640 px anyway |
| **Rotation applied to the pixels**, then **all EXIF data removed** | **Most important privacy rule.** Phone photos hide the **exact GPS location**, the phone model and the time inside the file (EXIF). Removed, the photo cannot reveal where a house is. Rotation is applied first because EXIF also stores "this photo is sideways" |
| The same photo the user reviewed | The boxes must match what the user saw |

## Each label file: `train/labels/<id>.txt`
Standard YOLO, one line per box:
```
class x_center y_center width height
```
- `class` is the number from `labels.txt` (the order in `CLAUDE.md`, never changed).
- The four numbers are from 0 to 1, **relative to the saved photo** (its width and height), **not** to the model's 640 × 640 letterboxed input. The app converts boxes back before saving. If it forgets the grey bars, every box will be shifted.
- Up to 6 decimals, boxes clamped inside the photo, width and height above 0.
- **An empty file is allowed and useful:** the user tapped "All correct" on a photo with no containers. It teaches the model what *not* to flag (a "background" image).

## Each info file: `meta/<id>.json`
```json
{
  "format_version": 1,
  "id": "app_k7m2q9xa_20261129_002",
  "group": "k7m2q9xa_20261129",
  "date": "2026-11-29",
  "kind": "scan",
  "user_action": "corrected",
  "model_version": "v1",
  "conf_threshold": 0.15,
  "consent_version": 1,
  "image": { "width": 960, "height": 1280 },
  "model_boxes": [
    { "class": "Cup", "conf": 0.42, "box": [0.53, 0.55, 0.42, 0.37] }
  ],
  "final_boxes": [
    { "class": "Plastic-Container", "box": [0.53, 0.55, 0.42, 0.37], "source": "relabeled" }
  ],
  "removed_boxes": []
}
```

| Field | Meaning | Why we keep it |
|---|---|---|
| `group` | `<install>_<date>` | Photos from one phone on one day are often the same yard. They must stay in one split (see "How it's used") |
| `date` | Day only, no time | Enough to trace a batch; less personal detail |
| `kind` | `scan` now; `after_photo` in Feature 3 | One format for both features |
| `user_action` | `confirmed` (tapped "All correct") or `corrected` | Corrected photos show the model's weak spots |
| `model_version`, `conf_threshold` | Which model made the boxes, at which threshold | Results of different models are compared fairly |
| `consent_version` | Which consent text the user agreed to | Proof of permission |
| `image` | Width and height of the saved photo | The checker confirms the boxes match this photo |
| `model_boxes` | What the model found, with confidence | We measure what it got wrong |
| `final_boxes` | The boxes in the label file, by class **name**, each with `source`: `model` (kept as is), `relabeled` (class changed by the user) or `user_added` (drawn by the user) | Member 2 checks `relabeled` and `user_added` boxes most carefully |
| `removed_boxes` | Model boxes the user deleted (false alarms) | False alarms are as useful to study as misses |

All `box` values use the same `[x_center, y_center, width, height]` from 0 to 1 as the label file. `final_boxes` must list exactly the boxes in the label file, in the same order.

### Never saved
**No location, no scan id, no name or account, no exact time, no phone ID, no EXIF.** The scan id is left out on purpose: on the shared map (Feature 2) it would link the photo back to a place.

## How it's used (training side, Member 1)
1. **Check:** `python scripts/check_app_export.py <zip>`, then `python scripts/inspect_dataset.py <zip>`.
2. **Review:** Member 2 uploads it to the Roboflow project "Aedex app uploads", fixes labels, and blurs or deletes anything with faces, house numbers or plates.
3. **Merge** as source `app` in `scripts/merge_datasets.py`:
   - classes are mapped **by name** (from `data.yaml`), so a future `labels.txt` with Pail-Basin cannot shift them
   - **all photos with the same `group` go to the same split** (no leakage: near-identical shots of one yard must not be in train and test at once)
   - the split comes from a **hash of the group name**, so adding new batches never moves old photos between train and test; about **20% of groups form the Philippine test set**, never used for training
   - in practice: put the export zips (raw, or re-downloaded from Roboflow after review) into `datasets/app/` and run `python scripts/merge_datasets.py`; the Philippine test set is written to its own folder `test-ph/`, so the original `test/` stays the same exam for every model

## For the app (Member 3)
- Keep unexported examples in the app's own storage, not in the phone's gallery.
- After a successful export, mark examples as exported (do not export them twice); the user can delete them.
- Run `scripts/check_app_export.py` on an export from a real phone before opening the pull request.

## Changes
- 2026-11-29: format version 1.
