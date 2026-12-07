-- Rule 5 guard independent of expected.json: every turn's intent equals the first rule (by priority)
-- whose keyword matches as a whole word/phrase in lower(text). Re-derived here with a different
-- formulation (correlated lookup) from the model's join + row_number.
select t.turn_id, t.intent as actual_intent, x.intent as reference_intent
from {{ ref('fct_turn') }} t
join {{ using_raw_turns() }} r using (turn_id)
cross join lateral (
    select coalesce(
        (select s.intent from {{ ref('intent_rules') }} s
         where regexp_matches(lower(r.text_redacted), '\b' || s.keyword || '\b')
         order by s.priority limit 1),
        'other') as intent
) x
where t.intent is distinct from x.intent
