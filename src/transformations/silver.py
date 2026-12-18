"""Bronze to Silver: typed, clean tables built from the latest accepted downloads.

For each source table, the latest accepted version is read through
data/bronze/manifest.json and rewritten as one Parquet file under data/silver/.
Silver is always rebuilt from Bronze, so it is not versioned.

Rules (see docs/data_dictionary/data_dictionary.md):
- one output row per input row, nothing dropped (rows without a value keep their status);
- hard rules stop the table: duplicated (ref_date, vector), a value next to a
  status x / F / "..", negative values, an unexpected unit or scalar factor;
- softer findings go to data/silver/quality_report.json;
- the scalar factor is applied to series in dollars only (never to an index).
"""
from __future__ import annotations

import json
import logging
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from src.ingestion.manifest import load_manifest

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BRONZE_DIR = PROJECT_ROOT / "data" / "bronze"
SILVER_DIR = PROJECT_ROOT / "data" / "silver"

NAICS_COLUMN = "North American Industry Classification System (NAICS)"
MISSING_STATUSES = {"x", "F", ".."}
ALLOWED_UNITS = {"Dollars", "Index"}
SCALAR_IDS = {"units": 0, "thousands": 3, "millions": 6}


class SilverError(Exception):
    """A hard rule failed: the table is not written."""


@dataclass(frozen=True)
class SilverTable:
    name: str
    product_id: str
    renames: dict[str, str]


COMMON_RENAMES = {
    "REF_DATE": "ref_date",
    "GEO": "geo",
    "DGUID": "dguid",
    NAICS_COLUMN: "naics",
    "UOM": "uom",
    "UOM_ID": "uom_id",
    "SCALAR_FACTOR": "scalar_factor",
    "SCALAR_ID": "scalar_id",
    "VECTOR": "vector",
    "COORDINATE": "coordinate",
    "VALUE": "value",
    "STATUS": "status",
    "SYMBOL": "symbol",
    "TERMINATED": "terminated",
    "DECIMALS": "decimals",
}

TABLES = [
    SilverTable(
        name="retail_sales",
        product_id="20100056",
        renames={**COMMON_RENAMES, "Sales": "sales_type", "Adjustments": "adjustment"},
    ),
    SilverTable(
        name="retail_price_volume",
        product_id="20100067",
        renames={**COMMON_RENAMES, "Sales, price and volume": "sales_price_and_volume"},
    ),
]

OUTPUT_ORDER = [
    "ref_date", "geo", "dguid", "naics_code", "naics_name",
    "sales_type", "adjustment", "sales_price_and_volume",
    "uom", "uom_id", "scalar_factor", "scalar_id", "vector", "coordinate",
    "value", "value_dollars", "status", "symbol", "terminated", "decimals",
    "source_version_id",
]


def read_bronze_csv(path: Path, table: SilverTable) -> pd.DataFrame:
    """Read every column as text, so nothing is guessed or silently converted."""
    raw = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    missing = sorted(set(table.renames) - set(raw.columns))
    if missing:
        raise SilverError(f"{path.name}: missing columns {missing}")
    unexpected = sorted(set(raw.columns) - set(table.renames))
    if unexpected:
        raise SilverError(f"{path.name}: unexpected columns {unexpected}")
    return raw.rename(columns=table.renames)


def transform(raw: pd.DataFrame, source_version_id: str) -> tuple[pd.DataFrame, dict]:
    """Type and clean one Bronze table. Returns the Silver table and its quality report."""
    df = raw.copy()
    rows_in = len(df)

    for col in df.columns:
        df[col] = df[col].mask(df[col] == "", pd.NA)

    # NAICS: code in the last brackets, name without them.
    extracted = df["naics"].str.extract(r"^(.*?)\s*\[([^\[\]]+)\]\s*$")
    if extracted[1].isna().any():
        bad = df.loc[extracted[1].isna(), "naics"].unique()[:3].tolist()
        raise SilverError(f"NAICS value without a code in brackets, for example {bad}")
    df["naics_name"] = extracted[0]
    df["naics_code"] = extracted[1]
    df = df.drop(columns="naics")

    df["ref_date"] = pd.to_datetime(df["ref_date"] + "-01", format="%Y-%m-%d")
    df["value"] = pd.to_numeric(df["value"], errors="raise")
    for col in ("uom_id", "scalar_id", "decimals"):
        df[col] = pd.to_numeric(df[col], errors="raise").astype("Int64")

    violations = _hard_violations(df)
    if violations:
        raise SilverError("; ".join(violations))

    # Scalar factor: dollars only. An index keeps its published value.
    is_dollars = df["uom"] == "Dollars"
    multiplier = 10.0 ** df["scalar_id"].astype("float64")
    dollars = (df["value"] * multiplier).round()
    df["value_dollars"] = dollars.where(is_dollars).astype("Int64")

    df["source_version_id"] = source_version_id
    for col in OUTPUT_ORDER:
        if col not in df.columns:
            df[col] = pd.NA
    df = df[OUTPUT_ORDER].copy()
    df = df.drop(columns=[c for c in ("sales_type", "adjustment", "sales_price_and_volume")
                          if df[c].isna().all()])

    if len(df) != rows_in:
        raise SilverError(f"row count changed: {rows_in} in, {len(df)} out")
    return df, _quality_report(df)


