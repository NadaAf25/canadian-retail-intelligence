select
    date_key::int           as date_key,
    month_start::date       as month_start_date,
    year::int               as year_number,
    quarter::int            as quarter_number,
    month::int              as month_number,
    month_name::text        as month_name,
    season::text            as season
from {{ source('warehouse', 'dim_date') }}
