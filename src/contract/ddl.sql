-- All timestamps are TIMESTAMP holding UTC.
CREATE TABLE IF NOT EXISTS raw_turns (
    turn_id         VARCHAR PRIMARY KEY,
    conversation_id VARCHAR NOT NULL,
    customer_id     VARCHAR NOT NULL,
    event_ts        TIMESTAMP NOT NULL,
    landed_ts       TIMESTAMP NOT NULL,
    channel         VARCHAR NOT NULL,
    speaker         VARCHAR NOT NULL,
    text_redacted   VARCHAR NOT NULL,
    payload_hash    VARCHAR NOT NULL
);
CREATE TABLE IF NOT EXISTS dead_letter (
    payload_hash VARCHAR PRIMARY KEY,
    reason       VARCHAR NOT NULL,   -- invalid_json | schema_invalid | turn_id_conflict
    rejected_ts  TIMESTAMP NOT NULL
);
-- fct_turn, fct_conversation and user_memory are built by dbt (lane B). Shapes:
--   fct_turn(turn_id PK, conversation_id, customer_id, speaker, intent, event_ts)
--   fct_conversation(conversation_id PK, customer_id, first_turn_ts, last_turn_ts, turn_count, latest_intent)
--   user_memory(customer_id PK, as_of_ts TIMESTAMP, recent_turns JSON, history_summary JSON)
