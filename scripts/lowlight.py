"""
Make photos look like they were taken in low light, and build a "dark exam" for our models.

Why this exists: our training photos are mostly daylight. Shade, dusk and night photos look different
in several ways at once, not just darker, so this script imitates all of them:
  - a gamma curve: shadows go black faster than bright areas (a flat "darken" looks fake)
  - lower contrast and colour: dim light washes them out
  - a colour cast: warm orange street lamps, or cool blue dusk
  - a slight blur: a phone uses a slower shutter in the dark
  - grain (noise): the camera boosts its sensor, which adds speckles
  - JPEG compression again, like a real phone photo
Only the pixels change, never where things are, so the label files are copied unchanged.

Usage (from the project folder):
  python scripts/lowlight.py dark-test            # datasets/dark-test/{shade,dusk,night} from the v1 test set
  python scripts/lowlight.py dark-test --zip      # also makes datasets/dark-test.zip for Google Drive

Needs Pillow and numpy (pip install pillow numpy); Google Colab has both.
"""
import argparse
import hashlib
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

PROJECT = Path(__file__).resolve().parent.parent

# Each level is a range; every photo gets its own values inside the range, so the set is varied
# like real evenings are. Values: gamma (curve), gain (overall brightness), contrast, saturation,
# blur radius in pixels (at 640 px), noise strength, and which colour casts are possible.
LEVELS = {
    "shade": dict(gamma=(1.3, 1.6), gain=(0.65, 0.80), contrast=(0.90, 0.95), saturation=(0.85, 0.95),
                  blur=(0.0, 0.3), noise=(0.006, 0.012), casts=("none", "cool")),
    "dusk":  dict(gamma=(1.8, 2.2), gain=(0.45, 0.60), contrast=(0.80, 0.90), saturation=(0.65, 0.80),
                  blur=(0.4, 0.8), noise=(0.015, 0.025), casts=("warm", "cool")),
    "night": dict(gamma=(2.4, 2.9), gain=(0.25, 0.38), contrast=(0.70, 0.80), saturation=(0.45, 0.60),
                  blur=(0.7, 1.2), noise=(0.025, 0.040), casts=("lamp", "cool")),
}
# How much each colour channel (red, green, blue) is multiplied by.
CASTS = {"none": (1.0, 1.0, 1.0), "cool": (0.88, 0.96, 1.10), "warm": (1.10, 0.98, 0.84),
         "lamp": (1.18, 0.95, 0.68)}   # "lamp" = orange sodium street lights common in our streets


def rng_for(name: str, level: str) -> np.random.Generator:
    """The same photo and level always get the same random values, so the dark exam never changes."""
    seed = int(hashlib.sha1(f"{level}:{name}".encode()).hexdigest()[:8], 16)
    return np.random.default_rng(seed)


def darken(img: Image.Image, level: str, rng: np.random.Generator) -> Image.Image:
    p = {k: (rng.uniform(*v) if isinstance(v[0], float) else v[rng.integers(len(v))]) for k, v in LEVELS[level].items()}
    scale = max(img.size) / 640                                      # keep blur the same on big photos
    if p["blur"] > 0.05:
        img = img.filter(ImageFilter.GaussianBlur(p["blur"] * scale))
    x = np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0
    x = p["gain"] * np.power(x, p["gamma"])                         # darker, shadows first
    mean = x.mean()
    x = mean + (x - mean) * p["contrast"]                            # flatter
    gray = x.mean(axis=2, keepdims=True)
    x = gray + (x - gray) * p["saturation"]                          # duller colours
    x = x * np.array(CASTS[p["casts"]], dtype=np.float32)            # colour cast
    luma_noise = rng.normal(0, p["noise"], x.shape[:2] + (1,))       # grain: mostly brightness speckles,
    color_noise = rng.normal(0, p["noise"] * 0.5, x.shape)           # plus a little colour speckle
    x = x + luma_noise + color_noise
    return Image.fromarray((np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8))


def save_jpeg(img: Image.Image, path: Path):
    img.save(path, "JPEG", quality=85)                               # a phone compresses its photos too


def build_dark_test(src: Path, out: Path):
    images = sorted(p for p in (src / "test" / "images").iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
    if not images:
        sys.exit(f"No test photos found in {src / 'test' / 'images'}. Build the merged dataset first.")
    if out.exists():
        shutil.rmtree(out)
    for level in LEVELS:
        (out / level / "images").mkdir(parents=True)
        (out / level / "labels").mkdir(parents=True)
        for img_path in images:
            img = Image.open(img_path)
            save_jpeg(darken(img, level, rng_for(img_path.name, level)), out / level / "images" / f"{img_path.stem}.jpg")
            label = src / "test" / "labels" / f"{img_path.stem}.txt"
            shutil.copy(label, out / level / "labels" / label.name)
        print(f"  {level:<6} {len(images)} photos")
    (out / "README.txt").write_text(
        "Dark exam for Aedex models, made by scripts/lowlight.py from the test split of "
        f"{src.relative_to(PROJECT).as_posix()}.\n"
        "Same photos and labels as the normal test set; only the light changed.\n"
        "Never train on these photos: they are an exam.\n")


def main():
    ap = argparse.ArgumentParser(description="Low-light copies of photos for Aedex.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    dt = sub.add_parser("dark-test", help="build the dark exam from a merged dataset's test split")
    dt.add_argument("--src", default="datasets/merged/v1", help="merged dataset folder")
    dt.add_argument("--out", default="datasets/dark-test", help="output folder")
    dt.add_argument("--zip", action="store_true", help="also zip it for Google Drive")
    args = ap.parse_args()

    if args.cmd == "dark-test":
        src, out = PROJECT / args.src, PROJECT / args.out
        if PROJECT / "datasets" not in out.resolve().parents:
            sys.exit("Refusing to write outside datasets/.")
        print(f"Building the dark exam from {src} ...")
        build_dark_test(src, out)
        if args.zip:
            archive = shutil.make_archive(str(out), "zip", root_dir=out)
            print(f"Zip: {archive}")


if __name__ == "__main__":
    main()
