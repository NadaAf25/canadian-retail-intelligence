-- Fisher volume growth (total retail trade only) versus the Python Gold, tolerance 0.001 point.
select m.date_key, m.industry_key
from {{ ref('mart_real_sales') }} m
join {{ ref('stg_fact_price_volume') }} g
  on g.date_key = m.date_key and g.industry_key = m.industry_key
where (m.fisher_volume_mom_growth_pct is null) <> (g.fisher_volume_mom_growth_pct is null)
   or (m.fisher_volume_yoy_growth_pct is null) <> (g.fisher_volume_yoy_growth_pct is null)
   or abs(m.fisher_volume_mom_growth_pct - g.fisher_volume_mom_growth_pct) > 0.001
   or abs(m.fisher_volume_yoy_growth_pct - g.fisher_volume_yoy_growth_pct) > 0.001