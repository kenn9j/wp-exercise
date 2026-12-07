# AGENTS.md

Per-customer conversation memory for a home-loan assistant. Synthetic data only.

## Commands
- `just setup` install, `just test` pytest with 65% coverage gate, `just dbt-build`, `just gen`, `just demo`, `just ci`.

## Layout and ownership (do not edit outside your directory)
| Path | Owner | What |
|---|---|---|
| `src/contract/` | WP-Builder only (PR 1, integration) | Event schema, DDL, intent rules, fixtures, expected results |
| `src/ingest/` | Lane A (#12) | Sources, validation, redaction, dead letter, idempotent sink |
| `dbt/` | Lane B (#15) | fct_turn, fct_conversation, user_memory on DuckDB |
| `src/memory/` | Lane C (#18) | Replayer source, compaction as pure functions |
| `src/datagen/` | Generator subagent (#8) | Seeded synthetic history and replay files |
| `pyproject.toml`, `justfile`, CI, version | WP-Builder | Ask, do not edit |

Tests live in your own directory (`src/<pkg>/tests/`, `dbt/tests/`).

## Hard rules
1. Tests first: write tests from the contract and commit them before implementation.
2. The contract is the truth. Rules are in `src/contract/README.md`; expected outputs in `src/contract/fixtures/expected.json`. If the contract looks wrong, stop and report; do not work around it.
3. Text is redacted before any write. No real personal data anywhere.
4. Never merge to `main`, force-push, or close issues by hand. Kenny merges.
5. One PR per issue group. Version bump is WP-Builder's last commit on each PR.
6. No new scope. New ideas go to the board labelled `deferred`.
7. Every PR body: intent, agent and model used, how verified, what was rejected or corrected.

## Review flow
Green PR -> label `to:reviewer` (Grace) -> `to:builder` -> fixes as new commits, recorded in `docs/reviews/`.
No review in 10 minutes -> separate reviewer subagent, stated in the PR.

## Recommendation contract
Any decision asked of Kenny lists options as MUST / SHOULD / COULD / MUST AVOID,
each with a reason and whether it can be deferred.

## Danger zone
| Area | Why |
|---|---|
| `src/contract/` | Every lane and the convergence test depend on it; changes ripple to all PRs |
