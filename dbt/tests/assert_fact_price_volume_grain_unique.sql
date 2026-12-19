-- Fails if two rows share the grain month x industry.
select date_key, industry_key, count(*) as n
from {{ ref('stg_fact_price_volume') }}
group by 1, 2
having count(*) > 1
