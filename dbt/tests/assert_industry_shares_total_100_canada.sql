-- For Canada, the level-1 industries add up to 100% of total retail trade when
-- all of them are available. Tolerance: 0.01 percentage point (rounding).
select date_key, adjustment, count(*) as industries, sum(share_of_total_pct) as total_pct
from {{ ref('int_industry_share') }}
where geo_level = 'country' and parent_naics_code = '44-45'
group by 1, 2
having count(*) = count(share_of_total_pct)
   and abs(sum(share_of_total_pct) - 100) > 0.01
