#!/usr/bin/env python3
"""Download NASA IMS feature tables + XJTU/FEMTO external feature tables.

Raw IMS vibration archives are multi-GB; this script fetches the
published per-snapshot feature tables computed from the NASA IMS
run-to-failure files (Lee et al., 2007) and the XJTU-SY / FEMTO
feature tables used for external validation.
"""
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
def fetch(url, path):
    if path.exists() and path.stat().st_size > 1000:
        print("skip", path.name); return
    print("fetch", url)
    req = urllib.request.Request(url, headers={"User-Agent": "bearingrul-research/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r, open(path, "wb") as w:
        w.write(r.read())
for name, url in FILES.items():
    fetch(url, DEST / name)
print("done", DEST)
