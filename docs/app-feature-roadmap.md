# App feature roadmap

The next three features for the Aedex app, in the order we build them, and what each member does for each one. Agreed 2026-11-29.

| # | Feature | Why | Needs a server? |
|---|---|---|---|
| 1 | **Fix the label** | Users correct the model's mistakes, and the corrected photos become real Philippine training data | No (exports a file first) |
| 2 | **Shared online map** | Everyone's scans on one map, so a barangay can use it, not just one phone | Yes |
| 3 | **Clean-up proof and barangay report** | Prove a site was cleaned, and give the barangay a report it can use in meetings | Uses the server from feature 2 |

**How we work** (same as always, see `CLAUDE.md`): each feature is planned first, then built when the member says go. Every part gets a `BUILD-WALKTHROUGH.md` section with check questions. Never commit to `main`: one branch per piece of work, a pull request, and another member reviews it.

**Privacy rules that apply to every feature:**
- No faces, house numbers or plate numbers in any photo we keep or share.
- Private homes are stored and shown at **street level** (about 100 m), never the exact house.
- Photos are used for training **only if the user switched sharing on**. It is off by default.
- The public map shows **areas and counts**, never who lives where, and never the photos.

---

## Feature 1: Fix the label

### What it does
After a scan, the user can correct what the model said:
- **Change a label:** tap a box, pick the right class (for example Plastic-Container → Bottle).
- **Delete a box:** the model saw something that isn't a container.
- **Add a box:** draw around a container the model missed.
- **"All correct":** confirm the model got everything right. A confirmed scan is just as useful for training as a corrected one.

If the user switched **"Help improve Aedex"** on, the app keeps the photo and the corrected boxes as a **training example**. These are real photos from Philippine yards, in real light, focused on exactly the cases the model gets wrong. In ML this is called *active learning*.

### Why the photos are not used for training directly
They go through a review first, because:
- **Users make mistakes** (or joke). A wrong label teaches the model something wrong; the model copies its labels.
- **Privacy:** yard photos can show faces, house numbers or plates, and our dataset is public (CC BY 4.0).
- **Permission:** only photos from users who agreed.
- **A new model must prove it is better** on the test set before it reaches users; training on every photo as it arrives could make the model quietly worse.

### The full loop
```
User scans → fixes labels → app saves photo + boxes (if sharing is on)
   → exported to Member 1 (feature 1) / uploaded to our server (after feature 2)
   → Member 2 reviews in Roboflow (labels, privacy)
   → Member 1 merges them as a new source "app", retrains, tests
   → if better: export .tflite → new app version
```

### Member 3 (app): the correction screen
1. **Edit mode on the scan result screen.** Boxes become tappable. Tap → a sheet with the class list (from `labels.txt`, never hard-coded), plus "Delete box".
2. **Draw a new box:** an "Add box" button, then drag on the photo; choose its class.
3. **"All correct"** button.
4. **Consent switch "Help improve Aedex"**: in a settings screen and asked once after the first scan. Off by default. Explain in plain words what is shared (the photo and the boxes, no location, no name) and why.
5. **A privacy reminder** on the camera screen: "Keep faces, house numbers and plates out of the photo."
6. **Save a training example** on the phone when sharing is on (format below, agreed with Member 1 in `docs/app-training-data.md`):
   - the photo, resized so the long side is at most 1280 px, saved as JPEG
   - a YOLO label file: one line per box, `class x_center y_center width height`, numbers from 0 to 1 **relative to the original photo** (not the 640×640 letterboxed model input)
   - a small JSON with: model version, the model's original boxes and confidences, what the user changed, the date. **No location.**
7. **Export button (until feature 2 exists):** shares all saved examples as one zip through Android's share sheet (Drive, Messenger, email), so Member 1 can collect them.
8. **Delete test scans** (and a "clear all" in settings), so demos start clean.
9. Tests for: label editing, box coordinates after drawing, consent off = nothing saved, the label file format.

### Member 2 (data): the review
1. In our Roboflow workspace, create a project **"Aedex app uploads"** (Object Detection, same 7 classes, same spelling).
2. Upload each batch Member 1 gives you, and review every photo with this checklist:
   - every container has a box, and every box has the right class (labeling rules from the team guide)
   - **privacy:** a face, house number or plate → blur it in Roboflow's editor, or delete the photo
   - not a real scene (a screen, a joke, a blank photo) → delete
