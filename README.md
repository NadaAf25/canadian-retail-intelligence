# Canadian Retail Intelligence Platform

End-to-end data platform on Statistics Canada retail data: ingestion, warehouse, dbt, forecasting and Power BI.

> **Status:** in progress. Phases 1 to 5 are complete (business understanding, data discovery, development environment, data ingestion pipeline, and the Bronze / Silver / Gold data lake). Next: Phase 6, data warehouse and dimensional modeling.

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

Requirements: Python 3.12, and PostgreSQL 18 for the warehouse phases.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

python -m src.ingestion.pipeline        # download and version both tables into data/bronze
python -m src.ingestion.pipeline --full-refresh   # download again even if unchanged
python -m src.transformations.silver    # Bronze -> Silver (typed, validated Parquet)
python -m src.transformations.gold      # Silver -> Gold (analysis-ready tables)
python -m pytest -q                     # run the tests
```

Database settings go in a `.env` file copied from `.env.example` (never committed).

## Data Lake

Data flows through three layers stored as files under `data/` (not versioned in Git: everything can be rebuilt from the pipeline).

| Layer | Content | Built by |
|-------|---------|----------|
| Bronze | Original CSV and metadata files, one folder per published version, never overwritten. A manifest points to the latest accepted version and an audit log records every run. | `src.ingestion.pipeline` |
| Silver | One typed table per source, one row per series and month. Dates are real dates, the scalar factor is applied to dollar series only, suppressed values stay as empty values with their status code, and hard rules stop the run (duplicates, a value under a suppression status, negative values, unexpected units). | `src.transformations.silver` |
| Gold | Analysis-ready tables: `sales_monthly` (with geography, NAICS hierarchy and growth rates), `province_share`, `industry_share`, `ecommerce` and `price_volume`. | `src.transformations.gold` |

Gold avoids double counting: nothing is summed across adjustments, geography levels or NAICS levels, growth is empty (never zero) when a value is missing, and shares carry a coverage indicator. Each layer writes a quality report. On the current data, the nine top-level industries add up to 100.0 % of Canadian retail sales in all 117 months, and the 13 provinces and territories cover 100.0 % of Canada.

## Tech Stack

| Technology | Purpose |
|------------|---------|
| Python, Pandas | Ingestion, cleaning, analysis |
| Statistics Canada Web Data Service | Data source |
| Parquet | Data lake storage (Silver / Gold) |
| PostgreSQL | Data warehouse (star schema) |
| dbt Core | Analytics engineering |
| Scikit-learn, Statsmodels | Forecasting |
| Apache Airflow, Docker | Orchestration and reproducibility |
| Pytest, GitHub Actions | Testing and CI |
| Power BI Desktop | Dashboard |

## Roadmap

| Phase | Name | Status |
|-------|------|--------|
| 1 | Project setup and business understanding | Done |
| 2 | Data discovery and source analysis | Done |
| 3 | Development environment | Done |
| 4 | Data ingestion pipeline | Done |
| 5 | Data lake and transformation (Bronze / Silver / Gold) | Done |
| 6 | Data warehouse and dimensional modeling | Next |
| 7 | dbt transformation layer | Planned |
| 8 | Exploratory data analysis and business analytics | Planned |
| 9 | Advanced analytics and forecasting | Planned |
| 10 | Power BI dashboard | Planned |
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

## Project Structure

```
canadian-retail-intelligence/
├── config/        # Pipeline and source configuration
├── data/          # Bronze / Silver / Gold layers (not versioned)
├── docs/          # Business and technical documentation
├── src/           # Python source code (ingestion, transformations)
├── sql/           # Warehouse and analysis queries
├── dbt/           # dbt project
├── airflow/       # Airflow DAGs
├── notebooks/     # Exploration and analysis notebooks
├── powerbi/       # Dashboard and screenshots
└── tests/         # Unit, integration and data quality tests
```

Folders are added as each phase is delivered.

## License

MIT. See [LICENSE](LICENSE).
