# Sample app export

A hand-made export in the exact format of [`docs/app-training-data.md`](../../app-training-data.md), so the app (Member 3) has something real to compare against and the training side (Member 1) has something to test the merge script with. It passes the checker:

```
python scripts/check_app_export.py docs/samples/app-export-sample
```

| Example | What the user did | Shows |
|---|---|---|
| `_001` | Tapped **"All correct"** on a tire the model found (conf 0.91) | `user_action: confirmed`, box `source: model` |
| `_002` | Changed the model's **Cup** (conf 0.42) to **Plastic-Container** | `source: relabeled` |
| `_003` | Deleted a false **Bottle** (conf 0.18) on the curb and drew a box around a **Cup** the model missed | `removed_boxes`, `source: user_added` |
| `_004` | Tapped **"All correct"** on bare pavement: no containers | An **empty** label file (a background photo) |

All four share one `group` (`k7m2q9xa_20261129`): same phone, same day. Example 004 is even cropped from the same photo as 001, which is exactly why a group must stay in one split.

The model boxes and confidences are **made up** for the sample; the photos and final boxes come from grace's dataset (ROVER, Roboflow Universe, **Public Domain**). The install code `k7m2q9xa` is invented.

Not a real export: a real one is a `.zip` with this same content (the checker reads both).
