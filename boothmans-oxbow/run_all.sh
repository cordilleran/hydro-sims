#!/usr/bin/env bash
# Model and figures from the data in this repository (about two minutes). Use `--fetch` to download the data again first.
set -euo pipefail
cd "$(dirname "$0")"
if [ "${1:-}" = "--fetch" ]; then python scripts/1_get_map_data.py; python scripts/2_get_flows.py; fi
python scripts/3_run_model.py
python scripts/4_animate.py
