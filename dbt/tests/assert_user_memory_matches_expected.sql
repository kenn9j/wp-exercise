-- depends_on: {{ ref('user_memory') }}
-- Both fixture user_memory rows must equal expected.json, compared as parsed JSON (structs, so
-- key order and whitespace do not matter).
{% if not using_fixtures() %}
select 1 as skipped where false
{% else %}
{% set shape %}STRUCT(
    customer_id VARCHAR, as_of_ts VARCHAR,
    recent_turns STRUCT(turn_id VARCHAR, event_ts VARCHAR, channel VARCHAR, speaker VARCHAR, text_redacted VARCHAR)[],
    history_summary STRUCT(
        intent_counts MAP(VARCHAR, BIGINT),
        key_facts STRUCT(intent VARCHAR, turn_id VARCHAR, event_ts VARCHAR, text_redacted VARCHAR)[]))
{% endset %}
with expected as (
    select (e.value)::JSON::{{ shape }} as doc
    from (select content::JSON as j from read_text('{{ expected_json_path() }}')),
         json_each(j->'user_memory') as e
),
actual as (
    select json_object(
        'customer_id', customer_id,
        'as_of_ts', strftime(as_of_ts, '%Y-%m-%dT%H:%M:%SZ'),
        'recent_turns', recent_turns,
        'history_summary', history_summary
    )::{{ shape }} as doc
    from {{ ref('user_memory') }}
)
select * from (select * from actual except select * from expected)
union all
select * from (select * from expected except select * from actual)
{% endif %}
