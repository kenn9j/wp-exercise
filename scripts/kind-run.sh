#!/usr/bin/env bash
# Run the batch job once from the CronJob, wait up to 10 minutes, print its logs.
# Usage: kind-run.sh <cluster>
# Exit status: 0 if Job batch-manual succeeded, 1 otherwise.
# Safety: every kubectl call is pinned with --context kind-<cluster>, derived here,
# never taken from the environment. Run kind-guard.sh before this script.
set -euo pipefail

cluster="${1:?usage: kind-run.sh <cluster>}"
context="kind-${cluster}"
kc=(kubectl --context "$context" -n wp-memory)

"${kc[@]}" delete job batch-manual --ignore-not-found || true
"${kc[@]}" create job batch-manual --from=cronjob/batch

for _ in $(seq 1 120); do
  state=$("${kc[@]}" get job batch-manual -o jsonpath='{.status.succeeded}{.status.failed}' 2>/dev/null || true)
  [ -n "$state" ] && break
  sleep 5
done

"${kc[@]}" logs job/batch-manual
[ "$("${kc[@]}" get job batch-manual -o jsonpath='{.status.succeeded}')" = "1" ] || {
  echo "batch-manual failed"
  exit 1
}
