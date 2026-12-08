-- depends_on: {{ ref('fct_turn') }}
-- Fixture intents per turn must equal src/contract/fixtures/expected.json (fct_turn_intent).
-- Only meaningful when the models were built from the fixtures (see macro using_fixtures).
{% if not using_fixtures() %}
{{ config(severity='warn') }}
select 'not asserted: raw_turns_source is not fixtures, expected.json comparison skipped' as reason
{% else %}
with expected as (
    select e.key as turn_id, e.value->>'$' as intent
    from (select content::JSON as j from read_text('{{ expected_json_path() }}')),
         json_each(j->'fct_turn_intent') as e
),
actual as (select turn_id, intent from {{ ref('fct_turn') }})
select coalesce(a.turn_id, e.turn_id) as turn_id, a.intent as actual_intent, e.intent as expected_intent
from actual a full outer join expected e using (turn_id)
where a.intent is distinct from e.intent
{% endif %}
