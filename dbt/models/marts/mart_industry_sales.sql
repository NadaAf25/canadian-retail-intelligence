{{ config(materialized='table') }}
-- Industries by geography: shares of total and of parent, plus growth.
select i.date_key, i.month_start_date, i.geography_key, i.geo_name, i.geo_level,
       i.adjustment, i.industry_key, i.naics_code, i.naics_name, i.naics_level,
       i.parent_naics_code, i.value_dollars, i.share_of_total_pct, i.share_of_parent_pct,
       s.quality_status, s.mom_growth_pct, s.yoy_growth_pct
from {{ ref('int_industry_share') }} i
left join {{ ref('int_sales_growth') }} s
  on  s.date_key = i.date_key
  and s.geography_key = i.geography_key
  and s.industry_key = i.industry_key
  and s.adjustment = i.adjustment
  and s.sales_type = 'Total retail sales'