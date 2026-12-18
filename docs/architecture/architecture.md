# Technical Architecture

Architecture of the Canadian Retail Intelligence Platform, based on the data verified in
Phase 2 (see `docs/data_dictionary/source_assessment.md`). Components up to the warehouse
(phases 4 to 6) are built as described here; later phases may be adjusted when they are
delivered.

## Overview

```mermaid
flowchart LR
    subgraph SRC["Sources: Statistics Canada"]
        T1["Table 20-10-0056-01<br/>sales by geography, industry,<br/>sales type and adjustment"]
        T2["Table 20-10-0067-01<br/>real sales, price and volume,<br/>Canada only"]
    end

    ING["Ingestion (Python)<br/>download, validate, log"]

    subgraph LAKE["Data lake"]
        B["Bronze<br/>original files, versioned,<br/>untouched"]
        S["Silver (Parquet)<br/>typed and cleaned,<br/>status codes kept"]
        G["Gold (Parquet)<br/>analytics-ready tables"]
    end

    subgraph DWH["PostgreSQL warehouse (star schema)"]
        DIM["dim_date, dim_geography,<br/>dim_industry, dim_measure"]
        F1["fact_retail_sales"]
        F2["fact_price_volume"]
    end

    DBT["dbt Core<br/>staging, intermediate, marts, tests"]

    subgraph USE["Analytics and BI"]
        AN["SQL and Python analysis<br/>KPIs, growth, seasonality"]
        FC["Forecasting<br/>12 months"]
        PBI["Power BI dashboard"]
    end

    AIR["Airflow and Docker<br/>orchestration"]

    T1 --> ING
    T2 --> ING
    ING --> B --> S --> G
    G -->|"load (Python)"| DIM
    G -->|"load (Python)"| F1
    G -->|"load (Python)"| F2
    DIM --> DBT
    F1 --> DBT
    F2 --> DBT
    DBT --> AN
    DBT --> FC
    DBT --> PBI
    AIR -.-> ING
    AIR -.-> DBT
```

## Layers

| Layer | Content | Technology | Phase |
|-------|---------|------------|-------|
| Sources | Two Statistics Canada tables, downloaded as full-table CSV files in English, with their cube metadata | Statistics Canada Web Data Service | 4 |
| Ingestion | Incremental download (a table is skipped when the server file is unchanged), full-refresh option, retries, integrity and structure checks, versioned storage, manifest and audit log | Python | 4 |
| Bronze | Files exactly as downloaded (zip, CSV and metadata), one folder per version, never overwritten. No change, including empty values and status codes | Original zip and CSV files | 4 |
| Silver | One typed table per source: English column names, real dates, `naics_code` extracted, `value` empty when the status is x, F or "..", scalar factor applied to dollar series only (`value_dollars`), `source_version_id` on every row. `symbol` and `terminated` are kept (always empty today). Hard rules stop the run | Python, Pandas, Parquet | 5 |
| Gold | Analysis-ready tables: `sales_monthly` (geography level, NAICS hierarchy, growth), `province_share`, `industry_share`, `ecommerce` and `price_volume` (real sales, implied price, Fisher series) | Python, Parquet | 5 |
| Warehouse | Star schema with keys, constraints and indexes, loaded from Gold in one transaction with checks and a load log | PostgreSQL, psycopg | 6 |
| Transformation | Staging, intermediate and mart models, tests, documentation, lineage | dbt Core | 7 |
| Analytics | KPIs, provincial and industry comparisons, seasonality, real growth | SQL, Python | 8 |
| Forecasting | Naive, seasonal naive, moving average, Holt-Winters and SARIMA, compared on a chronological test set | Statsmodels, Scikit-learn | 9 |
| BI | Five-page dashboard | Power BI Desktop | 10 |
| Orchestration | End-to-end pipeline with retries, quality gates and a run report | Airflow, Docker | 11 |
| Quality and CI | Unit, integration and data quality tests run on every push | Pytest, dbt tests, GitHub Actions | 12 |

## Data flow by source table

| Source | Gold input | Warehouse target | Grain |
|--------|------------|------------------|-------|
| 20-10-0056-01 | `sales_monthly` (total and e-commerce sales, both adjustments) | `fact_retail_sales` | Month x geography x industry x measure |
| 20-10-0067-01 | `price_volume` (constant-price sales, implied price, Fisher series) | `fact_price_volume` | Month x industry, Canada only |

The two fact tables are not merged because their grain differs: table 2 has one
geography and is seasonally adjusted only. They share `dim_date` and `dim_industry`.
Data quality is carried by the `status` and `is_available` columns of the fact tables,
not by a separate dimension.

## Bronze layout and ingestion

The ingestion pipeline (`python -m src.ingestion.pipeline`) stores each accepted
download in its own folder and records what happened:

```
data/bronze/
├── manifest.json                    latest accepted version of each table
├── 20100056/
│   └── 2026-11-20_86f2fe83/         release date + short hash of the zip
│       ├── 20100056-eng.zip         the original download
│       ├── 20100056.csv             extracted data
│       ├── 20100056_MetaData.csv    extracted cube metadata
│       └── meta.json                size, hash, rows, periods, download date
└── 20100067/
    └── 2026-11-20_3ac7df15/
logs/
└── audit_log.jsonl                  one line per table and per run
```

