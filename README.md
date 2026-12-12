# BearingRUL — conformal lower-bound RUL alerts on NASA IMS

**Author:** Mohammad Parsa Sohrabi <oil.ms.sohrabi@gmail.com>  
**Affiliation:** Petro Pala Toos, Tehran, Iran; Parsa International Group, Istanbul, Turkey  
**Product slug:** `bearingrul`  

**Host note:** Product repository for the accompanying manuscript; TRL5 evidence below.
## TRL claim (honest)

**TRL5 — integrated prototype validated on real NASA IMS bearing run-to-failure features in a relevant operational-replay environment (streaming snapshot scoring with latency/drift/failure-case reporting), with external validation on XJTU-SY and FEMTO/PRONOSTIA feature tables. Not plant fleet deployment.**

Operator / plant / TSO / OEM fleet deployment is **out of scope** of this evidence.

## Evidence table

| Evidence | Present | Location / note |
|---|---|---|
| Public dataset download script | yes | scripts/download_data.py |
| Runnable integrated prototype | yes | src/bearingrul/pipeline.py + run.py |
| Unit tests | yes | tests/test_pipeline.py |
| results.json + figures | yes | results/, figures/ |
| Leave-one-run-out + temporal cal | yes | results.json leave_one_run_out |
| External dataset validation | yes | XJTU-SY + FEMTO |
| Operational streaming replay | yes | latency/drift/failure-case fields |
| environment.lock | yes | environment.lock |

## One-command reproducible run

```bash
python scripts/download_data.py && python run.py && pytest -q
```

## Licence / data

Public datasets only. Cite original dataset providers in the manuscript. Do not redistribute raw third-party dumps beyond what the download script fetches.
