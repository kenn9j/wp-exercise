# Pipeline sequence diagrams and debugging guide

Per-customer conversation memory for a home-loan assistant. Only `src/contract/` exists today; everything marked
"(planned, lane X)" is not built yet, and any function name shown with "e.g." is a suggestion, not real code.
Rules referenced as "rule N" are in `src/contract/README.md`. DB file: `data/warehouse.duckdb` (`WP_DB` overrides).

| Participant | Status | Location |
|---|---|---|
| `Source` protocol, `TurnEvent`, `RawTurn`, `UserMemory`, `intent.classify`, `create_all` | built | `src/contract/` |
| Batch file Source, validate, redact, idempotent sink, dead_letter writer | (planned, lane A) | `src/ingest/` |
| dbt models `fct_turn`, `fct_conversation`, `user_memory` | (planned, lane B) | `dbt/` |
| Replayer Source, compaction pure functions | (planned, lane C) | `src/memory/` |
| `just demo`, convergence test | (planned, integration) | `justfile`, tests |

## 1. Batch ingest of one line

```mermaid
sequenceDiagram
    participant S as Source.lines (batch file Source, planned, lane A)
    participant V as Validate (planned, lane A)
    participant R as Redact (planned, lane A)
    participant K as Sink (planned, lane A)
    participant RT as raw_turns
    participant DL as dead_letter

    S->>V: raw line (unvalidated)
    Note over V: payload_hash = sha256(line.strip())
    V->>V: json.loads, then TurnEvent(...) (contract)
    alt not JSON
        V->>DL: payload_hash, reason=invalid_json
    else JSON fails TurnEvent (T010: no customer_id)
        V->>DL: payload_hash, reason=schema_invalid
    else valid TurnEvent
        V->>R: text
        R-->>K: text_redacted ([PHONE] [EMAIL] [ADDRESS] [ACCOUNT])
        K->>RT: look up turn_id
        alt not found (new)
            K->>RT: INSERT row, landed_ts = now (UTC)
        else found, same payload_hash (T003 repeat)
            Note over K: skip silently
        else found, different payload_hash
            K->>DL: payload_hash, reason=turn_id_conflict (first landed wins)
        end
    end
```

Redaction happens before any write, so neither `raw_turns` nor `dead_letter` ever holds raw text (dead_letter keeps
only the hash and reason).

## 2. Replay of one turn

Same validate, redact and sink path as section 1, fed by a different Source. Compaction then updates that customer's memory.

```mermaid
sequenceDiagram
    participant P as Replayer Source (planned, lane C, src/memory/)
    participant I as Ingest path (planned, lane A)
    participant RT as raw_turns
    participant C as Compaction, pure (planned, lane C)
    participant M as UserMemory (customer_id)

    P->>I: next line from replay file (one line at a time)
    I->>RT: validate, redact, dedupe, insert (section 1)
    alt skipped or dead-lettered
        I-->>P: nothing to compact
    else landed
        I->>C: RawTurn (e.g. apply_turn(memory, turn))
        C->>M: as_of_ts = max(as_of_ts, event_ts)
        alt event_ts newer than oldest of recent_turns (or window not full)
            C->>M: insert into recent_turns, keep order (event_ts, turn_id)
            opt more than 3 recent turns
                C->>M: pop oldest into history_summary
                Note over M: intent_counts[classify(text)] += 1<br/>customer turn with fact intent replaces key_fact if later
            end
        else late turn, older than the whole window (T008)
            C->>M: straight into history_summary (counts, key_facts)
        end
    end
```

Window size is 3 (`RECENT_WINDOW`), not 4: after the new turn arrives there are briefly 4, and the oldest rolls out.
Intent for summary counts must come from `contract.intent.classify` on `text_redacted`. Only customer turns can become key_facts.

Fixture walk-through (customer C001, file order T001 T002 T003 T004 T005 T008):
T001 and T002 roll into the summary when T004 and T005 arrive (window = T003 T004 T005). T008 (2026-05-20) is older than
T003, so it goes straight to the summary as `rate`. Result: `intent_counts` balance 1, change_of_circumstances 1, rate 1.

## 3. dbt build

```mermaid
sequenceDiagram
    participant J as just dbt-build
    participant D as dbt (planned, lane B, dbt/)
    participant RT as raw_turns
    participant SD as seeds/intent_rules.csv
    participant FT as fct_turn
    participant FC as fct_conversation
    participant UM as user_memory (dbt)

    J->>D: dbt build --profiles-dir .
    D->>SD: load seed (same CSV that intent.classify reads)
    D->>RT: select
    D->>FT: lowercase text_redacted, first rule by priority with \bkeyword\b, else 'other'
    FT->>FC: group by conversation, latest_intent = intent of last turn by (event_ts, turn_id)
    FT->>UM: window of last 3 per customer, older turns summarised
    Note over UM: recent_turns and history_summary stored as JSON, timestamps as YYYY-MM-DDTHH:MM:SSZ
    D-->>J: dbt tests pass or fail
```

## 4. `just demo` end to end plus convergence test

```mermaid
sequenceDiagram
    participant U as just demo (planned, integration)
    participant A as Batch ingest (lane A)
    participant L as Replayer plus compaction (lane C)
    participant W as warehouse.duckdb
    participant B as dbt build (lane B)
    participant T as Convergence test (planned, integration)

    U->>A: load batch history file
    A->>W: raw_turns, dead_letter
    U->>L: replay file, one line at a time
    L->>W: raw_turns (same sink), dead_letter
    L-->>T: Python-compacted UserMemory per customer
    U->>B: dbt build
    B->>W: fct_turn, fct_conversation, user_memory
    T->>W: read dbt user_memory
    T->>T: compare per customer with Python-compacted memory
    alt equal
        T-->>U: pass
    else any field differs
        T-->>U: fail with customer_id and field diff
    end
```