def _hard_violations(df: pd.DataFrame) -> list[str]:
    found = []
    duplicated = int(df.duplicated(["ref_date", "vector"]).sum())
    if duplicated:
        found.append(f"{duplicated} duplicated (ref_date, vector) rows")
    bad_status = int((df["value"].notna() & df["status"].isin(MISSING_STATUSES)).sum())
    if bad_status:
        found.append(f"{bad_status} rows have a value and a status of x, F or '..'")
    negative = int((df["value"] < 0).sum())
    if negative:
        found.append(f"{negative} negative values")
    units = set(df["uom"].dropna().unique()) - ALLOWED_UNITS
    if units:
        found.append(f"unexpected units {sorted(units)}")
    expected_id = df["scalar_factor"].map(SCALAR_IDS)
    mismatch = int((expected_id != df["scalar_id"]).sum())
    if mismatch:
        found.append(f"{mismatch} rows where scalar factor and scalar id disagree")
    return found


def _quality_report(df: pd.DataFrame) -> dict:
    empty = df["value"].isna()
    return {
        "rows": int(len(df)),
        "series": int(df["vector"].nunique()),
        "first_period": df["ref_date"].min().strftime("%Y-%m"),
        "last_period": df["ref_date"].max().strftime("%Y-%m"),
        "empty_values": int(empty.sum()),
        "empty_values_without_missing_status": int((empty & ~df["status"].isin(MISSING_STATUSES)).sum()),
        "zero_values": int((df["value"] == 0).sum()),
        "rows_by_status": {("(empty)" if k is pd.NA else str(k)): int(v)
                           for k, v in df["status"].value_counts(dropna=False).items()},
        "rows_by_unit": {str(k): int(v) for k, v in df["uom"].value_counts().items()},
        "source_version_id": str(df["source_version_id"].iloc[0]),
    }


def _write_parquet(df: pd.DataFrame, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".tmp")
    df.to_parquet(tmp, index=False, engine="pyarrow")
    tmp.replace(dest)


def build_table(table: SilverTable, bronze_dir: Path, silver_dir: Path) -> dict:
    """Build one Silver table from the latest accepted Bronze version."""
    manifest = load_manifest(bronze_dir / "manifest.json")
    entry = manifest["sources"].get(table.product_id)
    if entry is None:
        raise SilverError(f"{table.product_id} is not in the manifest: run the ingestion first")
    csv_path = bronze_dir / entry["path"] / f"{table.product_id}.csv"
    if not csv_path.exists():
        raise SilverError(f"Bronze file not found: {csv_path}")

    logger.info("%s: reading %s", table.name, csv_path)
    silver, report = transform(read_bronze_csv(csv_path, table), entry["version_id"])
    if report["rows"] != entry["rows"]:
        raise SilverError(f"{report['rows']} rows read, the manifest says {entry['rows']}")
    _write_parquet(silver, silver_dir / f"{table.name}.parquet")
    logger.info("%s: %d rows written", table.name, report["rows"])
    return report


def run_silver(bronze_dir: Path = BRONZE_DIR, silver_dir: Path = SILVER_DIR) -> int:
    """Build every Silver table. Returns 1 if a table failed, else 0."""
    reports: dict[str, dict] = {}
    failures = 0
    for table in TABLES:
        try:
            reports[table.name] = build_table(table, bronze_dir, silver_dir)
        except Exception as exc:  # one failing table must not stop the others
            failures += 1
            logger.error("%s failed: %s", table.name, exc)
            reports[table.name] = {"error": str(exc)}
    silver_dir.mkdir(parents=True, exist_ok=True)
    (silver_dir / "quality_report.json").write_text(
        json.dumps({"generated_at": datetime.now(timezone.utc).isoformat(), "tables": reports},
                   indent=2, sort_keys=True),
        encoding="utf-8",
    )
    return 1 if failures else 0


def main() -> None:
    log_dir = PROJECT_ROOT / "logs"
    log_dir.mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[logging.StreamHandler(), logging.FileHandler(log_dir / "silver.log", encoding="utf-8")],
    )
    sys.exit(run_silver())


if __name__ == "__main__":
    main()
