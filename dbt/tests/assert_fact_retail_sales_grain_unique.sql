-- Fails if two rows share the grain month x geography x industry x measure.
select date_key, geography_key, industry_key, measure_key, count(*) as n
from {{ ref('stg_fact_retail_sales') }}
group by 1, 2, 3, 4
having count(*) > 1
