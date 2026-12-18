"""Tests for the Gold layer, on small synthetic Silver tables."""
import json

import pandas as pd
import pytest

from src.transformations import gold
from src.transformations.gold import GoldError

MONTHS = pd.date_range("2024-01-01", periods=14, freq="MS")


def make_series(geo, naics, sales_type, adjustment, vector, values, start="2024-01-01", status=None):
    dates = pd.date_range(start, periods=len(values), freq="MS")
    return pd.DataFrame(
        {
            "ref_date": dates,
            "geo": geo,
            "naics_code": naics,
            "naics_name": f"name {naics}",
            "sales_type": sales_type,
            "adjustment": adjustment,
            "vector": vector,
            "value_dollars": pd.array(values, dtype="Int64"),
            "status": status if status is not None else [None] * len(values),
            "source_version_id": "v1",
        }
    )


def total(geo, vector, values, **kw):
    return make_series(geo, "44-45", gold.SALES_TOTAL, gold.ADJ_NSA, vector, values, **kw)


def silver_of(*frames):
    return pd.concat(frames, ignore_index=True)


# --- dimensions -------------------------------------------------------------

def test_geo_levels_and_province():
    assert gold.geo_level("Canada") == "country"
    assert gold.geo_level("Ontario") == "province"
    assert gold.geo_level("Toronto, Ontario") == "cma"
    assert gold.geo_province("Toronto, Ontario") == "Ontario"
    assert gold.geo_province("Yukon") == "Yukon"
    assert gold.geo_province("Canada") is None


def test_all_provinces_and_territories_counted():
    assert len(gold.PROVINCES) == 13
    assert len(gold.CMAS) == 9


def test_unknown_geo_is_rejected():
    with pytest.raises(GoldError):
        gold.geo_level("Atlantis")


def test_naics_hierarchy():
    assert len(gold.NAICS_HIERARCHY) == 30
    assert gold.naics_level("44-45") == 0
    assert gold.naics_level("441") == 1
    assert gold.naics_level("44111") == 3
    assert gold.naics_parent("44111") == "4411"
    assert gold.naics_parent("459A") == "459"
    assert gold.naics_parent("459993") == "459B"
    for code, (level, parent) in gold.NAICS_HIERARCHY.items():
        if parent is not None:
            assert gold.NAICS_HIERARCHY[parent][0] == level - 1, code


def test_unknown_naics_is_rejected():
    with pytest.raises(GoldError):
        gold.naics_level("999")


# --- sales_monthly ----------------------------------------------------------

def test_sales_monthly_keeps_every_row_and_adds_dimensions():
    silver = silver_of(total("Canada", "v1", [100, 110, 120]), total("Toronto, Ontario", "v2", [10, 11, 12]))
    out = gold.build_sales_monthly(silver)
    assert len(out) == len(silver)
    toronto = out[out["geo"] == "Toronto, Ontario"].iloc[0]
    assert toronto["geo_level"] == "cma"
    assert toronto["province"] == "Ontario"
    assert toronto["naics_level"] == 0
    assert bool(toronto["is_available"])


def test_duplicates_are_rejected():
    s = total("Canada", "v1", [100, 110])
    with pytest.raises(GoldError):
        gold.build_sales_monthly(pd.concat([s, s], ignore_index=True))


def test_missing_silver_column_is_rejected():
    with pytest.raises(GoldError):
        gold.build_sales_monthly(total("Canada", "v1", [1, 2]).drop(columns=["status"]))


def test_yoy_growth_on_unadjusted_only():
    values = [100 + i for i in range(14)]
    nsa = total("Canada", "v1", values)
    sa = make_series("Canada", "44-45", gold.SALES_TOTAL, gold.ADJ_SA, "v2", values)
    out = gold.build_sales_monthly(silver_of(nsa, sa))
    nsa_rows = out[out["adjustment"] == gold.ADJ_NSA].sort_values("ref_date")
    sa_rows = out[out["adjustment"] == gold.ADJ_SA]
    assert nsa_rows["yoy_growth_pct"].notna().sum() == 2          # months 13 and 14
    assert nsa_rows["yoy_growth_pct"].iloc[12] == pytest.approx((112 / 100 - 1) * 100)
    assert nsa_rows["mom_growth_pct"].isna().all()
    assert sa_rows["yoy_growth_pct"].isna().all()


def test_mom_growth_on_seasonally_adjusted_only():
    sa = make_series("Canada", "44-45", gold.SALES_TOTAL, gold.ADJ_SA, "v2", [100, 110, 99])
    out = gold.build_sales_monthly(sa).sort_values("ref_date")
    assert pd.isna(out["mom_growth_pct"].iloc[0])
    assert out["mom_growth_pct"].iloc[1] == pytest.approx(10.0)
    assert out["mom_growth_pct"].iloc[2] == pytest.approx(-10.0)


