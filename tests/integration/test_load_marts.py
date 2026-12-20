import pandas as pd
import pytest
from sqlalchemy import text

from src.analytics.load_marts import MARTS, load_mart
from src.warehouse.connection import get_engine


@pytest.fixture(scope="module")
def engine():
    try:
        engine = get_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as exc:  # database or .env not available (for example in CI)
        pytest.skip(f"PostgreSQL warehouse not reachable: {exc}")
    yield engine
    engine.dispose()


@pytest.mark.parametrize("name", MARTS)
def test_each_mart_is_readable_and_not_empty(engine, name):
    df = load_mart(name, engine)
    assert len(df) > 0
    assert pd.api.types.is_datetime64_any_dtype(df["month_start_date"])


def test_no_decimal_objects_in_numeric_columns(engine):
    df = load_mart("mart_national_sales", engine)
    assert pd.api.types.is_float_dtype(df["mom_growth_pct"])
    assert str(df["value_dollars"].dtype) == "Int64"


def test_national_mart_has_both_adjustments(engine):
    df = load_mart("mart_national_sales", engine)
    assert set(df["adjustment"]) == {"Seasonally adjusted", "Unadjusted"}
