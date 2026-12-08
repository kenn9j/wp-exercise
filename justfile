# Project commands. `just` lists them.
db := env_var_or_default("WP_DB", "data/warehouse.duckdb")

# Packages live under src/ (no build step): make `python -m <pkg>` work for every recipe
export PYTHONPATH := "src"

default:
    @just --list

# Install dependencies
setup:
    uv sync

# Python tests with the 65% coverage gate
test:
    uv run pytest

# dbt build (models + tests) against the DuckDB file
dbt-build:
    cd dbt && WP_DB=../{{db}} uv run dbt build --profiles-dir .

# Generate synthetic history and replay files into data/
gen seed="42":
    uv run python -m datagen --seed {{seed}} --out data

# Agent context must stay small: AGENTS source <= 8000 bytes, PROJECT_REFERENCE <= 6000, generated AGENTS.md <= 16000
budget:
    @test $(wc -c < .ruler/AGENTS.md) -le 8000 || (echo ".ruler/AGENTS.md over 8000 bytes" && exit 1)
    @test $(wc -c < .ruler/PROJECT_REFERENCE.md) -le 6000 || (echo "PROJECT_REFERENCE over 6000 bytes" && exit 1)
    @test $(wc -c < AGENTS.md) -le 16000 || (echo "AGENTS.md over 16000 bytes" && exit 1)

# Regenerate AGENTS.md and CLAUDE.md from .ruler/
ruler-apply:
    ruler apply --config .ruler/ruler.toml

# Everything CI runs
ci: budget test

# End-to-end: batch load, replay, models (wired in PR 5)
demo:
    @echo "demo is wired in the integration PR (#21)"
