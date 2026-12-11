-- Every randomized client must survive the feature join (left join, no silent drops).
select 1 as problem
where (select count(*) from {{ ref('experiment_units') }}) <> (select count(*) from {{ ref('stg_uplift_train') }})
