-- Exact reconciliation: every total-retail-sales value in the source fact must appear
-- unchanged in mart_industry_sales (same date, geography, industry, adjustment).
select s.date_key, s.geography_key, s.industry_key, m.adjustment,
       s.value_dollars as source_value, mi.value_dollars as mart_value
from {{ ref('stg_fact_retail_sales') }} s
join {{ ref('stg_dim_measure') }} m on m.measure_key = s.measure_key
left join {{ ref('mart_industry_sales') }} mi
  on  mi.date_key = s.date_key
  and mi.geography_key = s.geography_key
  and mi.industry_key = s.industry_key
  and mi.adjustment = m.adjustment
where m.sales_type = 'Total retail sales'
  and (mi.date_key is null or mi.value_dollars is distinct from s.value_dollars)