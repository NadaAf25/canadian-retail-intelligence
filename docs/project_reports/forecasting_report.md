# Forecasting Report

Phase 9 of the Canadian Retail Intelligence Platform. This report describes how the 12-month retail sales
forecast was built, how it was validated and what it cannot tell. Every figure comes from the notebooks
`08_forecasting.ipynb` and `09_forecast.ipynb`; nothing here was computed elsewhere.

## 1. Objective

Forecast total Canadian retail sales (NAICS 44-45) for the 12 months after the last published month
(October 2026 to September 2027), with prediction intervals, and show how reliable the forecast is.

## 2. Data

- Source: `marts.mart_national_sales` (Statistics Canada table 20-10-0056-01, current dollars).
- 117 monthly values, 2017-01 to 2026-09, with no missing month, no duplicate and no empty value.
- Two series are forecast separately and never mixed: **unadjusted** (for readers who want the seasonal shape)
  and **seasonally adjusted** (for the underlying trend).
- Values are in current dollars. The forecast includes price changes; it is not a forecast of volumes.

## 3. Methods compared

| Method | Idea |
|--------|------|
| Naive | The next months equal the last known month |
| Seasonal naive | Each month equals the same month one year earlier |
| Moving average (3 and 12 months) | The mean of the last 3 or 12 months |
| Damped Holt | Trend that flattens over the horizon, no seasonality |
| Holt-Winters | Trend and 12-month seasonality |

Every method uses only data known at its forecast origin. A test checks that no forecast uses the future.

## 4. Validation design

- **Rolling-origin backtest**: the first origin is 2019-12 (36 months of training), then one origin every
  3 months until 2025-09, giving 24 origins. At each origin, the 12 following months are forecast.
- Target months run from 2020-01 to 2026-09. Results are given with all months and **without the 2020 target
  months**, because 2020 is a shock that no method can anticipate.
- Errors: MAE (billion \$), RMSE (billion \$) and MAPE (%).
- A single 12-month test would be too fragile with 117 months, which is why the backtest is repeated at
  many origins.

## 5. Results of the comparison

MAPE (%), all target months, then without 2020:

| Method | Seasonally adjusted | Seasonally adjusted, without 2020 | Unadjusted | Unadjusted, without 2020 |
|--------|--------------------:|----------------------------------:|-----------:|-------------------------:|
| Naive | 3.55 | 2.95 | 8.18 | 7.71 |
| Seasonal naive | 5.57 | 5.22 | 5.69 | 5.31 |
| Moving average 3 | 4.10 | 3.27 | 9.47 | 8.78 |
| Moving average 12 | 5.51 | 5.00 | 9.51 | 9.09 |
| Damped Holt | **2.69** | **2.15** | 8.49 | 8.05 |
| Holt-Winters | 3.28 | 2.82 | **3.74** | **3.32** |

- The ranking of the six methods is the same with and without 2020: the result does not depend on the pandemic.
- Seasonally adjusted: damped Holt has the lowest MAE (1.62), RMSE (2.50) and MAPE (2.69%).
- Unadjusted: Holt-Winters has the lowest MAE (2.32), RMSE (3.17) and MAPE (3.74%). Seasonal naive, second,
  has a MAPE of 5.69%.
- Against the seasonal naive reference, on 23 origins (the first origin has all its targets in 2020):
  damped Holt on the seasonally adjusted series gains 57.9% in error and wins at every origin;
  Holt-Winters on the unadjusted series gains 38.4% and wins at 78% of the origins. Against the naive
  reference, Holt-Winters wins at every origin on the unadjusted series.
- On the seasonally adjusted series, the MAPE of damped Holt grows from 1.28% at 1 month to 3.05% at 12 months.
- On the last 12 months as a single test (training to 2025-09, test 2025-10 to 2026-09), damped Holt (2.49%)
  and Holt-Winters (3.51% on the unadjusted series) are again the best. All methods under-forecast that
  period: the actual 12-month total is 873.1 billion \$, against 851.3 for damped Holt (-2.50%) and 841.6 for
  Holt-Winters (-3.61%).

**Choice:** Holt-Winters for the unadjusted series and damped Holt for the seasonally adjusted series.

## 6. Prediction intervals

- Built from the **relative errors** of the backtest (actual / forecast - 1), by horizon, with no assumed
  distribution. Neighbouring horizons are pooled to give each quantile more observations. Intervals are given
  at 80% and 95%.
- Backtest used: 69 origins (2020-01 to 2025-09), 58 to 69 errors per horizon. The errors of the 2020 target
  months are left out.
- **Size and bias of the errors**

| | Unadjusted (Holt-Winters) | Seasonally adjusted (damped Holt) |
|---|---:|---:|
| MAPE at 1 month | 2.51% | 1.29% |
| MAPE at 12 months | 6.00% | 5.55% |
| MAPE over all steps | 4.63% | 3.15% |
| Mean error over all steps | -0.20% | +0.20% |
| Sales above the forecast | 53% | 58% |

At 9 months the mean and the median error have opposite signs and the MAPE jumps (7.44% and 5.69%), which
points to a few large errors; the analysis does not identify them.

- **Calibration, out of sample.** For each of 48 origins (2021-10 to 2025-09), the intervals use only errors
  known 12 months earlier.

