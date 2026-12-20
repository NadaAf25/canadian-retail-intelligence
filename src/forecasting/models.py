"""Forecasting methods. Each one takes a training series and a horizon and returns an array.

All methods use only the training series (no information from the test period).
"""
from __future__ import annotations

import warnings
from typing import Callable

import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing

SEASON = 12
Forecaster = Callable[[pd.Series, int], np.ndarray]


def naive(train: pd.Series, horizon: int) -> np.ndarray:
    """Last known value, repeated."""
    return np.repeat(float(train.iloc[-1]), horizon)


def seasonal_naive(train: pd.Series, horizon: int) -> np.ndarray:
    """Value of the same month of the previous year."""
    if len(train) < SEASON:
        raise ValueError("Seasonal naive needs at least 12 months of training data.")
    last_year = train.iloc[-SEASON:].to_numpy(dtype=float)
    return np.array([last_year[i % SEASON] for i in range(horizon)])


def moving_average(window: int) -> Forecaster:
    """Average of the last ``window`` months, repeated."""
    if window < 1:
        raise ValueError("window must be at least 1")

    def forecast(train: pd.Series, horizon: int) -> np.ndarray:
        if len(train) < window:
            raise ValueError(f"Moving average of {window} months needs more training data.")
        return np.repeat(float(train.iloc[-window:].mean()), horizon)

    forecast.__name__ = f"moving_average_{window}"
    return forecast


def _exponential_smoothing(train: pd.Series, horizon: int, **kwargs) -> np.ndarray:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fit = ExponentialSmoothing(
            train.to_numpy(dtype=float), initialization_method="estimated", **kwargs
        ).fit(optimized=True)
    return np.asarray(fit.forecast(horizon), dtype=float)


def holt_damped(train: pd.Series, horizon: int) -> np.ndarray:
    """Exponential smoothing with a damped trend and no seasonal component."""
    return _exponential_smoothing(train, horizon, trend="add", damped_trend=True)


def holt_winters(train: pd.Series, horizon: int) -> np.ndarray:
    """Exponential smoothing with an additive trend and an additive 12-month seasonal component."""
    if len(train) < 2 * SEASON:
        raise ValueError("Holt-Winters needs at least 24 months of training data.")
    return _exponential_smoothing(
        train, horizon, trend="add", seasonal="add", seasonal_periods=SEASON
    )


def default_models() -> dict[str, Forecaster]:
    """The methods compared in the analysis, from the simplest to the most elaborate."""
    return {
        "naive": naive,
        "seasonal_naive": seasonal_naive,
        "moving_average_3": moving_average(3),
        "moving_average_12": moving_average(12),
        "holt_damped": holt_damped,
        "holt_winters": holt_winters,
    }
