-- Contract rule 9: a conversation belongs to exactly one customer.
-- fct_conversation takes any_value(customer_id); this test fails the build if sources disagree.
select conversation_id, count(distinct customer_id) as customers
from {{ ref('fct_turn') }}
group by conversation_id
having count(distinct customer_id) > 1
