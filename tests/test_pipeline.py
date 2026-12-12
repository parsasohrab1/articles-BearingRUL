from pathlib import Path
import sys
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bearingrul.pipeline import load_ims, add_rul, conformal_q
import numpy as np

def test_ims_loads_three_runs():
    df = load_ims(ROOT / "data")
    assert set(df["run"]) >= {"test1", "test2", "test3"}
    assert len(df) > 1000

def test_rul_nonnegative():
    df = add_rul(load_ims(ROOT / "data"))
    assert (df["rul"] >= 0).all()

def test_conformal_q_positive():
    y = np.array([10.0, 8.0, 6.0, 4.0])
    yhat = np.array([9.0, 7.0, 7.0, 5.0])
    assert conformal_q(y, yhat, 0.1) >= 0
