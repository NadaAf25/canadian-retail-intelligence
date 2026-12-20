import pandas as pd
import pytest

from src.analytics.load_marts import MARTS, complete_years, load_mart


def test_unknown_mart_is_refused_before_any_connection():
    with pytest.raises(ValueError, match="Unknown mart"):
        load_mart("warehouse.fact_retail_sales")


def test_five_marts_are_declared():
    assert len(MARTS) == 5
    assert all(name.startswith("mart_") for name in MARTS)


def test_complete_years_ignores_partial_years():
    months = pd.date_range("2024-01-01", "2026-09-01", freq="MS")
    df = pd.DataFrame({"month_start_date": months})
    assert complete_years(df) == [2024, 2025]


def test_complete_years_counts_distinct_months_not_rows():
    # Two rows per month (e.g. two adjustments) must not make a partial year look complete.
    months = pd.date_range("2026-01-01", "2026-09-01", freq="MS")
    df = pd.DataFrame({"month_start_date": list(months) * 2})
    assert complete_years(df) == []
