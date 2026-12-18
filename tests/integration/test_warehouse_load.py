"""Tests for the warehouse loader.

The dimension and fact builders are tested without a database. The load tests need the
project PostgreSQL (settings in .env); they are skipped when it is unreachable. They
work in a throw-away schema (warehouse_test) and never touch the real one.
"""
from itertools import product

import pandas as pd
import pytest
from sqlalchemy import text

from src.warehouse import load as wl

TEST_SCHEMA = "warehouse_test"


def make_sales() -> pd.DataFrame:
    months = pd.to_datetime(["2017-01-01", "2017-02-01"])
    geos = [("Canada", "country", None), ("Quebec", "province", "Quebec"),
            ("Montréal, Quebec", "cma", "Quebec")]
    industries = [("44-45", "Retail trade", 1, None), ("441", "Motor vehicle and parts dealers", 2, "44-45")]
    measures = [("Total retail sales", "Unadjusted"), ("Retail e-commerce sales", "Seasonally adjusted")]
    rows = []
    for s, (geo, ind, mea) in enumerate(product(geos, industries, measures)):
        for m, month in enumerate(months):
            rows.append({
                "ref_date": month, "geo": geo[0], "geo_level": geo[1], "province": geo[2],
                "naics_code": ind[0], "naics_name": ind[1], "naics_level": ind[2],
                "parent_naics_code": ind[3], "sales_type": mea[0], "adjustment": mea[1],
                "vector": f"v{1000 + s}", "value_dollars": 1_000_000 * (s + 1) + m,
                "status": "A", "is_available": True,
                "mom_growth_pct": float("nan"), "yoy_growth_pct": float("nan"),
                "source_version_id": "2026-11-20_test",
            })
    df = pd.DataFrame(rows)
    df["value_dollars"] = df["value_dollars"].astype("Int64")
    df.loc[0, ["value_dollars", "status", "is_available"]] = [pd.NA, "x", False]
    return df


def make_price_volume() -> pd.DataFrame:
    rows = []
    for month, (code, name, level, parent) in product(
        pd.to_datetime(["2017-01-01", "2017-02-01"]),
        [("44-45", "Retail trade", 1, None), ("441", "Motor vehicle and parts dealers", 2, "44-45")],
    ):
        rows.append({
            "ref_date": month, "naics_code": code, "naics_name": name, "naics_level": level,
            "parent_naics_code": parent, "current_dollars": 50417.0, "real_dollars": 50138.0,
            "implied_price_index": 100.6, "real_mom_growth_pct": float("nan"),
            "real_yoy_growth_pct": float("nan"), "real_share_of_total_pct": 100.0,
            "real_share_of_parent_pct": float("nan"),
            "fisher_volume_dollars": 50138.0 if code == "44-45" else float("nan"),
            "fisher_volume_mom_growth_pct": float("nan"), "fisher_volume_yoy_growth_pct": float("nan"),
            "fisher_price_index": 100.6 if code == "44-45" else float("nan"),
            "exclude_from_real_analysis": False, "source_version_id": "2026-11-20_pv",
        })
    return pd.DataFrame(rows)


# ------------------------------------------------------- tests without a database

def test_dim_date_keys_and_seasons():
    dim = wl.build_dim_date(pd.Series(pd.to_datetime(["2017-01-01", "2017-07-01"])),
                            pd.Series(pd.to_datetime(["2017-01-01", "2017-10-01"])))
    assert list(dim["date_key"]) == [20170101, 20170701, 20171001]
    assert list(dim["season"]) == ["Winter", "Summer", "Fall"]
    assert list(dim["quarter"]) == [1, 3, 4]
    assert dim["month_name"].iloc[0] == "January"


def test_dim_date_rejects_mid_month_dates():
    with pytest.raises(ValueError):
        wl.build_dim_date(pd.Series(pd.to_datetime(["2017-01-15"])))


def test_dim_geography_orders_levels_and_keeps_parent_province():
    dim = wl.build_dim_geography(make_sales())
    assert list(dim["geo_name"]) == ["Canada", "Quebec", "Montréal, Quebec"]
    assert list(dim["geography_key"]) == [1, 2, 3]
    assert dim.loc[dim["geo_name"] == "Canada", "province_name"].isna().all()
    assert dim.loc[dim["geo_name"] == "Montréal, Quebec", "province_name"].iloc[0] == "Quebec"


def test_dim_geography_rejects_unknown_level():
    sales = make_sales()
    sales.loc[0, "geo_level"] = "planet"
    with pytest.raises(ValueError):
        wl.build_dim_geography(sales)


