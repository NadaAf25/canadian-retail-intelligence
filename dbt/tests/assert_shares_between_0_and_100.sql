-- Any share outside [0, 100] is a bug (tiny tolerance for floating point).
select 'industry_total' as share_name, date_key, share_of_total_pct as share_pct
from {{ ref('int_industry_share') }}
where share_of_total_pct < 0 or share_of_total_pct > 100.0001
union all
select 'industry_parent', date_key, share_of_parent_pct
from {{ ref('int_industry_share') }}
where share_of_parent_pct < 0 or share_of_parent_pct > 100.0001
union all
select 'province', date_key, share_of_canada_pct
from {{ ref('int_province_share') }}
where share_of_canada_pct < 0 or share_of_canada_pct > 100.0001
union all
select 'ecommerce', date_key, ecommerce_share_pct
from {{ ref('int_ecommerce_share') }}
where ecommerce_share_pct < 0 or ecommerce_share_pct > 100.0001
