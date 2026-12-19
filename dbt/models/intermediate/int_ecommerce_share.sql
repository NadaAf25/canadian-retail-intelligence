{#
  E-commerce share of Canadian total retail sales (44-45).
  The share uses the same series type: seasonally adjusted e-commerce over
  seasonally adjusted total, unadjusted over unadjusted. Never mixed.
#}
with base as (

    select * from {{ ref('int_sales_growth') }}
    where geo_level = 'country'
      and naics_code = '44-45'

),

total as (
    select * from base where sales_type = 'Total retail sales'
),

ecommerce as (
    select * from base where sales_type = 'Retail e-commerce sales'
)

select
    e.date_key,
    e.month_start_date,
    e.adjustment,
    e.value_dollars          as ecommerce_dollars,
    t.value_dollars          as total_retail_dollars,
    case
        when e.value_dollars is not null and t.value_dollars > 0
        then e.value_dollars::numeric / t.value_dollars * 100
    end                      as ecommerce_share_pct,
    e.mom_growth_pct         as ecommerce_mom_growth_pct,
    e.yoy_growth_pct         as ecommerce_yoy_growth_pct
from ecommerce as e
left join total as t
    on t.date_key = e.date_key and t.adjustment = e.adjustment
