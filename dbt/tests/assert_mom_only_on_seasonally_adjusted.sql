-- Fails if a MoM growth exists on an unadjusted row.
select * from {{ ref('int_sales_growth') }}
where adjustment = 'Unadjusted' and mom_growth_pct is not null
