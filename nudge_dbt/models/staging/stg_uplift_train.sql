with source as (
    select * from {{ source('raw', 'uplift_train') }}
)

select
    client_id,
    cast(treatment_flg as integer) as treatment_flg,
    cast(target as integer) as target
from source
