#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/download_data.py
python3 run.py
python3 -m pytest -q