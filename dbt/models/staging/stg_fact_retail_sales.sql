-- Growth columns computed by the Python Gold layer are kept with a gold_ prefix
-- only to reconcile them with the dbt recomputation. Marts must not use them.
select
    date_key::int               as date_key,
    geography_key::int          as geography_key,
    industry_key::int           as industry_key,
    measure_key::int            as measure_key,
    vector::text                as vector,
    value_dollars::bigint       as value_dollars,
    status::text                as quality_status,
    is_available::boolean       as is_available,
    mom_growth_pct::float8      as gold_mom_growth_pct,
    yoy_growth_pct::float8      as gold_yoy_growth_pct,
    source_version_id::text     as source_version_id
from {{ source('warehouse', 'fact_retail_sales') }}
