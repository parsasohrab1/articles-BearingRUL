#!/usr/bin/env python3
"""Download NASA IMS feature tables + XJTU/FEMTO external feature tables.

Raw IMS vibration archives are multi-GB; this script fetches the
published per-snapshot feature tables computed from the NASA IMS
run-to-failure files (Lee et al., 2007) and the XJTU-SY / FEMTO
feature tables used for external validation.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "data"
DEST.mkdir(parents=True, exist_ok=True)
BASE = "https://raw.githubusercontent.com/bhavjeetsinghh/ims-bearing-label-free-early-warning/main/data"
EXT = "https://raw.githubusercontent.com/bhavjeetsinghh/bearing-early-warning-transfer/main/data"
FILES = {
    "test1_features.csv": f"{BASE}/test1_features.csv",
    "test2_features.csv": f"{BASE}/test2_features.csv",
    "test3_features.csv": f"{BASE}/test3_features.csv",
    "xjtu_features.csv": f"{EXT}/xjtu_features.csv",
    "femto_features.csv": f"{EXT}/femto_features.csv",
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(url: str, path: Path) -> None:
    if path.exists() and path.stat().st_size > 1000:
        print("skip", path.name)
        return
    print("fetch", url)
    req = urllib.request.Request(url, headers={"User-Agent": "bearingrul-research/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r, open(path, "wb") as w:
        w.write(r.read())


def main() -> None:
    for name, url in FILES.items():
        fetch(url, DEST / name)
    prov = {
        "accessed_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "files": {
            name: {
                "url": url,
                "sha256": sha256(DEST / name),
                "bytes": (DEST / name).stat().st_size,
            }
            for name, url in FILES.items()
        },
        "primary_citation": "Lee, J., et al. (2007). IMS bearing data set, NASA Prognostics CoE.",
        "feature_table_note": "Per-snapshot RMS, kurtosis, skewness, variance, peak-to-peak from public GitHub feature extracts (not raw waveforms).",
    }
    (DEST / "download_provenance.json").write_text(json.dumps(prov, indent=2) + "\n", encoding="utf-8")
    print("wrote data/download_provenance.json")
    print("done", DEST)


if __name__ == "__main__":
    main()