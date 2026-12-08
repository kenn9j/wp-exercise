# Changelog

Newest first. One entry per merged PR, written by skill `commit-full`. Unmerged work is headed `Unreleased on <branch>`.

## 0.7.5 — Decisions 0004 and 0005 decided (2026-12-08)
- 0004 (WP-Builder commits on lane branches, declared) and 0005 (path to production) moved from draft to decided by Kenny; AGENTS.md rule 8 is no longer marked proposed.
- Decisions: `docs/decisions/0004-integrator-commits-on-lane-branches.md`, `docs/decisions/0005-path-to-production.md`.

## 0.7.4 — Close-out for #49: README quick start and playback deck link (2026-12-08)
- #49 (merged before its close-out, shipped inside 0.7.3): README quick start from a bare machine (uv; `just` via `uv tool install rust-just` or `uvx`) and links to the playback deck.
- The deck is a claude.ai artifact: readers can open it only once Kenny shares it.
- Review: `docs/reviews/pr49-readme-quickstart.md` (late review, approve).

## 0.7.3 — Decision 0006: review process and pre-existing kind cluster (2026-12-08)
- Records two of Kenny's calls: fallback and re-reviews by WP-Builder's reviewers, `to:reviewer` kept on for late external reviews, late findings fixed forward; KIND reuses an existing cluster and never targets another context.
- Decision: `docs/decisions/0006-review-process-and-cluster.md`.

## 0.7.2 — Lanes and models as run (2026-12-08)
- `.agents/lanes.md` records the model each piece of work actually ran on (container work ran on Sonnet, planned Haiku), plus the reviewers, the refactor session and the deck.
- `just monitors [db]`: the README's monitor command failed from a fresh clone (`No module named monitors`, no `src/` on the path); the recipe applies the justfile's PYTHONPATH.
- Verified: fresh clone of main at 33a71dd: `just setup`, `just test` (228 passed), `just demo` (dbt PASS=32 WARN=3 ERROR=0, convergence 10 customers, 0 differences).

## 0.7.1 — Forward fixes: Grace's review of #35, late review of #45 (2026-12-08)
- `data/defects.json`: key `out_of_order_history_turns` renamed `out_of_order_swapped_pairs` (3 swapped adjacent pairs, 6 lines).
- `.gitignore` listed as WP-Builder's file; AGENTS.md rule 8 and decision 0004 (proposed, pending Kenny). Record: `docs/reviews/pr35-datagen.md`.
- Scripts (late review of #45): kind-run keeps retrying on a transient kubectl error; kind-guard has no SIGPIPE false negative; kind-load uses `mktemp`; the justfile quotes script arguments. Record: `docs/reviews/pr45-justfile-scripts.md`.

## 0.7.0 — Answers to the independent review; submission docs (2026-12-08)
- Monitors: a database without `raw_turns`/`dead_letter` breaches `required_tables_missing` instead of reporting ok with every check skipped.
- Contract rule 9 and a dbt test: a conversation belongs to exactly one customer.
- README for submission: commands and expected output, the 3 expected dbt warnings, customer and failure stories, enforced vs advisory controls, agents used, Kenny's decisions, traceability. Decision 0005 (draft): path to production and the gaps an incident reviewer would ask about. `docs/war-stories.md`.
- Verified: 226 tests, 96.8% coverage; dbt fixtures PASS=35; `just demo` convergence 10 customers, 0 differences.

## 0.6.0 — Monitors as metrics, container and KIND (2026-12-08)
- `src/monitors/` (#39): timeliness (on historical synthetic data this measures data age, so a breach is expected), freshness, volume landed in a window, validity by reason, uniqueness, completeness. Thresholds come from env, validated at startup. `python -m monitors --once` (exit 2 when evaluation fails) or `--serve` `/metrics` with `wp_monitor_up`. #39 merged before its close-out commit, so its entry and review record (`docs/reviews/pr39-monitors.md`) land here.
- Container and KIND (#40): `Containerfile` (non-root, pinned base images), `k8s/` (namespace `wp-memory`, PVC, batch CronJob with a lock, replayer Deployment on its own DuckDB file), `just image|kind-up|kind-run|kind-status|kind-down`. The kube context is derived from the kind cluster name, never from the environment. `docs/operations/kind.md`.
- Review: fallback reviewers and re-reviews, all MUST/SHOULD fixed (`docs/reviews/pr39-monitors.md`, `docs/reviews/pr40-kind.md`).
- Verified: fresh clone on `kind-linx`: dbt PASS=31 WARN=3 ERROR=0, convergence 10 customers, 0 differences.

## 0.5.0 — dbt models and end-to-end integration (2026-12-08)
- `dbt/` (#36): `fct_turn` (keyword intent, Unicode-aware boundaries equal to Python), `fct_conversation` (accumulating, orphans removed), `user_memory`. The default source is the real `raw_turns`, and a build fails loudly without it; CI opts into the fixtures. #36 merged before its close-out commit, so its entry and review record (`docs/reviews/pr36-dbt.md`) land here.
- `src/pipeline/` (#21): batch load, then line-by-line replay through the same ingest with incremental compaction, dbt build, convergence diff. `just demo` runs it end to end.
- Contract rule 1: blank lines are ignored on both paths.
- Verified: 177 tests, 96% coverage; dbt fixtures build PASS=34; `just demo` on seed-42 data: 324 landed, 2 skipped, 4 dead-lettered, dbt real mode PASS=31 WARN=3 (fixture-equality tests only warn in real mode), convergence 10 customers, 0 differences.

## 0.4.0 — Replayer and compaction (2026-12-08)
- `src/memory/`: `Replayer` source (one line at a time, optional delay); compaction as pure functions: `build_memory` (batch), `apply_turn` (incremental), `build_all` (from raw_turns). Ordered by real `event_ts`, then `turn_id`; last 3 turns verbatim, older turns summarised as intent counts and key facts.
- Review: fallback reviewer subagent, 6 findings, all addressed (`docs/reviews/pr34-memory.md`).
- Verified: 80 lane tests; full suite 170; incremental equals batch over 3,000 random property cases (reviewer) and equals dbt on seed-42 data (integration check).

## 0.3.0 — Ingest: validate, redact, dead letter, idempotent sink (2026-12-08)
- `src/ingest/`: `FileSource`; `ingest_line` and `load` share one path for batch and replay. Results are landed, skipped (exact duplicate), dead_lettered (invalid_json, schema_invalid, turn_id_conflict) or ignored (blank line).
- Redaction of phone, email, address and account numbers before any write; dates and amounts are kept.
- Review: fallback reviewer subagent, 8 findings, 7 fixed, 1 nit deferred; Grace, 1 MUST (international phone numbers), fixed; PO Box and IBAN deferred (#42). Record in `docs/reviews/pr33-ingest.md`.
- Verified: 104 tests, 99% coverage; CI green.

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
