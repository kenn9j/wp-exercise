-- depends_on: {{ ref('user_memory') }}
-- Both fixture user_memory rows must equal expected.json as parsed JSON: every leaf compared by
-- path, JSON type and value (so string-vs-number drift fails), array lengths and object sizes
-- included. Object key order and whitespace are irrelevant.
{% if not using_fixtures() %}
select 1 as skipped where false
{% else %}
{% macro leaves(docs) %}
    select customer_id, 'as_of_ts' as path, json_type(d->'as_of_ts') as t, d->>'as_of_ts' as v from {{ docs }}
    union all
    select customer_id, 'recent_turns', json_type(d->'recent_turns'), json_array_length(d->'recent_turns')::VARCHAR from {{ docs }}
    union all
    select customer_id, 'recent_turns/' || r.key || '/' || f.key, json_type(f.value), f.value->>'$'
    from {{ docs }}, json_each(d->'recent_turns') r, json_each(r.value) f
    union all
    select customer_id, 'intent_counts', json_type(d->'history_summary'->'intent_counts'),
           json_array_length(json_keys(d->'history_summary'->'intent_counts'))::VARCHAR from {{ docs }}
    union all
    select customer_id, 'intent_counts/' || c.key, json_type(c.value), c.value->>'$'
    from {{ docs }}, json_each(d->'history_summary'->'intent_counts') c
    union all
    select customer_id, 'key_facts', json_type(d->'history_summary'->'key_facts'),
           json_array_length(d->'history_summary'->'key_facts')::VARCHAR from {{ docs }}
    union all
    select customer_id, 'key_facts/' || r.key || '/' || f.key, json_type(f.value), f.value->>'$'
    from {{ docs }}, json_each(d->'history_summary'->'key_facts') r, json_each(r.value) f
{% endmacro %}
with expected_docs as (
    select e.value->>'customer_id' as customer_id, e.value as d
    from (select content::JSON as j from read_text('{{ expected_json_path() }}')),
         json_each(j->'user_memory') as e
),
actual_docs as (
    select customer_id,
        json_object(
            'as_of_ts', strftime(as_of_ts, '%Y-%m-%dT%H:%M:%SZ'),
            'recent_turns', recent_turns,
            'history_summary', history_summary
        ) as d
    from {{ ref('user_memory') }}
),
expected as ({{ leaves('expected_docs') }}),
actual as ({{ leaves('actual_docs') }}),
customers as (
    select (select count(*) from expected_docs) as e, (select count(*) from actual_docs) as a
)
select * from (select * from actual except select * from expected)
union all
select * from (select * from expected except select * from actual)
union all
select 'customer count' as customer_id, e::VARCHAR, 'expected', a::VARCHAR from customers where e != a
{% endif %}
