with source as (
    select * from {{ source('raw', 'clients') }}
),

typed as (
    select
        client_id,
        cast(first_issue_date as date) as first_issue_date,
        -- Redemptions on/after the as-of date are post-campaign: treat as "not yet redeemed".
        case
            when first_redeem_date < cast('{{ var("as_of_date") }}' as timestamp)
                then cast(first_redeem_date as date)
        end as first_redeem_date,
        age as age_raw,
        case when age between 14 and 100 then cast(age as integer) end as age_clean,
        gender
    from source
)

select
    *,
    first_redeem_date is not null as has_redeemed,
    case
        when age_clean is null then 'unknown'
        when age_clean < 25 then '<25'
        when age_clean < 35 then '25-34'
        when age_clean < 45 then '35-44'
        when age_clean < 55 then '45-54'
        when age_clean < 65 then '55-64'
        else '65+'
    end as age_band
from typed
