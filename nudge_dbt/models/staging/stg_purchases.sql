with source as (
    select * from {{ source('raw', 'purchases') }}
)

select
    client_id,
    transaction_id,
    transaction_datetime,
    cast(transaction_datetime as date) as txn_date,
    regular_points_received,
    express_points_received,
    regular_points_spent,
    express_points_spent,
    purchase_sum,
    store_id,
    product_id,
    product_quantity,
    trn_sum_from_iss,
    trn_sum_from_red
from source