3. Tag each photo with its batch (for example `app-batch-01`) so we can trace problems.
4. Keep a short log in `docs/app-review-log.md`: photos received, kept, deleted (and why), most common corrections.
5. Your current dataset v2 work (Pail-Basin) continues; app batches are small extra reviews.

### Member 1 (model): the training-data pipeline
1. **Write `docs/app-training-data.md`:** the exact export format above, agreed with Member 3 before he builds the save step. *Done 2026-11-29: format version 1, with `scripts/check_app_export.py` and a sample in `docs/samples/app-export-sample/`.*
2. **Collect** the zips from testers (and later from the server), unpack them into `datasets/app/` (not on GitHub), and check them with `scripts/inspect_dataset.py`.
3. **Add the app as a source in `scripts/merge_datasets.py`** (id `app`, classes mapped by name). *Done 2026-11-29: drop exports into `datasets/app/`; see BUILD-WALKTHROUGH Part 10.* Two rules:
   - **Group photos by scan session** so near-identical shots of one yard never land in both train and test (same leakage rule as before).
   - **A fixed share (about 20%) goes to a new "Philippine test set" and never to training.** This finally answers "how does the model do in our yards?".
4. **Retrain** when about 300 reviewed photos have come in: fine-tune from the current best model, and compare old vs new on three exams: the original test set, the dark test set (low-light plan) and the Philippine test set. Ship only if recall improves without losing much elsewhere.
5. **Ship it:** run `notebooks/export_tflite.ipynb`, share the files, and tell Member 3 to bump `ModelFiles.current` and release a new app version.
6. **Read the corrections as a report card:** which classes users fix most often tells us what to collect next.

### Done when
- [ ] A user can change, delete and add boxes, or confirm "All correct"
- [ ] With sharing off, nothing is saved; with sharing on, photo + YOLO labels + JSON are saved without location
- [ ] The export zip opens with `inspect_dataset.py` without errors
- [ ] One test batch went through review in Roboflow and was merged by the script
- [ ] `BUILD-WALKTHROUGH.md` sections for the correction screen, the review and the pipeline

---

## Feature 2: Shared online map

### What it does
Today every scan lives **only on the phone that took it**. With a shared backend, all scans from all phones appear on one map. Residents report, barangay health workers see everything and move sites through the clean-up flow (reported → assigned → cleaned → verified). The app still works **offline**: scans wait in a queue and upload when there is internet.

### The backend (decide together first)
- **Recommended: Supabase** (free tier): a Postgres database, login, file storage, and row-level security so the rules are enforced on the server, not only in the app. Flutter package: `supabase_flutter`.
- **Alternative: Firebase** (Firestore has strong offline support in Flutter). Check the free tier for file storage before choosing.
- Member 1 and Member 3 decide in one meeting and write the decision in this file.

### Data (first draft)
| Table | Holds |
|---|---|
| `scans` | id, time, **rounded** lat/lng, precision, counts, status, zone, model version, who reported it |
| `status_changes` | which scan, from → to, who, when, an optional note |
| `training_uploads` | photo file, label file, JSON, review state (`new`, `in_roboflow`, `kept`, `deleted`) |
| `zones` | barangay zones (names and areas) for hotspots and reports |

**Roles:** *resident* (create scans, see the map), *health worker* (change status, see everything), *barangay admin* (manage zones and workers, export reports). Residents can use the app without an account (anonymous login); workers sign in.

### Member 3 (app)
1. Connect the app to the backend; keep the phone store (`ScanStore`) as the offline cache and add an **upload queue** with retry.
2. Load scans from the server into the map, hotspots and filters; show a small "synced / waiting" indicator.
3. Login for health workers and admins; residents stay anonymous. Show status buttons only to roles that may use them.
4. Upload training examples from feature 1 to storage (instead of the zip export) when sharing is on.
5. Tests with a fake backend, like the existing `MemoryScanStorage`.

### Member 1 (backend and model side)
1. Create the backend project, the tables and the **security rules**:
   - location is rounded **on the server** too, so an exact private-home location can never be stored, even by a modified app
   - only workers can change status; only admins can manage zones
   - training photos are private (only the team can read them)