| | Unadjusted | Seasonally adjusted |
|---|---:|---:|
| Actual values inside the 80% interval | 91.49% | 87.85% |
| Actual values inside the 95% interval | 98.26% | 98.44% |
| 80% interval, horizons 1-4 / 5-8 / 9-12 months | 91.67 / 92.71 / 90.10 | 95.83 / 93.75 / **73.96** |
| Last 12 origins: 80% / 95% | 92.4% / 99.3% | 92.4% / 100.0% |

The intervals are generally wider than their nominal level. The one exception is the seasonally adjusted
series at 9 to 12 months, where the 80% interval is too narrow (73.96%).

## 7. Forecast, October 2026 to September 2027

Billion \$ (current dollars). Intervals at 80%.

| Month | Unadjusted forecast | 80% interval | Seasonally adjusted forecast | 80% interval |
|-------|--------------------:|:------------:|-----------------------------:|:------------:|
| 2026-10 | 77.18 | 74.06 - 81.22 | 75.46 | 74.12 - 77.17 |
| 2026-11 | 77.71 | 74.16 - 81.91 | 75.60 | 74.26 - 77.41 |
| 2026-12 | 78.55 | 74.38 - 82.94 | 75.75 | 74.42 - 78.07 |
| 2027-01 | 66.20 | 62.73 - 69.96 | 75.89 | 74.52 - 78.51 |
| 2027-02 | 65.11 | 61.74 - 69.25 | 76.04 | 74.63 - 78.87 |
| 2027-03 | 73.97 | 70.36 - 78.90 | 76.18 | 74.73 - 79.46 |
| 2027-04 | 74.56 | 70.96 - 79.77 | 76.32 | 74.92 - 79.92 |
| 2027-05 | 81.72 | 77.70 - 87.77 | 76.47 | 75.08 - 80.42 |
| 2027-06 | 81.10 | 76.96 - 87.34 | 76.61 | 75.30 - 80.96 |
| 2027-07 | 80.30 | 76.18 - 86.31 | 76.75 | 75.44 - 81.28 |
| 2027-08 | 80.07 | 76.55 - 85.67 | 76.89 | 75.65 - 81.84 |
| 2027-09 | 77.82 | 74.73 - 82.59 | 77.03 | 75.74 - 82.14 |

- The next 12 months total 914.3 billion \$ (unadjusted) and 915.0 billion \$ (seasonally adjusted), against
  873.1 for the last 12 months (+4.72% and +4.79%).
- The last observed seasonally adjusted value (75.31) repeated for 12 months gives about 903.7: the
  seasonally adjusted forecast adds only about 1.2% of further growth to the level already reached.
- The 80% interval is 9.3% of the forecast wide at 1 month and 10.1% at 12 months (unadjusted), and 4.0% and
  8.3% (seasonally adjusted).
- The unadjusted forecast is lowest in February 2027 (65.11) and highest in May 2027 (81.72).
- The sums of the monthly bounds (870.5 to 973.6 unadjusted, 898.8 to 956.0 seasonally adjusted) are **not**
  an interval for the 12-month total.

## 8. Sensitivity

| | Unadjusted | Seasonally adjusted |
|---|---:|---:|
| 12-month total, base | 914.28 | 914.99 |
| 12-month total, fitted from 2021 | 915.50 (+0.13%) | 909.14 (-0.64%) |
| Largest monthly change, fitted from 2021 | 2.71% | 0.74% |
| Six common months with six months less data | -2.17% on average | -2.33% on average |
| Largest monthly difference, six months less | 2.42% | 2.34% |

The forecast moves little when the history changes, but removing the six latest months lowers it by about
2.2% to 2.3%: the latest months raise the forecast, in line with the under-forecast of recent months.

## 9. Limits

- **Short history.** 117 months, with one major shock in 2020. The intervals depend on the errors of a few
  years, and the 48 backtest origins used for calibration overlap, so coverage percentages are not precise.
- **Under-forecast of recent growth.** Over the last 12 months of data, every method under-forecast sales,
  and the seasonally adjusted forecast assumes that growth slows. If recent growth continues, sales will be
  above the forecast.
- **Intervals are per month.** They are not an interval for a 12-month total or for a growth rate.
- **Seasonally adjusted intervals at 9 to 12 months** cover less than their nominal 80%.
- **Current dollars.** The forecast cannot separate prices from volumes. Real (constant-price) values exist
  only at national and industry level and are not forecast here.
- **No explanatory variables.** The methods use only the past of the series. They cannot anticipate shocks,
  policy changes or changes of prices.
- **One national series.** No forecast is made by province or by industry.
- **Unexplained errors at 9 months.** The jump in error at that horizon is observed but not explained.
- **A forecast is not a target.** It must be refreshed each time Statistics Canada publishes a new month.

## 10. Files and reproduction

| File | Content |
|------|---------|
| `src/forecasting/data.py` | Loads and checks the national series |
| `src/forecasting/models.py` | The six methods |
| `src/forecasting/evaluation.py` | Errors, chronological split, rolling-origin backtest |
| `src/forecasting/intervals.py` | Empirical intervals and out-of-sample coverage |
| `notebooks/08_forecasting.ipynb` | Comparison of methods |
| `notebooks/09_forecast.ipynb` | Final forecast, calibration, sensitivity, export |
| `data/gold/forecast_retail_sales.parquet` and `.csv` | History and forecast, 258 rows (234 history, 24 forecast), for Power BI (not versioned) |
| `docs/figures/forecast_*.png` | Figures of both notebooks |

```powershell
python -m pytest -q
```

Then open `notebooks/08_forecasting.ipynb` and `notebooks/09_forecast.ipynb` in VS Code with the `.venv` kernel and run all cells.
