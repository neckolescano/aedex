"""
Check an Aedex app export (Feature 1, "Fix the label") against docs/app-training-data.md.

Why this exists: app exports come from many phones and app versions. Before Member 2 reviews them
or Member 1 merges them, we check that every rule holds. Above all the privacy rules: no hidden
EXIF data (it can hold the exact GPS location of a house) and no location fields in the info files.

Usage (from the project folder):
  python scripts/check_app_export.py "datasets/app/aedex-app-export_k7m2q9xa_20261129-1530.zip"
  python scripts/check_app_export.py docs/samples/app-export-sample

Needs only Python 3: it reads the JPEG headers itself instead of using an image library.
Exit code 0 = no errors, 1 = errors found (so the app's tests or a script can use it too).
"""
import argparse
import json
import re
import struct
import sys
from pathlib import Path

from inspect_dataset import Source, parse_data_yaml

FORMAT_VERSION = 1
# The fixed class order from CLAUDE.md. Later versions may only add classes at the end.
KNOWN_CLASSES = ["Bottle", "Coconut-Exocarp", "Drain-Inlet", "Tire", "Vase", "Cup", "Plastic-Container",
                 "Pail-Basin"]
MAX_SIDE = 1280
TOLERANCE = 1e-4          # rounding slack when comparing box numbers
ID_RE = re.compile(r"^app_([a-z0-9]{8})_(\d{8})_(\d{3})$")
META_REQUIRED = ["format_version", "id", "group", "date", "kind", "user_action", "model_version",
                 "conf_threshold", "consent_version", "image", "model_boxes", "final_boxes", "removed_boxes"]
# Keys that must never appear anywhere in an info file: they could point back to a person or a house.
FORBIDDEN_KEYS = {"lat", "lng", "lon", "latitude", "longitude", "location", "gps", "address", "scan_id",
                  "name", "user", "email", "phone", "device", "device_id", "time", "timestamp", "exif"}
SOURCES = {"model", "relabeled", "user_added"}


def read_bytes(src: Source, name: str) -> bytes:
    return src.zip.read(name) if src.is_zip else (src.path / name).read_bytes()


