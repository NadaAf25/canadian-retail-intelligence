select
    geography_key::int      as geography_key,
    geo_name::text          as geo_name,
    geo_level::text         as geo_level,
    province_name::text     as province_name
from {{ source('warehouse', 'dim_geography') }}
