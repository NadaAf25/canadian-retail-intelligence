# Acceptance Criteria

Objective criteria used to decide whether the Canadian Retail Intelligence Platform
is complete. A phase is closed only when its criterion is met and the evidence exists
in the repository.

## Delivery criteria

| Domain | Success criterion | Evidence | Phase |
|--------|-------------------|----------|-------|
| Data sources | Both tables are assessed, documented and compatibility between them is stated | `source_assessment.md`, `data_dictionary.md` | 2 |
| Ingestion | A run downloads both tables reproducibly, logs it, and does not download twice | Pipeline run log, tests | 4 |
| Data lake | Bronze, Silver and Gold are produced from raw files by code only | Parquet files, transformation code | 5 |
| Data warehouse | Star schema with keys and constraints, all rows loaded, row counts match the source | SQL scripts, load report | 6 |
| dbt | Models documented and tested (unique, not null, relationships, business tests) | `dbt test` and `dbt docs` | 7 |
| SQL | Analytical queries using joins, windows and aggregations | `sql/analysis/` | 8 |
| Python | Modular code with unit tests | `src/`, `tests/` | 4 to 9 |
| Analytics | At least 15 business questions answered with charts and conclusions backed by data | Analysis notebooks and report | 8 |
| Forecasting | At least four methods compared on a chronological test set with MAE, RMSE and MAPE, plus a 12-month forecast with intervals | Forecasting notebook | 9 |
| Power BI | Five working pages with filters and navigation, no Pro licence needed | `.pbix` file and screenshots | 10 |
| Orchestration | The full pipeline runs manually and on a schedule, with retries and failure handling | Airflow DAG and run history | 11 |
| CI | Tests run automatically on every push | GitHub Actions run | 12 |
| Documentation | README, architecture, data dictionary, KPI dictionary, insights and recommendations | `docs/` | 12 |
| Cost | The whole project runs locally with free tools only | Setup instructions | All |

## Data quality criteria

These criteria come from the Phase 2 findings and become automated tests.

| # | Criterion | Reference |
|---|-----------|-----------|
| 1 | Row counts match the source: 81,648 rows for table 1 and 7,212 rows for table 2 | Data dictionary, rule 1 |
| 2 | (`ref_date`, `vector`) is unique | Data dictionary, rule 2 |
| 3 | `value` is empty exactly when the status is x, F or ".." | Data dictionary, rule 3 |
| 4 | No imputed value anywhere in the pipeline | Source assessment, decision 4 |
| 5 | Provinces and territories add up to Canada within rounding | Data dictionary, rule 7 |
| 6 | Table 2 current prices match table 1 seasonally adjusted within 0.5 million dollars | Data dictionary, rule 9 |
| 7 | Seasonally adjusted and unadjusted values never appear in the same indicator | KPI dictionary conventions |
| 8 | Nominal and real values never appear in the same indicator | KPI dictionary conventions |

## Analytical criteria

- Every KPI shown in an analysis or in the dashboard follows its definition in the KPI dictionary.
- Every market share states its denominator.
- Forecasts are evaluated on a chronological split, never a random one.
- Results describe trends and do not claim causes.
- Limits of the data (suppressed values, short histories, national-only real and e-commerce series) are stated wherever they apply.
