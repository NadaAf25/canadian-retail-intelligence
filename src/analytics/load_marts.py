"""Read the dbt marts into pandas DataFrames for the analysis notebooks.

The notebooks read the marts only, never the warehouse tables, so that every figure
comes from models that are tested (dbt tests and reconciliation with the Gold layer).
"""
from __future__ import annotations

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

MARTS_SCHEMA = "marts"

MARTS = (
    "mart_national_sales",
    "mart_province_sales",
    "mart_industry_sales",
    "mart_ecommerce_sales",
    "mart_real_sales",
)

SEASONALLY_ADJUSTED = "Seasonally adjusted"
UNADJUSTED = "Unadjusted"

# Money columns are stored as bigint (dollars). Nullable integers keep NULL as <NA>.
_INTEGER_COLUMNS = ("value_dollars", "canada_value_dollars", "ecommerce_dollars", "total_retail_dollars")


def load_mart(name: str, engine: Engine | None = None) -> pd.DataFrame:
    """Return one mart as a DataFrame.

    - month_start_date is a datetime column.
    - PostgreSQL numeric columns are floats (no Decimal objects).
    - Dollar columns are nullable integers (Int64).
    """
    if name not in MARTS:
        raise ValueError(f"Unknown mart {name!r}. Available marts: {', '.join(MARTS)}")

    owns_engine = engine is None
    if owns_engine:
        from src.warehouse.connection import get_engine

        engine = get_engine()
    try:
        # `name` is validated against MARTS above, so the f-string cannot inject SQL.
        with engine.connect() as conn:
            df = pd.read_sql(text(f"SELECT * FROM {MARTS_SCHEMA}.{name}"), conn, coerce_float=True)
    finally:
        if owns_engine:
            engine.dispose()

    if "month_start_date" in df.columns:
        df["month_start_date"] = pd.to_datetime(df["month_start_date"])
    for column in _INTEGER_COLUMNS:
        if column in df.columns:
            df[column] = df[column].astype("Int64")
    return df


def complete_years(df: pd.DataFrame, date_column: str = "month_start_date") -> list[int]:
    """Years that have all 12 months in the DataFrame.

    Used to avoid comparing a full year with a partial one (the last year has 9 months).
    """
    months_per_year = df.groupby(df[date_column].dt.year)[date_column].nunique()
    return sorted(int(year) for year, months in months_per_year.items() if months == 12)
