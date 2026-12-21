import numpy as np
import pandas as pd
import pytest

from src.forecasting import intervals as iv


def fake_results(n_origins=40, horizon=12, sigma=0.02, bias=0.0, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for i, origin in enumerate(pd.date_range("2020-01-01", periods=n_origins, freq="MS")):
        for k in range(1, horizon + 1):
            f = 100.0
            rows.append({"origin": origin, "step": k, "date": origin + pd.DateOffset(months=k),
                         "forecast": f, "actual": f * (1 + bias + rng.normal(0, sigma * np.sqrt(k)))})
    return pd.DataFrame(rows)


def test_relative_error_and_zero_forecast():
    df = pd.DataFrame({"actual": [110.0], "forecast": [100.0], "step": [1], "origin": [pd.Timestamp("2020-01-01")]})
    assert iv.relative_errors(df)["rel_error"].iloc[0] == pytest.approx(0.10)
    with pytest.raises(ValueError):
        iv.relative_errors(df.assign(forecast=0.0))


def test_factors_widen_with_the_horizon_and_levels_nest():
    f = iv.interval_factors(iv.relative_errors(fake_results()))
    assert len(f) == 12 and (f["n"] > 0).all()
    width80 = f["hi_80"] - f["lo_80"]
    assert width80.iloc[-1] > width80.iloc[0]
    assert (f["lo_95"] <= f["lo_80"]).all() and (f["hi_95"] >= f["hi_80"]).all()
    with pytest.raises(ValueError):
        iv.interval_factors(iv.relative_errors(fake_results()), levels=(1.2,))


def test_apply_intervals_brackets_the_forecast():
    f = iv.interval_factors(iv.relative_errors(fake_results()))
    out = iv.apply_intervals([100.0] * 6, f)
    assert (out["lower_80"] < 100).all() and (out["upper_80"] > 100).all()
    assert (out["lower_95"] <= out["lower_80"]).all()
    with pytest.raises(ValueError):
        iv.apply_intervals([100.0] * 13, f)


def test_bias_is_kept_in_the_interval():
    f = iv.interval_factors(iv.relative_errors(fake_results(bias=0.05, sigma=0.005)))
    assert (f["lo_80"] > 0).all()  # the actual values are always above the forecast


def test_rolling_coverage_uses_only_known_errors_and_is_near_nominal():
    errors = iv.relative_errors(fake_results(n_origins=80, seed=1))
    cov = iv.rolling_coverage(errors, min_origins=12)
    assert len(cov) > 0
    assert (cov["last_origin_used"] <= cov["origin"] - pd.DateOffset(months=12)).all()
    assert 0.70 < cov["inside_80"].mean() < 0.90
    assert 0.90 < cov["inside_95"].mean() <= 1.0
