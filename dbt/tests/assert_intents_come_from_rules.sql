-- depends_on: {{ ref('fct_conversation') }}
-- Intent vocabulary comes from the seeded contract rules plus 'other'; no second copy in schema.yml.
with allowed as (
    select distinct intent from {{ ref('intent_rules') }} union select 'other'
)
select 'fct_turn' as model, intent from {{ ref('fct_turn') }} where intent not in (select intent from allowed)
union all
select 'fct_conversation', latest_intent from {{ ref('fct_conversation') }}
where latest_intent not in (select intent from allowed)
