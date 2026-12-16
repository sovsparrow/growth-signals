"""Download the three public datasets into data/landing/<brand>/ and write MANIFEST.json.

    giftware     UCI Online Retail II            CC BY 4.0
    grocery      dunnhumby The Complete Journey  ODbL 1.0 + DbCL 1.0 (Kaggle)
    marketplace  Olist Brazilian E-Commerce      CC BY-NC-SA 4.0     (Kaggle)

Public Kaggle datasets download without an account. Nothing here is ever committed.
Run again with --force to download fresh copies.
"""

import argparse
import hashlib
import json
import os
import shutil
import sys
import urllib.request
import zipfile
from datetime import UTC, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
LANDING = REPO_ROOT / "data" / "landing"
CACHE = REPO_ROOT / "data" / ".cache"

SOURCES = {
    "giftware": {
        "dataset": "UCI Online Retail II",
        "url": "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip",
        "page": "https://archive.ics.uci.edu/dataset/502/online+retail+ii",
        "license": "CC BY 4.0",
        "citation": "Chen, D. (2012). Online Retail II [Dataset]. UCI Machine Learning Repository. "
        "https://doi.org/10.24432/C5CG6D",
    },
    "grocery": {
        "dataset": "dunnhumby The Complete Journey",
        "kaggle": "frtgnn/dunnhumby-the-complete-journey",
        "page": "https://www.kaggle.com/datasets/frtgnn/dunnhumby-the-complete-journey",
        "license": "ODbL 1.0 (database) + DbCL 1.0 (contents)",
        # 695 MB of weekly display/mailer flags per product and store. Not used yet.
        "skip": ["causal_data.csv"],
    },
    "marketplace": {
        "dataset": "Olist Brazilian E-Commerce Public Dataset",
        "kaggle": "olistbr/brazilian-ecommerce",
        "page": "https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce",
        "license": "CC BY-NC-SA 4.0",
        "skip": [],
    },
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch_giftware(dest: Path) -> None:
    src = SOURCES["giftware"]
    zip_path = CACHE / "uci" / "online_retail_ii.zip"
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    print(f"  downloading {src['url']}")
    urllib.request.urlretrieve(src["url"], zip_path)
    with zipfile.ZipFile(zip_path) as z:
        for name in z.namelist():
            if name.endswith(".xlsx"):
                with z.open(name) as f_in, (dest / Path(name).name).open("wb") as f_out:
                    shutil.copyfileobj(f_in, f_out)
    zip_path.unlink()


def fetch_kaggle(brand: str, dest: Path) -> None:
    os.environ.setdefault("KAGGLEHUB_CACHE", str(CACHE / "kagglehub"))
    import kagglehub

    src = SOURCES[brand]
    print(f"  downloading kaggle:{src['kaggle']}")
    path = Path(kagglehub.dataset_download(src["kaggle"]))
    for f in sorted(path.rglob("*.csv")):
        if f.name in src["skip"]:
            print(f"  skipping {f.name} (not used)")
            continue
        shutil.copy2(f, dest / f.name)
    # The extracted copy in the cache is no longer needed (dunnhumby alone is ~800 MB).
    shutil.rmtree(path, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="download again even if files exist")
    parser.add_argument("brands", nargs="*", default=list(SOURCES))
    args = parser.parse_args()

    manifest_path = LANDING / "MANIFEST.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}

    for brand in args.brands:
        dest = LANDING / brand
        if dest.exists() and any(dest.iterdir()) and not args.force:
            print(f"{brand}: already in {dest.relative_to(REPO_ROOT)} (use --force to refresh)")
            continue
        print(f"{brand}:")
        if dest.exists():
            shutil.rmtree(dest)
        dest.mkdir(parents=True)
        if brand == "giftware":
            fetch_giftware(dest)
        else:
            fetch_kaggle(brand, dest)

        src = {k: v for k, v in SOURCES[brand].items() if k != "skip"}
        manifest[brand] = {
            **src,
            "downloaded_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "files": {
                f.name: {"bytes": f.stat().st_size, "sha256": sha256(f)}
                for f in sorted(dest.iterdir())
            },
        }
        for name, meta in manifest[brand]["files"].items():
            print(f"  {name:45s} {meta['bytes']:>12,d} bytes")

    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"manifest: {manifest_path.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
