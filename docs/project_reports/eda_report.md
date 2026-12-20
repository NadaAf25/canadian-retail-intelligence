# Exploratory Data Analysis Report

**Project:** Canadian Retail Intelligence Platform
**Phase:** 8, exploratory data analysis and business analytics
**Period covered:** January 2017 to September 2026 (117 months). Complete years: 2017 to 2025.
**Sources:** Statistics Canada tables 20-10-0056-01 and 20-10-0067-01, read through the dbt marts in PostgreSQL.

## 1. Purpose and method

This report answers 26 business questions on Canadian retail sales, in six analysis notebooks (02 to 07). Every conclusion was written after the exact figures were seen, and every figure comes from a dbt mart that is reconciled with the Python Gold layer.

| Notebook | Mart | Questions |
|----------|------|-----------|
| `02_national_analysis` | `mart_national_sales` | 4 |
| `03_provincial_analysis` | `mart_province_sales` | 4 |
| `04_industry_analysis` | `mart_industry_sales` | 5 |
| `05_real_analysis` | `mart_real_sales` | 5 |
| `06_ecommerce_analysis` | `mart_ecommerce_sales` | 4 |
| `07_seasonality_analysis` | `mart_national_sales` | 4 |

Rules applied in all notebooks (KPI dictionary):

- Month-over-month growth is read on seasonally adjusted data only. Year-over-year growth and annual totals are read on unadjusted data. The two are never mixed.
- Nominal (current dollars) and real (constant 2017 dollars) values are never mixed.
- Complete years only: 2026 has 9 months, so it is compared with the same 9 months of 2025.
- A missing value stays empty. It is never replaced by zero, and an annual total is computed only when all 12 months have a value.
- Parents and children in the NAICS hierarchy are never added together.
- The notebooks describe what changed and when. They do not state causes that the data do not contain.

## 2. Headline results

1. **Retail sales grew from 612.4 to 843.6 billion CAD between 2017 and 2025** (+37.8%, 4.08% a year in current dollars). Only 1.96% a year is volume; prices explain +2.09% a year (price index 100.0 to 118.0).
2. **Ontario and Quebec make up 60.0% of Canadian retail sales** in 2025 (37.9% and 22.2%). Quebec gained the most share since 2017 (+1.10 points); Alberta (-0.68) and British Columbia (-0.67) lost the most.
3. **Three industries make up 60.7% of sales**: motor vehicles and parts (27.2%), food and beverage (18.8%) and general merchandise (14.7%). General merchandise gained the most share (+3.10 points) and gasoline stations lost the most (-1.97).
4. **The 2020 shock was deep and short for the total**: -31.6% between February and April 2020, back to the February level in June 2020. Industries differ widely: clothing fell 81.0% and needed 15 months.
5. **Online sales grew 3.8 times** (15.76 to 59.24 billion CAD) and their share went from 2.57% to 7.02%. Growth has slowed: +5.74% over the last 12 months against +12.32% in 2023-2025.
6. **Retail is seasonal, but moderately.** February is the lowest month (index 80.2) and May the highest (109.5), a 29.3-point gap. November and December hold 17.63% of annual sales against 16.67% if spread evenly. The pattern is stable from year to year, with a narrowing amplitude since 2022.
7. **Recent growth is mostly prices.** Real growth over the last 12 months is +0.99%, against +1.92% in 2023-2025, and prices account for about three quarters of the nominal growth.

## 3. National performance (notebook 02)

| Question | Finding |
|----------|---------|
| Q1. Annual sales | 612.4 billion CAD in 2017, 843.6 in 2025. 2020 is the only year of decline (-0.9%). Growth: +11.9% in 2021, +8.3% in 2022, +1.9% in 2023, +2.8% in 2024, +3.6% in 2025. January-September 2026 is +4.7% on the same months of 2025. |
| Q2. Seasonally adjusted trend | Sales fell 31.6% between February and April 2020, to 37.6 billion CAD, the lowest month. The highest month is September 2026 (75.3 billion CAD, about 37% above February 2020, nominal). |
| Q3. Slowdowns | 45 of 116 months (39%) are negative; each complete year has 3 to 7. Only April 2020 (-23.0%) and March 2020 (-11.1%) are exceptional. Outside March-June 2020, the standard deviation of monthly growth is 1.55 points. |
| Q4. Recent growth | Not slowing in nominal terms: +3.94% over the last 12 months against +2.85% in 2023-2025. |

## 4. Provincial performance (notebook 03)

