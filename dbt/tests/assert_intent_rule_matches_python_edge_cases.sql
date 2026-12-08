-- The dbt keyword rule must give the same intent as contract.intent.classify (README rule 5) on
-- seeds/intent_edge_cases.csv. Its expected_intent column was produced by running classify.
-- Covers non-ASCII neighbours, punctuation, phrases, priorities, and plain sentences.
select e.text, e.expected_intent, x.intent as dbt_intent
from {{ ref('intent_edge_cases') }} e
cross join lateral (
    select coalesce(
        (select s.intent from {{ ref('intent_rules') }} s
         where {{ keyword_match('e.text', 's.keyword') }}
         order by s.priority limit 1),
        'other') as intent
) x
where x.intent is distinct from e.expected_intent
