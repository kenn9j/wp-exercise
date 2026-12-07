-- README rule 5: first rule by priority whose keyword matches the lowercased text as a whole
-- word/phrase wins; otherwise 'other'. Equal to contract.intent.classify.
with turns as (
    select * from {{ using_raw_turns() }}
),
matched as (
    select
        t.turn_id,
        r.intent,
        row_number() over (partition by t.turn_id order by r.priority) as rn
    from turns t
    join {{ ref('intent_rules') }} r
      on regexp_matches(lower(t.text_redacted), '\b' || r.keyword || '\b')
)
select
    t.turn_id,
    t.conversation_id,
    t.customer_id,
    t.speaker,
    coalesce(m.intent, 'other') as intent,
    t.event_ts
from turns t
left join matched m on m.turn_id = t.turn_id and m.rn = 1
