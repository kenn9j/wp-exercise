#!/usr/bin/env bash
# End-to-end demo: generate data, batch load, live replay, dbt models, convergence check.
# Usage: demo.sh <seed> <delay> <db-path>   (the justfile passes its defaults: 42, 0, WP_DB)
# Writes data/ and the DuckDB file at <db-path>; synthetic data only.
# Final line printed by the pipeline: "convergence: N customers, 0 differences".
set -euo pipefail

seed="${1:?usage: demo.sh <seed> <delay> <db-path>}"
delay="${2:?usage: demo.sh <seed> <delay> <db-path>}"
db="${3:?usage: demo.sh <seed> <delay> <db-path>}"

uv run python -m datagen --seed "$seed" --out data
uv run python -m pipeline --db "$db" --history data/history.jsonl --replay data/replay.jsonl --delay "$delay"
