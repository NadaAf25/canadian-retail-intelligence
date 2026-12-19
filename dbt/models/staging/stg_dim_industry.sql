select
    industry_key::int           as industry_key,
    naics_code::text            as naics_code,
    naics_name::text            as naics_name,
    naics_level::int            as naics_level,
    parent_naics_code::text     as parent_naics_code
from {{ source('warehouse', 'dim_industry') }}
