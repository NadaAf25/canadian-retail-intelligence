{{ config(materialized='table') }}
-- Provinces and territories: total retail trade, share of Canada and growth.
select p.date_key, p.month_start_date, p.geography_key, p.geo_name, s.province_name,
       p.adjustment, p.value_dollars, p.canada_value_dollars, p.share_of_canada_pct,
       p.coverage_pct, s.quality_status, s.mom_growth_pct, s.yoy_growth_pct
from {{ ref('int_province_share') }} p
left join {{ ref('int_sales_growth') }} s
  on  s.date_key = p.date_key
  and s.geography_key = p.geography_key
  and s.adjustment = p.adjustment
  and s.naics_code = '44-45'
  and s.sales_type = 'Total retail sales'