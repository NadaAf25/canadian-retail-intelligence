select date_key, industry_key, count(*) as n
from {{ ref('mart_real_sales') }}
group by 1, 2
having count(*) > 1