-- README rules 6-7. Per customer: last N turns verbatim; older turns summarised.
{% set fact_list = "'" ~ var('fact_intents') | join("','") ~ "'" %}
with ordered as (
    select
        t.customer_id, t.turn_id, t.event_ts, t.intent, t.speaker, r.channel, r.text_redacted,
        row_number() over (partition by t.customer_id order by t.event_ts desc, t.turn_id desc) as rn
    from {{ ref('fct_turn') }} t
    join {{ using_raw_turns() }} r using (turn_id)
),
recent as (
    select
        customer_id,
        max(event_ts) as as_of_ts,
        to_json(list(json_object(
            'turn_id', turn_id, 'event_ts', {{ fmt_ts('event_ts') }}, 'channel', channel,
            'speaker', speaker, 'text_redacted', text_redacted
        ) order by event_ts, turn_id)) as recent_turns
    from ordered
    where rn <= {{ var('recent_window') }}
    group by customer_id
),
counts as (
    select customer_id, intent, count(*) as n
    from ordered where rn > {{ var('recent_window') }}
    group by customer_id, intent
),
counts_json as (
    select customer_id, to_json(map(list(intent order by intent), list(n order by intent))) as intent_counts
    from counts group by customer_id
),
latest_facts as (
    select *, row_number() over (partition by customer_id, intent order by event_ts desc, turn_id desc) as frn
    from ordered
    where rn > {{ var('recent_window') }} and speaker = 'customer' and intent in ({{ fact_list }})
),
facts_json as (
    select customer_id,
        to_json(list(json_object(
            'intent', intent, 'turn_id', turn_id, 'event_ts', {{ fmt_ts('event_ts') }},
            'text_redacted', text_redacted
        ) order by intent)) as key_facts
    from latest_facts where frn = 1
    group by customer_id
)
select
    r.customer_id,
    r.as_of_ts,
    r.recent_turns::JSON as recent_turns,
    json_object(
        'intent_counts', coalesce(c.intent_counts, '{}'::JSON),
        'key_facts', coalesce(f.key_facts, '[]'::JSON)
    ) as history_summary
from recent r
left join counts_json c using (customer_id)
left join facts_json f using (customer_id)
