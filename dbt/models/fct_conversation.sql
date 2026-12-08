{{ config(materialized='incremental', unique_key='conversation_id', incremental_strategy='delete+insert',
    post_hook="delete from {{ this }} where conversation_id not in (select conversation_id from {{ ref('fct_turn') }})") }}
-- Accumulating: rows are replaced only for conversations whose aggregate changed (new turns,
-- late turns). latest_intent = intent of the last turn by (event_ts, turn_id) (README rules 4, 8).
with agg as (
    select
        conversation_id,
        any_value(customer_id) as customer_id,
        min(event_ts) as first_turn_ts,
        max(event_ts) as last_turn_ts,
        count(*) as turn_count,
        arg_max(intent, struct_pack(ts := event_ts, id := turn_id)) as latest_intent
    from {{ ref('fct_turn') }}
    group by conversation_id
)
select a.*
from agg a
{% if is_incremental() %}
left join {{ this }} o using (conversation_id)
where o.conversation_id is null
   or (o.customer_id, o.first_turn_ts, o.last_turn_ts, o.turn_count, o.latest_intent)
      is distinct from (a.customer_id, a.first_turn_ts, a.last_turn_ts, a.turn_count, a.latest_intent)
{% endif %}
