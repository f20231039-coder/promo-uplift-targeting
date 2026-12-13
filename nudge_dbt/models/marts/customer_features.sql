{% set as_of = "cast('" ~ var('as_of_date') ~ "' as date)" %}

with clients as (
    select * from {{ ref('stg_clients') }}
),

txns as (
    select * from {{ ref('int_transactions') }}
),

txn_agg as (
    select
        client_id,
        max(txn_date) as last_txn_date,
        count(*) as txn_count,
        count(*) filter (where txn_date >= {{ as_of }} - interval 30 day) as txn_count_last_30d,
        sum(purchase_sum) as total_spend,
        avg(purchase_sum) as avg_basket,
        sum(purchase_sum) filter (where txn_date >= {{ as_of }} - interval 30 day) as spend_last_30d,
        sum(purchase_sum) filter (
            where txn_date >= {{ as_of }} - interval 60 day and txn_date < {{ as_of }} - interval 30 day
        ) as spend_prior_30d,
        sum(regular_points_received) as regular_points_received,
        sum(express_points_received) as express_points_received,
        sum(regular_points_spent) as regular_points_spent,
        sum(express_points_spent) as express_points_spent,
        count(distinct store_id) as n_unique_stores,
        min(txn_date) as first_txn_date,
        count(distinct txn_date) as n_active_days,
        max(purchase_sum) as max_basket,
        stddev_samp(purchase_sum) as std_basket,
        avg(n_lines) as avg_lines_per_txn,
        avg(case when regular_points_spent > 0 then 1.0 else 0.0 end) as share_txn_regular_points_spent,
        avg(case when express_points_spent > 0 then 1.0 else 0.0 end) as share_txn_express_points_spent,
        {% for d in [7, 14, 60, 90] %}
            count(*) filter (where txn_date >= {{ as_of }} - interval {{ d }} day) as txn_count_last_{{ d }}d,
            coalesce(sum(purchase_sum) filter (where txn_date >= {{ as_of }} - interval {{ d }} day), 0)
                as spend_last_{{ d }}d,
        {% endfor %}
        sum(own_brand_spend) as own_brand_spend,
        sum(alcohol_spend) as alcohol_spend,
        sum(line_spend) as line_spend
    from txns
    group by client_id
),

products_agg as (
    select
        client_id,
        count(distinct product_id) as n_unique_products,
        avg(product_quantity) as avg_quantity_per_line
    from {{ ref('stg_purchases') }}
    group by client_id
),

category_shares as (
    select
        client_id,
        {{ safe_divide('spend', 'sum(spend) over (partition by client_id)') }} as share
    from {{ ref('int_client_category_spend') }}
    where spend > 0
),

category_agg as (
    select
        client_id,
        max(share) as top_category_share,
        -sum(share * ln(share)) as category_entropy
    from category_shares
    group by client_id
),

joined as (
    select
        c.client_id,
        c.age_clean,
        c.age_band,
        c.gender,
        date_diff('day', c.first_issue_date, {{ as_of }}) as card_tenure_days,
        c.has_redeemed,
        date_diff('day', c.first_issue_date, c.first_redeem_date) as days_issue_to_redeem,
        t.client_id is not null as has_purchases,
        date_diff('day', t.last_txn_date, {{ as_of }}) as days_since_last_txn,
        coalesce(t.txn_count, 0) as txn_count,
        coalesce(t.txn_count_last_30d, 0) as txn_count_last_30d,
        coalesce(t.total_spend, 0) as total_spend,
        t.avg_basket,
        {{ safe_divide('coalesce(t.spend_last_30d, 0)', 't.spend_prior_30d') }} as spend_trend,
        coalesce(t.regular_points_received, 0) as regular_points_received,
        coalesce(t.express_points_received, 0) as express_points_received,
        coalesce(t.regular_points_spent, 0) as regular_points_spent,
        coalesce(t.express_points_spent, 0) as express_points_spent,
        {{ safe_divide('t.express_points_spent', 't.regular_points_spent + t.express_points_spent') }}
            as express_points_spent_share,
        coalesce(t.express_points_spent, 0) > 0 as uses_express_points,
        coalesce(p.n_unique_products, 0) as n_unique_products,
        p.avg_quantity_per_line,
        date_diff('day', t.first_txn_date, {{ as_of }}) as days_since_first_txn,
        {{ safe_divide('t.n_active_days', "date_diff('day', t.first_txn_date, " ~ as_of ~ ")") }}
            as active_day_share,
        t.max_basket,
        t.std_basket,
        t.avg_lines_per_txn,
        t.share_txn_regular_points_spent,
        t.share_txn_express_points_spent,
        {{ safe_divide('t.regular_points_received', 't.txn_count') }} as regular_points_per_txn,
        date_diff('day', c.first_redeem_date, {{ as_of }}) as days_since_first_redeem,
        {% for d in [7, 14, 60, 90] %}
            coalesce(t.txn_count_last_{{ d }}d, 0) as txn_count_last_{{ d }}d,
            coalesce(t.spend_last_{{ d }}d, 0) as spend_last_{{ d }}d,
        {% endfor %}
        coalesce(t.n_unique_stores, 0) as n_unique_stores,
        {{ safe_divide('t.own_brand_spend', 't.line_spend') }} as own_brand_share,
        {{ safe_divide('t.alcohol_spend', 't.line_spend') }} as alcohol_share,
        ca.top_category_share,
        ca.category_entropy,
        tp.weekend_share,
        tp.evening_share,
        tp.avg_days_between_txns
    from clients as c
    left join txn_agg as t using (client_id)
    left join products_agg as p using (client_id)
    left join category_agg as ca using (client_id)
    left join {{ ref('int_client_time_patterns') }} as tp using (client_id)
)

select
    *,
    case
        when days_since_last_txn is null then 'none'
        when days_since_last_txn <= 2 then '0-2'
        when days_since_last_txn <= 6 then '3-6'
        when days_since_last_txn <= 13 then '7-13'
        else '14+'
    end as recency_bucket,
    case
        when txn_count = 0 then 'none'
        when txn_count <= 7 then '1-7'
        when txn_count <= 15 then '8-15'
        when txn_count <= 30 then '16-30'
        else '31+'
    end as frequency_bucket,
    case
        when card_tenure_days < 183 then '<6m'
        when card_tenure_days < 365 then '6-12m'
        when card_tenure_days < 548 then '12-18m'
        else '18m+'
    end as tenure_bucket
from joined
