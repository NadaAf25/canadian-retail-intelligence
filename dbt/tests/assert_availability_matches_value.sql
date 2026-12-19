-- Fails if is_available disagrees with the presence of a value.
select *
from {{ ref('stg_fact_retail_sales') }}
where is_available <> (value_dollars is not null)
