# Business Problem

## Context
Retail is one of the main drivers of the Canadian economy. Statistics Canada
publishes monthly retail trade data, but it is spread across several tables
(by province, by industry, e-commerce) with different dimensions and levels
of detail, so they cannot be compared directly.

## Problem
Analysts and decision-makers who want to understand how the retail sector is
evolving must currently:
- consult each table separately,
- clean and reconcile the data by hand,
- rebuild the same indicators every time the data is updated.

There is no unified, reliable and automated view of the sector.

## Solution
The Canadian Retail Intelligence Platform is a local, end-to-end data platform
with two complementary sides.

**Data Engineering side**
- Automated ingestion from the Statistics Canada Web Data Service API
- Bronze / Silver / Gold data layers with documented quality checks
- A PostgreSQL star-schema data warehouse modelled with dbt Core
- Automated tests and local orchestration with Airflow

**Data Analytics side**
- A dictionary of business KPIs (YoY growth, market share, e-commerce share...)
- Exploratory and business analysis by province, industry and period
- Seasonality analysis and 12-month sales forecasts
- An interactive Power BI dashboard with actionable insights

## Target users
Market analysts, sales managers, planning teams and decision-makers.

## Decisions supported
- Which provinces and industries to prioritise
- When to anticipate seasonal peaks and slowdowns
- What growth rate to expect for e-commerce
- Which industries show signs of slowing down

## Limitations
The data is aggregated: the project analyses periods, provinces and
industries, not individual customer behaviour. Table definitions and
coverage differ, so only compatible measures are combined.

## Why this project
I chose this project to build a complete data platform on real public data,
from the raw source to the final dashboard, and to understand every link in
the chain.