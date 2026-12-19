-- Fails if a growth rate exists on a row whose own value is unavailable.
select * from {{ ref('int_sales_growth') }}
where not is_available
  and (mom_growth_pct is not null or yoy_growth_pct is not null)
