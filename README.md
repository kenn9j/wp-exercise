# Conversation memory for a home-loan assistant

## Purpose
A home-loan customer talks to the bank over months, across channels and staff. An assistant helping them
needs the last few things they said and the few facts from their history that still matter. This slice
keeps a per-customer memory current, compact and auditable: batch history and a simulated live queue
share one validated, redacted path; older turns are compacted, recent turns kept verbatim; replaying
turn by turn reaches the same state as loading in batch; quality is monitored against thresholds.
All data is synthetic.

## Documentation
| Doc | What it covers |
|---|---|
| [Problem statement](docs/design/problem-statement.md) | Business problem, why it matters in a regulated bank, what this slice proves |
| [Solution design](docs/design/solution-design.md) | Data flow, memory compaction and build roles, with diagrams ([architecture.svg](docs/design/architecture.svg)) |
| [AI engineering and prerequisites](docs/design/ai-engineering.md) | How agents build it, the human gate, what you need installed |
| [Contract](src/contract/README.md) | Event schema, tables and the rules every component follows |
| [Decisions](docs/decisions/INDEX.md) | Decision records |
| [Coding references](docs/reference/CODE_QUALITY_GUIDELINES.md) | General, [Python](docs/reference/CODE_QUALITY_PYTHON.md), [SQL](docs/reference/CODE_QUALITY_SQL.md), [Bash](docs/reference/CODE_QUALITY_BASH.md) |

## Run it
```
just setup
just test
just demo
```

## Pre-clock work
About 30 minutes of framing with Claude before 10:00: problem statement, architecture, issue plan and the
orchestrator prompt. No solution code was written before the clock.

## Agents used
| Agent | Model | Did |
|---|---|---|
| WP-Builder (orchestrator, integrator) | claude-opus-5-5 | Issues and board, scaffold, contract, integration |
| _lanes filled in as they run; see `.agents/lanes.md`_ | | |

## Planted defects (test cases)
`just gen` (seed 42) writes `data/history.jsonl` (305 lines), `data/replay.jsonl` (25 lines) and `data/defects.json`.
| Defect | Count | Expected handling |
|---|---|---|
| Exact duplicate lines | 2 | skipped (idempotent) |
| Malformed: missing customer_id, bad timestamp, unknown speaker | 1 each | dead letter `schema_invalid` |
| Out of order in history | 3 swapped adjacent pairs (6 lines out of `event_ts` order) | ordered by `event_ts`, then `turn_id` |
| Late-arriving replay turn | 1 | placed by `event_ts` |
| Replay turn reusing a history turn_id with different text | 1 | dead letter `turn_id_conflict` |
| Fake phone, email, address, account (BSB) in text | each kind at least once, history and replay | `[PHONE]` `[EMAIL]` `[ADDRESS]` `[ACCOUNT]` |

## Traceability
| Requirement | Issue | PR | Test |
|---|---|---|---|
| One validated, redacted path for batch and live | #12 #18 | #33 #34 | `src/ingest/tests/`, `test_ingest_counts_match_planted_defects` |
| Compaction keeps last 3 verbatim | #18 | #34 | `src/memory/tests/` |
| dbt facts and memory equal the contract | #15 | #36 | `dbt/tests/` (fixtures build) |
| Replay converges with batch | #21 | this PR | `src/pipeline/tests/test_convergence.py` |
| Monitors: timeliness, volume, validity, uniqueness | #24 #15 | | |
| Container and KIND manifests | #25 | | |
