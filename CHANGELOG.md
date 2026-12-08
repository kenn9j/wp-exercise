# Changelog

Newest first. One entry per merged PR, written by skill `commit-full`. Unmerged work is headed `Unreleased on <branch>`.


## Unreleased on `fix-grace-review-35` — Forward fix for Grace's review of #35 (2026-12-08)
- `data/defects.json`: key `out_of_order_history_turns` renamed `out_of_order_swapped_pairs` (3 swapped adjacent pairs, 6 lines).
- README planted-defects table; `.gitignore` listed as WP-Builder's file; AGENTS.md rule 8 and decision 0004 (proposed, pending Kenny).
- Not a release yet: version and title set at the bump when this PR is next to merge.
## 0.2.0 — Synthetic data generator (2026-12-08)
- `src/datagen/`: seeded, byte-reproducible history (305 lines, 300 valid turns, 10 customers, 30 conversations, six months) and replay (25 lines, 3 storylines) with planted defects listed in `data/defects.json`.
- `justfile`: `src/` on PYTHONPATH so `just gen` works.
- Review: fallback reviewer subagent, 7 findings, all fixed (`docs/reviews/pr35-datagen.md`).
- Verified: 32 tests, 99% coverage; CI green.

## 0.1.0 — Scaffold, procedural layer and contract (2026-12-08)
- Procedural layer: AGENTS.md generated from `.ruler/`, project reference, skills (tests-first, commit-quick, commit-full), lanes and models, justfile, CI with 65% coverage gate and AGENTS budget.
- Contract v1: `TurnEvent`, DDL, `Source` protocol, memory types, intent rules CSV, 10 fixture lines, expected results for every table.
- Decisions: 0001 DuckDB + dbt with file replay; 0002 convergence contract; 0003 agent context from .ruler and commit skills.
- Verified: 14 tests, 100% coverage on contract; CI green.
