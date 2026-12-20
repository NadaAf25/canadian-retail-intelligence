"""Monthly national series used by the forecasting models.

The series come from the dbt mart ``mart_national_sales`` (Canada, total retail trade).
Values are in billions of current Canadian dollars.
"""
from __future__ import annotations

import pandas as pd

from src.analytics.load_marts import SEASONALLY_ADJUSTED, UNADJUSTED, load_mart

ADJUSTMENTS = (SEASONALLY_ADJUSTED, UNADJUSTED)


def to_monthly_series(df: pd.DataFrame, adjustment: str) -> pd.Series:
    """Turn the mart into a complete monthly series, in billions of dollars.

    Raises ValueError when the adjustment is unknown, a month is missing or a value is empty:
    a forecast must never be fitted on a series with holes.
    """
    if adjustment not in ADJUSTMENTS:
        raise ValueError(f"Unknown adjustment: {adjustment!r}. Expected one of {ADJUSTMENTS}.")
    part = df[df["adjustment"] == adjustment].sort_values("month_start_date")
    if part.empty:
        raise ValueError(f"No rows for adjustment {adjustment!r}.")
    series = pd.Series(
        part["value_dollars"].astype("float64").to_numpy() / 1e9,
        index=pd.DatetimeIndex(part["month_start_date"]),
        name="sales_billion",
    )
    if series.isna().any():
        raise ValueError("The series has empty values.")
    full = pd.date_range(series.index.min(), series.index.max(), freq="MS")
    if len(full) != len(series) or not series.index.equals(full):
        raise ValueError("The series has missing or duplicated months.")
    return series.asfreq("MS")


def load_national_series(adjustment: str, engine=None) -> pd.Series:
    """Load the national monthly sales series for one adjustment."""
    return to_monthly_series(load_mart("mart_national_sales", engine=engine), adjustment)
