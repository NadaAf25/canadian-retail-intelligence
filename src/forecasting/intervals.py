"""Empirical prediction intervals built from the errors of a rolling-origin backtest.

The relative error of a forecast is ``actual / forecast - 1``. For each horizon, the quantiles of
the past relative errors give the interval: ``forecast * (1 + q_low)`` to ``forecast * (1 + q_high)``.
No distribution is assumed, and any bias of the method is kept in the interval.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

DEFAULT_LEVELS = (0.8, 0.95)


def relative_errors(results: pd.DataFrame) -> pd.DataFrame:
    """Add a ``rel_error`` column (actual / forecast - 1) to backtest results."""
    if (results["forecast"] == 0).any():
        raise ValueError("A forecast of zero has no relative error.")
    out = results.copy()
    out["rel_error"] = out["actual"] / out["forecast"] - 1
    return out


def interval_factors(errors: pd.DataFrame, levels=DEFAULT_LEVELS, window: int = 1) -> pd.DataFrame:
    """Quantiles of the relative error for each step, pooling the steps within ``window`` of it.

    Pooling neighbouring horizons gives each quantile more observations. Columns: ``n`` (number
    of errors pooled), then ``lo_<level>`` and ``hi_<level>`` for each level (in percent).
    """
    for level in levels:
        if not 0 < level < 1:
            raise ValueError("Levels must be between 0 and 1.")
    rows = []
    for k in range(1, int(errors["step"].max()) + 1):
        pool = errors.loc[(errors["step"] - k).abs() <= window, "rel_error"]
        row = {"step": k, "n": int(len(pool))}
        for level in levels:
            tail = (1 - level) / 2
            row[f"lo_{round(level * 100)}"] = float(pool.quantile(tail))
            row[f"hi_{round(level * 100)}"] = float(pool.quantile(1 - tail))
        rows.append(row)
    return pd.DataFrame(rows).set_index("step")


def apply_intervals(forecast, factors: pd.DataFrame) -> pd.DataFrame:
    """Lower and upper bounds around a point forecast (one value per step ahead, from step 1)."""
    f = np.asarray(forecast, dtype=float)
    if len(f) > len(factors):
        raise ValueError("The forecast is longer than the horizons covered by the factors.")
    out = pd.DataFrame({"step": np.arange(1, len(f) + 1), "forecast": f}).set_index("step")
    for col in factors.columns:
        if col.startswith("lo_") or col.startswith("hi_"):
            out[f"lower_{col[3:]}" if col.startswith("lo_") else f"upper_{col[3:]}"] = f * (1 + factors[col].iloc[: len(f)].to_numpy())
    return out


def rolling_coverage(
    errors: pd.DataFrame, levels=DEFAULT_LEVELS, window: int = 1, min_origins: int = 10, gap_months: int = 12
) -> pd.DataFrame:
    """Out-of-sample coverage of the intervals.

    For each origin, the intervals are built only from the errors of origins at least
    ``gap_months`` earlier, so that every error used was already known at that origin. The result
    has one row per origin and step, with ``inside_<level>`` set to True when the actual value
    falls inside the interval, and ``last_origin_used`` to show which errors were used.
    """
    origins = sorted(errors["origin"].unique())
    rows = []
    for origin in origins:
        cutoff = pd.Timestamp(origin) - pd.DateOffset(months=gap_months)
        past = errors[errors["origin"] <= cutoff]
        if past["origin"].nunique() < min_origins:
            continue
        factors = interval_factors(past, levels, window)
        last_used = past["origin"].max()
        for r in errors[errors["origin"] == origin].itertuples():
            row = {"origin": origin, "step": r.step, "last_origin_used": last_used}
            for level in levels:
                key = round(level * 100)
                lo = r.forecast * (1 + factors.loc[r.step, f"lo_{key}"])
                hi = r.forecast * (1 + factors.loc[r.step, f"hi_{key}"])
                row[f"inside_{key}"] = bool(lo <= r.actual <= hi)
            rows.append(row)
    return pd.DataFrame(rows)