- A table is downloaded only when the server's last-modified date or size differs
  from the accepted version. `--full-refresh` downloads everything again.
- A download must pass the checks of `src/ingestion/validation.py` (column count,
  English header, rows of constant width, minimum row count, valid periods, latest
  period never going backwards). A file that fails never replaces the last accepted
  version, and one failing table does not stop the others.
- Identical content always maps to the same version folder, so a repeated run never
  creates duplicates.
- Silver reads the latest version through `manifest.json`, never a hard-coded path.

## Warehouse (PostgreSQL)

Schema `warehouse` in the database `retail_dw`, created by `sql/warehouse/01_schema.sql`
and `02_indexes.sql` and filled by `python -m src.warehouse.load`.

```mermaid
erDiagram
    dim_date ||--o{ fact_retail_sales : date_key
    dim_geography ||--o{ fact_retail_sales : geography_key
    dim_industry ||--o{ fact_retail_sales : industry_key
    dim_measure ||--o{ fact_retail_sales : measure_key
    dim_date ||--o{ fact_price_volume : date_key
    dim_industry ||--o{ fact_price_volume : industry_key
    dim_industry |o--o{ dim_industry : parent_naics_code
```

| Table | Key | Notes |
|-------|-----|-------|
| `dim_date` | `date_key` (yyyymmdd of the first day of the month) | Year, quarter, month name, season |
| `dim_geography` | `geography_key`, unique `geo_name` | Level (country, province, cma) and province name |
| `dim_industry` | `industry_key`, unique `naics_code` | NAICS level and parent code (self-reference) |
| `dim_measure` | `measure_key`, unique (sales type, adjustment) | Four members, e-commerce included |
| `fact_retail_sales` | (date, geography, industry, measure); unique (date, vector) | `value_dollars` NULL when suppressed, `status`, `is_available`, month-over-month and year-over-year growth, `source_version_id` |
| `fact_price_volume` | (date, industry) | Current and real dollars, implied price index, real growth and shares, Fisher volume and price series, `exclude_from_real_analysis` |
| `etl_load_log` | `load_id` | Table, rows loaded, source version and duration for every load |

Load rules (`src/warehouse/load.py`):

- Surrogate keys are assigned in Python in a fixed order, so every load produces the same keys.
- Everything happens in one transaction: truncate, copy (PostgreSQL `COPY`), then checks. The
  row count of each table and the total of `value_dollars` must match Gold, otherwise the
  transaction is rolled back and the previous content stays.
- `--rebuild` drops and recreates the schema. The load never touches another schema.
- Shares are not loaded; dbt recomputes them in Phase 7 as a reconciliation test.

## Design decisions

| Decision | Reason | Evidence |
|----------|--------|----------|
| Join on `dguid`, `vector`, `coordinate` and NAICS code, never on labels | Labels are inconsistent ("Montréal, Quebec", a double space in one industry label) | Source assessment, decision 2 |
| Keep Bronze untouched | Raw data can always be reloaded and audited | Source assessment, decision 3 |
| Keep `status` as a column and never impute | 10,560 values are suppressed or unavailable in table 1, and imputation would invent data | Source assessment, decision 4 |
| Nominal sales come from table 1 only | Table 2 current prices are a rounded copy of the table 1 seasonally adjusted series (largest gap 0.5 million). Kept as a reconciliation test | Source assessment, decision 20 |
| Apply the scalar factor to dollar series only | The Fisher price index has a scalar factor but is an index | Source assessment, decision 19 |
| Real analysis is national and seasonally adjusted | Table 2 covers Canada only | Source assessment, decision 13 |
| E-commerce is a member of `dim_measure`, with no separate fact table | It is published in table 1 with the same grain as total sales (national, total retail only) | Silver `sales_type` column |
| Version Bronze by release date and content hash | Any past download can be audited or reloaded, and a repeated run is harmless | `tests/unit/test_ingestion_pipeline.py` |
| A rejected download never replaces the accepted version | A broken file must not reach Silver | `tests/unit/test_ingestion_pipeline.py` |
| Reload the warehouse in one transaction | A failed load must not leave a half-filled warehouse, and a rerun must give the same result | `tests/integration/test_warehouse_load.py` |

## A note on scale

The two tables are small: about 81,600 and 7,200 rows (16.6 MB and 1.5 MB as CSV).
A single script and a local database would handle them. The warehouse, dbt, Airflow
and Docker are used here to demonstrate how a production data platform is built and
tested, not because the volume requires them.

## Repository mapping

| Folder | Content | Phase |
|--------|---------|-------|
| `config/` | Source definitions and pipeline settings | 4 |
| `src/ingestion/` | Download and validation code | 4 |
| `src/transformations/` | Bronze to Silver to Gold | 5 |
| `src/warehouse/` | Database connection and Gold-to-PostgreSQL loader | 6 |
| `sql/warehouse/` | PostgreSQL tables, keys, constraints and indexes | 6 |
| `dbt/` | dbt project | 7 |
| `src/analytics/`, `notebooks/` | Analysis | 8 |
| `src/forecasting/` | Forecasting models | 9 |
| `powerbi/` | Dashboard | 10 |
| `airflow/`, `docker/` | Orchestration and containers | 11 |
| `tests/` | Unit and integration tests (data quality tests come with dbt) | 12 |
