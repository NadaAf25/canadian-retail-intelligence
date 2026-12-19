-- dbt (SQL) versus the Gold computed in Python. Same grain, same month, same scope.
-- Tolerance fixed in advance: 0.001 percentage point. A NULL on one side only is a failure.
select m.date_key, m.industry_key, m.naics_code
from {{ ref('mart_real_sales') }} m
join {{ ref('stg_fact_price_volume') }} g
  on g.date_key = m.date_key and g.industry_key = m.industry_key
where (m.real_mom_growth_pct is null) <> (g.gold_real_mom_growth_pct is null)
   or (m.real_yoy_growth_pct is null) <> (g.gold_real_yoy_growth_pct is null)
   or (m.real_share_of_total_pct is null) <> (g.gold_real_share_of_total_pct is null)
   or (m.real_share_of_parent_pct is null) <> (g.gold_real_share_of_parent_pct is null)
   or abs(m.real_mom_growth_pct - g.gold_real_mom_growth_pct) > 0.001
   or abs(m.real_yoy_growth_pct - g.gold_real_yoy_growth_pct) > 0.001
   or abs(m.real_share_of_total_pct - g.gold_real_share_of_total_pct) > 0.001
   or abs(m.real_share_of_parent_pct - g.gold_real_share_of_parent_pct) > 0.001