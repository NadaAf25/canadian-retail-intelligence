{{ config(materialized='table') }}
{#
  Provincial and territorial share of Canadian total retail sales (44-45).
  Same month, same seasonal adjustment.
  coverage_pct = sum of the available provinces / Canada. The provincial shares
  add up to 100% only when every province is available (provinces_available =
  provinces_total).
#}
with base as (

    select * from {{ ref('int_sales_growth') }}
    where sales_type = 'Total retail sales'
      and naics_code = '44-45'

),

canada as (

    select date_key, adjustment, value_dollars as canada_value_dollars
    from base
    where geo_level = 'country'

),

provinces as (

    select * from base where geo_level = 'province'

)

select
    p.date_key,
    p.month_start_date,
    p.geography_key,
    p.geo_name,
    p.adjustment,
    p.value_dollars,
    c.canada_value_dollars,
    case
        when p.value_dollars is not null and c.canada_value_dollars > 0
        then p.value_dollars::numeric / c.canada_value_dollars * 100
    end as share_of_canada_pct,
    count(*) over w                                                    as provinces_total,
    count(p.value_dollars) over w                                      as provinces_available,
    sum(p.value_dollars) over w::numeric / nullif(c.canada_value_dollars, 0) * 100
                                                                       as coverage_pct
from provinces as p
inner join canada as c
    on c.date_key = p.date_key and c.adjustment = p.adjustment
window w as (partition by p.date_key, p.adjustment, c.canada_value_dollars)