| Question | Finding |
|----------|---------|
| Q1. Ranking | Ontario 319.5 billion CAD (37.9%), Quebec 186.9 (22.2%), British Columbia 13.7%, Alberta 12.7%. The four largest make up 86.4%. The three territories are each at or below 0.14%. |
| Q2. Growth | Six geographies grew faster than Canada (+4.08% a year) over 2017-2025: Nunavut (+6.06%), Prince Edward Island (+5.23%), Quebec (+4.75%), New Brunswick (+4.73%), Yukon (+4.60%), Ontario (+4.20%). British Columbia (+3.47%) and Alberta (+3.41%) are the slowest provinces. In 2020, Ontario (-2.7%), Nova Scotia (-2.4%), Alberta (-1.8%) and Manitoba (-0.1%) declined. |
| Q3. Momentum | Over the last 12 months, eleven of 13 geographies are faster than in 2023-2025. Alberta accelerates by 3.67 points (+6.81%). The Northwest Territories slow (-3.03%) but its series is volatile. |
| Q4. Share changes | Quebec 21.05% to 22.16%, Ontario 37.54% to 37.87%; Alberta 13.35% to 12.67%, British Columbia 14.34% to 13.68%. The changes sum to 0.000, as shares must. |

## 5. Industry performance (notebook 04)

| Question | Finding |
|----------|---------|
| Q1. Weight and shares | Motor vehicles 229.38 billion CAD (27.2%), food and beverage 158.66 (18.8%), general merchandise 123.87 (14.7%). Nine level-1 shares add up to 100.00%. Gasoline (+17.23%) and health and personal care (+12.41%) grow fastest in January-September 2026. |
| Q2. Growth | Ten of 28 industries grew faster than the total over 2017-2025. At level 1: general merchandise +7.22% a year, sporting goods and miscellaneous +5.74%, health +5.07%, motor vehicles +4.28%; gasoline +1.51% and furniture and electronics +1.48% are the slowest. In 2020, 13 industries fell (clothing -24.77%, gasoline -18.54%). |
| Q3. 2020 shock | Clothing fell 81.0% and recovered in 15 months (July 2021); gasoline fell 47.5% and recovered in 14 months. Food and beverage never fell below its February 2020 level. By September 2026 all nine industries are above it, from +8.2% (furniture and electronics) to +66.8% (general merchandise). |
| Q4. Mix by province | Gasoline weighs 1.84 times the Canadian weight in Prince Edward Island and 0.85 in Ontario. Motor vehicles are the largest industry in all ten provinces (24.2% in British Columbia to 30.3% in Newfoundland and Labrador). Territory data are incomplete (16 unavailable province-industry cells). |
| Q5. Cannabis | Sales rose from 1.19 billion CAD in 2019 to 5.62 billion in 2025 (4.7 times); share 0.18% to 0.67%. Growth slows every year: +119.6% in 2020 down to +4.2% in 2025. |

## 6. Prices versus volumes (notebook 05)

| Question | Finding |
|----------|---------|
| Q1. Nominal vs real | 4.08% a year nominal, 1.96% real, +2.09% prices. 2022 is almost all price (+7.90% prices, +0.34% volume); 2021 and 2023 are carried by volume. |
| Q2. 2021 rebound | About 73% of the 2021 growth is volume; about 96% of the 2022 growth is prices. Sales are 37.2% above February 2020 in current dollars but only 17.2% in volume. |
| Q3. Industries | Food and beverage grows +3.28% a year nominal but -0.35% in volume (prices +3.64%). General merchandise is the fastest in volume (+4.72%). Prices rose faster than volumes in 12 of 22 industries. |
| Q4. Real shares | Food and beverage weighs 18.81% nominal but 16.52% real (largest gap, 2.28 points). Motor vehicles, building materials and clothing change sign once prices are removed. |
| Q5. Recent growth | Real growth is +0.99% over the last 12 months against +1.92% in 2023-2025. Four of nine level-1 industries fall in volume; gasoline slows the most. |

## 7. E-commerce (notebook 06)

| Question | Finding |
|----------|---------|
| Q1. Weight | 15.76 to 59.24 billion CAD, +18.00% a year against +3.48% for the rest of retail. In 2020 e-commerce added 2.60 points to retail growth while the rest of retail fell 3.59%. |
| Q2. Pandemic | Seasonally adjusted share: 3.47% in 2019, 10.70% peak in April 2020, 5.12% in March 2022, 7.25% over the last 12 months (52% of the peak gain remains). Most of the remaining gain comes in one step: +24.8% in January 2024. |
| Q3. Growth vs rest | Faster than the rest of retail in 6 of 8 years (not in 2022 and 2025). Last 12 months +5.74% against +3.83% for the rest of retail. |
| Q4. Seasonality | November and December are about 30% above an average month for e-commerce (index 130.0 and 131.1), against 5% to 6% for total retail. The share ranges from 5.86% (August) to 8.17% (November). |

## 8. Seasonality (notebook 07)

