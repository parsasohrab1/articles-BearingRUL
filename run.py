#!/usr/bin/env python3
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from bearingrul.pipeline import run
if __name__ == "__main__":
    res = run(ROOT)
    print("wrote results/results.json")
    print("TRL:", res["trl_claim"][:120], "...")
