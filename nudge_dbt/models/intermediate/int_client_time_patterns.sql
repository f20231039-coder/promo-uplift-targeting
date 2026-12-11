with txns as (
    select
        client_id,
        transaction_datetime,
        lag(transaction_datetime) over (partition by client_id order by transaction_datetime) as prev_datetime
    from {{ ref('int_transactions') }}
)

select
    client_id,
    avg(case when dayofweek(transaction_datetime) in (0, 6) then 1.0 else 0.0 end) as weekend_share,
    avg(case when hour(transaction_datetime) >= 18 then 1.0 else 0.0 end) as evening_share,
    avg(date_diff('second', prev_datetime, transaction_datetime) / 86400.0) as avg_days_between_txns
from txns
group by client_id
