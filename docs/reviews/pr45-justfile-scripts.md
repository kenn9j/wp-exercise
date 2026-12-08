# Review: PR #45 (justfile scripts into scripts/), late review

Reviewer: separate reviewer subagent (claude-opus-5-5); read-only and dry-run only. **Verdict: approve.** #45 was already in main (via `kind-manifests` and #40). Every script derives `context="kind-${cluster}"`; nothing reads a context from the environment; the guard runs before every kind recipe (and now also before `kind-load`); recipe names, parameters and defaults are unchanged; `set -euo pipefail`, quoted arguments, mode 100755; no leaks; 224 tests.
| # | Sev | Finding | Response (forward fix in #46) |
|---|---|---|---|
| 1 | should | `kind-run.sh:17`: under `set -e`, one failed `kubectl get job` ends the wait loop with no logs. | Fixed: `... 2>/dev/null \|\| true`, so it retries as before. |
| 2 | could | `kind-guard.sh`: `grep -q` under `pipefail` can report a false "missing" on SIGPIPE. | Fixed: output captured first, then matched. |
| 3 | could | `kind-load.sh`: a fixed tar path on shared `/tmp`. | Fixed: `mktemp`. |
| 4 | could | `{{db}}`, `{{seed}}`, `{{kind_cluster}}` passed unquoted. | Fixed: `{{quote(...)}}` for every script argument. |
Verified: `bash -n` on all scripts; `just --dry-run` shows quoted arguments; `just kind-status` (guard plus read-only get pods on `kind-linx`) works; 228 tests.
