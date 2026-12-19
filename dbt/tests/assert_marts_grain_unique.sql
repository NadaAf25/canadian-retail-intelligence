-- Each mart must have one row per grain. Any row returned is a duplicate.
select 'mart_national_sales' as mart, count(*) as n
from {{ ref('mart_national_sales') }} group by date_key, adjustment having count(*) > 1
union all
select 'mart_province_sales', count(*)
from {{ ref('mart_province_sales') }} group by date_key, geography_key, adjustment having count(*) > 1
union all
select 'mart_industry_sales', count(*)
from {{ ref('mart_industry_sales') }} group by date_key, geography_key, industry_key, adjustment having count(*) > 1
union all
select 'mart_ecommerce_sales', count(*)
from {{ ref('mart_ecommerce_sales') }} group by date_key, adjustment having count(*) > 1