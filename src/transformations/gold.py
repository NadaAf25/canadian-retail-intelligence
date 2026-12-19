"""Build the Gold layer from the Silver retail_sales table.

Silver holds one row per (month, series). Gold turns it into analysis-ready tables
while avoiding double counting. The table mixes several levels that must never be
added together: geographies (Canada, provinces, metropolitan areas), NAICS levels
(a parent and its children), adjustments (unadjusted and seasonally adjusted) and
sales types (total and e-commerce).

Outputs (data/gold/):
- sales_monthly:   every Silver row, enriched with geography and NAICS hierarchy and
                   with growth rates. Same row count as Silver.
- province_share:  share of each province or territory in Canada (total retail
                   sales, unadjusted) with a coverage indicator.
- industry_share:  share of each industry in total retail sales and in its parent,
                   per geography (total retail sales, unadjusted).
- ecommerce:       Canada e-commerce sales next to total retail sales, with share
                   and growth.
- quality_report.json

Rules:
- Nothing is summed across adjustments, geography levels or NAICS levels.
- A growth rate is empty when either value is missing. It is never zero.
- Monthly growth is computed on seasonally adjusted series only, annual growth on
  unadjusted series only. Growth compares calendar months, so a gap in a series
  gives an empty growth, not a growth over the gap.
- Shares carry a coverage indicator because suppressed values (status x, F, ..)
  mean the parts do not always add up to the whole.

- price_volume:    table 20-10-0067-01 (Canada, seasonally adjusted), built from the
                   Silver retail_price_volume table when it exists. It keeps its own
                   granularity and is never joined to sales_monthly. Constant-price
                   sales (Laspeyres, 2017 prices) are the only additive real series,
                   so they drive real shares and real growth by industry. The Fisher
                   volume and price series exist for total retail trade only.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SILVER_DIR = PROJECT_ROOT / "data" / "silver"
GOLD_DIR = PROJECT_ROOT / "data" / "gold"

TOTAL_RETAIL = "44-45"
SALES_TOTAL = "Total retail sales"
SALES_ECOM = "Retail e-commerce sales"
ADJ_NSA = "Unadjusted"
ADJ_SA = "Seasonally adjusted"

# A share above 100 % is impossible. The margin only absorbs rounding.
MAX_SHARE_PCT = 100.5

# ---------------------------------------------------------------------------
# Dimensions: geography and NAICS hierarchy
# ---------------------------------------------------------------------------

COUNTRY = "Canada"
PROVINCES = [
    "Newfoundland and Labrador",
    "Prince Edward Island",
    "Nova Scotia",
    "New Brunswick",
    "Quebec",
    "Ontario",
    "Manitoba",
    "Saskatchewan",
    "Alberta",
    "British Columbia",
    "Yukon",
    "Northwest Territories",
    "Nunavut",
]
# Metropolitan area -> province it belongs to.
CMAS = {
    "Montréal, Quebec": "Quebec",
    "Quebec, Quebec": "Quebec",
    "Gatineau, Quebec": "Quebec",
    "Toronto, Ontario": "Ontario",
    "Ottawa, Ontario": "Ontario",
    "Winnipeg, Manitoba": "Manitoba",
    "Calgary, Alberta": "Alberta",
    "Edmonton, Alberta": "Alberta",
    "Vancouver, British Columbia": "British Columbia",
}

# NAICS code -> (level, parent code). Level 0 is total retail trade.
# 459A and 459B are children of 459; cannabis (459993) is a child of 459B.
NAICS_HIERARCHY: dict[str, tuple[int, str | None]] = {
    "44-45": (0, None),
    "441": (1, "44-45"),
    "4411": (2, "441"),
    "44111": (3, "4411"),
    "44112": (3, "4411"),
    "4412": (2, "441"),
    "4413": (2, "441"),
    "444": (1, "44-45"),
    "445": (1, "44-45"),
    "4451": (2, "445"),
    "44511": (3, "4451"),
    "44513": (3, "4451"),
    "4452": (2, "445"),
    "4453": (2, "445"),
    "449": (1, "44-45"),
    "4491": (2, "449"),
    "44911": (3, "4491"),
    "44912": (3, "4491"),
    "4492": (2, "449"),
    "455": (1, "44-45"),
    "456": (1, "44-45"),
    "457": (1, "44-45"),
    "458": (1, "44-45"),
    "4581": (2, "458"),
    "4582": (2, "458"),
    "4583": (2, "458"),
    "459": (1, "44-45"),
    "459A": (2, "459"),
    "459B": (2, "459"),
    "459993": (3, "459B"),
}


class GoldError(Exception):
    """A hard rule of the Gold layer is violated."""


def geo_level(geo: str) -> str:
    if geo == COUNTRY:
        return "country"
    if geo in PROVINCES:
        return "province"
    if geo in CMAS:
        return "cma"
    raise GoldError(f"unknown geography: {geo!r}")


def geo_province(geo: str) -> str | None:
    """Province of a geography: itself for a province, the parent for a CMA."""
    level = geo_level(geo)
    if level == "province":
        return geo
    if level == "cma":
        return CMAS[geo]
    return None


def naics_level(code: str) -> int:
    try:
        return NAICS_HIERARCHY[code][0]
    except KeyError:
        raise GoldError(f"unknown NAICS code: {code!r}") from None


def naics_parent(code: str) -> str | None:
    try:
        return NAICS_HIERARCHY[code][1]
    except KeyError:
        raise GoldError(f"unknown NAICS code: {code!r}") from None


# ---------------------------------------------------------------------------
# sales_monthly
# ---------------------------------------------------------------------------

REQUIRED_SILVER_COLUMNS = [
    "ref_date", "geo", "naics_code", "naics_name", "sales_type", "adjustment",
    "vector", "value_dollars", "status", "source_version_id",
]


def _as_float(series: pd.Series) -> np.ndarray:
    return series.to_numpy(dtype="float64", na_value=np.nan)


def _growth(df: pd.DataFrame, months: int, value_col: str = "value_dollars") -> pd.Series:
    """Growth (%) of each row versus the same series `months` calendar months earlier.

    Empty when the current or the earlier value is missing, or when the earlier
    value is not positive.
    """
    lag = df[["vector", "ref_date", value_col]].copy()
    lag["ref_date"] = lag["ref_date"] + pd.DateOffset(months=months)
    lag = lag.rename(columns={value_col: "previous"})
    merged = df[["vector", "ref_date", value_col]].merge(
        lag, on=["vector", "ref_date"], how="left", validate="one_to_one"
    )
    current = _as_float(merged[value_col])
    previous = _as_float(merged["previous"])
    with np.errstate(divide="ignore", invalid="ignore"):
        growth = (current / previous - 1.0) * 100.0
    growth[~np.isfinite(growth) | ~(previous > 0)] = np.nan
    return pd.Series(growth, index=df.index, dtype="float64")


def build_sales_monthly(silver: pd.DataFrame) -> pd.DataFrame:
    missing = [c for c in REQUIRED_SILVER_COLUMNS if c not in silver.columns]
    if missing:
        raise GoldError(f"Silver table is missing columns: {missing}")

    df = silver.copy()
    if df.duplicated(["ref_date", "vector"]).any():
        raise GoldError("duplicated (ref_date, vector) in Silver")

    df["geo_level"] = df["geo"].map(geo_level)
    df["province"] = df["geo"].map(geo_province)
    df["naics_level"] = df["naics_code"].map(naics_level).astype("int64")
    df["parent_naics_code"] = df["naics_code"].map(naics_parent)
    df["is_available"] = df["value_dollars"].notna()

    df = df.sort_values(["vector", "ref_date"]).reset_index(drop=True)

    mom = _growth(df, 1)
    yoy = _growth(df, 12)
    df["mom_growth_pct"] = mom.where(df["adjustment"] == ADJ_SA)
    df["yoy_growth_pct"] = yoy.where(df["adjustment"] == ADJ_NSA)

    columns = [
        "ref_date", "geo", "geo_level", "province",
        "naics_code", "naics_name", "naics_level", "parent_naics_code",
        "sales_type", "adjustment", "vector",
        "value_dollars", "status", "is_available",
        "mom_growth_pct", "yoy_growth_pct", "source_version_id",
    ]
    out = df[columns].sort_values(
        ["geo", "naics_code", "sales_type", "adjustment", "ref_date"]
    ).reset_index(drop=True)

    if len(out) != len(silver):
        raise GoldError(f"row count changed: Silver {len(silver)}, Gold {len(out)}")
    return out


# ---------------------------------------------------------------------------
# Shares
# ---------------------------------------------------------------------------

def _total_retail_nsa(sales: pd.DataFrame) -> pd.DataFrame:
    return sales[(sales["sales_type"] == SALES_TOTAL) & (sales["adjustment"] == ADJ_NSA)]


def _pct(part: pd.Series, whole: pd.Series) -> pd.Series:
    p = _as_float(part)
    w = _as_float(whole)
    with np.errstate(divide="ignore", invalid="ignore"):
        pct = p / w * 100.0
    pct[~np.isfinite(pct) | ~(w > 0)] = np.nan
    return pd.Series(pct, index=part.index, dtype="float64")


def build_province_share(sales: pd.DataFrame) -> pd.DataFrame:
    base = _total_retail_nsa(sales)
    base = base[base["naics_code"] == TOTAL_RETAIL]

    canada = base[base["geo"] == COUNTRY][["ref_date", "value_dollars"]].rename(
        columns={"value_dollars": "canada_value_dollars"}
    )
    prov = base[base["geo_level"] == "province"][
        ["ref_date", "geo", "value_dollars", "status"]
    ].merge(canada, on="ref_date", how="left")
    prov["share_pct"] = _pct(prov["value_dollars"], prov["canada_value_dollars"])

    by_month = prov.groupby("ref_date")
    prov["provinces_available"] = by_month["value_dollars"].transform("count").astype("int64")
    prov["provinces_total"] = len(PROVINCES)
    covered = by_month["value_dollars"].transform(
        lambda s: float(s.astype("float64").sum(skipna=True))
    )
    prov["coverage_pct"] = _pct(
        pd.Series(covered, index=prov.index), prov["canada_value_dollars"]
    )
    return prov.sort_values(["ref_date", "geo"]).reset_index(drop=True)


def build_industry_share(sales: pd.DataFrame) -> pd.DataFrame:
    base = _total_retail_nsa(sales)
    total = base[base["naics_code"] == TOTAL_RETAIL][["ref_date", "geo", "value_dollars"]]
    total = total.rename(columns={"value_dollars": "total_retail_dollars"})
    parent = base[["ref_date", "geo", "naics_code", "value_dollars"]].rename(
        columns={"naics_code": "parent_naics_code", "value_dollars": "parent_value_dollars"}
    )

    ind = base[base["naics_level"] > 0][
        ["ref_date", "geo", "geo_level", "naics_code", "naics_name", "naics_level",
         "parent_naics_code", "value_dollars", "status"]
    ]
    ind = ind.merge(total, on=["ref_date", "geo"], how="left")
    ind = ind.merge(parent, on=["ref_date", "geo", "parent_naics_code"], how="left")
    ind["share_of_total_pct"] = _pct(ind["value_dollars"], ind["total_retail_dollars"])
    ind["share_of_parent_pct"] = _pct(ind["value_dollars"], ind["parent_value_dollars"])
    ind = ind.drop(columns=["parent_value_dollars"])
    return ind.sort_values(["geo", "naics_code", "ref_date"]).reset_index(drop=True)


# ---------------------------------------------------------------------------
# E-commerce
# ---------------------------------------------------------------------------

def build_ecommerce(sales: pd.DataFrame) -> pd.DataFrame:
    base = sales[(sales["geo"] == COUNTRY) & (sales["naics_code"] == TOTAL_RETAIL)]
    keys = ["ref_date", "adjustment"]

    total = base[base["sales_type"] == SALES_TOTAL][keys + ["value_dollars"]].rename(
        columns={"value_dollars": "total_retail_dollars"}
    )
    ecom = base[base["sales_type"] == SALES_ECOM][
        keys + ["value_dollars", "status", "mom_growth_pct", "yoy_growth_pct"]
    ].rename(
        columns={
            "value_dollars": "ecommerce_dollars",
            "mom_growth_pct": "ecommerce_mom_growth_pct",
            "yoy_growth_pct": "ecommerce_yoy_growth_pct",
        }
    )
    out = ecom.merge(total, on=keys, how="left")
    out["ecommerce_share_pct"] = _pct(out["ecommerce_dollars"], out["total_retail_dollars"])
    return out.sort_values(["adjustment", "ref_date"]).reset_index(drop=True)


# ---------------------------------------------------------------------------
# Price and volume (table 20-10-0067-01)
# ---------------------------------------------------------------------------

PV_COLUMNS = {
    "current": "current_dollars",
    "real": "real_dollars",
    "fisher_volume": "fisher_volume_dollars",
    "fisher_price": "fisher_price_index",
}
REQUIRED_PV_COLUMNS = [
    "ref_date", "geo", "naics_code", "naics_name", "sales_price_and_volume",
    "vector", "value", "value_dollars", "source_version_id",
]
# Cannabis values are not seasonally adjusted before 2020 (cube note).
CANNABIS = "459993"
CANNABIS_FIRST_ADJUSTED = pd.Timestamp("2020-01-01")


def pv_measure(name: str) -> str:
    """Map a 'Sales, price and volume' member to a short key."""
    lowered = name.lower()
    if "current prices" in lowered:
        return "current"
    if "constant prices" in lowered:
        return "real"
    if "volume index" in lowered:
        return "fisher_volume"
    if "price index" in lowered:
        return "fisher_price"
    raise GoldError(f"unknown price and volume measure: {name!r}")


def build_price_volume(silver_pv: pd.DataFrame) -> pd.DataFrame:
    missing = [c for c in REQUIRED_PV_COLUMNS if c not in silver_pv.columns]
    if missing:
        raise GoldError(f"Silver price and volume table is missing columns: {missing}")

    df = silver_pv.copy()
    other_geos = sorted(df.loc[df["geo"] != COUNTRY, "geo"].unique().tolist())
    if other_geos:
        raise GoldError(f"price and volume is expected for Canada only, found: {other_geos}")
    if df.duplicated(["ref_date", "vector"]).any():
        raise GoldError("duplicated (ref_date, vector) in Silver price and volume")

    df["measure"] = df["sales_price_and_volume"].map(pv_measure)
    if df.duplicated(["ref_date", "naics_code", "measure"]).any():
        raise GoldError("duplicated (ref_date, naics_code, measure) in price and volume")
    df["naics_level"] = df["naics_code"].map(naics_level).astype("int64")

    # Dollar series use value_dollars (scalar factor applied); the price index keeps value.
    is_index = (df["measure"] == "fisher_price").to_numpy()
    df["amount"] = np.where(is_index, _as_float(df["value"]), _as_float(df["value_dollars"]))

    df = df.sort_values(["vector", "ref_date"]).reset_index(drop=True)
    df["mom"] = _growth(df, 1, "amount")
    df["yoy"] = _growth(df, 12, "amount")

    keys = ["ref_date", "naics_code"]
    wide = df.pivot(index=keys, columns="measure", values="amount")
    wide = wide.reindex(columns=list(PV_COLUMNS)).rename(columns=PV_COLUMNS)
    wide.columns.name = None
    wide = wide.reset_index()

    for measure in ("real", "fisher_volume"):
        growth = df[df["measure"] == measure][keys + ["mom", "yoy"]].rename(
            columns={"mom": f"{measure}_mom_growth_pct", "yoy": f"{measure}_yoy_growth_pct"}
        )
        wide = wide.merge(growth, on=keys, how="left")

    meta = df[["naics_code", "naics_name"]].drop_duplicates("naics_code")
    wide = wide.merge(meta, on="naics_code", how="left")
    wide["naics_level"] = wide["naics_code"].map(naics_level).astype("int64")
    wide["parent_naics_code"] = wide["naics_code"].map(naics_parent)

    wide["implied_price_index"] = _pct(wide["current_dollars"], wide["real_dollars"])

    total_real = wide[wide["naics_code"] == TOTAL_RETAIL][["ref_date", "real_dollars"]].rename(
        columns={"real_dollars": "total_real_dollars"}
    )
    parent_real = wide[["ref_date", "naics_code", "real_dollars"]].rename(
        columns={"naics_code": "parent_naics_code", "real_dollars": "parent_real_dollars"}
    )
    wide = wide.merge(total_real, on="ref_date", how="left")
    wide = wide.merge(parent_real, on=["ref_date", "parent_naics_code"], how="left")
    in_hierarchy = wide["naics_level"] > 0
    wide["real_share_of_total_pct"] = _pct(wide["real_dollars"], wide["total_real_dollars"]).where(in_hierarchy)
    wide["real_share_of_parent_pct"] = _pct(wide["real_dollars"], wide["parent_real_dollars"]).where(in_hierarchy)
    wide["exclude_from_real_analysis"] = (wide["naics_code"] == CANNABIS) & (
        wide["ref_date"] < CANNABIS_FIRST_ADJUSTED
    )
    # Growth and shares are NULL when the month, or the month it is compared with, is
    # excluded from real analysis (only cannabis, whose first adjusted month is 2020-01).
    is_cannabis = wide["naics_code"] == CANNABIS
    mom_reference_ok = ~is_cannabis | (wide["ref_date"] >= CANNABIS_FIRST_ADJUSTED + pd.DateOffset(months=1))
    yoy_reference_ok = ~is_cannabis | (wide["ref_date"] >= CANNABIS_FIRST_ADJUSTED + pd.DateOffset(months=12))
    wide["real_mom_growth_pct"] = wide["real_mom_growth_pct"].where(mom_reference_ok)
    wide["real_yoy_growth_pct"] = wide["real_yoy_growth_pct"].where(yoy_reference_ok)
    for share_column in ("real_share_of_total_pct", "real_share_of_parent_pct"):
        wide[share_column] = wide[share_column].where(~wide["exclude_from_real_analysis"])
    wide["source_version_id"] = df["source_version_id"].iloc[0] if len(df) else None

    columns = [
        "ref_date", "naics_code", "naics_name", "naics_level", "parent_naics_code",
        "current_dollars", "real_dollars", "implied_price_index",
        "real_mom_growth_pct", "real_yoy_growth_pct",
        "real_share_of_total_pct", "real_share_of_parent_pct",
        "fisher_volume_dollars", "fisher_volume_mom_growth_pct", "fisher_volume_yoy_growth_pct",
        "fisher_price_index", "exclude_from_real_analysis", "source_version_id",
    ]
    return wide[columns].sort_values(["naics_code", "ref_date"]).reset_index(drop=True)


# ---------------------------------------------------------------------------
# Checks and report
# ---------------------------------------------------------------------------

def check_shares(tables: dict[str, pd.DataFrame]) -> None:
    """Hard rule: a share is between 0 and 100 (with a small rounding margin)."""
    columns = {
        "province_share": ["share_pct", "coverage_pct"],
        "industry_share": ["share_of_total_pct", "share_of_parent_pct"],
        "ecommerce": ["ecommerce_share_pct"],
        "price_volume": ["real_share_of_total_pct", "real_share_of_parent_pct"],
    }
    for name, cols in columns.items():
        if name not in tables:
            continue
        for col in cols:
            values = tables[name][col].dropna()
            if ((values < 0) | (values > MAX_SHARE_PCT)).any():
                raise GoldError(f"{name}.{col} has values outside 0-{MAX_SHARE_PCT}")


def _round(value: float | None, digits: int = 4) -> float | None:
    return None if value is None or pd.isna(value) else round(float(value), digits)


def build_report(tables: dict[str, pd.DataFrame]) -> dict:
    sales = tables["sales_monthly"]
    prov = tables["province_share"]
    ind = tables["industry_share"]
    ecom = tables["ecommerce"]

    # Canada, unadjusted: do the level-1 industries add up to total retail?
    can = ind[(ind["geo"] == COUNTRY) & (ind["naics_level"] == 1)]
    level1 = can.groupby("ref_date")["share_of_total_pct"].agg(["sum", "count"])
    full = level1[level1["count"] == 9]

    ecom_sa = ecom[ecom["adjustment"] == ADJ_SA]["ecommerce_share_pct"]

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "tables": {name: {"rows": int(len(df))} for name, df in tables.items()},
        "sales_monthly": {
            "rows_by_geo_level": {k: int(v) for k, v in sales["geo_level"].value_counts().items()},
            "rows_unavailable": int((~sales["is_available"]).sum()),
            "mom_growth_values": int(sales["mom_growth_pct"].notna().sum()),
            "yoy_growth_values": int(sales["yoy_growth_pct"].notna().sum()),
            "source_version_ids": sorted(sales["source_version_id"].unique().tolist()),
        },
        "province_share": {
            "min_provinces_available": None if prov.empty else int(prov["provinces_available"].min()),
            "months_with_all_provinces": int((prov.groupby("ref_date")["provinces_available"].first() == len(PROVINCES)).sum()),
            "min_coverage_pct": _round(prov["coverage_pct"].min()),
            "max_coverage_pct": _round(prov["coverage_pct"].max()),
        },
        "industry_share": {
            "canada_level1_months_checked": int(len(full)),
            "canada_level1_sum_min_pct": _round(full["sum"].min()),
            "canada_level1_sum_max_pct": _round(full["sum"].max()),
        },
        "ecommerce": {
            "first_period": None if ecom.empty else str(ecom["ref_date"].min().date()),
            "last_period": None if ecom.empty else str(ecom["ref_date"].max().date()),
            "share_sa_min_pct": _round(ecom_sa.min()),
            "share_sa_max_pct": _round(ecom_sa.max()),
        },
    }
    if "price_volume" in tables:
        report["price_volume"] = _price_volume_report(tables["price_volume"])
    return report


def _price_volume_report(pv: pd.DataFrame) -> dict:
    level1 = pv[pv["naics_level"] == 1].groupby("ref_date")["real_share_of_total_pct"].agg(["sum", "count"])
    full = level1[level1["count"] == 9]
    total = pv[pv["naics_code"] == TOTAL_RETAIL]
    both = total.dropna(subset=["implied_price_index", "fisher_price_index"])
    gap = (both["implied_price_index"] - both["fisher_price_index"]).abs()
    return {
        "months": int(pv["ref_date"].nunique()),
        "industries": int(pv["naics_code"].nunique()),
        "real_level1_months_checked": int(len(full)),
        "real_level1_sum_min_pct": _round(full["sum"].min()),
        "real_level1_sum_max_pct": _round(full["sum"].max()),
        "implied_vs_fisher_price_max_abs_gap": _round(gap.max()),
        "rows_excluded_from_real_analysis": int(pv["exclude_from_real_analysis"].sum()),
    }


# ---------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------

def _write_parquet(df: pd.DataFrame, path: Path) -> None:
    tmp = path.with_name(path.name + ".tmp")
    df.to_parquet(tmp, index=False)
    tmp.replace(path)


def build_gold(
    silver: pd.DataFrame, silver_pv: pd.DataFrame | None = None
) -> dict[str, pd.DataFrame]:
    sales = build_sales_monthly(silver)
    tables = {
        "sales_monthly": sales,
        "province_share": build_province_share(sales),
        "industry_share": build_industry_share(sales),
        "ecommerce": build_ecommerce(sales),
    }
    if silver_pv is not None:
        tables["price_volume"] = build_price_volume(silver_pv)
    check_shares(tables)
    return tables


def run(silver_dir: Path = SILVER_DIR, gold_dir: Path = GOLD_DIR) -> dict:
    path = silver_dir / "retail_sales.parquet"
    logger.info("retail_sales: reading %s", path)
    silver = pd.read_parquet(path)

    pv_path = silver_dir / "retail_price_volume.parquet"
    silver_pv = None
    if pv_path.exists():
        logger.info("retail_price_volume: reading %s", pv_path)
        silver_pv = pd.read_parquet(pv_path)
    else:
        logger.warning("retail_price_volume: %s not found, price_volume skipped", pv_path)

    tables = build_gold(silver, silver_pv)
    report = build_report(tables)

    gold_dir.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        _write_parquet(df, gold_dir / f"{name}.parquet")
        logger.info("%s: %d rows written", name, len(df))
    (gold_dir / "quality_report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True), encoding="utf-8"
    )
    return report


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    run()


if __name__ == "__main__":
    main()
