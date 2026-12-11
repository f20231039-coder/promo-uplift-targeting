with source as (
    select * from {{ source('raw', 'products') }}
)

select
    product_id,
    level_1,
    level_2,
    level_3,
    level_4,
    cast(segment_id as integer) as segment_id,
    brand_id,
    vendor_id,
    netto,
    is_own_trademark = 1 as is_own_brand,
    is_alcohol = 1 as is_alcohol
from source