def test_growth_is_empty_not_zero_when_a_value_is_missing():
    sa = make_series("Canada", "44-45", gold.SALES_TOTAL, gold.ADJ_SA, "v2",
                     [100, None, 120, 130], status=[None, "x", None, None])
    out = gold.build_sales_monthly(sa).sort_values("ref_date").reset_index(drop=True)
    assert out["mom_growth_pct"].isna().iloc[:3].all()   # month 2 empty, month 3 has no previous
    assert out["mom_growth_pct"].iloc[3] == pytest.approx(130 / 120 * 100 - 100)
    assert not out["is_available"].iloc[1]


def test_growth_compares_calendar_months_across_a_gap():
    s = total("Canada", "v1", [100, 110, 120, 130])
    s = s.drop(index=2)  # remove 2024-03
    sa = s.assign(adjustment=gold.ADJ_SA, vector="v2")
    out = gold.build_sales_monthly(sa).sort_values("ref_date").reset_index(drop=True)
    # 2024-04 follows a missing month: no growth over the gap
    assert pd.isna(out.loc[out["ref_date"] == "2024-04-01", "mom_growth_pct"].iloc[0])


def test_series_growth_does_not_mix_series():
    a = make_series("Canada", "44-45", gold.SALES_TOTAL, gold.ADJ_SA, "v1", [100, 200])
    b = make_series("Canada", "441", gold.SALES_TOTAL, gold.ADJ_SA, "v2", [1000, 500])
    out = gold.build_sales_monthly(silver_of(a, b))
    g = out.set_index(["naics_code", "ref_date"])["mom_growth_pct"]
    assert g[("44-45", pd.Timestamp("2024-02-01"))] == pytest.approx(100.0)
    assert g[("441", pd.Timestamp("2024-02-01"))] == pytest.approx(-50.0)


# --- province share ---------------------------------------------------------

def provinces_silver(canada, values_by_province):
    frames = [total("Canada", "vc", canada)]
    for i, (prov, vals) in enumerate(values_by_province.items()):
        frames.append(total(prov, f"vp{i}", vals))
    return silver_of(*frames)


def test_province_share_and_full_coverage():
    silver = provinces_silver([100], {"Ontario": [40], "Quebec": [25], "Alberta": [35]})
    prov = gold.build_province_share(gold.build_sales_monthly(silver))
    shares = prov.set_index("geo")["share_pct"]
    assert shares["Ontario"] == pytest.approx(40.0)
    assert prov["coverage_pct"].iloc[0] == pytest.approx(100.0)
    assert prov["provinces_available"].iloc[0] == 3
    assert (prov["provinces_total"] == 13).all()


def test_suppressed_province_lowers_coverage_and_has_no_share():
    silver = silver_of(
        total("Canada", "vc", [100]),
        total("Ontario", "v1", [60]),
        total("Nunavut", "v2", [None], status=["x"]),
    )
    prov = gold.build_province_share(gold.build_sales_monthly(silver)).set_index("geo")
    assert pd.isna(prov.loc["Nunavut", "share_pct"])
    assert prov.loc["Ontario", "coverage_pct"] == pytest.approx(60.0)
    assert prov.loc["Ontario", "provinces_available"] == 1


def test_province_share_ignores_cmas_and_other_measures():
    silver = silver_of(
        total("Canada", "vc", [100]),
        total("Ontario", "v1", [50]),
        total("Toronto, Ontario", "v2", [30]),
        make_series("Ontario", "44-45", gold.SALES_TOTAL, gold.ADJ_SA, "v3", [55]),
        make_series("Ontario", "44-45", gold.SALES_ECOM, gold.ADJ_NSA, "v4", [5]),
    )
    prov = gold.build_province_share(gold.build_sales_monthly(silver))
    assert list(prov["geo"]) == ["Ontario"]
    assert prov["value_dollars"].iloc[0] == 50


# --- industry share ---------------------------------------------------------

def test_industry_share_of_total_and_of_parent():
    def nsa(naics, vector, v):
        return make_series("Canada", naics, gold.SALES_TOTAL, gold.ADJ_NSA, vector, [v])
    silver = silver_of(nsa("44-45", "a", 1000), nsa("441", "b", 400), nsa("4411", "c", 100))
    ind = gold.build_industry_share(gold.build_sales_monthly(silver)).set_index("naics_code")
    assert "44-45" not in ind.index
    assert ind.loc["441", "share_of_total_pct"] == pytest.approx(40.0)
    assert ind.loc["441", "share_of_parent_pct"] == pytest.approx(40.0)
    assert ind.loc["4411", "share_of_total_pct"] == pytest.approx(10.0)
    assert ind.loc["4411", "share_of_parent_pct"] == pytest.approx(25.0)


