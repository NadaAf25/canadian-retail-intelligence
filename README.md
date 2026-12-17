# Canadian Retail Intelligence Platform

End-to-end data platform on Statistics Canada retail data: ingestion, warehouse, dbt, forecasting and Power BI.

> **Status:** in progress. Phases 1 to 3 are complete (business understanding, data discovery and development environment). Next: Phase 4, data ingestion pipeline.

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

## Tech Stack

| Technology | Purpose |
|------------|---------|
| Python, Pandas | Ingestion, cleaning, analysis |
| Statistics Canada Web Data Service | Data source |
| Parquet | Data lake storage (Bronze / Silver / Gold) |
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
| 4 | Data ingestion pipeline | Next |
| 5 | Data lake and transformation (Bronze / Silver / Gold) | Planned |
| 6 | Data warehouse and dimensional modeling | Planned |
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
├── src/           # Python source code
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
