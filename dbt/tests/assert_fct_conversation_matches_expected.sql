-- depends_on: {{ ref('fct_conversation') }}
-- The 3 fixture conversations must equal expected.json (fct_conversation).
{% if not using_fixtures() %}
{{ config(severity='warn') }}
select 'not asserted: raw_turns_source is not fixtures, expected.json comparison skipped' as reason
{% else %}
with expected as (
    select
        e.value->>'conversation_id' as conversation_id,
        e.value->>'customer_id' as customer_id,
        e.value->>'first_turn_ts' as first_turn_ts,
        e.value->>'last_turn_ts' as last_turn_ts,
        (e.value->>'turn_count')::BIGINT as turn_count,
        e.value->>'latest_intent' as latest_intent
    from (select content::JSON as j from read_text('{{ expected_json_path() }}')),
         json_each(j->'fct_conversation') as e
),
actual as (
    select
        conversation_id, customer_id,
        strftime(first_turn_ts, '%Y-%m-%dT%H:%M:%SZ') as first_turn_ts,
        strftime(last_turn_ts, '%Y-%m-%dT%H:%M:%SZ') as last_turn_ts,
        turn_count::BIGINT as turn_count, latest_intent
    from {{ ref('fct_conversation') }}
)
select * from (select * from actual except select * from expected)
union all
select * from (select * from expected except select * from actual)
{% endif %}
