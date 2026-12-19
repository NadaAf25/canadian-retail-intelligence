# dbt transformation layer (Phase 7)

dbt Core transforms the PostgreSQL star schema (`warehouse` schema) into analytics-ready
tables. dbt never loads data: the Python pipeline loads the warehouse, dbt reads it.

```
warehouse.* (6 tables)  ->  staging (views)  ->  intermediate  ->  marts (tables)  ->  Power BI
```

## Layers

| Layer | Schema | Models | Role |
|-------|--------|--------|------|
| Sources | `warehouse` | 4 dimensions, 2 facts | Declared in `models/staging/_sources.yml` |
| Staging | `staging` | `stg_dim_date`, `stg_dim_geography`, `stg_dim_industry`, `stg_dim_measure`, `stg_fact_retail_sales`, `stg_fact_price_volume` | One view per source table. Renames and types only. |
| Intermediate | `intermediate` | `int_sales_growth`, `int_industry_share`, `int_province_share`, `int_ecommerce_share` | Business logic: growth rates and shares recomputed in SQL |
| Marts | `marts` | `mart_national_sales`, `mart_province_sales`, `mart_industry_sales`, `mart_ecommerce_sales`, `mart_real_sales` | Final tables read by the analysis notebooks and Power BI |

Schema names are used as is (`staging`, `intermediate`, `marts`) through the
`generate_schema_name` macro.

## Calculation rules

These rules come from the KPI dictionary and are enforced by tests.

- Month-over-month growth is computed on seasonally adjusted series only.
- Year-over-year growth is computed on unadjusted series.
- Seasonally adjusted and unadjusted values are never mixed. The e-commerce share divides a
  series by the total series of the same adjustment.
- Nominal and real values are never mixed.
- A growth rate is NULL, never 0, when the current value or the reference period is
  unavailable. The reference period is found by calendar date, not by row position.
- Industry shares are computed within the same geography, month and adjustment.
- Provincial and industry shares add up to 100% only when coverage is complete. The tests
  tolerate 0.01 percentage point of rounding.
- Real-sales rows flagged `exclude_from_real_analysis` (cannabis before its first adjusted
  month) have NULL growth and shares.

## Tests

`dbt build` runs 15 models and 61 data tests (last run: 76 PASS, 0 WARN, 0 ERROR).

- Generic tests: `unique`, `not_null`, `relationships` on all keys; `accepted_values` on
  geography level, season and adjustment.
- Business tests (`dbt/tests/`): unique grain on both facts and on the marts, no negative
  sales, availability consistent with the value, MoM only on adjusted series, YoY only on
  unadjusted series, growth NULL when the value is unavailable, shares between 0 and 100,
  shares totalling 100% when coverage is complete.
- Reconciliation with the Python Gold layer: `assert_reconcile_value_dollars` (exact),
  `assert_reconcile_real_with_gold` and `assert_reconcile_fisher_with_gold` (tolerance
  0.001 percentage point, fixed in advance, NULL must match NULL).

The first reconciliation of real sales found 144 differences. They came from the excluded
cannabis months, for which the Gold layer still produced growth and shares. The Gold layer
was fixed (not the test) and the reconciliation now passes.

## Running dbt

dbt runs in its own virtual environment (`.venv-dbt`) so that its dependencies do not
interfere with the pipeline. Versions are pinned in `requirements-dbt.txt`
(dbt-core 1.12.8, dbt-postgres 1.11.0).

```powershell
.\.venv-dbt\Scripts\Activate.ps1
. .\dbt\load_env.ps1      # loads .env and sets DBT_PROFILES_DIR
cd dbt
dbt build                 # models and tests
dbt docs generate
dbt docs serve --port 8081
```

Credentials are read from environment variables (`profiles.yml` contains no secret).

dbt-core 1.12 bundles an optional plugin called dbt State, which opens a browser sign-in
when it is enabled. This project does not use it: `load_env.ps1` sets
`DBT_ENGINE_MANAGE_STATE=false`. dbt prints a deprecation warning about the reserved
`DBT_ENGINE` prefix; it is harmless.

## Lineage

![dbt lineage](dbt_lineage.png)
