-- Provincial shares add up to 100% when every province is available.
-- Tolerance: 0.01 percentage point (rounding).
select date_key, adjustment, sum(share_of_canada_pct) as total_pct
from {{ ref('int_province_share') }}
where provinces_available = provinces_total
group by 1, 2
having abs(sum(share_of_canada_pct) - 100) > 0.01
