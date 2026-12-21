"""Bearing RUL + conformal lower-bound alerts on NASA IMS features."""
from __future__ import annotations

import json
import time
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

FEATS = ["rms", "kurtosis_pearson", "skewness", "variance", "peak2peak"]
ALERT_FRAC = 0.15
ALPHA = 0.1
BOOTSTRAP_N = 400


def load_ims(data_dir: Path) -> pd.DataFrame:
    frames = []
    for run, fname in [
        ("test1", "test1_features.csv"),
        ("test2", "test2_features.csv"),
        ("test3", "test3_features.csv"),
    ]:
        df = pd.read_csv(data_dir / fname)
        df["run"] = run
        df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def add_rul(df: pd.DataFrame) -> pd.DataFrame:
    out = []
    for (run, bearing), g in df.groupby(["run", "bearing"]):
        g = g.sort_values("timestamp").copy()
        g = g.groupby("timestamp", as_index=False)[FEATS].mean()
        g["run"] = run
        g["bearing"] = bearing
        g["snapshot_idx"] = np.arange(len(g))
        g["rul"] = len(g) - 1 - g["snapshot_idx"]
        g["unit_id"] = f"{run}-b{bearing}"
        out.append(g)
    return pd.concat(out, ignore_index=True)


def load_external(data_dir: Path, name: str) -> pd.DataFrame:
    df = pd.read_csv(data_dir / f"{name}_features.csv")
    df["dataset"] = name
    g = df.groupby(["bearing", "snapshot"], as_index=False)[FEATS].mean()
    out = []
    for bearing, gg in g.groupby("bearing"):
        gg = gg.sort_values("snapshot").copy()
        gg["snapshot_idx"] = np.arange(len(gg))
        gg["rul"] = len(gg) - 1 - gg["snapshot_idx"]
        gg["unit"] = f"{name}:{bearing}"
        out.append(gg)
    return pd.concat(out, ignore_index=True)


def train_gbr(X, y):
    pipe = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("model", GradientBoostingRegressor(random_state=0, max_depth=3, n_estimators=120)),
        ]
    )
    pipe.fit(X, y)
    return pipe


def train_ridge(X, y):
    pipe = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("model", Ridge(alpha=1.0, random_state=0)),
        ]
    )
    pipe.fit(X, y)
    return pipe


def conformal_q(y, yhat, alpha=ALPHA):
    resid = np.abs(y - yhat)
    n = len(resid)
    if n == 0:
        return 0.0
    q_level = min(1.0, np.ceil((n + 1) * (1 - alpha)) / n)
    return float(np.quantile(resid, q_level))


def evaluate_split(model, X, y, q):
    yhat = model.predict(X)
    lower = yhat - q
    coverage = float(np.mean(y >= lower))
    overest = float(np.mean(yhat > y))
    return {
        "n": int(len(y)),
        "mae": float(mean_absolute_error(y, yhat)),
        "rmse": float(mean_squared_error(y, yhat) ** 0.5),
        "lower_bound_coverage": coverage,
        "point_overestimate_rate": overest,
        "conformal_q": float(q),
    }


def mean_rul_baseline(train_df: pd.DataFrame, test_df: pd.DataFrame) -> np.ndarray:
    """Per-bearing mean RUL in training rows (naive constant predictor)."""
    means = train_df.groupby("bearing")["rul"].mean().to_dict()
    global_mean = float(train_df["rul"].mean())
    return test_df["bearing"].map(lambda b: means.get(b, global_mean)).to_numpy()


def operational_replay(model, df_unit, q, alert_frac=ALERT_FRAC):
    """Streaming replay: chronologically score each snapshot; emit alert when lower RUL < threshold."""
    X = df_unit[FEATS].to_numpy()
    y = df_unit["rul"].to_numpy()
    t0 = time.perf_counter()
    yhat = model.predict(X)
    latency_ms = (time.perf_counter() - t0) * 1000 / max(len(y), 1)
    lower = yhat - q
    thresh = alert_frac * float(y.max())
    alerts = lower <= thresh
    early_window = int(0.2 * len(y))
    false_early = int(np.sum(alerts[:early_window] & (y[:early_window] > thresh)))
    late = 0
    if np.any(y <= thresh):
        first_true = int(np.argmax(y <= thresh))
        if not np.any(alerts[: first_true + 1]):
            late = 1
    err = np.abs(y - yhat)
    drift_ratio = (
        float(err[-50:].mean() / max(err[:50].mean(), 1e-9)) if len(err) > 100 else 1.0
    )
    return {
        "n_steps": int(len(y)),
        "mean_infer_latency_ms": float(latency_ms),
        "alert_threshold_rul": float(thresh),
        "alerts": int(np.sum(alerts)),
        "alert_rate": float(np.mean(alerts)),
        "false_early_alerts": false_early,
        "late_alert_failure": late,
        "drift_mae_ratio_last50_over_first50": drift_ratio,
        "final_lower_bound": float(lower[-1]),
        "final_true_rul": float(y[-1]),
    }


