"""Download the public datasets and pre-trained models EyeNova uses, and verify them.

    python scripts/download_datasets.py            download what is missing, then verify
    python scripts/download_datasets.py --verify   only verify files already on disk

Fingerprints (SHA-256) are kept in datasets/manifest.json. The first download records them; later runs compare.
Sources, licences and terms of use: docs/DATASETS.md.
"""

from __future__ import annotations

import hashlib
import json
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "datasets" / "manifest.json"
CDC = "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/{year}/DataFiles/{name}.xpt"
MINILM = "https://huggingface.co/Xenova/all-MiniLM-L6-v2/resolve/main/"

FILES: dict[str, str] = {
    **{f"datasets/nhanes/{part}_{letter}.xpt": CDC.format(year=year, name=f"{part}_{letter}")
       for year, letter in ((2005, "D"), (2007, "E")) for part in ("VIX", "DEMO", "VIQ", "DIQ")},
    "datasets/myopia/myopia.rda": "https://raw.githubusercontent.com/cran/aplore3/master/data/myopia.rda",
    "pretrained/face_detection_yunet_2023mar.onnx":
        "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx",
    "pretrained/minilm/model_quantized.onnx": MINILM + "onnx/model_quantized.onnx",
    "pretrained/minilm/tokenizer.json": MINILM + "tokenizer.json",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fetch(rel: str) -> str:
    path = ROOT / rel
    if path.exists():
        return f"have      {rel}"
    path.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(FILES[rel], headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    if data[:15].lstrip().lower().startswith((b"<!doctype", b"<html")):
        raise RuntimeError(f"{rel}: the server sent a web page instead of the file")
    tmp = path.with_suffix(path.suffix + ".part")
    tmp.write_bytes(data)
    tmp.replace(path)
    return f"downloaded {rel} ({len(data) / 1024:.0f} KB)"


def verify() -> int:
    known = json.loads(MANIFEST.read_text("utf-8")) if MANIFEST.exists() else {}
    bad = 0
    for rel, url in FILES.items():
        path = ROOT / rel
        if not path.exists():
            print(f"MISSING  {rel}")
            bad += 1
            continue
        digest = sha256(path)
        old = known.get(rel, {}).get("sha256")
        if old and old != digest:
            print(f"CHANGED  {rel} (does not match the recorded fingerprint)")
            bad += 1
        elif not old:
            known[rel] = {"url": url, "bytes": path.stat().st_size, "sha256": digest}
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(known, indent=2) + "\n", "utf-8")
    print(f"{len(FILES) - bad} of {len(FILES)} files verified.")
    return 1 if bad else 0


if __name__ == "__main__":
    if "--verify" not in sys.argv[1:]:
        with ThreadPoolExecutor(4) as pool:
            for line in pool.map(fetch, FILES):
                print(line)
    raise SystemExit(verify())
