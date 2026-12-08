-- depends_on: {{ ref('fct_conversation') }}
-- Fail closed: an empty or wrong source must not produce a green build with zero rows.
select 'fct_turn is empty' as reason where (select count(*) from {{ ref('fct_turn') }}) = 0
union all
select 'fct_conversation is empty' where (select count(*) from {{ ref('fct_conversation') }}) = 0
union all
select 'user_memory is empty' where (select count(*) from {{ ref('user_memory') }}) = 0
