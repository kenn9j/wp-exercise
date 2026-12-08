# Solution design (v1, approved by Kenny 10:20)

Starting point for the build; the contract in `src/contract/README.md` is the precise version.

![Architecture](architecture.svg)

## Flow
Each conversation turn is one JSON line. Batch history and the replay file (standing in for a live queue)
pass through the same validate -> redact -> land path. dbt builds the facts and the memory. A second,
turn-by-turn build of the memory in Python must agree with the dbt build: that is the convergence test.

```mermaid
flowchart LR
  H[history.jsonl<br/>batch] --> S{{Source protocol}}
  R[replay.jsonl<br/>one turn at a time] --> S
  S --> V[Validate<br/>TurnEvent v1]
  V -- invalid --> DL[(dead_letter)]
  V --> X[Redact<br/>PHONE EMAIL ADDRESS ACCOUNT]
  X --> K{turn_id seen?}
  K -- same payload --> SKIP[skip, idempotent]
  K -- different payload --> DL
  K -- new --> RT[(raw_turns)]
  RT --> FT[fct_turn<br/>keyword intent]
  FT --> FC[fct_conversation<br/>accumulating]
  FT --> UM[(user_memory<br/>dbt, batch)]
  RT --> C[Compaction<br/>Python, turn by turn]
  C --> UMP[user_memory<br/>replayed]
  UM <-. convergence test .-> UMP
  RT --> M[Monitors<br/>timeliness volume validity uniqueness]
```

## Memory per customer
```mermaid
flowchart LR
  T[Customer turns ordered by event_ts, turn_id] --> W{Last 3?}
  W -- yes --> RT[recent_turns<br/>verbatim, redacted]
  W -- no --> HS[history_summary<br/>intent_counts + key_facts]
```
Key facts: the latest customer turn for each of hardship, change of circumstances and complaint.
Built this way the summary can be updated one turn at a time, including late turns, and still match the batch build.

## Who builds what
```mermaid
flowchart TB
  K[Kenny: approves, merges] --> WB[WP-Builder: board, scaffold, contract, integration]
  WB --> A[Lane A session: src/ingest]
  WB --> B[Lane B session: dbt]
  WB --> C[Lane C session: src/memory]
  WB --> G[Subagent: src/datagen]
  A & B & C --> RV[Grace or reviewer subagent]
  RV --> WB
```

## Code flow
Step-by-step sequence diagrams and a debugging-by-hand table: [sequence.md](sequence.md).

## Decisions
See `docs/decisions/INDEX.md`. Cut list (point-in-time history, LLM summariser, Grafana, cloud warehouses) goes
into the path-to-production record.
