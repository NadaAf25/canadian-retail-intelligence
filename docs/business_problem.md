# Business Problem

## Context
The Canadian retail sector is an important component of the national economy.
Statistics Canada publishes official retail trade statistics covering sales by
geography, industry and other dimensions.

However, these datasets are distributed across multiple statistical tables with
different structures, dimensions, definitions and levels of detail. Accessing,
cleaning, reconciling and analyzing them requires multiple manual steps.

## Problem
Analysts and decision-makers seeking to understand Canadian retail trends face
several challenges:
- Consulting multiple statistical tables independently.
- Cleaning and standardizing data from different sources.
- Reconciling dimensions, units, periods and statistical definitions.
- Rebuilding business indicators whenever datasets are updated.
- Comparing provincial and industry performance consistently.
- Distinguishing nominal sales growth from inflation-adjusted growth.
- Identifying trends, seasonal patterns and potential slowdowns.
- Producing reliable forecasts from historical data.

These challenges make it difficult to maintain a consistent, reproducible and
comprehensive view of Canadian retail performance.

## Solution
The Canadian Retail Intelligence Platform is a local, end-to-end data platform that integrates official Canadian retail statistics into a structured, reproducible and analytics-ready environment. It combines two components.

**Data Engineering**
- Automated ingestion from the Statistics Canada Web Data Service API
- Raw data preservation through a Bronze layer
- Cleaning, standardization and validation through a Silver layer
- Analytics-ready transformations through a Gold layer
- A PostgreSQL data warehouse using a dimensional star schema
- SQL transformations managed with dbt Core
- Automated data quality tests
- Local pipeline orchestration using Apache Airflow

**Data Analytics**
- A documented business KPI framework
- Retail sales analysis by province, industry and period
- Month-over-month and year-over-year growth analysis
- Provincial and industry comparisons
- E-commerce trend analysis
- Inflation-adjusted sales analysis, where supported by compatible data
- Trend and seasonality analysis
- Twelve-month sales forecasting
- An interactive Power BI dashboard
- Evidence-based business insights and recommendations

## Target Users
- Market analysts
- Retail business analysts
- Sales managers
- Business planning teams
- Economic research teams
- Decision-makers interested in Canadian retail trends

## Decisions Supported
- Identifying provinces with stronger retail performance
- Comparing growth opportunities across industries
- Understanding seasonal sales patterns
- Evaluating e-commerce growth
- Distinguishing nominal growth from real growth
- Identifying industries showing signs of slowdown
- Supporting planning through historical trends and forecasts

## Limitations
- Data are aggregated: no individual customer, store or product-level observations.
- Statistical tables may differ in definitions, coverage, dimensions and update frequency.
- Only compatible measures will be combined.
- Inflation-adjusted analysis depends on an appropriate price index and a documented methodology.
- Forecasts are estimates based on historical patterns and are subject to uncertainty.
- The project describes trends and supports forecasting; it does not establish causal relationships.

## Why This Project
This project was selected to develop and demonstrate a complete Data Analyst and Data Engineer skill set through a real-world data platform.

It provides hands-on experience with data ingestion, data quality, ETL/ELT,
dimensional modelling, SQL, analytics engineering, statistical analysis, forecasting, orchestration and business intelligence.

The objective is to build a reproducible end-to-end solution using real public data, from the original source to actionable analytical outputs.