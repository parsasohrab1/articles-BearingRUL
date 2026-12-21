# BearingRUL — conformal lower-bound RUL alerts on NASA IMS

**Author:** Mohammad Parsa Sohrabi (محمد پارسا سهرابی) <oil.ms.sohrabi@gmail.com>  
**Affiliation:** Petro Pala Toos, Tehran, Iran; Parsa International Group, Istanbul, Turkey  
**Product slug:** `bearingrul`  
**Repository:** https://github.com/parsasohrab1/articles-BearingRUL

## Maturity level 5 (evidence)

**Maturity level 5** — integrated prototype validated on real NASA IMS bearing run-to-failure **feature tables** in a streaming operational-replay harness (per-snapshot scoring with latency, drift, and alert-failure reporting), with leave-one-run-out evaluation, temporal conformal calibration, external validation on XJTU-SY and FEMTO/PRONOSTIA feature tables, and reproducible `results/results.json`. Plant or fleet deployment is **out of scope**.

| Evidence | Present | Location |
|---|---|---|
| Public dataset download + checksums | yes | `scripts/download_data.py`, `data/download_provenance.json` |
| Runnable pipeline | yes | `src/bearingrul/pipeline.py`, `run.py` |
| Unit tests | yes | `tests/test_pipeline.py` |
| results.json + figures | yes | `results/`, `figures/` |
| Leave-one-run-out + temporal cal | yes | `results.json` → `leave_one_run_out` |
| External validation | yes | `external_validation` |
| Operational replay | yes | `operational_replay` fields |
| environment.lock | yes | `environment.lock` |

## One-command reproducible run

```bash
bash scripts/run_all.sh
```

Or:

```bash
python3 scripts/download_data.py && python3 run.py && python3 -m pytest -q
```

## Data licence

Public feature-table extracts only (see `download_provenance.json` for URLs and SHA-256). Cite NASA IMS (Lee et al., 2007) and the original dataset providers in the manuscript.