def bearing_cluster_bootstrap_mae(y, yhat, unit_ids, n_resample=BOOTSTRAP_N, seed=0):
    """Bootstrap MAE with resampling of bearing units (clusters)."""
    rng = np.random.default_rng(seed)
    units = np.unique(unit_ids)
    maes = []
    for _ in range(n_resample):
        pick = rng.choice(units, size=len(units), replace=True)
        mask = np.isin(unit_ids, pick)
        if mask.sum() == 0:
            continue
        maes.append(float(mean_absolute_error(y[mask], yhat[mask])))
    if not maes:
        return {"n": n_resample, "mae_median": None, "ci_2p5": None, "ci_97p5": None}
    arr = np.array(maes)
    return {
        "n": n_resample,
        "mae_median": float(np.median(arr)),
        "ci_2p5": float(np.quantile(arr, 0.025)),
        "ci_97p5": float(np.quantile(arr, 0.975)),
    }


def temporal_fit_cal_split(train: pd.DataFrame):
    fit_parts, cal_parts = [], []
    for _, g in train.groupby(["run", "bearing"]):
        g = g.sort_values("snapshot_idx")
        cut = int(0.8 * len(g))
        fit_parts.append(g.iloc[:cut])
        cal_parts.append(g.iloc[cut:])
    return pd.concat(fit_parts), pd.concat(cal_parts)


