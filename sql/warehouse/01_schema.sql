-- Star schema for the Canadian Retail Intelligence warehouse.
-- Run with search_path set to the target schema (src/warehouse/load.py does this).

CREATE TABLE IF NOT EXISTS dim_date (
    date_key     integer  PRIMARY KEY,          -- yyyymmdd of the first day of the month
    month_start  date     NOT NULL UNIQUE,
    year         smallint NOT NULL,
    quarter      smallint NOT NULL CHECK (quarter BETWEEN 1 AND 4),
    month        smallint NOT NULL CHECK (month BETWEEN 1 AND 12),
    month_name   text     NOT NULL,
    season       text     NOT NULL CHECK (season IN ('Winter', 'Spring', 'Summer', 'Fall'))
);

CREATE TABLE IF NOT EXISTS dim_geography (
    geography_key integer PRIMARY KEY,
    geo_name      text    NOT NULL UNIQUE,
    geo_level     text    NOT NULL CHECK (geo_level IN ('country', 'province', 'cma')),
    province_name text                        -- the province itself, or the parent of a CMA; NULL for Canada
);

CREATE TABLE IF NOT EXISTS dim_industry (
    industry_key      integer  PRIMARY KEY,
    naics_code        text     NOT NULL UNIQUE,
    naics_name        text     NOT NULL,
    naics_level       smallint NOT NULL CHECK (naics_level >= 0),
    parent_naics_code text     REFERENCES dim_industry (naics_code)
);

CREATE TABLE IF NOT EXISTS dim_measure (
    measure_key integer PRIMARY KEY,
    sales_type  text    NOT NULL,
    adjustment  text    NOT NULL,
    UNIQUE (sales_type, adjustment)
);

-- Grain: month x geography x industry x measure (one row per Statistics Canada series and month).
CREATE TABLE IF NOT EXISTS fact_retail_sales (
    date_key          integer  NOT NULL REFERENCES dim_date (date_key),
    geography_key     integer  NOT NULL REFERENCES dim_geography (geography_key),
    industry_key      integer  NOT NULL REFERENCES dim_industry (industry_key),
    measure_key       integer  NOT NULL REFERENCES dim_measure (measure_key),
    vector            text     NOT NULL,
    value_dollars     bigint   CHECK (value_dollars IS NULL OR value_dollars >= 0),
    status            text,
    is_available      boolean  NOT NULL,
    mom_growth_pct    double precision,
    yoy_growth_pct    double precision,
    source_version_id text     NOT NULL,
    PRIMARY KEY (date_key, geography_key, industry_key, measure_key),
    UNIQUE (date_key, vector)
);

-- Grain: month x industry, Canada only, seasonally adjusted. Never joined to fact_retail_sales.
CREATE TABLE IF NOT EXISTS fact_price_volume (
    date_key                     integer  NOT NULL REFERENCES dim_date (date_key),
    industry_key                 integer  NOT NULL REFERENCES dim_industry (industry_key),
    current_dollars              numeric(24, 4),
    real_dollars                 numeric(24, 4),
    implied_price_index          numeric(14, 6),
    real_mom_growth_pct          double precision,
    real_yoy_growth_pct          double precision,
    real_share_of_total_pct      double precision,
    real_share_of_parent_pct     double precision,
    fisher_volume_dollars        numeric(24, 4),
    fisher_volume_mom_growth_pct double precision,
    fisher_volume_yoy_growth_pct double precision,
    fisher_price_index           numeric(14, 6),
    exclude_from_real_analysis   boolean  NOT NULL,
    source_version_id            text     NOT NULL,
    PRIMARY KEY (date_key, industry_key)
);

CREATE TABLE IF NOT EXISTS etl_load_log (
    load_id           integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    loaded_at         timestamptz NOT NULL DEFAULT now(),
    table_name        text    NOT NULL,
    rows_loaded       integer NOT NULL,
    source_version_id text,
    duration_seconds  numeric(10, 3)
);
