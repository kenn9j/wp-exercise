# Conversation memory for a home-loan assistant

## Quick start
Prerequisites: `git` and [uv](https://docs.astral.sh/uv/getting-started/installation/). uv fetches Python 3.11+
and every dependency (DuckDB, dbt) itself. No accounts or secrets; the network is used only to download packages.
```
curl -LsSf https://astral.sh/uv/install.sh | sh      # skip if uv is installed
git clone https://github.com/kenn9j/wp-exercise.git && cd wp-exercise
uv tool install rust-just                            # the `just` command runner; or brew install just
just setup && just demo                              # ends with "convergence: 10 customers, 0 differences"
```
No install of `just`: run any recipe as `uvx --from rust-just just <recipe>`, e.g. `uvx --from rust-just just demo`.
Playback deck: [slides](https://claude.ai/artifact/QAke6tmWW2qcTDHcLxhx7E).

## Purpose
A home-loan customer talks to the bank over months, across channels and staff. An assistant helping them needs
the last few things they said and the few facts from their history that still matter. This slice keeps a
per-customer memory current, compact and auditable: batch history and a simulated live queue share one validated,
redacted path; older turns are compacted, recent turns kept word for word; replaying turn by turn reaches the same
memory as loading in batch; quality is monitored against thresholds. All data is synthetic.

## Run it (Python 3.11+, uv, just)
```
just setup     # install
just test      # pytest, 65% coverage gate (about 226 tests)
just demo      # generate seed-42 data, batch load, live replay, dbt, convergence check
just monitors  # data-quality monitors on the demo database (JSON)
```
Expected `just demo` output (seed 42):
```
ingest: {'file:history.jsonl:dead_lettered': 3, 'file:history.jsonl:landed': 300, 'file:history.jsonl:skipped': 2, 'replay:dead_lettered': 1, 'replay:landed': 24}
dead_letter: [('schema_invalid', 3), ('turn_id_conflict', 1)]
Done. PASS=32 WARN=3 ERROR=0 SKIP=0 NO-OP=0 REUSED=0 TOTAL=35
convergence: 10 customers, 0 differences
```
**The 3 dbt warnings are expected.** Three tests compare the models with the 10 hand-checked fixture rows
(`src/contract/fixtures/expected.json`). On real data they do not apply, so they warn rather than fail. On fixtures
(CI: `--vars '{raw_turns_source: fixtures}'`) they pass. The real-data equality check is the convergence test.

Optional, on an existing kind cluster (default `linx`; never created or deleted by these recipes):
`just kind-up`, then `just kind-run`. See [docs/operations/kind.md](docs/operations/kind.md).
CI: [GitHub Actions](https://github.com/kenn9j/wp-exercise/actions/workflows/ci.yml) runs the tests, the dbt fixtures build and a secret scan.

## One customer story: a late change of circumstances
Customer C001 had 40 turns of history (22 January to 12 June) and then came back on 2 July, on the same branch
conversation, to say: "Since then we separated and my budget changed." After `just demo`, C001's memory holds:
- `recent_turns`: the last 3 turns word for word (R0007–R0009, 2 July).
- `history_summary.key_facts`: the latest customer turn for each fact intent. The new **change_of_circumstances**
  fact is R0003 from 2 July, replacing the March one (H0128). Hardship (January) and complaint (March) facts stay.
- A late turn, R0021 (event time 9 June), arrived after the July turns. It is placed by its event time, not by
  arrival, so it is counted in the summary and never pushes a July turn out of the recent window.
The memory is identical whether built turn by turn in Python or in batch by dbt (`convergence: 0 differences`).

## One failure story: duplicates, conflicts, and checks that did not run
- Two exact duplicate lines are **skipped** (idempotent by `turn_id` and payload hash).
- A replay turn reusing a history `turn_id` with different text is **dead-lettered** as `turn_id_conflict`;
  the first landed turn wins. The dead letter keeps a hash and a reason, never the payload.
- Three malformed lines (missing customer_id, impossible date, unknown speaker) are dead-lettered as `schema_invalid`.
- An operator can tell when checks did not run: `just monitors <file>` (default `data/warehouse.duckdb`) on an empty or wrong
  database reports `breach: required_tables_missing` (it does not report ok). On the demo database it reports
  `breach: timeliness_p95_s`, which is expected: the synthetic history is months old, so event-to-landing lag
  measures data age. Live latency is `wp_freshness_seconds`.

## What is enforced today, and what is not
| Control | State |
|---|---|
| Schema validation, redaction before any write, idempotent ingest | Enforced in code and tests |
| dbt tests, including one customer per conversation (contract rule 9) | Run in CI on fixtures and in `just demo`; the negative case is tested (`src/pipeline/tests/test_ownership_rule.py`) |
| Convergence of Python and dbt memory | Enforced in CI (`src/pipeline/tests/test_convergence.py`) |
| Secret scan (gitleaks) | **Advisory**: `main` is not branch-protected, so a red scan does not block a merge |
| Monitors | Report and expose metrics; nothing pages |
| Audit | `raw_turns` and `dead_letter` show what landed and what was rejected. Memory is the **current** state only; it cannot show what an assistant saw at a past moment (see decision 0005) |
| Redaction | Regex heuristics with documented gaps (#42); not a reviewed PII service |

Production gaps (identity ownership, replay recovery, retention, incident evidence): [decision 0005](docs/decisions/0005-path-to-production.md).

## Documentation
| Doc | What it covers |
|---|---|
| [Playback deck](https://claude.ai/artifact/QAke6tmWW2qcTDHcLxhx7E) | 18 slides: problem, architecture, agents, timeline, demo, reviews, challenges, path to production |
| [Problem statement](docs/design/problem-statement.md) | Business problem, why it matters in a regulated bank |
| [Solution design](docs/design/solution-design.md), [sequence diagrams](docs/design/sequence.md) | Data flow, memory compaction, debugging by hand |
| [AI engineering and prerequisites](docs/design/ai-engineering.md) | How agents built it, the human gate |
| [Contract](src/contract/README.md) | Event schema, tables and the rules every component follows |
| [Decisions](docs/decisions/INDEX.md) | Decision records |
| [Reviews](docs/reviews/) | Every review finding and how it was answered |
| [War stories](docs/war-stories.md) | What went wrong during the build and what changed |
| [Coding references](docs/reference/CODE_QUALITY_GUIDELINES.md) | General, Python, SQL, Bash |

## Preparation before the build
About 30 minutes of framing with Claude before any code: problem statement, architecture, issue plan and the
orchestrator prompt. No solution code was written before the build started.

## Agents used
| Agent | Model | Did |
|---|---|---|
| WP-Builder (orchestrator, integrator) | claude-opus-5-5 | Issues and board, scaffold, contract, integration, review fixes, releases |
| Lane A, B, C sessions (own worktrees) | claude-sonnet-5-5 | Ingest (#33), dbt models (#36), replayer and compaction (#34), tests first |
| Data generator, monitors subagents | claude-haiku-5-5 | Synthetic data (#35), monitors (#39) |
| Container and KIND subagent | claude-sonnet-5-5 | Containerfile, manifests, live run on kind (#40) |
| Fallback reviewers and re-reviewers | claude-opus-5-5, claude-sonnet-5-5 | Independent review of every PR (`docs/reviews/`) |
| Grace (external reviewer agent) | her own models | Reviews of #33, #35, #36, #41 |
| Justfile refactor session | claude-sonnet-5-5 | `scripts/` (#45) |

## Human decisions (Kenny)
- Required design approval before issues; it came after the issues were created, and the issues were kept.
- Merged the docs (#31) before the contract, and asked for sequence diagrams for debugging by hand.
- Moved agent context into `.ruler/` with a project reference and commit skills, overriding the prep plan.
- Reused the existing kind cluster; the public repo must carry no secrets, so a secret scan was added.
- Stopped waiting for late external reviews: fallback reviewers after 10 minutes, late reviews forward-fixed (#43).
- Merged #36 and #39 ahead of their close-out commits; those records landed in the next PR.

## Planted defects (test cases)
| Defect | Count | Expected handling |
|---|---|---|
| Exact duplicate lines | 2 | skipped |
| Malformed: missing customer_id, bad timestamp, unknown speaker | 1 each | `schema_invalid` |
| Out of order in history | 3 swapped adjacent pairs | ordered by `event_ts`, then `turn_id` |
| Late-arriving replay turn | 1 | placed by `event_ts` |
| Replay turn reusing a history turn_id | 1 | `turn_id_conflict` |
| Fake phone, email, address, account (BSB) | each at least once | `[PHONE]` `[EMAIL]` `[ADDRESS]` `[ACCOUNT]` |

## Traceability
| Requirement | Issue | PR | Test |
|---|---|---|---|
| One validated, redacted path for batch and live | #12 #18 | #33 #34 | `src/ingest/tests/`, `test_ingest_counts_match_planted_defects` |
| Compaction keeps last 3 verbatim | #18 | #34 | `src/memory/tests/` |
| dbt facts and memory equal the contract; one customer per conversation | #15 | #36 | `dbt/tests/` |
| Replay converges with batch | #21 | #44 | `src/pipeline/tests/test_convergence.py` |
| Monitors: timeliness, freshness, volume, validity, uniqueness, required tables | #24 | #39 | `src/monitors/tests/` |
| Container and KIND | #25 | #40 | live run on kind (`docs/reviews/pr40-kind.md`) |
