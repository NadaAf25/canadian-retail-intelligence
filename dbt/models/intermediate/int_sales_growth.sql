{{ config(materialized='table') }}
{#
  Retail sales enriched with labels and growth rates recomputed in SQL.

  Rules (KPI dictionary):
  - MoM growth is computed on seasonally adjusted series only.
  - YoY growth is computed on unadjusted series only.
  - A growth rate is NULL (never 0) when the current value or the reference
    period is unavailable, or when the reference value is 0.
  - The reference period is found by calendar date (exactly 1 or 12 months
    earlier), never by row position, so a gap cannot shift the comparison.
#}
with sales as (

    select
        f.date_key,
        d.month_start_date,
        f.geography_key,
        g.geo_name,
        g.geo_level,
        g.province_name,
        f.industry_key,
        i.naics_code,
        i.naics_name,
        i.naics_level,
        i.parent_naics_code,
        f.measure_key,
        m.sales_type,
        m.adjustment,
        f.vector,
        f.value_dollars,
        f.is_available,
        f.quality_status,
        f.source_version_id
    from {{ ref('stg_fact_retail_sales') }} as f
    inner join {{ ref('stg_dim_date') }} as d on d.date_key = f.date_key
    inner join {{ ref('stg_dim_geography') }} as g on g.geography_key = f.geography_key
    inner join {{ ref('stg_dim_industry') }} as i on i.industry_key = f.industry_key
    inner join {{ ref('stg_dim_measure') }} as m on m.measure_key = f.measure_key

)

select
    s.*,
    case
        when s.adjustment = 'Seasonally adjusted'
         and s.value_dollars is not null
         and prev_month.value_dollars is not null
         and prev_month.value_dollars <> 0
        then (s.value_dollars::numeric / prev_month.value_dollars - 1) * 100
    end as mom_growth_pct,
    case
        when s.adjustment = 'Unadjusted'
         and s.value_dollars is not null
         and prev_year.value_dollars is not null
         and prev_year.value_dollars <> 0
        then (s.value_dollars::numeric / prev_year.value_dollars - 1) * 100
    end as yoy_growth_pct
from sales as s
left join sales as prev_month
    on  prev_month.geography_key = s.geography_key
    and prev_month.industry_key  = s.industry_key
    and prev_month.measure_key   = s.measure_key
    and prev_month.month_start_date = (s.month_start_date - interval '1 month')::date
left join sales as prev_year
    on  prev_year.geography_key = s.geography_key
    and prev_year.industry_key  = s.industry_key
    and prev_year.measure_key   = s.measure_key
    and prev_year.month_start_date = (s.month_start_date - interval '12 months')::date
