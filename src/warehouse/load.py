"""Load the Gold Parquet tables into the PostgreSQL star schema.

Run with:  python -m src.warehouse.load [--rebuild]

The load is a full reload in ONE transaction: the fact and dimension tables are
emptied and refilled, then checked (row counts, total of value_dollars). If anything
fails, everything is rolled back and the warehouse keeps its previous content.
Running it twice gives the same result.
"""
from __future__ import annotations

import argparse
import logging
import re
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy.engine import Engine

from .connection import get_engine

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
GOLD_DIR = PROJECT_ROOT / "data" / "gold"
SQL_DIR = PROJECT_ROOT / "sql" / "warehouse"
SQL_FILES = ("01_schema.sql", "02_indexes.sql")

MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
SEASONS = {
    12: "Winter", 1: "Winter", 2: "Winter",
    3: "Spring", 4: "Spring", 5: "Spring",
    6: "Summer", 7: "Summer", 8: "Summer",
    9: "Fall", 10: "Fall", 11: "Fall",
}
GEO_LEVEL_ORDER = {"country": 0, "province": 1, "cma": 2}

# Order matters for truncation lists only; TRUNCATE handles foreign keys when all are listed.
DATA_TABLES = (
    "fact_retail_sales", "fact_price_volume",
    "dim_date", "dim_geography", "dim_industry", "dim_measure",
)


# ---------------------------------------------------------------- dimensions

def date_key(dates: pd.Series) -> pd.Series:
    """yyyymmdd as an integer, e.g. 2017-01-01 -> 20170101."""
    dates = pd.to_datetime(dates)
    return (dates.dt.year * 10000 + dates.dt.month * 100 + dates.dt.day).astype("int64")


def build_dim_date(*date_series: pd.Series) -> pd.DataFrame:
    months = pd.to_datetime(pd.concat(date_series, ignore_index=True)).drop_duplicates().sort_values()
    if not (months.dt.day == 1).all():
        raise ValueError("ref_date must always be the first day of a month")
    return pd.DataFrame(
        {
            "date_key": date_key(months).to_numpy(),
            "month_start": months.dt.date.to_numpy(),
            "year": months.dt.year.to_numpy(),
            "quarter": months.dt.quarter.to_numpy(),
            "month": months.dt.month.to_numpy(),
            "month_name": [MONTH_NAMES[m - 1] for m in months.dt.month],
            "season": [SEASONS[m] for m in months.dt.month],
        }
    )


def build_dim_geography(sales: pd.DataFrame) -> pd.DataFrame:
    dim = (
        sales[["geo", "geo_level", "province"]]
        .drop_duplicates()
        .rename(columns={"geo": "geo_name", "province": "province_name"})
    )
    if dim["geo_name"].duplicated().any():
        raise ValueError("a geography has more than one level or province in Gold")
    unknown = set(dim["geo_level"]) - set(GEO_LEVEL_ORDER)
    if unknown:
        raise ValueError(f"unknown geography levels: {sorted(unknown)}")
    dim = dim.assign(_order=dim["geo_level"].map(GEO_LEVEL_ORDER))
    dim = dim.sort_values(["_order", "geo_name"]).drop(columns="_order").reset_index(drop=True)
    dim.insert(0, "geography_key", range(1, len(dim) + 1))
    return dim


def build_dim_industry(sales: pd.DataFrame, price_volume: pd.DataFrame) -> pd.DataFrame:
    cols = ["naics_code", "naics_name", "naics_level", "parent_naics_code"]
    dim = sales[cols].drop_duplicates()
    if dim["naics_code"].duplicated().any():
        raise ValueError("a NAICS code has more than one name, level or parent in Gold")
    extra = set(price_volume["naics_code"]) - set(dim["naics_code"])
    if extra:
        raise ValueError(f"NAICS codes in price_volume but not in sales: {sorted(extra)}")
    dim = dim.sort_values("naics_code").reset_index(drop=True)
    dim.insert(0, "industry_key", range(1, len(dim) + 1))
    return dim


def build_dim_measure(sales: pd.DataFrame) -> pd.DataFrame:
    dim = (
        sales[["sales_type", "adjustment"]]
        .drop_duplicates()
        .sort_values(["sales_type", "adjustment"])
        .reset_index(drop=True)
    )
    dim.insert(0, "measure_key", range(1, len(dim) + 1))
    return dim


# --------------------------------------------------------------------- facts

def _as_nullable_int(series: pd.Series) -> pd.Series:
    """Whole numbers as Python ints, missing values as None (never 1000001.0)."""
    ints = series.astype("Int64").astype(object)
    return ints.where(ints.notna(), None).reset_index(drop=True)


def build_fact_sales(sales: pd.DataFrame, dim_geo: pd.DataFrame, dim_ind: pd.DataFrame,
                     dim_mea: pd.DataFrame) -> pd.DataFrame:
    geo_map = dict(zip(dim_geo["geo_name"], dim_geo["geography_key"]))
    ind_map = dict(zip(dim_ind["naics_code"], dim_ind["industry_key"]))
    mea_map = {(r.sales_type, r.adjustment): r.measure_key for r in dim_mea.itertuples()}
    measure_keys = [mea_map[k] for k in zip(sales["sales_type"], sales["adjustment"])]
    return pd.DataFrame(
        {
            "date_key": date_key(sales["ref_date"]).to_numpy(),
            "geography_key": sales["geo"].map(geo_map).to_numpy(),
            "industry_key": sales["naics_code"].map(ind_map).to_numpy(),
            "measure_key": measure_keys,
            "vector": sales["vector"].to_numpy(),
            "value_dollars": _as_nullable_int(sales["value_dollars"]),
            "status": sales["status"].to_numpy(),
            "is_available": sales["is_available"].astype(bool).to_numpy(),
            "mom_growth_pct": sales["mom_growth_pct"].to_numpy(),
            "yoy_growth_pct": sales["yoy_growth_pct"].to_numpy(),
            "source_version_id": sales["source_version_id"].to_numpy(),
        }
    )


