-- A mart with zero rows means a filter did not match. Any row returned is a failure.
select 'mart_national_sales' as mart from {{ ref('mart_national_sales') }} having count(*) = 0
union all
select 'mart_province_sales' from {{ ref('mart_province_sales') }} having count(*) = 0
union all
select 'mart_industry_sales' from {{ ref('mart_industry_sales') }} having count(*) = 0
union all
select 'mart_ecommerce_sales' from {{ ref('mart_ecommerce_sales') }} having count(*) = 0