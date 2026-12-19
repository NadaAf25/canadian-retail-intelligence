select
    measure_key::int    as measure_key,
    sales_type::text    as sales_type,
    adjustment::text    as adjustment
from {{ source('warehouse', 'dim_measure') }}
