with lines as (
    select
        s.client_id,
        s.trn_sum_from_iss,
        coalesce(p.level_2, 'unknown') as category
    from {{ ref('stg_purchases') }} as s
    left join {{ ref('stg_products') }} as p using (product_id)
)

select
    client_id,
    category,
    sum(trn_sum_from_iss) as spend
from lines
group by client_id, category