def test_industry_share_empty_when_value_suppressed():
    silver = silver_of(
        make_series("Yukon", "44-45", gold.SALES_TOTAL, gold.ADJ_NSA, "a", [1000]),
        make_series("Yukon", "441", gold.SALES_TOTAL, gold.ADJ_NSA, "b", [None], status=["x"]),
    )
    ind = gold.build_industry_share(gold.build_sales_monthly(silver))
    assert ind["share_of_total_pct"].isna().all()


# --- e-commerce -------------------------------------------------------------

def test_ecommerce_share_and_growth():
    silver = silver_of(
        make_series("Canada", "44-45", gold.SALES_TOTAL, gold.ADJ_SA, "t", [1000, 1000]),
        make_series("Canada", "44-45", gold.SALES_ECOM, gold.ADJ_SA, "e", [50, 100]),
        make_series("Canada", "44-45", gold.SALES_TOTAL, gold.ADJ_NSA, "tn", [900, 900]),
        make_series("Canada", "44-45", gold.SALES_ECOM, gold.ADJ_NSA, "en", [45, 90]),
    )
    ecom = gold.build_ecommerce(gold.build_sales_monthly(silver))
    sa = ecom[ecom["adjustment"] == gold.ADJ_SA].reset_index(drop=True)
    assert sa["ecommerce_share_pct"].iloc[0] == pytest.approx(5.0)
    assert sa["ecommerce_share_pct"].iloc[1] == pytest.approx(10.0)
    assert sa["ecommerce_mom_growth_pct"].iloc[1] == pytest.approx(100.0)
    nsa = ecom[ecom["adjustment"] == gold.ADJ_NSA]
    assert nsa["ecommerce_mom_growth_pct"].isna().all()
    assert len(ecom) == 4


# --- hard rule on shares ----------------------------------------------------

def test_share_above_100_is_rejected():
    silver = silver_of(
        total("Canada", "vc", [100]),
        total("Ontario", "v1", [150]),
    )
    with pytest.raises(GoldError):
        gold.build_gold(silver)


# --- end to end -------------------------------------------------------------

def test_run_writes_tables_and_report(tmp_path):
    silver_dir = tmp_path / "silver"
    silver_dir.mkdir()
    frames = [
        total("Canada", "vc", [100, 101, 102]),
        total("Ontario", "v1", [40, 41, 42]),
        total("Quebec", "v2", [30, 30, 30]),
        make_series("Canada", "441", gold.SALES_TOTAL, gold.ADJ_NSA, "v3", [20, 21, 22]),
        make_series("Canada", "44-45", gold.SALES_TOTAL, gold.ADJ_SA, "t", [100, 100, 100]),
        make_series("Canada", "44-45", gold.SALES_ECOM, gold.ADJ_SA, "e", [5, 6, 7]),
        make_series("Canada", "44-45", gold.SALES_ECOM, gold.ADJ_NSA, "en", [5, 6, 7]),
    ]
    silver = silver_of(*frames)
    silver.to_parquet(silver_dir / "retail_sales.parquet", index=False)

    gold_dir = tmp_path / "gold"
    report = gold.run(silver_dir, gold_dir)

    for name in ["sales_monthly", "province_share", "industry_share", "ecommerce"]:
        assert (gold_dir / f"{name}.parquet").exists()
    assert not list(gold_dir.glob("*.tmp"))
    saved = json.loads((gold_dir / "quality_report.json").read_text(encoding="utf-8"))
    assert saved["tables"]["sales_monthly"]["rows"] == len(silver)
    assert report["ecommerce"]["last_period"] == "2024-03-01"
    back = pd.read_parquet(gold_dir / "sales_monthly.parquet")
    assert len(back) == len(silver)


# --- price and volume -------------------------------------------------------

M_CURRENT = "Retail sales in current prices"
M_REAL = "Retail sales at 2017 constant prices (Unchained Laspeyres Index)"
M_FVOL = "Retail sales Chained Fisher volume index (scaled to equal 100 in 2017)"
M_FPRICE = "Fisher Chained Price Index (scaled to equal 100 in 2017)"


def pv_series(naics, measure, vector, values, geo="Canada", start="2024-01-01"):
    dates = pd.date_range(start, periods=len(values), freq="MS")
    is_index = measure == M_FPRICE
    dollars = [None if v is None or is_index else int(v * 1_000_000) for v in values]
    return pd.DataFrame(
        {
            "ref_date": dates,
            "geo": geo,
            "naics_code": naics,
            "naics_name": f"name {naics}",
            "sales_price_and_volume": measure,
            "vector": vector,
            "value": [None if v is None else float(v) for v in values],
            "value_dollars": pd.array(dollars, dtype="Int64"),
            "source_version_id": "pv1",
        }
    )


