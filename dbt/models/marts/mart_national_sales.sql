{{ config(materialized='table') }}
-- Canada, total retail trade [44-45], total retail sales, both adjustments.
select date_key, month_start_date, adjustment, value_dollars, is_available,
       quality_status, mom_growth_pct, yoy_growth_pct, source_version_id
from {{ ref('int_sales_growth') }}
where geo_level = 'country'
  and naics_code = '44-45'
  and sales_type = 'Total retail sales'