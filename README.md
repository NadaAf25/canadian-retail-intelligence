# Canadian Retail Intelligence Platform

End-to-end data platform on Statistics Canada retail data: ingestion, warehouse, dbt, forecasting and Power BI.

> **Status:** in progress. Phases 1 to 9 are complete (business understanding, data discovery, development environment, data ingestion pipeline, the Bronze / Silver / Gold data lake, the PostgreSQL star-schema warehouse, the dbt transformation layer, the exploratory data analysis and the 12-month forecast). Next: Phase 10, the Power BI dashboard.

## Overview

Official Canadian retail statistics are spread across several tables with different structures, dimensions and definitions. This project builds a local, reproducible platform that ingests these data, models them in a dimensional warehouse and turns them into business insights: provincial and industry performance, e-commerce trends, seasonality, inflation-adjusted growth and 12-month forecasts.

The whole project runs locally with free tools only: no paid data, cloud services or subscriptions.

## Data Sources

| Table | Content | Coverage |
|-------|---------|----------|
| 20-10-0056-01 | Monthly retail trade sales by province and territory: 23 geographies, 30 NAICS industries, unadjusted and seasonally adjusted, plus e-commerce (Canada only) | 2017-01 to 2026-09 |
| 20-10-0067-01 | Monthly retail sales, price and volume, seasonally adjusted: constant-price sales, Fisher volume and price indexes (Canada only) | 2017-01 to 2026-09 |

Both tables were profiled and checked against each other in Phase 2. See the
[source assessment](docs/data_dictionary/source_assessment.md) for the findings.

## Getting Started

Requirements: Python 3.12, and PostgreSQL 18 for the warehouse.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

