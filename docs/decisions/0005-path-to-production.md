# 0005 Path to production: what changes for a real warehouse and queue

Status: decided (Kenny, 13:10; drafted by WP-Builder)
Decided by: Kenny
Date: 2026-12-08

Context: this slice runs on DuckDB and a replay file, so it fits a fresh clone and a single kind node. A bank deployment changes the edges, not the contract.

Decision (what changes, and what stays):
| Area | This slice | Production | Stays the same |
|---|---|---|---|
| Queue | `Replayer` over a JSONL file | A managed queue or stream consumer implementing `contract.Source` | `ingest_line`, the redaction rules and the dead letter |
| Warehouse | One DuckDB file per workload (single writer) | Snowflake or BigQuery via the dbt adapter; `profiles.yml` per target | dbt models, tests and the intent seed |
| Memory updates | `apply_turn` in-process, `seen` held in memory | Incremental dbt or a stream processor with a durable `seen` set keyed by customer | The compaction rules (contract rules 4–7) and the convergence test as a release gate |
| Monitors | `/metrics` on DuckDB read-only | The same gauges from warehouse queries; alerts in the bank's monitoring | Thresholds as configuration, not code |
| Runtime | kind CronJob + Deployment, podman image | Managed Kubernetes, image from a private registry, secrets from a vault | The `Containerfile` and the manifests' shape |
| Redaction | Regex heuristics | A reviewed PII service, plus regex as a backstop; deferred cases (#42) | Redact before any write |

Production gaps an incident reviewer would ask about:
| Question | Answer today | In production |
|---|---|---|
| Who owns customer identity? | The source system's `customer_id` is trusted; dbt fails the build if a conversation has two customers (contract rule 9). | The bank's customer master resolves identity before ingest; mismatches go to the dead letter. |
| How does replay recover after an interruption? | Ingest is idempotent by `turn_id`, so a rerun from the start is safe; there is no consumer offset. | Committed offsets in the queue; replay from the last offset, with dedup by `turn_id` as the backstop. |
| How is retained conversation text governed? | Text is redacted before any write; the regex redactor has documented gaps (#42); no retention period is set. | A reviewed PII service, a retention period per data class, and deletion on request. |
| What evidence would an incident reviewer have? | `raw_turns` (redacted, with `landed_ts`), `dead_letter` (hash and reason, no payload), the current `user_memory`, and the CI and review records. It cannot show what the assistant saw at a past moment: memory is the latest row only. | Point-in-time memory snapshots keyed by request id, so the exact context an answer used can be produced. |

Controls enforced today: schema validation, redaction before write, idempotent ingest, the dbt tests (including ownership), the convergence test in CI and the 65% coverage gate. Advisory only: the gitleaks secret scan (not a required check until `main` is protected) and the monitors (they report; nothing pages).

Cut from this slice, one line each:
- Point-in-time memory history: `user_memory` keeps only the latest row per customer; history is reconstructable from `raw_turns`.
- LLM summariser: `history_summary` is deterministic (intent counts and key facts), so the convergence test can compare exactly.
- Grafana dashboards: metrics are exposed; dashboards are the platform's job.
- ngrok and Terraform: no public endpoint and no cloud infrastructure in a local slice.
- Snowflake and BigQuery targets: a commented `profiles.yml` example only, when added.

Consequence: moving to production swaps `Source` implementations and dbt targets; the contract, fixtures, expected results and convergence test carry over unchanged.
