# Data Dictionary

Field-level documentation of the two Statistics Canada tables used by the Canadian
Retail Intelligence Platform, the planned Silver treatment of each field, and the
dimensions of the future star schema.

- Table 1: 20-10-0056-01, monthly retail trade sales by province and territory (x 1,000).
- Table 2: 20-10-0067-01, monthly retail sales, price and volume, seasonally adjusted (x 1,000,000).

Every fact below is verified on the downloaded files (see `source_assessment.md`).
The star schema in section 4 is conceptual and is finalised in Phase 6.

## 1. Source fields (Bronze) and Silver treatment

Bronze keeps every column as text, exactly as downloaded. Column names below are the
names used after renaming in the exploration notebooks (lower case, English).

| # | Source column | Silver column | Silver type | Description | Table 1 | Table 2 | Example |
|---|---------------|---------------|-------------|-------------|---------|---------|---------|
| 1 | `REF_DATE` | `ref_date` | date | Reference month. Text `YYYY-MM` in Bronze; Silver stores the first day of the month | Yes | Yes | 2017-01 |
| 2 | `GEO` | `geo` | string | Geography label, for display only, never a join key | 23 values | 1 value | Montréal, Quebec |
| 3 | `DGUID` | `dguid` | string | Statistics Canada geography identifier, join key for geography | 23 values | 1 value | 2021A000011124 |
| 4 | `North American Industry Classification System (NAICS)` | `naics_name` | string | Industry label, code in brackets, for display only | 30 values | 30 values | Retail trade [44-45] |
| 5 | `Sales` | `sales_type` | string | Total retail sales or retail e-commerce sales | 2 values | Absent | Total retail sales |
| 6 | `Sales, price and volume` | `measure` | string | Current prices, constant prices, Fisher volume, Fisher price index | Absent | 4 values | Retail sales in current prices |
| 7 | `Adjustments` | `adjustment` | string | Unadjusted or seasonally adjusted | 2 values | Absent (all seasonally adjusted) | Seasonally adjusted |
| 8 | `UOM` | `uom` | string | Unit of measure | Dollars | Dollars, Index | Dollars |
| 9 | `UOM_ID` | `uom_id` | integer | Unit identifier: 81 = Dollars, 160 = Index | 81 | 81, 160 | 81 |
| 10 | `SCALAR_FACTOR` | `scalar_factor` | string | Multiplier label | thousands | millions | thousands |
| 11 | `SCALAR_ID` | `scalar_id` | integer | Power of ten of the multiplier: 3 = thousands, 6 = millions | 3 | 6 | 3 |
| 12 | `VECTOR` | `vector` | string | Unique series identifier. Different in each table | 738 values | 62 values | v1446859481 |
| 13 | `COORDINATE` | `coordinate` | string | Member identifiers separated by dots | 4 parts | 3 parts | 1.1.1.1 |
| 14 | `VALUE` | `value` | decimal | Published value, in the unit and scale of the row. Empty when the status is x, F or ".."; Silver stores null | Yes | Yes | 41377009 |
| 15 | `STATUS` | `status` | string | Quality or availability code (section 2). Empty means no code published | Yes | Yes | A |
| 16 | `SYMBOL` | not kept | n/a | Empty in all rows of both tables. Dropped in Silver, checked at every download | Empty | Empty | n/a |
| 17 | `TERMINATED` | not kept | n/a | Empty in all rows of both tables. Dropped in Silver, checked at every download | Empty | Empty | n/a |
| 18 | `DECIMALS` | `decimals` | integer | Number of decimals of the value | 0 | 0 (dollars), 1 (price index) | 0 |

Table 1 has 17 columns (all except `Sales, price and volume`). Table 2 has 16 columns
(all except `Sales` and `Adjustments`).

### Derived columns added in Silver

| Silver column | Type | Rule |
|---------------|------|------|
| `naics_code` | string | Text between the brackets of `naics_name`, for example `44-45`, `441`, `459A`. This is the join key for industries |
| `value_dollars` | decimal | `value` x 10^`scalar_id`, only when `uom` is Dollars. Null for index rows, because the scalar factor of the price index must not be applied |
| `is_value_missing` | boolean | True when `value` is null |
| `source_table` | string | Product id of the source table: 20100056 or 20100067 |
| `extraction_date` | date | Date of download, taken from the Bronze file metadata |

## 2. Status codes

| Code | Meaning | Value present? | Rows, table 1 | Rows, table 2 |
|------|---------|----------------|---------------|---------------|
| (empty) | No quality code published | Yes | 39,321 | 3,380 |
| A | Excellent quality | Yes | 17,816 | 3,274 |
| B | Very good | Yes | 6,775 | 518 |
| C | Good | Yes | 4,484 | 40 |
| D | Acceptable | Yes | 1,944 | 0 |
| E | Use with caution | Yes | 748 | 0 |
| F | Too unreliable to be published | No | 820 | 0 |
| x | Suppressed for confidentiality | No | 9,148 | 0 |
| .. | Not available for a specific reference period | No | 592 | 0 |

Codes defined in the legend but absent from both files: `...` (not applicable), `p`
(preliminary), `r` (revised), `t` (terminated), `0s` (rounded to zero), `<LOD`
(below limit of detection). Quality codes A to E are published from 2020 and
systematically from 2023, so they are compared across years only from 2023.

## 3. Dimension members

### Geography

