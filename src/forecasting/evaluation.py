"""Chronological validation: metrics, splits and rolling-origin backtest."""
from __future__ import annotations

from typing import Iterator, Mapping

import numpy as np
import pandas as pd

from src.forecasting.models import Forecaster


def mae(actual, forecast) -> float:
    a, f = np.asarray(actual, dtype=float), np.asarray(forecast, dtype=float)
    return float(np.mean(np.abs(a - f)))


def rmse(actual, forecast) -> float:
    a, f = np.asarray(actual, dtype=float), np.asarray(forecast, dtype=float)
    return float(np.sqrt(np.mean((a - f) ** 2)))


def mape(actual, forecast) -> float:
    """Mean absolute percentage error, in percent. Not defined when an actual value is zero."""
    a, f = np.asarray(actual, dtype=float), np.asarray(forecast, dtype=float)
    if np.any(a == 0):
        raise ValueError("MAPE is not defined when an actual value is zero.")
    return float(np.mean(np.abs((a - f) / a)) * 100)


def chronological_split(series: pd.Series, test_months: int) -> tuple[pd.Series, pd.Series]:
    """Last ``test_months`` months for the test, everything before for the training."""
    if not 0 < test_months < len(series):
        raise ValueError("test_months must be between 1 and len(series) - 1.")
    return series.iloc[:-test_months], series.iloc[-test_months:]


def rolling_origins(n: int, initial: int, horizon: int, step: int = 1) -> Iterator[int]:
    """Training sizes of an expanding window; each one leaves ``horizon`` months to forecast."""
    if initial < 1 or horizon < 1 or step < 1:
        raise ValueError("initial, horizon and step must be at least 1.")
    size = initial
    while size + horizon <= n:
        yield size
        size += step


def backtest(
    series: pd.Series,
    models: Mapping[str, Forecaster],
    initial: int,
    horizon: int = 12,
    step: int = 1,
) -> pd.DataFrame:
    """Forecast ``horizon`` months from each origin of an expanding window.

    Returns one row per model, origin and step ahead, with the date forecast, the actual value
    and the forecast. A model never sees data after its origin.
    """
    rows = []
    for size in rolling_origins(len(series), initial, horizon, step):
        train, test = series.iloc[:size], series.iloc[size : size + horizon]
        for name, model in models.items():
            pred = model(train, horizon)
            if len(pred) != horizon or not np.all(np.isfinite(pred)):
                raise ValueError(f"{name} returned an invalid forecast at origin {train.index[-1]:%Y-%m}.")
            for k in range(horizon):
                rows.append(
                    {
                        "model": name,
                        "origin": train.index[-1],
                        "step": k + 1,
                        "date": test.index[k],
                        "actual": float(test.iloc[k]),
                        "forecast": float(pred[k]),
                    }
                )
    return pd.DataFrame(rows)


def score(results: pd.DataFrame, by: str | list[str] = "model") -> pd.DataFrame:
    """MAE, RMSE and MAPE of backtest results, grouped by ``by`` (a column name or a list)."""
    out = results.groupby(by).apply(
        lambda g: pd.Series(
            {
                "mae": mae(g["actual"], g["forecast"]),
                "rmse": rmse(g["actual"], g["forecast"]),
                "mape_pct": mape(g["actual"], g["forecast"]),
                "n": len(g),
            }
        ),
        include_groups=False,
    )
    return out
