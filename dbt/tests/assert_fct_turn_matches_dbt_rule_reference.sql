-- Consistency guard (not a Python-equality test; see assert_intent_rule_matches_python_edge_cases):
-- every fct_turn intent equals the first rule by priority matching its text, re-derived with a
-- correlated lookup instead of the model's join + row_number.
select t.turn_id, t.intent as actual_intent, x.intent as reference_intent
from {{ ref('fct_turn') }} t
join {{ using_raw_turns() }} r using (turn_id)
cross join lateral (
    select coalesce(
        (select s.intent from {{ ref('intent_rules') }} s
         where {{ keyword_match('r.text_redacted', 's.keyword') }}
         order by s.priority limit 1),
        'other') as intent
) x
where t.intent is distinct from x.intent
