# Project reference (current state only)

> Verified as of 2026-12-08, v0.7.5. Current state only: history goes to `CHANGELOG.md`,
> reasons go to `docs/decisions/`. Keep under 120 lines; replace, do not append.

## Version
| Item | Value |
|---|---|
| Version | 0.7.5 (`pyproject.toml`) |
| Versioning | Semver from 0.1.0. One minor bump per merged PR while < 1.0; patch for fix-only PRs. Bump is the last commit on the PR branch (skill `commit-full`). |

## What exists
| Area | State | Where |
|---|---|---|
| Contract v1 | Built, tested | `src/contract/` (rules in its README) |
| Ingest (lane A) | Built (#12): `ingest_line` per line, `load` per source; blank lines ignored | `src/ingest/` |
| dbt models (lane B) | Built (#15): real source by default; `--vars '{raw_turns_source: fixtures}'` for fixtures | `dbt/` |
| Replayer + compaction (lane C) | Built (#18): `Replayer`, `build_memory`, `apply_turn`, `build_all` | `src/memory/` |
| Synthetic data | Built (#8): `just gen` writes `data/history.jsonl`, `replay.jsonl`, `defects.json` | `src/datagen/` |
| Integration, `just demo` | Built (#21): `python -m pipeline`; convergence tests in `src/pipeline/tests/` | `src/pipeline/` |
| Monitors | Built (#24): `python -m monitors --db <file> --once` or `--serve 9108` | `src/monitors/` |
| Container + KIND | Built (#25): `just kind-up`, `just kind-run` on an existing kind cluster (default `linx`) | `Containerfile`, `k8s/`, `docs/operations/kind.md` |

## Key decisions (only those that constrain work outside their own area)
| Decision | Rule |
|---|---|
| `docs/decisions/0001-duckdb-dbt-file-replay.md` | DuckDB + dbt-duckdb; replay file through the same `Source` protocol as batch |
| `docs/decisions/0002-convergence-contract.md` | dbt and Python builds of `user_memory` must be equal; rules pinned in the contract |
| `docs/decisions/0003-agent-context-and-commit-skills.md` | Edit `.ruler/` sources, never root AGENTS.md/CLAUDE.md; lanes commit with commit-quick only |
| `docs/decisions/0004-integrator-commits-on-lane-branches.md` | WP-Builder may commit its own files on a lane branch (never `src/<pkg>/` or `dbt/`); scope `integration`/`release`, declared in the PR body |
| `docs/decisions/0006-review-process-and-cluster.md` | Green PR → `to:reviewer`; own reviewer after 10 min; late findings fixed forward. KIND: existing cluster only, context `kind-<cluster>` |

## Documentation map
| Need | Read |
|---|---|
| Why this exists | `docs/design/problem-statement.md` |
| How it fits together | `docs/design/solution-design.md`, `docs/design/sequence.md` |
| Who builds what, models | `docs/design/ai-engineering.md`, `.agents/lanes.md` |
| Coding standards | `docs/reference/CODE_QUALITY_*.md` |

If you cannot find where something lives, stop and ask Kenny; do not guess.
