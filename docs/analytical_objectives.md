# Analytical Objectives

This document defines the business questions the Canadian Retail Intelligence
Platform must answer. Each objective is linked to the phases responsible for
delivering it. Phase numbers refer to the project roadmap in the README.

| # | Objective | Business question | Delivered in |
|---|-----------|-------------------|--------------|
| 1 | Measure retail sales performance | How large is Canadian retail, and how have sales evolved over time? | Phase 8, 10 |
| 2 | Compare provincial performance | Which provinces generate the most retail sales, and which grow fastest? | Phase 8, 10 |
| 3 | Analyze provincial differences | How do retail trends, growth rates and seasonal patterns differ between selected provinces? | Phase 8, 10 |
| 4 | Compare industry performance | Which industries are the largest, growing fastest or declining? | Phase 8, 10 |
| 5 | Measure annual and monthly growth | How do sales compare with the previous month and the same period last year? | Phase 8, 10 |
| 6 | Analyze e-commerce trends | How fast are online retail sales growing, and what share of retail sales do they represent when definitions are compatible? | Phase 8, 10 |
| 7 | Examine inflation-adjusted growth | Are retail sales increasing in real terms after accounting for inflation? (Canada and industries, seasonally adjusted; no provincial real series) | Phase 8, 10 |
| 8 | Detect trends and seasonality | When do retail sales peak or slow down, and how do seasonal patterns vary across provinces and industries? | Phase 8, 9 |
| 9 | Identify changing industry dynamics | Which industries are gaining or losing importance within retail over time? | Phase 8, 10 |
| 10 | Forecast retail sales | What are the expected retail sales trends over the next 12 months? | Phase 9, 10 |

Phases 4 to 7 (ingestion, data lake, data warehouse, dbt) build the data
foundation that all objectives depend on.

## Scope Rules
- Analysis uses aggregated data by period, province, industry and other compatible dimensions.
- Measures are combined only when definitions, units, geographic coverage, periods and statistical characteristics are compatible.
- Seasonally adjusted and unadjusted values are never mixed in the same analysis.
- Nominal sales and inflation-adjusted sales are clearly distinguished.
- Inflation-adjusted analysis is national and seasonally adjusted only, because the source table (20-10-0067-01) covers Canada only.
- Growth rates are calculated using appropriate comparison periods.
- Market share calculations use explicitly defined and compatible denominators.
- Forecasts are evaluated with chronological train/test splits to avoid data leakage.
- Results are interpreted carefully and do not imply causal relationships.

## Out of Scope
- Individual customer behaviour and customer segmentation.
- Store-level or product-level analysis.
- Customer lifetime value, churn or RFM analysis.
- Causal inference or claims that one factor directly causes sales changes.
- Predicting individual purchasing decisions.
- Combining incompatible datasets to produce misleading indicators.

## Analytical Deliverables
- Retail sales performance analysis
- Provincial and industry comparisons
- Year-over-year and month-over-month growth indicators
- E-commerce trend analysis
- Inflation-adjusted sales analysis for Canada and its industries (seasonally adjusted)
- Seasonality and trend analysis
- Twelve-month sales forecasting
- Interactive Power BI dashboard
- Documented business insights and recommendations
