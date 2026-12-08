# Project commands. `just` lists them.
db := env_var_or_default("WP_DB", "data/warehouse.duckdb")
kube_context := env_var_or_default("KUBE_CONTEXT", "kind-linx")
kind_cluster := env_var_or_default("KIND_CLUSTER", "linx")
image_ref := "localhost/wp-memory:dev"
export KIND_EXPERIMENTAL_PROVIDER := "podman"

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

# Build the container image with podman
image:
    podman build -f Containerfile -t {{image_ref}} .

# Load the image into the existing kind cluster
kind-load:
    podman save -o /tmp/wp-memory-dev.tar {{image_ref}}
    kind load image-archive /tmp/wp-memory-dev.tar --name {{kind_cluster}}
    rm -f /tmp/wp-memory-dev.tar

# Build, load and apply manifests (the kind cluster must already exist)
kind-up:
    @kind get clusters 2>/dev/null | grep -qx '{{kind_cluster}}' || (echo "kind cluster '{{kind_cluster}}' not found: create it first (this recipe never creates clusters)" && exit 1)
    just image
    just kind-load
    kubectl --context {{kube_context}} apply -f k8s/00-namespace.yaml
    kubectl --context {{kube_context}} apply -f k8s/
    kubectl --context {{kube_context}} -n wp-memory rollout restart deployment/replayer

# Run the batch job once from the CronJob, wait, print logs
kind-run:
    -kubectl --context {{kube_context}} -n wp-memory delete job batch-manual --ignore-not-found
    kubectl --context {{kube_context}} -n wp-memory create job batch-manual --from=cronjob/batch
    kubectl --context {{kube_context}} -n wp-memory wait --for=condition=complete job/batch-manual --timeout=600s || (kubectl --context {{kube_context}} -n wp-memory logs job/batch-manual; exit 1)
    kubectl --context {{kube_context}} -n wp-memory logs job/batch-manual

# Pods in the wp-memory namespace
kind-status:
    kubectl --context {{kube_context}} -n wp-memory get pods

# Remove only the wp-memory namespace
kind-down:
    kubectl --context {{kube_context}} delete namespace wp-memory