Unadjusted national series, complete years 2017-2025, with 2020 excluded from the index because its spring collapse is not a seasonal pattern. The index is the month's sales divided by the average month of the same year (100 = average month).

| Question | Finding |
|----------|---------|
| Q1. Pattern | February is the lowest month (index 80.2) and January the second lowest (82.1); March (96.4) and April (98.8) are still below average. May is the highest (109.5), then June (106.7) and December (106.6). About 6.6 points of February's low level come from its length (daily index 86.8). |
| Q2. Year-end | November and December make up 17.63% of annual sales (17.44% to 17.91%), against 16.67% if spread evenly. The December index is 106.6, only 1.6 points above November. For e-commerce the same months are about 30% above average. |
| Q3. Stability | The index of each month varies by 1.08 points (August) to 2.79 points (May) between years. Since 2017-2019, February rose by 3.23 points and May fell by 1.93: the amplitude has narrowed. 2020 does not follow the pattern (April index 69.3). |
| Q4. Extreme months | May is the highest month in six of nine years and February the lowest in six. The gap between the highest and the lowest month goes from 43.3% (2018) to 30.2% (2024), outside 2020 (63.4%). |

## 9. What the analyses show together

- **Nominal growth overstates real growth.** The same retail total grows 4.08% a year in dollars and 1.96% in volume. Any ranking by dollars (provinces, industries, shares) carries the price effect, and real values exist only for Canada and for industries.
- **Industry mix explains part of the provincial differences, but the data do not prove it.** Gasoline weighs most in the provinces where its share is highest, and gasoline is the industry with the strongest swings, but sales by province and industry are not decomposed here.
- **Recovery in dollars is not recovery in volume.** The total is 37.2% above February 2020 in dollars and 17.2% in volume.
- **Concentration is stable.** Ontario and Quebec hold 60.0% of sales and the three largest industries hold 60.7%. Share changes between 2017 and 2025 are small (largest: Quebec +1.10 points, general merchandise +3.10).

## 10. Limits

- **Nominal values.** Provincial and most industry results are in current dollars. Real values exist for Canada and industries only.
- **Possible break in the e-commerce series in January 2024.** Online sales rise 24.8% in one month (the share goes from 5.47% to 6.75%) while total retail rises 1.2%. The data do not explain it; it should be read as a possible break before it is read as a trend, and the notes of the source table should be checked.
- **Cannabis.** It starts in October 2018 and is seasonally adjusted from January 2020 only. It is excluded from real analysis before 2020 and it inflates the growth of miscellaneous retailers (459B) and of the group that contains it (459).
- **Simple seasonal index.** It is a ratio to the average month, not a model: it does not separate the trend inside the year, and calendar effects (weekends, Easter) are not removed. 2020 is excluded by choice.
- **Small series are unstable.** The territories (provincial growth) and level-2 industries (real growth: miscellaneous retailers -18.57% in 2024 then +4.23% in 2025) swing widely. The total and level 1 are more reliable.
- **No e-commerce detail.** The source gives e-commerce for total Canadian retail only, so the contribution of each industry or province cannot be measured.
- **Territory coverage.** Some province-industry cells are unavailable for the territories (16 cells); they are left empty, not estimated.
- **Seasonally adjusted industry data cover Canada only.** Provinces have a seasonally adjusted series for total retail only.
- **2026 covers nine months.** It is compared only with the same months of 2025.
- **Where, not why.** Sales are recorded where the sale takes place, not where the buyer lives, and the analyses do not attribute causes.
- **Revisions.** Statistics Canada may revise published values. The Bronze layer keeps the version used (`source_version_id`).

## 11. Implications for the forecasting phase (Phase 9)

- Forecast the **seasonally adjusted total retail series** first: it is the most reliable and its history is complete (117 months). Nominal and real forecasts must be kept apart.
- The **2020 shock** (-23.0% in April 2020) is an exception outside the usual variation (standard deviation 1.55 points). The validation must report results with and without it.
- With only nine complete years, the chronological split must leave enough months for training and testing, and the forecast should be compared with seasonal naive and naive baselines.
- **Seasonality is regular and moderate** (February index 80.2, May 109.5, stable from year to year but narrowing since 2022): a model with a seasonal component is justified, and the seasonal naive baseline (same month of the previous year) will be a demanding benchmark.
- Year-over-year growth has been stable at +2.85% (2023-2025) to +3.94% (last 12 months). Nominal forecasts will mostly reflect prices, which is stated in the documentation of the model limits.
- E-commerce should not be forecast from its trend without handling the January 2024 step.

## 12. Reproducibility

Each figure can be reproduced from the notebooks in `notebooks/` after `python -m src.warehouse.load` and `dbt build`. Charts are saved in `docs/figures/`. The tests (`python -m pytest -q`) cover the reader module `src/analytics/load_marts.py`.