| Level | Members, table 1 | Members, table 2 |
|-------|------------------|------------------|
| Country | Canada | Canada |
| Province | 10 | none |
| Territory | 3 | none |
| Census metropolitan area (CMA) | 9: Montréal, Toronto, Vancouver (full history, 117 months); Quebec, Gatineau, Ottawa, Winnipeg, Calgary, Edmonton (from 2019-01, 93 months) | none |

Each CMA has its province as parent. Labels are not stable across languages and
spellings ("Montréal, Quebec"), so geographies are joined on `dguid`.

### Industry (NAICS)

30 members, identical in both tables, with a hierarchy (depth in brackets):

- Retail trade [44-45] (1)
- Nine 3-digit industries (2): 441, 444, 445, 449, 455, 456, 457, 458, 459
- 4-digit industries (3): 4411, 4412, 4413, 4451, 4452, 4453, 4491, 4492, 4581, 4582, 4583, and the Statistics Canada groupings 459A and 459B (children of 459)
- 5-digit industries (4): 44111, 44112, 44511, 44513, 44911, 44912, and cannabis retailers [459993] (child of 459B, from 2018-10)

Industries of different depth are never added together, because the levels are nested.

### Measures

| Source | Measure | Unit | Scope |
|--------|---------|------|-------|
| Table 1 | Total retail sales, unadjusted | Dollars (thousands) | All geographies, 30 industries |
| Table 1 | Total retail sales, seasonally adjusted | Dollars (thousands) | Canada: 30 industries. Other 16 geographies: total retail only. None for the 6 smaller CMAs |
| Table 1 | Retail e-commerce sales, unadjusted and seasonally adjusted | Dollars (thousands) | Canada, total retail only |
| Table 2 | Retail sales in current prices | Dollars (millions) | Canada, 30 industries. Rounded copy of the table 1 seasonally adjusted series |
| Table 2 | Retail sales at 2017 constant prices (Unchained Laspeyres) | Dollars (millions) | Canada, 30 industries |
| Table 2 | Retail sales Chained Fisher volume index (2017 = 100) | Dollars (millions) | Canada, total retail only |
| Table 2 | Fisher Chained Price Index (2017 = 100) | Index | Canada, total retail only |

## 4. Conceptual star schema (to be finalised in Phase 6)

| Table | Grain / key | Main attributes |
|-------|-------------|-----------------|
| `dim_date` | One row per month, 117 months | `date_key` (YYYYMM), `month_start_date`, `year`, `quarter`, `month_number`, `month_name`, `season`, `is_complete_year` |
| `dim_geography` | One row per geography, 23 rows | `geography_key`, `dguid`, `geo_name`, `geo_level` (country, province, territory, CMA), `parent_dguid`, `first_period` |
| `dim_industry` | One row per NAICS member, 30 rows | `industry_key`, `naics_code`, `naics_name`, `level` (1 to 4), `parent_naics_code`, `is_statcan_grouping` |
| `dim_measure` | One row per measure and adjustment | `measure_key`, `measure_name`, `measure_type` (nominal, real, volume, price index), `adjustment`, `uom`, `source_table` |
| `dim_data_quality` | One row per status code | `status_code`, `description`, `has_value`, `is_quality_grade` |
| `fact_retail_sales` | Month x geography x industry x measure (table 1) | `value`, `value_dollars`, `status_code`, `vector`, `extraction_date` |
| `fact_real_sales` | Month x industry x measure, Canada only (table 2) | `value`, `value_dollars`, `status_code`, `vector`, `extraction_date` |

The two fact tables stay separate because their grain differs: table 2 has one
geography and one adjustment. They share `dim_date`, `dim_industry`, `dim_geography`
and `dim_data_quality`.

## 5. Data quality rules verified on the current data

These rules become automated tests in Phases 5 and 7.

| # | Rule | Result on current data |
|---|------|------------------------|
| 1 | Row counts: table 1 has 81,648 rows and 738 series; table 2 has 7,212 rows and 62 series | Verified |
| 2 | (`ref_date`, `vector`) is unique | 0 duplicates in both tables |
| 3 | `value` is empty exactly when `status` is x, F or ".." | Table 1: 10,560 rows, all explained. Table 2: 0 empty values |
| 4 | No negative and no zero value | 0 in both tables |
| 5 | One unit and one scalar factor per measure | Table 1: Dollars, thousands. Table 2: Dollars and Index, millions |
| 6 | Months are continuous within a series | 117 months, except 93 for the 6 smaller CMAs and 96 for cannabis retailers |
| 7 | Provinces and territories add up to Canada within rounding | Seasonally adjusted total, 2026-09: gap of 2 thousand dollars |
| 8 | The nine 3-digit industries add up to the total (constant prices) | 2026-09: gap of 1 million dollars |
| 9 | Table 2 current prices match table 1 seasonally adjusted | 3,489 pairs, largest difference 0.5 million (rounding) |
| 10 | `symbol` and `terminated` are empty | Empty in both tables |

## 6. Known pitfalls

- Labels are unreliable: "Montréal, Quebec" carries an accent on one word only, and the
  label of industry 44511 contains a double space. Join on `dguid` and `naics_code`.
- The scalar factor of the Fisher price index says "millions", but the index is not in
  millions. Apply the scalar factor to dollar series only.
- The Fisher volume series is published in dollars although its title says "index".
- Seasonally adjusted cannabis values before January 2020 are actually unadjusted
  (cube note 3).
- Seasonally adjusted data outside Canada exist for total retail only; the 6 smaller
  CMAs have none.
- Industry values for Nunavut, the Northwest Territories and Yukon are mostly suppressed.
- E-commerce exists for Canada and total retail only, and covers retailers established
  in Canada.