2. **Keep all keys out of the app.** The app only uses the public "anon" key, protected by the security rules. The **Roboflow key never goes into the app**: anyone can unpack an APK and read it.
3. Write `scripts/pull_app_uploads.py`: downloads new training uploads from storage and sends them to the "Aedex app uploads" Roboflow project, run by Member 1 on a laptop where the Roboflow key stays.

### Member 2 (data and people)
1. **Get the zones:** the barangay(s) we test in, split into zones the health workers already use (ask them). Member 1 loads them into `zones`.
2. **Talk to one or two barangay health workers:** how do they plan clean-ups today, who should be allowed to change a status, what would they want on the map. Write short notes in `docs/user-research.md`. This shapes features 2 and 3.
3. Review training uploads as in feature 1, now arriving through `pull_app_uploads.py`.

### Done when
- [ ] Two phones see each other's scans on the map within a minute when online
- [ ] A scan made offline uploads by itself later
- [ ] A resident cannot change a status; a health worker can
- [ ] A private-home scan sent with an exact location is stored rounded (tested on the server)
- [ ] No secret keys in the app code or the APK
- [ ] `BUILD-WALKTHROUGH.md` sections for the backend, the sync and the security rules

---

## Feature 3: Clean-up proof and barangay report

### What it does
- **Proof:** when a health worker marks a site **cleaned**, the app asks for an **after photo** and scans it with the model. If it finds **no containers**, the site can move to **verified**; if it still finds some, the app shows them so the team can finish the job.
- **Report:** a per-zone summary the barangay can use in meetings, exported as **PDF** and **spreadsheet (CSV)**.

### Member 3 (app)
1. **After photo** on "Mark cleaned": take a photo → run the model → show the result. 0 containers → offer **Verify**; otherwise show the boxes.
   The after photo itself is not shown on the public map; only the count is kept. With sharing on, it also becomes a training example (a cleaned yard with no containers teaches the model what is *not* a breeding site, which reduces false alarms).
2. **Report screen:** choose zone(s) and dates → found, cleaned, verified, still pending, most common containers, average days from report to clean-up.
3. **Export:** PDF (Flutter packages `pdf` and `printing`) and CSV, shared through the share sheet.

### Member 1 (model)
1. **Decide the verify rule:** for the after photo use a **lower** confidence threshold than normal (for example 0.10), because here a missed container is worse: it would mark a dirty site as clean. Test the rule on cleaned and not-cleaned photos and write it in `docs/model-for-app.md`.
2. **Add the numbers behind the report** (which counts and averages) to the backend as a view or query, so app and report always agree.

### Member 2 (data and people)
1. **Design the report with the users:** show a draft to the health workers from feature 2: what they need on one page, what words they use. Update `docs/user-research.md`.
2. **Field test:** run one real clean-up with the app (before scans, clean-up, after photos) and note what was confusing.

### Done when
- [ ] Marking a site cleaned asks for an after photo, and the model result decides whether "Verify" is offered
- [ ] A report for one zone and date range exports as PDF and CSV and matches the map's numbers
- [ ] One real clean-up was tested in the field, with notes
- [ ] `BUILD-WALKTHROUGH.md` sections for the proof flow and the report

---

## Summary: who does what

| | Feature 1: Fix the label | Feature 2: Shared map | Feature 3: Proof and report |
|---|---|---|---|
| **Member 1** (model, Nicho) | Training-data format; merge the `app` source; Philippine test set; retrain and ship | Backend project, tables, security rules; `pull_app_uploads.py` | After-photo verify rule; report numbers |
| **Member 2** (data) | Review uploads in Roboflow (labels, privacy); review log | Barangay zones; interviews with health workers; ongoing reviews | Report design with users; field test |
| **Member 3** (app, Christian) | Correction screen; consent switch; save + export; delete test scans | Sync, offline queue, login, roles | After-photo flow; report screen; PDF/CSV export |

**Branch names** (suggested): `fix-the-label`, `app-training-data`, `review-app-uploads`, `shared-backend`, `shared-map-sync`, `cleanup-proof`, `barangay-report`.

**Order:** finish feature 1 before starting feature 2, and agree `docs/app-training-data.md` before Member 3 builds the save step. Member 1's low-light training (planned separately) can run alongside, since it doesn't touch the app.

**Talking to Claude:** open the repo and say, for example, *"I'm Member 3. Read docs/app-feature-roadmap.md. Let's plan my part of Feature 1."* Claude explains the plan first and builds when you say go.
