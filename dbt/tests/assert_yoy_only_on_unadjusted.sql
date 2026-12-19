-- Fails if a YoY growth exists on a seasonally adjusted row.
select * from {{ ref('int_sales_growth') }}
where adjustment = 'Seasonally adjusted' and yoy_growth_pct is not null
