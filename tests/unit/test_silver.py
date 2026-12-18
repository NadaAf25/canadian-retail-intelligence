"""Tests of the Bronze to Silver transformation, on small hand-made tables."""
import json

import pandas as pd
import pytest

from src.transformations import silver
from src.transformations.silver import SilverError, TABLES, read_bronze_csv, transform

T1, T2 = TABLES
NAICS = silver.NAICS_COLUMN
H1 = ["REF_DATE", "GEO", "DGUID", NAICS, "Sales", "Adjustments", "UOM", "UOM_ID",
      "SCALAR_FACTOR", "SCALAR_ID", "VECTOR", "COORDINATE", "VALUE", "STATUS",
      "SYMBOL", "TERMINATED", "DECIMALS"]
H2 = ["REF_DATE", "GEO", "DGUID", NAICS, "Sales, price and volume", "UOM", "UOM_ID",
      "SCALAR_FACTOR", "SCALAR_ID", "VECTOR", "COORDINATE", "VALUE", "STATUS",
      "SYMBOL", "TERMINATED", "DECIMALS"]


def row1(date="2017-01", vector="v1", value="41377009", status="", naics="Retail trade [44-45]"):
    return [date, "Canada", "2021A000011124", naics, "Total retail sales", "Unadjusted",
            "Dollars", "81", "thousands", "3", vector, "1.1.1.1", value, status, "", "", "0"]


def row2(date="2017-01", vector="v1", value="50417", uom="Dollars", scalar="millions", sid="6"):
    return [date, "Canada", "2021A000011124", "Retail trade [44-45]", "Retail sales in current prices",
            uom, "81", scalar, sid, vector, "1.1.1", value, "", "", "", "0"]


def csv_file(tmp_path, header, rows, name="t.csv"):
    path = tmp_path / name
    lines = [",".join(f'"{c}"' for c in header)]
    lines += [",".join(f'"{c}"' for c in r) for r in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def load(tmp_path, table, header, rows):
    return transform(read_bronze_csv(csv_file(tmp_path, header, rows), table), "2026-11-20_abcd1234")


def test_keeps_every_row_and_types_columns(tmp_path):
    df, report = load(tmp_path, T1, H1, [
        row1(vector="v1"),
        row1(vector="v2", value="", status="x"),
        row1(date="2017-02", vector="v1", value="50", status="A"),
    ])
    assert len(df) == 3 and report["rows"] == 3
    assert str(df["ref_date"].dtype).startswith("datetime64")
    assert df["ref_date"].iloc[0] == pd.Timestamp("2017-01-01")
    assert df["value"].dtype == "float64"
    assert str(df["value_dollars"].dtype) == "Int64"
    assert (df["source_version_id"] == "2026-11-20_abcd1234").all()


def test_missing_value_keeps_its_status(tmp_path):
    df, report = load(tmp_path, T1, H1, [row1(vector="v2", value="", status="x")])
    assert pd.isna(df["value"].iloc[0]) and pd.isna(df["value_dollars"].iloc[0])
    assert df["status"].iloc[0] == "x"
    assert report["empty_values"] == 1 and report["empty_values_without_missing_status"] == 0


def test_naics_code_and_name(tmp_path):
    df, _ = load(tmp_path, T1, H1, [
        row1(vector="v1", naics="Supermarkets and other grocery retailers (except convenience retailers)  [44511]"),
    ])
    assert df["naics_code"].iloc[0] == "44511"
    assert df["naics_name"].iloc[0] == "Supermarkets and other grocery retailers (except convenience retailers)"


def test_scalar_factor_applies_to_dollars_only(tmp_path):
    df, _ = load(tmp_path, T2, H2, [
        row2(vector="v1", value="50417"),
        row2(vector="v2", value="100.6", uom="Index"),
    ])
    assert df["value_dollars"].iloc[0] == 50_417_000_000
    assert pd.isna(df["value_dollars"].iloc[1])
    assert df["value"].iloc[1] == 100.6


def test_thousands_become_dollars(tmp_path):
    df, _ = load(tmp_path, T1, H1, [row1(value="41377009")])
    assert df["value_dollars"].iloc[0] == 41_377_009_000


def test_each_table_keeps_only_its_own_dimension_columns(tmp_path):
    df1, _ = load(tmp_path, T1, H1, [row1()])
    df2, _ = load(tmp_path, T2, H2, [row2()])
    assert "sales_type" in df1 and "sales_price_and_volume" not in df1
    assert "sales_price_and_volume" in df2 and "sales_type" not in df2


def test_duplicate_series_month_is_refused(tmp_path):
    with pytest.raises(SilverError, match="duplicated"):
        load(tmp_path, T1, H1, [row1(), row1()])


def test_value_with_missing_status_is_refused(tmp_path):
    with pytest.raises(SilverError, match="status of x, F"):
        load(tmp_path, T1, H1, [row1(value="10", status="F")])


def test_negative_value_is_refused(tmp_path):
    with pytest.raises(SilverError, match="negative"):
        load(tmp_path, T1, H1, [row1(value="-5")])


def test_unexpected_unit_is_refused(tmp_path):
    with pytest.raises(SilverError, match="unexpected units"):
        load(tmp_path, T2, H2, [row2(uom="Percent")])


def test_scalar_mismatch_is_refused(tmp_path):
    with pytest.raises(SilverError, match="scalar"):
        load(tmp_path, T2, H2, [row2(scalar="millions", sid="3")])


def test_missing_naics_code_is_refused(tmp_path):
    with pytest.raises(SilverError, match="NAICS"):
        load(tmp_path, T1, H1, [row1(naics="Retail trade")])


def test_unexpected_header_is_refused(tmp_path):
    path = csv_file(tmp_path, H1[:-1] + ["OTHER"], [row1()])
    with pytest.raises(SilverError, match="columns"):
        read_bronze_csv(path, T1)


def test_end_to_end_writes_parquet_and_report(tmp_path):
    pytest.importorskip("pyarrow")
    bronze, out = tmp_path / "bronze", tmp_path / "silver"
    sources = {}
    for table, header, rows in ((T1, H1, [row1()]), (T2, H2, [row2()])):
        version = f"{table.product_id}/2026-11-20_abcd1234"
        (bronze / version).mkdir(parents=True)
        csv_file(bronze / version, header, rows, name=f"{table.product_id}.csv")
        sources[table.product_id] = {"path": version, "version_id": "2026-11-20_abcd1234", "rows": 1}
    (bronze / "manifest.json").write_text(json.dumps({"sources": sources}), encoding="utf-8")

    assert silver.run_silver(bronze, out) == 0
    assert len(pd.read_parquet(out / "retail_sales.parquet")) == 1
    report = json.loads((out / "quality_report.json").read_text(encoding="utf-8"))
    assert report["tables"]["retail_price_volume"]["rows"] == 1


def test_failed_table_does_not_stop_the_other(tmp_path):
    pytest.importorskip("pyarrow")
    bronze, out = tmp_path / "bronze", tmp_path / "silver"
    version = "20100067/2026-11-20_abcd1234"
    (bronze / version).mkdir(parents=True)
    csv_file(bronze / version, H2, [row2()], name="20100067.csv")
    (bronze / "manifest.json").write_text(json.dumps({"sources": {
        "20100067": {"path": version, "version_id": "2026-11-20_abcd1234", "rows": 1}}}), encoding="utf-8")
    assert silver.run_silver(bronze, out) == 1
    assert (out / "retail_price_volume.parquet").exists()
    assert not (out / "retail_sales.parquet").exists()
