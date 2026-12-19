{{ config(materialized='table') }}
{#
  Industry shares of total retail sales.
  Same geography, same month, same seasonal adjustment, total retail sales only
  (e-commerce is excluded: it is a different measure, not an industry).
  share_of_total_pct : industry / total retail trade (44-45)
  share_of_parent_pct: industry / its parent NAICS code
  A share is NULL when the numerator or the denominator is unavailable.
#}
with base as (

    select * from {{ ref('int_sales_growth') }}
    where sales_type = 'Total retail sales'

)

select
    b.date_key,
    b.month_start_date,
    b.geography_key,
    b.geo_name,
    b.geo_level,
    b.adjustment,
    b.industry_key,
    b.naics_code,
    b.naics_name,
    b.naics_level,
    b.parent_naics_code,
    b.value_dollars,
    case
        when b.value_dollars is not null and total.value_dollars > 0
        then b.value_dollars::numeric / total.value_dollars * 100
    end as share_of_total_pct,
    case
        when b.value_dollars is not null and parent.value_dollars > 0
        then b.value_dollars::numeric / parent.value_dollars * 100
    end as share_of_parent_pct
from base as b
left join base as total
    on  total.geography_key = b.geography_key
    and total.date_key      = b.date_key
    and total.adjustment    = b.adjustment
    and total.naics_code    = '44-45'
left join base as parent
    on  parent.geography_key = b.geography_key
    and parent.date_key      = b.date_key
    and parent.adjustment    = b.adjustment
    and parent.naics_code    = b.parent_naics_code
