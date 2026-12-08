-- depends_on: {{ ref('user_memory') }}
-- Both fixture user_memory rows must equal expected.json as parsed JSON: every leaf compared by
-- path, JSON type and value (so string-vs-number drift fails), array lengths and object sizes
-- included. Object key order and whitespace are irrelevant.
{% if not using_fixtures() %}
{{ config(severity='warn') }}
select 'not asserted: raw_turns_source is not fixtures, expected.json comparison skipped' as reason
{% else %}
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
expected as ({{ json_leaves('expected_docs') }}),
actual as ({{ json_leaves('actual_docs') }}),
customers as (
    select (select count(*) from expected_docs) as e, (select count(*) from actual_docs) as a
)
select * from (select * from actual except select * from expected)
union all
select * from (select * from expected except select * from actual)
union all
select 'customer count' as customer_id, e::VARCHAR, 'expected', a::VARCHAR from customers where e != a
{% endif %}
