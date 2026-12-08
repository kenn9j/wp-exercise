## Fallback review: PR #40 (Container and KIND manifests)

Reviewer: separate reviewer subagent (claude-opus-5-5) that did not see the KIND subagent's work. It used read-only commands only, all with `--context kind-linx -n wp-memory`. **Verdict: changes requested.** It found no secrets, tokens, kubeconfig content, emails or local paths. In the cluster: PVC Bound, replayer 1/1 Running with 0 restarts, manual and scheduled batch jobs both Complete.

| # | Sev | Finding | Response (ff51e86 unless noted) |
|---|---|---|---|
| 1 | medium | `kind-run` creates a Job outside the CronJob, so `concurrencyPolicy: Forbid` does not stop it overlapping a scheduled run on the same DuckDB file. | Fixed: the batch script takes `flock -n /data/batch.lock` and exits cleanly if one is already running. |
| 2 | medium | `KUBE_CONTEXT` from the environment could point the recipes at a non-kind cluster (e.g. `kind-down` deleting a namespace on production). | Fixed: the context is derived as `kind-<cluster>` and never read from the environment; every kind recipe runs `_kind-guard` (the cluster exists and the context exists). |
| 3 | medium | On `main` the image cannot build (no `dbt/`, no `pipeline`), so "Closes #25" would close the issues with a deliverable that does not work. | PR set to draft; it merges only after the lanes and integration (#21) are in `main`, then gets a fresh-clone build. |
| 4 | low | `kind-run` waits 10 minutes on a failed job. | Fixed: polls for succeeded or failed, prints the logs, fails fast. |
| 5 | low | `.dockerignore` misses `.claude`, `internal`, nested data, DuckDB and env files. | Fixed. |
| 6 | low | Base images float (`uv:latest`, `python:3.12-slim`). | Fixed: `python:3.12.11-slim`, `uv:0.7.21` (versions pinned; digests not pinned). |
| 7 | low | Containers lack `allowPrivilegeEscalation: false`, `drop: [ALL]`, `RuntimeDefault` seccomp. | Fixed on both workloads; server dry-run passes. |
| 8 | nit | The docs omit that `kind-up` restarts the replayer; the cluster name `linx` is environment-specific. | Docs fixed. `linx` is kept on purpose: Kenny's instruction is to reuse the existing `kind-linx` cluster, and it can be overridden with `KIND_CLUSTER`. |

## WP-Builder re-review of #40 at `ff51e86`
Reviewer: separate re-reviewer subagent (claude-sonnet-5-5), new to this PR; it checked prior findings (fallback and Grace) and the delta. **Verdict: changes requested.**
Tests it ran: At head ff51e86 in a scratch worktree (since removed), `uv sync -q && PYTHONPATH=src uv run pytest -q` gave 32 passed with 99% coverage. `kubectl --context kind-linx apply --dry-run=server -f k8s/` passed for the namespace, PVC, CronJob and Deployment. Read-only `get pods,jobs` in wp-memory showed t

| Prior finding status | Finding |
|---|---|
| partly | 1 (medium) kind-run Job can overlap a scheduled run on the same DuckDB file |
| closed | 2 (medium) KUBE_CONTEXT from environment could target production |
| open | 3 (medium) Image cannot build on main; do not close issues until the lanes and integration are in main |
| closed | 4 (low) kind-run waits 10 minutes on a failed job |
| closed | 5 (low) .dockerignore gaps |
| closed | 6 (low) floating base images |
| closed | 7 (low) container securityContext |
| closed | 8 (nit) docs omit that kind-up restarts the replayer, and linx is environment-specific |

| New | Finding |
|---|---|
| should | The `flock -n ... // exit 0` skip is counted as success by kind-run. |
| could | The image tar is written to a fixed /tmp/wp-memory-dev.tar and is not removed if `kind load` fails. |
| could | The poll has no error handling for kubectl failures. |

**WP-Builder response:** SHOULD fixed in bc91333: the batch now waits for the lock (`flock -w 900`) and fails on timeout instead of exiting 0. COULDs (tar cleanup, poll error handling) deferred. Stays draft until #21.
`to:reviewer` stays on for a late review from Grace.
### Verified after fixes (12:09)
Fresh clone of `kind-manifests` merged with main: `just kind-up` built the image, loaded it into `kind-linx` and applied the manifests; `just kind-run`: ingest 300/2/3 and replay 24/1, dbt PASS=31 WARN=3 ERROR=0, **convergence: 10 customers, 0 differences**; replayer restarted on the new image.