PRICE_VOLUME_COLUMNS = [
    "current_dollars", "real_dollars", "implied_price_index", "real_mom_growth_pct",
    "real_yoy_growth_pct", "real_share_of_total_pct", "real_share_of_parent_pct",
    "fisher_volume_dollars", "fisher_volume_mom_growth_pct", "fisher_volume_yoy_growth_pct",
    "fisher_price_index", "exclude_from_real_analysis", "source_version_id",
]


def build_fact_price_volume(pv: pd.DataFrame, dim_ind: pd.DataFrame) -> pd.DataFrame:
    ind_map = dict(zip(dim_ind["naics_code"], dim_ind["industry_key"]))
    fact = pd.DataFrame(
        {
            "date_key": date_key(pv["ref_date"]).to_numpy(),
            "industry_key": pv["naics_code"].map(ind_map).to_numpy(),
        }
    )
    for col in PRICE_VOLUME_COLUMNS:
        fact[col] = pv[col].to_numpy()
    fact["exclude_from_real_analysis"] = fact["exclude_from_real_analysis"].astype(bool)
    return fact


# ------------------------------------------------------------------- loading

def _copy(raw_conn, table: str, df: pd.DataFrame) -> None:
    """Bulk-insert a DataFrame with COPY; missing values become NULL."""
    data = df.astype(object).where(df.notna(), None)
    columns = ", ".join(df.columns)
    with raw_conn.cursor() as cur:
        with cur.copy(f"COPY {table} ({columns}) FROM STDIN") as copy:
            for row in data.itertuples(index=False, name=None):
                # psycopg does not adapt numpy scalars; convert them to Python values.
                copy.write_row([v.item() if isinstance(v, np.generic) else v for v in row])


def _scalar(raw_conn, sql: str):
    with raw_conn.cursor() as cur:
        cur.execute(sql)
        return cur.fetchone()[0]


def _versions(df: pd.DataFrame) -> str:
    return ", ".join(sorted(df["source_version_id"].dropna().unique()))


def load_warehouse(engine: Engine, sales: pd.DataFrame, price_volume: pd.DataFrame,
                   schema: str = "warehouse", rebuild: bool = False) -> dict[str, int]:
    """Reload both Gold tables into `schema` in a single transaction."""
    if not re.fullmatch(r"[a-z_][a-z0-9_]*", schema):
        raise ValueError(f"invalid schema name: {schema!r}")
    started = time.perf_counter()

    dim_date = build_dim_date(sales["ref_date"], price_volume["ref_date"])
    dim_geo = build_dim_geography(sales)
    dim_ind = build_dim_industry(sales, price_volume)
    dim_mea = build_dim_measure(sales)
    fact_sales = build_fact_sales(sales, dim_geo, dim_ind, dim_mea)
    fact_pv = build_fact_price_volume(price_volume, dim_ind)
    loads = {
        "dim_date": dim_date, "dim_geography": dim_geo, "dim_industry": dim_ind,
        "dim_measure": dim_mea, "fact_retail_sales": fact_sales, "fact_price_volume": fact_pv,
    }

    with engine.begin() as conn:
        raw = conn.connection.driver_connection
        with raw.cursor() as cur:
            if rebuild:
                cur.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
            cur.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
            cur.execute(f"SET LOCAL search_path TO {schema}")
            for name in SQL_FILES:
                cur.execute((SQL_DIR / name).read_text(encoding="utf-8"))
            cur.execute("TRUNCATE " + ", ".join(DATA_TABLES))

        # Parents before children; dim_industry is inserted in code order, parents first.
        for table in ("dim_date", "dim_geography", "dim_industry", "dim_measure",
                      "fact_retail_sales", "fact_price_volume"):
            _copy(raw, table, loads[table])

        for table, df in loads.items():
            in_db = _scalar(raw, f"SELECT count(*) FROM {table}")
            if in_db != len(df):
                raise RuntimeError(f"{table}: {in_db} rows in the database, {len(df)} expected")
        total_db = _scalar(raw, "SELECT coalesce(sum(value_dollars), 0) FROM fact_retail_sales")
        total_src = int(sales["value_dollars"].sum())
        if int(total_db) != total_src:
            raise RuntimeError(f"value_dollars total differs: {total_db} in the database, {total_src} in Gold")

        duration = round(time.perf_counter() - started, 3)
        with raw.cursor() as cur:
            for table, df in loads.items():
                version = _versions(fact_sales if table == "fact_retail_sales" else
                                    fact_pv if table == "fact_price_volume" else sales)
                cur.execute(
                    "INSERT INTO etl_load_log (table_name, rows_loaded, source_version_id, duration_seconds) "
                    "VALUES (%s, %s, %s, %s)",
                    (table, len(df), version, duration),
                )
    counts = {table: len(df) for table, df in loads.items()}
    logger.info("warehouse loaded in %.1f s: %s", duration, counts)
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Load Gold Parquet files into PostgreSQL.")
    parser.add_argument("--rebuild", action="store_true",
                        help="drop and recreate the warehouse schema before loading")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    sales = pd.read_parquet(GOLD_DIR / "sales_monthly.parquet")
    price_volume = pd.read_parquet(GOLD_DIR / "price_volume.parquet")
    counts = load_warehouse(get_engine(), sales, price_volume, rebuild=args.rebuild)
    for table, rows in counts.items():
        print(f"{table}: {rows} rows")


if __name__ == "__main__":
    main()