python -m src.ingestion.pipeline        # download and version both tables into data/bronze
python -m src.ingestion.pipeline --full-refresh   # download again even if unchanged
python -m src.transformations.silver    # Bronze -> Silver (typed, validated Parquet)
python -m src.transformations.gold      # Silver -> Gold (analysis-ready tables)
python -m src.warehouse.load --rebuild  # Gold -> PostgreSQL star schema (first run)
python -m src.warehouse.load            # reload without recreating the schema
python -m pytest -q                     # run the tests
```

Database settings go in a `.env` file copied from `.env.example` (never committed). The
database and its user must exist before the warehouse step; the tests that need
PostgreSQL are skipped when the database is not reachable.

## Data Lake

Data flows through three layers stored as files under `data/` (not versioned in Git: everything can be rebuilt from the pipeline).

| Layer | Content | Built by |
|-------|---------|----------|
| Bronze | Original CSV and metadata files, one folder per published version, never overwritten. A manifest points to the latest accepted version and an audit log records every run. | `src.ingestion.pipeline` |
| Silver | One typed table per source, one row per series and month. Dates are real dates, the scalar factor is applied to dollar series only, suppressed values stay as empty values with their status code, and hard rules stop the run (duplicates, a value under a suppression status, negative values, unexpected units). | `src.transformations.silver` |
| Gold | Analysis-ready tables: `sales_monthly` (with geography, NAICS hierarchy and growth rates), `province_share`, `industry_share`, `ecommerce` and `price_volume`. | `src.transformations.gold` |

Gold avoids double counting: nothing is summed across adjustments, geography levels or NAICS levels, growth is empty (never zero) when a value is missing, and shares carry a coverage indicator. Each layer writes a quality report. On the current data, the nine top-level industries add up to 100.0 % of Canadian retail sales in all 117 months, and the 13 provinces and territories cover 100.0 % of Canada.

## Data Warehouse

Gold is loaded into a PostgreSQL star schema (`warehouse`) by `src.warehouse.load`. The SQL
lives in `sql/warehouse/`.

| Table | Grain | Rows |
|-------|-------|------|
| `dim_date` | one month | 117 |
| `dim_geography` | one geography (country, province or metropolitan area) | 23 |
| `dim_industry` | one NAICS code, with its parent | 30 |
| `dim_measure` | one sales type and adjustment | 4 |
| `fact_retail_sales` | month x geography x industry x measure | 81,648 |
| `fact_price_volume` | month x industry (Canada, seasonally adjusted) | 3,489 |
| `etl_load_log` | one line per table and per load | |

Design choices:

- **E-commerce is a measure, not a separate fact table.** It sits in table 20-10-0056-01
  next to total sales, so it is a member of `dim_measure`.
- **The two fact tables are never joined**, because their grain differs.
- **One transaction per load.** The tables are emptied and refilled, then checked (row
  counts and the total of `value_dollars`). Any failure rolls everything back, so running
  the load twice gives the same result.
- **Suppressed values stay as NULL** with their status code and `is_available = false`: 10,560
  rows in total, all in total retail sales, unadjusted.
- **Shares are not loaded.** dbt recomputes them in SQL in Phase 7 and the result is
  compared with the Gold Parquet files.

## Tech Stack

| Technology | Purpose |
|------------|---------|
| Python, Pandas | Ingestion, cleaning, analysis |
| Statistics Canada Web Data Service | Data source |
| Parquet | Data lake storage (Silver / Gold) |
| PostgreSQL | Data warehouse (star schema) |
| dbt Core | Analytics engineering |
| Statsmodels | Forecasting (Holt and Holt-Winters exponential smoothing) |
| Apache Airflow, Docker | Orchestration and reproducibility |
| Pytest, GitHub Actions | Testing and CI |
| Power BI Desktop | Dashboard |

## Analytics engineering (dbt)

dbt Core reads the warehouse and builds the analytical models: 6 staging views, 4 intermediate models and 5 marts (15 models, 61 data tests). Growth rates and shares are recomputed in SQL following the KPI dictionary (month-over-month on seasonally adjusted data only, year-over-year on unadjusted data, never mixed, NULL rather than 0 when the reference period is unavailable).

The dbt results are reconciled with the Python Gold layer by tests with a tolerance fixed in advance (exact for dollar values, 0.001 percentage point for growth and shares). The first reconciliation found 144 differences, caused by excluded cannabis months. The Gold layer was fixed and the reconciliation now passes.

dbt runs in its own virtual environment (versions pinned in `requirements-dbt.txt`):

```powershell
.\.venv-dbt\Scripts\Activate.ps1
. .\dbt\load_env.ps1
cd dbt
dbt build
```

Details, test strategy and the note on the optional dbt State plugin: [docs/architecture/dbt_layer.md](docs/architecture/dbt_layer.md).

## Business analytics

Phase 8 answers 26 business questions in six notebooks that read the dbt marts through `src/analytics/load_marts.py`. Every conclusion was written from the exact figures, and the charts are saved in `docs/figures/`. The full write-up, with its limits, is in the [EDA report](docs/project_reports/eda_report.md).

| Notebook | Topic | Questions |
|----------|-------|-----------|
| `02_national_analysis` | National sales, trend, slowdowns | 4 |
| `03_provincial_analysis` | Provinces and territories: ranking, growth, shares | 4 |
| `04_industry_analysis` | Industries, 2020 shock, cannabis | 5 |
| `05_real_analysis` | Prices versus volumes (real sales) | 5 |
| `06_ecommerce_analysis` | E-commerce weight, pandemic, growth, seasonality | 4 |
| `07_seasonality_analysis` | Seasonal pattern of total retail sales | 4 |

Main results (2017-2025, current dollars unless stated):

- Retail sales grew from 612.4 to 843.6 billion CAD (+4.08% a year), but only +1.96% a year in volume: prices explain +2.09% a year.
- Ontario and Quebec make up 60.0% of sales. Three industries (motor vehicles, food and beverage, general merchandise) make up 60.7%.
- Total sales fell 31.6% between February and April 2020 and were back at their February level in June 2020. Clothing needed 15 months.
- Online sales grew 3.8 times (share 2.57% to 7.02%). The data show a possible break in the series in January 2024, which the source does not explain.
- Sales are lowest in February and highest in May, and the pattern is stable from year to year. The year-end effect is moderate for total retail.

Limits stated in the report: nominal values for provinces, no e-commerce detail by industry or province, cannabis excluded from real analysis before 2020, and unstable small series (territories, level-2 industries).

## Forecasting

Phase 9 forecasts total retail sales for the 12 months after the last published month (October 2026 to September 2027), with prediction intervals, and measures how reliable the forecast is. The full write-up, with its limits, is the [forecasting report](docs/project_reports/forecasting_report.md).

- **Method comparison** (`notebooks/08_forecasting.ipynb`): six methods (naive, seasonal naive, 3 and 12-month moving averages, damped Holt, Holt-Winters) are compared on a rolling-origin backtest (24 origins, 12-month horizon), with and without the 2020 shock. The unadjusted and the seasonally adjusted series are forecast separately and never mixed.
- **Final forecast** (`notebooks/09_forecast.ipynb`): Holt-Winters for the unadjusted series and damped Holt for the seasonally adjusted series. The 80% and 95% intervals come from the real errors of the backtest, by horizon, with no assumed distribution, and are checked out of sample.
- The history and the forecast are saved in `data/gold/forecast_retail_sales.parquet` and `.csv` (not versioned) for the dashboard.

Main results:

- Holt-Winters has the lowest error on the unadjusted series (MAPE 3.74%, against 5.69% for the seasonal naive reference) and damped Holt on the seasonally adjusted series (2.69%). The ranking of the methods is the same without 2020.
- The next 12 months total about 914 to 915 billion CAD (+4.7% to +4.8% on the last 12 months). The unadjusted forecast is lowest in February 2027 and highest in May 2027.
- Out of sample, the 80% intervals contain 91.5% (unadjusted) and 87.8% (seasonally adjusted) of the actual values, so they are cautious. The exception is the seasonally adjusted series at 9 to 12 months, where the 80% interval contains only 74.0%.

Limits stated in the report: 117 months of history with one major shock, an under-forecast of the most recent growth, intervals that apply to single months (not to the 12-month total), forecasts in current dollars (prices and volumes are not separated) and no explanatory variables.

## Roadmap

| Phase | Name | Status |
|-------|------|--------|
| 1 | Project setup and business understanding | Done |
| 2 | Data discovery and source analysis | Done |
| 3 | Development environment | Done |
| 4 | Data ingestion pipeline | Done |
| 5 | Data lake and transformation (Bronze / Silver / Gold) | Done |
| 6 | Data warehouse and dimensional modeling | Done |
| 7 | dbt transformation layer | Done |
| 8 | Exploratory data analysis and business analytics | Done |
| 9 | Advanced analytics and forecasting | Done |
| 10 | Power BI dashboard | Next |
| 11 | Orchestration and automation | Planned |
| 12 | Testing, documentation and portfolio | Planned |

## Documentation

- [Business problem](docs/business_problem.md)
- [Analytical objectives](docs/analytical_objectives.md)
- [Acceptance criteria](docs/business_requirements/acceptance_criteria.md)
- [KPI dictionary](docs/business_requirements/kpi_dictionary.md)
- [Source assessment](docs/data_dictionary/source_assessment.md)
- [Data dictionary](docs/data_dictionary/data_dictionary.md)
- [Technical architecture](docs/architecture/architecture.md)
- [EDA report](docs/project_reports/eda_report.md)
- [Forecasting report](docs/project_reports/forecasting_report.md)

## Project Structure

```
canadian-retail-intelligence/
├── config/        # Pipeline and source configuration
├── data/          # Bronze / Silver / Gold layers (not versioned)
├── docs/          # Business and technical documentation
├── src/           # Python source code (ingestion, transformations, warehouse, analytics, forecasting)
├── sql/           # Warehouse schema and analysis queries
├── dbt/           # dbt project
├── airflow/       # Airflow DAGs
├── notebooks/     # Exploration and analysis notebooks
├── powerbi/       # Dashboard and screenshots
└── tests/         # Unit and integration tests
```

Folders are added as each phase is delivered.

## License

MIT. See [LICENSE](LICENSE).
