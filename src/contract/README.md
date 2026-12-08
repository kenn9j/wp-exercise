# Contract (v1)

Everything every lane relies on. Changes only in PR 1 or by WP-Builder during integration.

## Turn event (input, JSONL, same shape for batch and replay)
`TurnEvent` in `events.py`: turn_id, conversation_id, customer_id (non-empty strings); event_ts (timezone-aware,
normalised to UTC); channel in {chat, phone, branch}; speaker in {customer, agent}; text; schema_version = 1.
Unknown fields are rejected. `landed_ts` and `intent` are derived by the pipeline, never in the input.

## Tables
DDL in `ddl.sql` (`create_all(con)` in `ddl.py`). All timestamps are DuckDB `TIMESTAMP` holding UTC.

## Rules
1. **Blank lines.** An empty or whitespace-only line is ignored (result `ignored`), on both the batch and the replay path; it is not dead-lettered.
   **Rejection.** A line that is not JSON (or not valid UTF-8) -> dead letter `invalid_json`. JSON that fails `TurnEvent` -> `schema_invalid`.
   `payload_hash` = sha256 hex of the line with surrounding whitespace stripped.
2. **Duplicates.** Same turn_id with identical payload hash as the landed turn -> skipped silently (idempotent).
   Same turn_id with a different payload -> dead letter `turn_id_conflict`; the first landed turn wins.
3. **Redaction** before any write. Tokens: `[PHONE]`, `[EMAIL]`, `[ADDRESS]`, `[ACCOUNT]`.
4. **Order.** `event_ts` ascending, ties by `turn_id` ascending. Late turns take their place by event_ts.
5. **Intent.** Lowercase `text_redacted`; walk `seeds/intent_rules.csv` by `priority` ascending; first keyword that
   matches as a whole word or phrase (regex `\b<keyword>\b`) wins; no match -> `other`. Python: `intent.classify`.
6. **user_memory**, one row per customer:
   - `as_of_ts` = max event_ts of the customer's turns.
   - `recent_turns` = the customer's last 3 turns (any speaker, any conversation) in order, each
     `{turn_id, event_ts, channel, speaker, text_redacted}`.
   - `history_summary` = over all *older* turns: `intent_counts` {intent: count}; `key_facts` = for each intent in
     `FACT_INTENTS` (hardship, change_of_circumstances, complaint), the latest customer turn with that intent as
     `{intent, turn_id, event_ts, text_redacted}`, list sorted by intent.
7. **Timestamps in JSON** are `YYYY-MM-DDTHH:MM:SSZ` (`fmt_ts`).
8. **fct_conversation.latest_intent** = intent of the conversation's last turn by rule 4.
9. **Ownership.** A conversation belongs to exactly one customer. The source system is authoritative for `customer_id`; this slice does not resolve identity. dbt fails the build if one `conversation_id` arrives with two customers (`assert_conversation_has_one_customer`).

## Fixtures
`fixtures/turns.jsonl`: 10 hand-checked lines: 8 valid, 1 exact duplicate (T003), 1 missing customer_id (T010).
T008 arrives late (event_ts before C001's other turns). `fixtures/expected.json`: expected contents of every table
after ingesting them (landed_ts excluded). `fixtures/raw_turns.csv`: expected `raw_turns` with a fixed landed_ts,
for lanes that need landed rows without ingest.
