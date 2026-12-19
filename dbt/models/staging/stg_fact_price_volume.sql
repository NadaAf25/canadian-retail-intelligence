-- Columns computed by the Python Gold layer are prefixed gold_ (used for reconciliation).
select
    date_key::int                           as date_key,
    industry_key::int                       as industry_key,
    current_dollars::numeric                as current_dollars,
    real_dollars::numeric                   as real_dollars,
    implied_price_index::numeric            as implied_price_index,
    real_mom_growth_pct::float8             as gold_real_mom_growth_pct,
    real_yoy_growth_pct::float8             as gold_real_yoy_growth_pct,
    real_share_of_total_pct::float8         as gold_real_share_of_total_pct,
    real_share_of_parent_pct::float8        as gold_real_share_of_parent_pct,
    fisher_volume_dollars::numeric          as fisher_volume_dollars,
    fisher_volume_mom_growth_pct::float8    as fisher_volume_mom_growth_pct,
    fisher_volume_yoy_growth_pct::float8    as fisher_volume_yoy_growth_pct,
    fisher_price_index::numeric             as fisher_price_index,
    exclude_from_real_analysis::boolean     as exclude_from_real_analysis,
    source_version_id::text                 as source_version_id
from {{ source('warehouse', 'fact_price_volume') }}
