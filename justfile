# Commands for wp-exercise. `just` lists them.
db := env_var_or_default("WP_DB", "data/warehouse.duckdb")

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

# AGENTS.md must stay under its byte budget
budget:
    @test $(wc -c < AGENTS.md) -le 8000 || (echo "AGENTS.md over 8000 bytes" && exit 1)

# Everything CI runs
ci: budget test

# End-to-end: batch load, replay, models (wired in PR 5)
demo:
    @echo "demo is wired in the integration PR (#21)"
