-- Leakage guard: every purchase must be before the as-of date.
select *
from {{ ref('stg_purchases') }}
where transaction_datetime >= cast('{{ var("as_of_date") }}' as timestamp)
