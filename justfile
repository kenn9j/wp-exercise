# Project commands. `just --list` shows them; multi-line shell lives in scripts/.
db := env_var_or_default("WP_DB", "data/warehouse.duckdb")
# The kube context is DERIVED from the kind cluster name, never taken from the environment,
# so these recipes cannot reach a non-kind cluster.
kind_cluster := env_var_or_default("KIND_CLUSTER", "linx")
kube_context := "kind-" + kind_cluster
image_ref := "localhost/wp-memory:dev"
export KIND_EXPERIMENTAL_PROVIDER := "podman"

# Packages live under src/ (no build step): make `python -m <pkg>` work for every recipe
export PYTHONPATH := "src"

default:
    @just --list

# --- setup and test ---

# Install dependencies
setup:
    uv sync

# Python tests with the 65% coverage gate
test:
    uv run pytest

# Everything CI runs
ci: budget test

# --- data and demo ---

# dbt build (models + tests) against the DuckDB file
dbt-build:
    cd dbt && WP_DB=../{{db}} uv run dbt build --profiles-dir .

# Generate synthetic history and replay files into data/
gen seed="42":
    uv run python -m datagen --seed {{seed}} --out data

# End-to-end: generate data, batch load, live replay, dbt models, convergence check
demo seed="42" delay="0":
    scripts/demo.sh {{quote(seed)}} {{quote(delay)}} {{quote(db)}}

# Data-quality monitors once, as JSON (status ok / breach / error)
monitors db=db:
    uv run python -m monitors --db {{quote(db)}} --once

# --- agent context ---

# Agent context size budgets: AGENTS source <= 8000 bytes, PROJECT_REFERENCE <= 6000, generated AGENTS.md <= 16000
budget:
    scripts/budget.sh

# Regenerate AGENTS.md and CLAUDE.md from .ruler/
ruler-apply:
    ruler apply --config .ruler/ruler.toml

# --- container and kind (never creates clusters; kube context is derived as kind-<cluster>) ---

# Build the container image with podman
image:
    podman build -f Containerfile -t {{image_ref}} .

# Refuse to run unless the kind cluster and its context exist
_kind-guard:
    scripts/kind-guard.sh {{quote(kind_cluster)}}

# Load the image into the existing kind cluster
kind-load: _kind-guard
    scripts/kind-load.sh {{quote(kind_cluster)}} {{quote(image_ref)}}

# Build, load and apply manifests (the kind cluster must already exist)
kind-up: _kind-guard
    just image
    just kind-load
    scripts/kind-up.sh {{quote(kind_cluster)}}

# Run the batch job once from the CronJob, wait, print logs
kind-run: _kind-guard
    scripts/kind-run.sh {{quote(kind_cluster)}}

# Pods in the wp-memory namespace
kind-status: _kind-guard
    kubectl --context {{kube_context}} -n wp-memory get pods

# Remove only the wp-memory namespace
kind-down: _kind-guard
    kubectl --context {{kube_context}} delete namespace wp-memory
