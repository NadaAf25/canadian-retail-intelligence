{{ config(materialized='table') }}
-- Canada, seasonally adjusted, by industry. Real values use the 2017 constant-price
-- (Laspeyres) series, the only additive one: used for industries and shares.
-- The Fisher volume series exists for total retail trade [44-45] only and is the
-- headline growth for the total. Rows flagged exclude_from_real_analysis get NULL metrics.
with base as (
    select pv.date_key, d.month_start_date, pv.industry_key,
           i.naics_code, i.naics_name, i.naics_level, i.parent_naics_code,
           pv.current_dollars, pv.real_dollars, pv.implied_price_index,
           pv.fisher_volume_dollars, pv.fisher_price_index,
           pv.exclude_from_real_analysis, pv.source_version_id,
           case when not pv.exclude_from_real_analysis then pv.real_dollars end as real_valid,
           case when not pv.exclude_from_real_analysis then pv.fisher_volume_dollars end as fisher_valid
    from {{ ref('stg_fact_price_volume') }} pv
    join {{ ref('stg_dim_date') }} d on d.date_key = pv.date_key
    join {{ ref('stg_dim_industry') }} i on i.industry_key = pv.industry_key
),
joined as (
    select b.*,
           pm.real_valid   as real_prev_month,
           py.real_valid   as real_prev_year,
           pm.fisher_valid as fisher_prev_month,
           py.fisher_valid as fisher_prev_year,
           t.real_valid    as real_total,
           p.real_valid    as real_parent
    from base b
    left join base pm on pm.industry_key = b.industry_key
         and pm.month_start_date = (b.month_start_date - interval '1 month')::date
    left join base py on py.industry_key = b.industry_key
         and py.month_start_date = (b.month_start_date - interval '12 month')::date
    left join base t on t.date_key = b.date_key and t.naics_code = '44-45'
    left join base p on p.date_key = b.date_key and p.naics_code = b.parent_naics_code
)
select date_key, month_start_date, industry_key, naics_code, naics_name, naics_level,
       parent_naics_code, current_dollars, real_dollars, implied_price_index,
       fisher_volume_dollars, fisher_price_index, exclude_from_real_analysis,
       100.0 * (real_valid / nullif(real_prev_month, 0) - 1)  as real_mom_growth_pct,
       100.0 * (real_valid / nullif(real_prev_year, 0) - 1)   as real_yoy_growth_pct,
       100.0 * (fisher_valid / nullif(fisher_prev_month, 0) - 1) as fisher_volume_mom_growth_pct,
       100.0 * (fisher_valid / nullif(fisher_prev_year, 0) - 1)  as fisher_volume_yoy_growth_pct,
       case when naics_code = '44-45' then null else 100.0 * real_valid / nullif(real_total, 0) end as real_share_of_total_pct,
       100.0 * real_valid / nullif(real_parent, 0) as real_share_of_parent_pct,
       case when naics_code = '44-45'
            then 100.0 * (fisher_valid / nullif(fisher_prev_month, 0) - 1)
            else 100.0 * (real_valid / nullif(real_prev_month, 0) - 1) end as headline_real_mom_growth_pct,
       case when naics_code = '44-45'
            then 100.0 * (fisher_valid / nullif(fisher_prev_year, 0) - 1)
            else 100.0 * (real_valid / nullif(real_prev_year, 0) - 1) end as headline_real_yoy_growth_pct,
       source_version_id
from joined