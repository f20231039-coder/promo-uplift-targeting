-- purchase_sum repeats on every line of a transaction; if it ever varies, max() aggregation is wrong.
-- transaction_id is only unique within a client (28 ids are shared across clients), so the key is both.
select client_id, transaction_id
from {{ ref('stg_purchases') }}
group by client_id, transaction_id
having min(purchase_sum) <> max(purchase_sum)