def pv_silver():
    return silver_of(
        pv_series("44-45", M_CURRENT, "a1", [1100, 1210, 1331]),
        pv_series("44-45", M_REAL, "a2", [1000, 1000, 1000]),
        pv_series("44-45", M_FVOL, "a3", [1000, 1010, 1020]),
        pv_series("44-45", M_FPRICE, "a4", [110.0, 121.0, 133.1]),
        pv_series("441", M_CURRENT, "b1", [550, 600, 650]),
        pv_series("441", M_REAL, "b2", [400, 400, 480]),
        pv_series("444", M_CURRENT, "c1", [550, 600, 650]),
        pv_series("444", M_REAL, "c2", [600, 600, 520]),
    )


def test_pv_measure_mapping():
    assert gold.pv_measure(M_CURRENT) == "current"
    assert gold.pv_measure(M_REAL) == "real"
    assert gold.pv_measure(M_FVOL) == "fisher_volume"
    assert gold.pv_measure(M_FPRICE) == "fisher_price"
    with pytest.raises(GoldError):
        gold.pv_measure("something else")


def test_price_volume_shape_and_columns():
    out = gold.build_price_volume(pv_silver())
    assert len(out) == 9                       # 3 industries x 3 months
    total = out[out["naics_code"] == "44-45"].sort_values("ref_date")
    assert total["current_dollars"].iloc[0] == 1100 * 1_000_000
    assert total["fisher_price_index"].iloc[0] == pytest.approx(110.0)
    ind = out[out["naics_code"] == "441"]
    assert ind["fisher_volume_dollars"].isna().all()
    assert ind["fisher_price_index"].isna().all()


def test_price_volume_implied_price_and_real_shares():
    out = gold.build_price_volume(pv_silver())
    first = out[out["ref_date"] == "2024-01-01"].set_index("naics_code")
    assert first.loc["44-45", "implied_price_index"] == pytest.approx(110.0)
    assert first.loc["441", "real_share_of_total_pct"] == pytest.approx(40.0)
    assert first.loc["444", "real_share_of_total_pct"] == pytest.approx(60.0)
    assert pd.isna(first.loc["44-45", "real_share_of_total_pct"])


def test_price_volume_growth():
    out = gold.build_price_volume(pv_silver())
    ind = out[out["naics_code"] == "441"].sort_values("ref_date").reset_index(drop=True)
    assert pd.isna(ind["real_mom_growth_pct"].iloc[0])
    assert ind["real_mom_growth_pct"].iloc[2] == pytest.approx(20.0)
    total = out[out["naics_code"] == "44-45"].sort_values("ref_date").reset_index(drop=True)
    assert total["fisher_volume_mom_growth_pct"].iloc[1] == pytest.approx(1.0)


def test_price_volume_cannabis_flag_before_2020():
    silver = silver_of(
        pv_series("44-45", M_REAL, "a", [1000, 1000, 1000], start="2019-11-01"),
        pv_series("459993", M_REAL, "b", [5, 6, 7], start="2019-11-01"),
    )
    out = gold.build_price_volume(silver)
    flagged = out[out["exclude_from_real_analysis"]]
    assert set(flagged["naics_code"]) == {"459993"}
    assert list(flagged["ref_date"].dt.strftime("%Y-%m")) == ["2019-11", "2019-12"]


def test_price_volume_rejects_other_geography_duplicates_and_unknown_measure():
    with pytest.raises(GoldError):
        gold.build_price_volume(silver_of(pv_series("44-45", M_REAL, "a", [1], geo="Ontario")))
    dup = pv_series("44-45", M_REAL, "a", [1, 2])
    with pytest.raises(GoldError):
        gold.build_price_volume(pd.concat([dup, dup], ignore_index=True))
    with pytest.raises(GoldError):
        gold.build_price_volume(silver_of(pv_series("44-45", "Mystery", "a", [1])))


def test_run_builds_price_volume_when_silver_exists(tmp_path):
    silver_dir = tmp_path / "silver"
    silver_dir.mkdir()
    sales = silver_of(
        total("Canada", "vc", [100, 101, 102]),
        make_series("Canada", "44-45", gold.SALES_ECOM, gold.ADJ_SA, "e", [5, 6, 7]),
        make_series("Canada", "44-45", gold.SALES_TOTAL, gold.ADJ_SA, "t", [100, 100, 100]),
    )
    sales.to_parquet(silver_dir / "retail_sales.parquet", index=False)
    pv_silver().to_parquet(silver_dir / "retail_price_volume.parquet", index=False)

    report = gold.run(silver_dir, tmp_path / "gold")
    assert (tmp_path / "gold" / "price_volume.parquet").exists()
    assert report["tables"]["price_volume"]["rows"] == 9
    assert report["price_volume"]["months"] == 3
