-- The primary keys already index the leading column(s). These cover the other
-- foreign keys and the most common analytical filters.
CREATE INDEX IF NOT EXISTS ix_fact_sales_geography ON fact_retail_sales (geography_key);
CREATE INDEX IF NOT EXISTS ix_fact_sales_industry  ON fact_retail_sales (industry_key);
CREATE INDEX IF NOT EXISTS ix_fact_sales_measure   ON fact_retail_sales (measure_key);
CREATE INDEX IF NOT EXISTS ix_fact_price_industry  ON fact_price_volume (industry_key);
CREATE INDEX IF NOT EXISTS ix_dim_industry_parent  ON dim_industry (parent_naics_code);
CREATE INDEX IF NOT EXISTS ix_dim_geography_province ON dim_geography (province_name);
