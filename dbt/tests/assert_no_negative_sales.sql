-- Fails if any available sales value is negative.
select *
from {{ ref('stg_fact_retail_sales') }}
where value_dollars < 0