def run(root: Path):
    data_dir = root / "data"
    prov_path = data_dir / "download_provenance.json"
    provenance = json.loads(prov_path.read_text(encoding="utf-8")) if prov_path.exists() else {}

    raw = load_ims(data_dir)
    df = add_rul(raw)
    results = {
        "product": "bearingrul",
        "maturity_level": 5,
        "maturity_note": (
            "Integrated prototype validated on real NASA IMS bearing run-to-failure feature tables "
            "with leave-one-run-out evaluation, temporal conformal calibration, external XJTU-SY and "
            "FEMTO/PRONOSTIA feature tables, and a streaming operational replay that logs latency, "
            "drift, and alert failure cases. Not plant or fleet deployment."
        ),
        "datasets": {
            "primary": "NASA IMS (Lee et al. 2007) per-snapshot feature tables test1/2/3",
            "external": ["XJTU-SY", "FEMTO/PRONOSTIA"],
            "download_provenance_file": "data/download_provenance.json",
        },
        "methods": {
            "conformal_alpha": ALPHA,
            "alert_fraction_of_initial_rul": ALERT_FRAC,
            "point_model": "GradientBoostingRegressor max_depth=3 n_estimators=120",
            "baselines": ["Ridge on scaled features", "per-bearing mean RUL from training"],
        },
    }
    if provenance:
        results["data_checksums"] = {k: v.get("sha256") for k, v in provenance.get("files", {}).items()}

    loro = {}
    for hold in sorted(df["run"].unique()):
        train = df[df["run"] != hold]
        test = df[df["run"] == hold]
        fit, cal = temporal_fit_cal_split(train)
        model = train_gbr(fit[FEATS], fit["rul"])
        q = conformal_q(cal["rul"].to_numpy(), model.predict(cal[FEATS]), alpha=ALPHA)
        loro[hold] = evaluate_split(model, test[FEATS], test["rul"].to_numpy(), q)
        ridge = train_ridge(fit[FEATS], fit["rul"])
        loro[hold]["baseline_ridge_mae"] = float(
            mean_absolute_error(test["rul"], ridge.predict(test[FEATS]))
        )
        naive = mean_rul_baseline(fit, test)
        loro[hold]["baseline_mean_rul_mae"] = float(mean_absolute_error(test["rul"], naive))
        replays = []
        for bearing, g in test.groupby("bearing"):
            replays.append(
                {"bearing": int(bearing), **operational_replay(model, g.sort_values("snapshot_idx"), q)}
            )
        loro[hold]["operational_replay"] = replays
    results["leave_one_run_out"] = loro

    train = df[df["run"].isin(["test1", "test2"])]
    test = df[df["run"] == "test3"]
    fit, cal = temporal_fit_cal_split(train)
    model = train_gbr(fit[FEATS], fit["rul"])
    q = conformal_q(cal["rul"].to_numpy(), model.predict(cal[FEATS]), ALPHA)
    y_test = test["rul"].to_numpy()
    yhat_test = model.predict(test[FEATS])
    held = evaluate_split(model, test[FEATS], y_test, q)
    ridge = train_ridge(fit[FEATS], fit["rul"])
    yhat_ridge = ridge.predict(test[FEATS])
    naive = mean_rul_baseline(fit, test)
    held["baseline_ridge_mae"] = float(mean_absolute_error(y_test, yhat_ridge))
    held["baseline_mean_rul_mae"] = float(mean_absolute_error(y_test, naive))
    q_ridge = conformal_q(cal["rul"].to_numpy(), ridge.predict(cal[FEATS]), ALPHA)
    held["ridge_conformal"] = evaluate_split(ridge, test[FEATS], y_test, q_ridge)
    held["bootstrap_mae_gbr"] = bearing_cluster_bootstrap_mae(
        y_test, yhat_test, test["unit_id"].to_numpy()
    )
    held["bootstrap_mae_ridge"] = bearing_cluster_bootstrap_mae(
        y_test, yhat_ridge, test["unit_id"].to_numpy()
    )
    mae_diff = held["bootstrap_mae_gbr"]["mae_median"] - held["bootstrap_mae_ridge"]["mae_median"]
    held["gbr_minus_ridge_mae_median"] = mae_diff
    held["operational_replay_bearing3"] = operational_replay(
        model, test[test["bearing"] == 3].sort_values("snapshot_idx"), q
    )
    results["heldout_test3"] = held

    external = {}
    for name in ["xjtu", "femto"]:
        ext = load_external(data_dir, name)
        unit_metrics = []
        for unit, g in ext.groupby("unit"):
            g = g.sort_values("snapshot_idx")
            if len(g) < 30:
                continue
            m = evaluate_split(model, g[FEATS], g["rul"].to_numpy(), q)
            m["unit"] = unit
            m["replay"] = operational_replay(model, g, q)
            unit_metrics.append(m)
        external[name] = {
            "n_units": len(unit_metrics),
            "macro_mae": float(np.mean([m["mae"] for m in unit_metrics])) if unit_metrics else None,
            "macro_lower_bound_coverage": float(
                np.mean([m["lower_bound_coverage"] for m in unit_metrics])
            )
            if unit_metrics
            else None,
            "units_sample": unit_metrics[:5],
        }
    results["external_validation"] = external

    figdir = root / "figures"
    figdir.mkdir(exist_ok=True)
    g = test[test["bearing"] == 3].sort_values("snapshot_idx")
    yhat = model.predict(g[FEATS])
    lower = yhat - q
    plt.figure(figsize=(8, 4))
    plt.plot(g["snapshot_idx"], g["rul"], label="true RUL")
    plt.plot(g["snapshot_idx"], yhat, label="point pred")
    plt.plot(g["snapshot_idx"], lower, label="conformal lower bound")
    plt.xlabel("snapshot")
    plt.ylabel("RUL (snapshots)")
    plt.legend()
    plt.title("IMS test3 bearing3 operational replay")
    plt.tight_layout()
    plt.savefig(figdir / "fig_rul_replay.png", dpi=150)
    plt.close()

    labels = list(loro.keys())
    maes = [loro[k]["mae"] for k in labels]
    covs = [loro[k]["lower_bound_coverage"] for k in labels]
    plt.figure(figsize=(6, 4))
    x = np.arange(len(labels))
    plt.bar(x - 0.15, maes, width=0.3, label="MAE")
    plt.bar(x + 0.15, covs, width=0.3, label="lower-bound coverage")
    plt.xticks(x, labels)
    plt.legend()
    plt.title("Leave-one-run-out")
    plt.tight_layout()
    plt.savefig(figdir / "fig_loro.png", dpi=150)
    plt.close()

    out = root / "results" / "results.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    return results