def jpeg_info(data: bytes):
    """Return (width, height, has_exif) by walking the JPEG's segments, or raise ValueError."""
    if data[:2] != b"\xff\xd8":
        raise ValueError("not a JPEG file")
    i, has_exif, size = 2, False, None
    while i + 4 <= len(data):
        if data[i] != 0xFF:
            raise ValueError("broken JPEG segment")
        marker = data[i + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:      # markers without a length
            i += 2
            continue
        if marker == 0xD9:                                         # end of image
            break
        length = struct.unpack(">H", data[i + 2:i + 4])[0]
        body = data[i + 4:i + 2 + length]
        if marker == 0xE1 and body[:6] == b"Exif\x00\x00":         # APP1 = EXIF (may hold GPS)
            has_exif = True
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            h, w = struct.unpack(">HH", body[1:5])                 # "start of frame" holds the size
            size = (w, h)
        if marker == 0xDA:                                         # start of the pixel data: headers done
            break
        i += 2 + length
    if size is None:
        raise ValueError("no image size found")
    return size[0], size[1], has_exif


def find_keys(obj, path=""):
    """Every key in a nested JSON object, with its path, so forbidden keys can't hide deeper down."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k, f"{path}.{k}" if path else k
            yield from find_keys(v, f"{path}.{k}" if path else k)
    elif isinstance(obj, list):
        for n, v in enumerate(obj):
            yield from find_keys(v, f"{path}[{n}]")


def check_box(box, where, errors):
    if not (isinstance(box, list) and len(box) == 4 and all(isinstance(v, (int, float)) for v in box)):
        errors.append(f"{where}: box must be 4 numbers [x_center, y_center, width, height]")
        return False
    x, y, w, h = box
    if not (w > 0 and h > 0):
        errors.append(f"{where}: width and height must be above 0")
    if x - w / 2 < -TOLERANCE or x + w / 2 > 1 + TOLERANCE or y - h / 2 < -TOLERANCE or y + h / 2 > 1 + TOLERANCE:
        errors.append(f"{where}: box reaches outside the photo")
    return True


def check(src: Source):
    errors, warnings = [], []
    files = set(src.files)

    # ---- the two files at the top
    for name in ("data.yaml", "export.json"):
        if name not in files:
            errors.append(f"missing {name}")
    if errors:
        return errors, warnings, {}

    names = parse_data_yaml(src.read_text("data.yaml"))["names"] or []
    if names != KNOWN_CLASSES[:len(names)]:
        errors.append(f"data.yaml class list {names} does not follow the fixed order in CLAUDE.md")

    try:
        export = json.loads(src.read_text("export.json"))
    except json.JSONDecodeError as e:
        return [f"export.json is not valid JSON: {e}"], warnings, {}
    if export.get("format_version") != FORMAT_VERSION:
        errors.append(f"export.json: format_version {export.get('format_version')!r}, expected {FORMAT_VERSION}")
    install = export.get("install", "")
    if not re.fullmatch(r"[a-z0-9]{8}", str(install)):
        errors.append("export.json: install must be 8 lowercase letters or digits")

    # ---- match photos, label files and info files by id
    def ids(folder, ext):
        return {Path(f).stem for f in files if f.startswith(folder) and f.lower().endswith(ext)}
    img_ids, lbl_ids, meta_ids = ids("train/images/", ".jpg"), ids("train/labels/", ".txt"), ids("meta/", ".json")
    for f in files:
        if f.startswith("train/images/") and not f.lower().endswith(".jpg"):
            errors.append(f"{f}: photos must be .jpg")
    for missing, have, what in ((lbl_ids, img_ids, "label file"), (meta_ids, img_ids, "info file"),
                                (img_ids, lbl_ids, "photo"), (img_ids, meta_ids, "photo")):
        for i in sorted(have - missing):
            errors.append(f"{i}: has no {what}")
    if export.get("examples") != len(img_ids):
        errors.append(f"export.json says {export.get('examples')} examples, found {len(img_ids)} photos")

    stats = {"examples": len(img_ids), "boxes": 0, "empty": 0, "corrected": 0, "groups": set()}
    for i in sorted(img_ids & lbl_ids & meta_ids):
        where = i
        m = ID_RE.match(i)
        if not m:
            errors.append(f"{where}: id must look like app_<install>_<YYYYMMDD>_<NNN>")
        elif m.group(1) != install:
            errors.append(f"{where}: id's install part differs from export.json")

        # photo: a real JPEG, no EXIF, not too large
        try:
            w, h, has_exif = jpeg_info(read_bytes(src, f"train/images/{i}.jpg"))
        except ValueError as e:
            errors.append(f"{where}: photo: {e}")
            continue
        if has_exif:
            errors.append(f"{where}: photo still has EXIF data (can hold the GPS location): remove it")
        if max(w, h) > MAX_SIDE:
            errors.append(f"{where}: photo is {w}x{h}, the long side must be at most {MAX_SIDE}")

        # info file
        try:
            meta = json.loads(src.read_text(f"meta/{i}.json"))
        except json.JSONDecodeError as e:
            errors.append(f"{where}: info file is not valid JSON: {e}")
            continue
        for key in META_REQUIRED:
            if key not in meta:
                errors.append(f"{where}: info file is missing '{key}'")
        for key, path in find_keys(meta):
            if key.lower() in FORBIDDEN_KEYS:
                errors.append(f"{where}: info file must not contain '{path}' (privacy)")
        if any(k not in meta for k in META_REQUIRED):
            continue
        if meta["id"] != i:
            errors.append(f"{where}: info file id is {meta['id']!r}")
        if m and meta["group"] != f"{install}_{m.group(2)}":
            errors.append(f"{where}: group must be <install>_<YYYYMMDD> = {install}_{m.group(2)}")
        if m and meta["date"].replace("-", "") != m.group(2):
            errors.append(f"{where}: date {meta['date']} differs from the date in the id")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(meta["date"])):
            errors.append(f"{where}: date must be YYYY-MM-DD (day only)")
        if meta["kind"] not in ("scan", "after_photo"):
            errors.append(f"{where}: kind must be 'scan' or 'after_photo'")
        if meta["user_action"] not in ("confirmed", "corrected"):
            errors.append(f"{where}: user_action must be 'confirmed' or 'corrected'")
        if meta["image"] != {"width": w, "height": h}:
            errors.append(f"{where}: image size in the info file {meta['image']} differs from the photo ({w}x{h})")
        stats["groups"].add(meta["group"])

        for list_name in ("model_boxes", "final_boxes", "removed_boxes"):
            for n, b in enumerate(meta[list_name]):
                bw = f"{where}: {list_name}[{n}]"
                if b.get("class") not in names:
                    errors.append(f"{bw}: class {b.get('class')!r} is not in data.yaml")
                check_box(b.get("box"), bw, errors)
                if list_name != "final_boxes" and not isinstance(b.get("conf"), (int, float)):
                    errors.append(f"{bw}: needs the model's confidence 'conf'")
                if list_name == "final_boxes" and b.get("source") not in SOURCES:
                    errors.append(f"{bw}: source must be one of {sorted(SOURCES)}")

        # label file must match final_boxes exactly, line by line
        lines = [l for l in src.read_text(f"train/labels/{i}.txt").splitlines() if l.strip()]
        if not lines:
            stats["empty"] += 1
        if len(lines) != len(meta["final_boxes"]):
            errors.append(f"{where}: label file has {len(lines)} boxes, final_boxes has {len(meta['final_boxes'])}")
        for n, (line, fb) in enumerate(zip(lines, meta["final_boxes"])):
            parts = line.split()
            lw = f"{where}: label line {n + 1}"
            if len(parts) != 5:
                errors.append(f"{lw}: needs 5 values 'class x y w h' (boxes only, no polygons)")
                continue
            try:
                cls, box = int(parts[0]), [float(v) for v in parts[1:]]
            except ValueError:
                errors.append(f"{lw}: not numbers")
                continue
            if not 0 <= cls < len(names):
                errors.append(f"{lw}: class number {cls} is outside 0..{len(names) - 1}")
                continue
            check_box(box, lw, errors)
            if names[cls] != fb.get("class"):
                errors.append(f"{lw}: class {names[cls]} differs from final_boxes ({fb.get('class')})")
            if isinstance(fb.get("box"), list) and len(fb["box"]) == 4 and \
                    any(abs(a - b) > TOLERANCE for a, b in zip(box, fb["box"])):
                errors.append(f"{lw}: numbers differ from final_boxes")
        stats["boxes"] += len(lines)

        if meta["user_action"] == "confirmed" and (meta["removed_boxes"] or
                                                   any(b.get("source") != "model" for b in meta["final_boxes"])):
            errors.append(f"{where}: 'confirmed' means the user changed nothing, but boxes were changed")
        if meta["user_action"] == "corrected":
            stats["corrected"] += 1
            if not meta["removed_boxes"] and all(b.get("source") == "model" for b in meta["final_boxes"]):
                warnings.append(f"{where}: 'corrected' but no box was changed, added or removed")

    return errors, warnings, stats


def main():
    ap = argparse.ArgumentParser(description="Check an Aedex app export against docs/app-training-data.md.")
    ap.add_argument("export", help="path to the export .zip or an unzipped folder")
    args = ap.parse_args()
    path = Path(args.export)
    if not path.exists():
        sys.exit(f"Not found: {path}")
    errors, warnings, stats = check(Source(path))

    print(f"Checked: {path}")
    if stats:
        print(f"  {stats['examples']} examples in {len(stats['groups'])} group(s), {stats['boxes']} boxes, "
              f"{stats['empty']} with no containers, {stats['corrected']} corrected by the user")
    for w in warnings:
        print(f"  WARNING {w}")
    for e in errors:
        print(f"  ERROR   {e}")
    print("OK: follows docs/app-training-data.md" if not errors else f"{len(errors)} error(s): fix before review")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
