with units as (
    select * from {{ ref('stg_uplift_train') }}
),

joined as (
    select
        u.client_id,
        u.treatment_flg,
        u.target,
        f.* exclude (client_id)
    from units as u
    left join {{ ref('customer_features') }} as f using (client_id)
),

ranked as (
    select
        *,
        row_number() over (
            partition by treatment_flg, target
            order by hash(client_id || '{{ var("split_seed") }}'), client_id
        ) as rn,
        count(*) over (partition by treatment_flg, target) as n
    from joined
)

select
    * exclude (rn, n),
    case when rn <= 0.6 * n then 'train' when rn <= 0.8 * n then 'valid' else 'test' end as split
from ranked
