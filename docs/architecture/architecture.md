# Technical Architecture

Target architecture of the Canadian Retail Intelligence Platform, based on the data
verified in Phase 2 (see `docs/data_dictionary/source_assessment.md`). Each component
is built in the phase shown in the layer table and may be adjusted when that phase is
delivered.

## Overview

```mermaid
flowchart LR
    subgraph SRC["Sources: Statistics Canada"]
        T1["Table 20-10-0056-01<br/>sales by geography, industry,<br/>sales type and adjustment"]
        T2["Table 20-10-0067-01<br/>real sales, price and volume,<br/>Canada only"]
    end

    ING["Ingestion (Python)<br/>download, validate, log"]

    subgraph LAKE["Data lake (Parquet)"]
        B["Bronze<br/>raw files, untouched"]
        S["Silver<br/>typed and cleaned,<br/>status codes kept"]
        G["Gold<br/>analytics-ready tables"]
    end

    subgraph DWH["PostgreSQL warehouse (star schema)"]
        DIM["dim_date, dim_geography,<br/>dim_industry, dim_measure,<br/>dim_data_quality"]
        F1["fact_retail_sales"]
        F2["fact_real_sales"]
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
    G --> DIM
    G --> F1
    G --> F2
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
| Ingestion | Download, integrity checks, retries, logs, download date, no duplicate downloads | Python | 4 |
| Bronze | Files exactly as downloaded, with extraction date. No change, including empty values and status codes | Parquet and original CSV | 5 |
| Silver | Typed columns, English names, `naics_code` extracted, `value` null when the status is x, F or "..", scalar factor applied to dollar series only, `symbol` and `terminated` dropped | Python, Pandas, Parquet | 5 |
| Gold | Tables shaped for the warehouse: dimensions and the two fact tables | Python, Parquet | 5 |
| Warehouse | Star schema with keys and constraints, loaded from Gold | PostgreSQL | 6 |
| Transformation | Staging, intermediate and mart models, tests, documentation, lineage | dbt Core | 7 |
| Analytics | KPIs, provincial and industry comparisons, seasonality, real growth | SQL, Python | 8 |
| Forecasting | Naive, seasonal naive, moving average, Holt-Winters and SARIMA, compared on a chronological test set | Statsmodels, Scikit-learn | 9 |
| BI | Five-page dashboard | Power BI Desktop | 10 |
| Orchestration | End-to-end pipeline with retries, quality gates and a run report | Airflow, Docker | 11 |
| Quality and CI | Unit, integration and data quality tests run on every push | Pytest, dbt tests, GitHub Actions | 12 |

## Data flow by source table

| Source | Silver output | Warehouse target | Grain |
|--------|---------------|------------------|-------|
| 20-10-0056-01 | Nominal sales and e-commerce, both adjustments | `fact_retail_sales` | Month x geography x industry x measure |
| 20-10-0067-01 | Constant-price, volume and price series | `fact_real_sales` | Month x industry x measure, Canada only |

The two fact tables are not merged because their grain differs: table 2 has one
geography and is seasonally adjusted only. They share `dim_date`, `dim_industry`,
`dim_geography` and `dim_data_quality`.

## Design decisions

| Decision | Reason | Evidence |
|----------|--------|----------|
| Join on `dguid`, `vector`, `coordinate` and NAICS code, never on labels | Labels are inconsistent ("Montréal, Quebec", a double space in one industry label) | Source assessment, decision 2 |
| Keep Bronze untouched | Raw data can always be reloaded and audited | Source assessment, decision 3 |
| Keep `status` as a column and never impute | 10,560 values are suppressed or unavailable in table 1, and imputation would invent data | Source assessment, decision 4 |
| Nominal sales come from table 1 only | Table 2 current prices are a rounded copy of the table 1 seasonally adjusted series (largest gap 0.5 million). Kept as a reconciliation test | Source assessment, decision 20 |
| Apply the scalar factor to dollar series only | The Fisher price index has a scalar factor but is an index | Source assessment, decision 19 |
| Real analysis is national and seasonally adjusted | Table 2 covers Canada only | Source assessment, decision 13 |
| E-commerce is national and total retail only | It exists for no other geography or industry | Source assessment, decision 6 |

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
| `sql/warehouse/` | PostgreSQL tables, keys and constraints | 6 |
| `dbt/` | dbt project | 7 |
| `src/analytics/`, `notebooks/` | Analysis | 8 |
| `src/forecasting/` | Forecasting models | 9 |
| `powerbi/` | Dashboard | 10 |
| `airflow/`, `docker/` | Orchestration and containers | 11 |
| `tests/` | Unit, integration and data quality tests | 12 |
