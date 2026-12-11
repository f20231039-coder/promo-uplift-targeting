with lines as (
    select
        s.*,
        coalesce(p.is_own_brand, false) as is_own_brand,
        coalesce(p.is_alcohol, false) as is_alcohol
    from {{ ref('stg_purchases') }} as s
    left join {{ ref('stg_products') }} as p using (product_id)
)

select
    client_id || '|' || transaction_id as txn_key,
    client_id,
    transaction_id,
    max(transaction_datetime) as transaction_datetime,
    max(txn_date) as txn_date,
    max(store_id) as store_id,
    max(purchase_sum) as purchase_sum,
    max(regular_points_received) as regular_points_received,
    max(express_points_received) as express_points_received,
    -- points spent are stored as negative numbers; keep them positive
    abs(max(regular_points_spent)) as regular_points_spent,
    abs(max(express_points_spent)) as express_points_spent,
    count(*) as n_lines,
    count(distinct product_id) as n_products,
    sum(case when is_own_brand then trn_sum_from_iss else 0 end) as own_brand_spend,
    sum(case when is_alcohol then trn_sum_from_iss else 0 end) as alcohol_spend,
    sum(trn_sum_from_iss) as line_spend
from lines
group by client_id, transaction_id
