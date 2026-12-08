# Running on a local kind cluster

Runs the pipeline as a Kubernetes CronJob plus a live replayer on an EXISTING kind
cluster. The recipes never create or delete clusters.

## Prerequisites
- A kind cluster, default name `linx` (context `kind-linx`) with a default
  StorageClass `standard`. Override with `KIND_CLUSTER=<name>`; the kube context is always `kind-<name>` (never read from the environment).
- podman (no docker). The justfile sets `KIND_EXPERIMENTAL_PROVIDER=podman`.
- `kubectl`, `kind`, `just`.

Every kubectl call passes `--context {{kube_context}}` explicitly, so the current
kubeconfig context is never used or changed.

## Commands
| Command | Does |
|---|---|
| `just image` | `podman build` of `Containerfile` into `localhost/wp-memory:dev` |
| `just kind-load` | `podman save` to a tar, `kind load image-archive` into the cluster |
| `just kind-up` | Checks the cluster exists, builds, loads, applies `k8s/`, restarts the replayer (it replays from scratch into a fresh `live.duckdb`) |
| `just kind-run` | Creates Job `batch-manual` from the CronJob, waits, prints its log |
| `just kind-status` | Pods in namespace `wp-memory` |
| `just kind-down` | Deletes namespace `wp-memory` (and with it the PVC and data) |

Pods use `imagePullPolicy: Never`, so the image must be loaded first.

## What runs where
Namespace `wp-memory`, one 1Gi PVC `wp-data` (`standard`) mounted at `/data`.

| Workload | Data | What |
|---|---|---|
| CronJob `batch` (every 15 min, `Forbid`) | `/data/warehouse.duckdb` | Generates seed-42 data if missing, loads history, replays, runs dbt, checks convergence |
| Deployment `replayer` (1 replica) | `/data/live.duckdb` | Replays the replay file at 2 s per line through the same ingest, then sleeps |

Expected job log: ingest counts, dbt `PASS=34 ... ERROR=0`, and
`convergence: 10 customers, 0 differences`.

## Single-writer limitation
DuckDB allows one writing process per file. The batch job and the replayer therefore
use separate files and separate generated-data directories. Do not scale `replayer`
above 1 and do not point both at the same `.duckdb` file. `concurrencyPolicy: Forbid`
keeps two batch runs from overlapping.

## Cleanup
`just kind-down` removes the namespace only. Nothing outside `wp-memory` is touched.
The image stays in the node's containerd cache; it is harmless.