For convergence, compaction is fed every landed turn (history and replay), one at a time, in arrival order; dbt sees the same `raw_turns` in one batch. `just demo` is currently a stub that only echoes a message. Where the Python-compacted memory is kept (table or
in-memory) is decided by lane C and integration.

## 5. Debugging by hand

Open the DB with `duckdb data/warehouse.duckdb` (or `uv run python -c "import duckdb; ..."`).
Expected values come from `src/contract/fixtures/expected.json`.

| Symptom | Where to look | Check |
|---|---|---|
| A turn is missing from `raw_turns` (e.g. T008 not there) | `raw_turns`, then `dead_letter`, then the source file | `SELECT turn_id, event_ts, landed_ts FROM raw_turns WHERE turn_id='T008';` If absent: `grep -n '"T008"' data/*.jsonl` (is it in the input?), then `SELECT * FROM dead_letter ORDER BY rejected_ts;` and match by `payload_hash`: `printf '%s' "$(grep '"T008"' file.jsonl)" \| shasum -a 256` (hash is of the stripped line). |
| A duplicate seems "lost" (T003 appears twice in input, once in table) | Correct by rule 2. Confirm exactly one row and no dead_letter row | `SELECT turn_id, count(*) FROM raw_turns GROUP BY 1 HAVING count(*)>1;` (must be empty) and `SELECT count(*) FROM raw_turns;` (8 after the fixture). A `turn_id_conflict` row means the payloads differed. |
| Wrong intent (e.g. T001 not `change_of_circumstances`) | `seeds/intent_rules.csv` priority order, `raw_turns.text_redacted`, `fct_turn.intent` | `SELECT r.turn_id, r.text_redacted, f.intent FROM raw_turns r JOIN fct_turn f USING (turn_id) WHERE turn_id='T001';` Then in Python: `uv run python -c "from contract.intent import classify; print(classify('I changed jobs, so please check my loan balance.'))"`. T001 contains both "changed jobs" (priority 5) and "balance" (19); lowest priority number wins. If Python and dbt disagree, suspect word-boundary regex or seed not reloaded (`dbt seed --full-refresh`). |
| Redaction is wrong or leaked | `raw_turns.text_redacted` (and the intent that follows from it) | `SELECT turn_id, text_redacted FROM raw_turns WHERE turn_id IN ('T003','T006');` expect `[PHONE]` and `[EMAIL]`. Leak scan: `SELECT turn_id FROM raw_turns WHERE regexp_matches(text_redacted, '@\|\d{4} ?\d{3} ?\d{3}');` must be empty. |
| `recent_turns` wrong for C001 | Order in `raw_turns` by `(event_ts, turn_id)`, then `user_memory` | `SELECT turn_id, event_ts FROM raw_turns WHERE customer_id='C001' ORDER BY event_ts DESC, turn_id DESC LIMIT 3;` expect T005, T004, T003 (T008 sits before T001, so it must not appear). Then `SELECT recent_turns FROM user_memory WHERE customer_id='C001';` Common causes: ordered by landed_ts instead of event_ts, late T008 inserted into the window, or window of 4 instead of 3. |
| Summary wrong (`history_summary` for C001) | Older turns = all but last 3 | `SELECT t.intent, count(*) FROM fct_turn t WHERE t.customer_id='C001' AND t.turn_id NOT IN ('T003','T004','T005') GROUP BY 1;` expect balance 1, change_of_circumstances 1, rate 1. Key fact for hardship must be absent (T003, T004 are recent, T005 is an agent turn). |
| Convergence mismatch (dbt vs Python) | Compare JSON per customer, field by field | `SELECT customer_id, as_of_ts, recent_turns, history_summary FROM user_memory ORDER BY 1;` and diff against the Python-compacted memory (`UserMemory.model_dump_json()`). Likely culprits, in order: late turn handling (T008 goes to summary, not window), tie-break on equal event_ts by turn_id, timestamp format (`fmt_ts`, not `+00:00`), key_facts ordering (sorted by intent), customer turns only, different intent source (Python must use `classify`, dbt the seed). Also check both sides saw the same `raw_turns` (same row count). |
| `dead_letter` unexpectedly non-empty | `dead_letter.reason` | `SELECT reason, count(*) FROM dead_letter GROUP BY 1;` After the fixture expect exactly one `schema_invalid` (T010, missing `customer_id`). `invalid_json`: truncated or blank line, check the file for a stray header/footer. `schema_invalid`: extra field (unknown fields are rejected), `schema_version` not 1, naive `event_ts`, bad channel or speaker. `turn_id_conflict`: same id, different text, which also happens if redaction or hashing is not deterministic (hash is of the raw line, stripped). Find the line: `grep -n -F -- '<line>' file` after hashing as above. |
| `fct_conversation` off | `latest_intent` is the intent of the last turn by rule 4 | `SELECT * FROM fct_conversation WHERE conversation_id='V001';` expect turn_count 5, latest_intent hardship (T005), first_turn_ts 2026-06-01 09:00. V003 (T008 only) should be `rate`. |

Quick sanity after the fixture: 8 rows in `raw_turns`, 1 in `dead_letter`, 1 skipped duplicate (not stored), 3 conversations,
2 `user_memory` rows (C001, C002).
