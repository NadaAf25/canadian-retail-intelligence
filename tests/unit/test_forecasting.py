import numpy as np
import pandas as pd
import pytest

from src.forecasting import evaluation as ev
from src.forecasting import models as md
from src.forecasting.data import to_monthly_series


def seasonal_series(n=60, trend=0.5, seed=0):
    idx = pd.date_range("2017-01-01", periods=n, freq="MS")
    season = 10 * np.sin(2 * np.pi * (np.arange(n) % 12) / 12)
    noise = np.random.default_rng(seed).normal(0, 0.2, n)
    return pd.Series(100 + trend * np.arange(n) + season + noise, index=idx)


def mart(values, adjustment="Unadjusted", skip=None):
    months = pd.date_range("2017-01-01", periods=len(values), freq="MS")
    df = pd.DataFrame({"month_start_date": months, "adjustment": adjustment,
                       "value_dollars": pd.array([int(v * 1e9) for v in values], dtype="Int64")})
    return df.drop(index=skip) if skip is not None else df


def test_metrics_known_values():
    assert ev.mae([10, 20], [12, 18]) == 2
    assert ev.rmse([10, 20], [12, 18]) == 2
    assert ev.mape([100, 200], [110, 180]) == pytest.approx(10.0)


def test_mape_refuses_zero_actual():
    with pytest.raises(ValueError):
        ev.mape([0, 1], [1, 1])


def test_chronological_split_has_no_overlap():
    s = seasonal_series()
    train, test = ev.chronological_split(s, 12)
    assert train.index.max() < test.index.min()
    assert len(train) + len(test) == len(s) and len(test) == 12
    with pytest.raises(ValueError):
        ev.chronological_split(s, 0)


def test_naive_and_seasonal_naive_and_moving_average():
    s = pd.Series(np.arange(24, dtype=float), index=pd.date_range("2020-01-01", periods=24, freq="MS"))
    assert list(md.naive(s, 3)) == [23.0, 23.0, 23.0]
    assert list(md.seasonal_naive(s, 14)[:2]) == [12.0, 13.0]
    assert md.seasonal_naive(s, 14)[12] == 12.0  # wraps after one year
    assert md.moving_average(3)(s, 2).tolist() == [22.0, 22.0]
    with pytest.raises(ValueError):
        md.seasonal_naive(s.iloc[:11], 3)


def test_holt_winters_follows_a_seasonal_trend():
    s = seasonal_series(n=72)
    train, test = ev.chronological_split(s, 12)
    err_hw = ev.mae(test, md.holt_winters(train, 12))
    err_naive = ev.mae(test, md.naive(train, 12))
    assert err_hw < err_naive
    with pytest.raises(ValueError):
        md.holt_winters(train.iloc[:23], 12)


def test_rolling_origins_leave_room_for_the_horizon():
    origins = list(ev.rolling_origins(n=40, initial=24, horizon=12, step=2))
    assert origins == [24, 26, 28]
    assert list(ev.rolling_origins(n=30, initial=24, horizon=12)) == []


def test_backtest_never_uses_the_future():
    s = seasonal_series(n=48)
    seen = []

    def spy(train, horizon):
        seen.append((train.index.max(), len(train)))
        return np.repeat(float(train.iloc[-1]), horizon)

    res = ev.backtest(s, {"spy": spy}, initial=24, horizon=6, step=6)
    assert (res["date"] > res["origin"]).all()
    assert res.groupby("origin")["step"].max().eq(6).all()
    assert all(last < s.index[size] for last, size in seen)


def test_score_by_model_and_step():
    s = seasonal_series(n=60)
    res = ev.backtest(s, {"naive": md.naive, "seasonal_naive": md.seasonal_naive}, initial=36, horizon=12, step=3)
    by_model = ev.score(res)
    assert set(by_model.index) == {"naive", "seasonal_naive"}
    assert by_model.loc["seasonal_naive", "mae"] < by_model.loc["naive", "mae"]
    assert set(ev.score(res, ["model", "step"]).columns) == {"mae", "rmse", "mape_pct", "n"}


def test_to_monthly_series_ok_and_guards():
    s = to_monthly_series(mart([50.0, 51.0, 52.0]), "Unadjusted")
    assert s.index.freqstr == "MS" and s.iloc[0] == 50.0
    with pytest.raises(ValueError):
        to_monthly_series(mart([50.0, 51.0, 52.0, 53.0], skip=2), "Unadjusted")
    with pytest.raises(ValueError):
        to_monthly_series(mart([50.0]), "Seasonally adjusted")
    with pytest.raises(ValueError):
        to_monthly_series(mart([50.0]), "Other")