def test_dim_industry_rejects_codes_missing_from_sales():
    pv = make_price_volume()
    pv.loc[0, "naics_code"] = "999"
    with pytest.raises(ValueError):
        wl.build_dim_industry(make_sales(), pv)


def test_fact_sales_has_no_missing_keys_and_keeps_null_values():
    sales, pv = make_sales(), make_price_volume()
    geo, ind, mea = wl.build_dim_geography(sales), wl.build_dim_industry(sales, pv), wl.build_dim_measure(sales)
    fact = wl.build_fact_sales(sales, geo, ind, mea)
    assert len(fact) == len(sales)
    assert not fact[["date_key", "geography_key", "industry_key", "measure_key"]].isna().any().any()
    assert fact["value_dollars"].isna().sum() == 1
    assert not fact.duplicated(["date_key", "geography_key", "industry_key", "measure_key"]).any()


def test_fact_price_volume_keeps_all_rows():
    sales, pv = make_sales(), make_price_volume()
    fact = wl.build_fact_price_volume(pv, wl.build_dim_industry(sales, pv))
    assert len(fact) == len(pv)
    assert fact["industry_key"].notna().all()


def test_invalid_schema_name_is_refused():
    with pytest.raises(ValueError):
        wl.load_warehouse(None, make_sales(), make_price_volume(), schema="bad; DROP SCHEMA x")


# ------------------------------------------------------------ tests with PostgreSQL

@pytest.fixture(scope="module")
def engine():
    try:
        from src.warehouse.connection import get_engine
        eng = get_engine()
        with eng.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as exc:  # no .env, server stopped, wrong password...
        pytest.skip(f"PostgreSQL not reachable: {exc}")
    yield eng
    with eng.begin() as conn:
        conn.execute(text(f"DROP SCHEMA IF EXISTS {TEST_SCHEMA} CASCADE"))
    eng.dispose()


def count(engine, table: str) -> int:
    with engine.connect() as conn:
        return conn.execute(text(f"SELECT count(*) FROM {TEST_SCHEMA}.{table}")).scalar_one()


def test_load_creates_all_tables_with_expected_counts(engine):
    sales, pv = make_sales(), make_price_volume()
    counts = wl.load_warehouse(engine, sales, pv, schema=TEST_SCHEMA, rebuild=True)
    assert counts["fact_retail_sales"] == len(sales) == count(engine, "fact_retail_sales")
    assert counts["fact_price_volume"] == len(pv) == count(engine, "fact_price_volume")
    assert count(engine, "dim_date") == 2
    assert count(engine, "dim_geography") == 3
    assert count(engine, "dim_industry") == 2
    assert count(engine, "dim_measure") == 2


def test_null_values_and_status_are_preserved(engine):
    wl.load_warehouse(engine, make_sales(), make_price_volume(), schema=TEST_SCHEMA, rebuild=True)
    with engine.connect() as conn:
        row = conn.execute(text(
            f"SELECT count(*), min(status) FROM {TEST_SCHEMA}.fact_retail_sales "
            "WHERE value_dollars IS NULL AND NOT is_available"
        )).one()
    assert row == (1, "x")


def test_reload_is_idempotent_and_logged(engine):
    sales, pv = make_sales(), make_price_volume()
    wl.load_warehouse(engine, sales, pv, schema=TEST_SCHEMA, rebuild=True)
    wl.load_warehouse(engine, sales, pv, schema=TEST_SCHEMA)
    assert count(engine, "fact_retail_sales") == len(sales)
    assert count(engine, "etl_load_log") == 12  # 6 tables x 2 loads


def test_failed_load_rolls_back_and_keeps_previous_data(engine):
    sales, pv = make_sales(), make_price_volume()
    wl.load_warehouse(engine, sales, pv, schema=TEST_SCHEMA, rebuild=True)
    duplicated = pd.concat([sales, sales.iloc[[1]]], ignore_index=True)  # breaks the primary key
    with pytest.raises(Exception):
        wl.load_warehouse(engine, duplicated, pv, schema=TEST_SCHEMA)
    assert count(engine, "fact_retail_sales") == len(sales)
    assert count(engine, "etl_load_log") == 6


def test_foreign_keys_refuse_orphan_rows(engine):
    wl.load_warehouse(engine, make_sales(), make_price_volume(), schema=TEST_SCHEMA, rebuild=True)
    with pytest.raises(Exception):
        with engine.begin() as conn:
            conn.execute(text(
                f"INSERT INTO {TEST_SCHEMA}.fact_price_volume "
                "(date_key, industry_key, exclude_from_real_analysis, source_version_id) "
                "VALUES (19990101, 1, false, 'x')"
            ))
