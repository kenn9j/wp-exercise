{# Test helper: flatten a user_memory document into (customer_id, path, json type, value) leaves. #}
{% macro json_leaves(docs) %}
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
