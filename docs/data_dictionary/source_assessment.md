# Source Assessment

Assessment of the Statistics Canada tables considered for the Canadian Retail
Intelligence Platform. Everything in this document is verified on the Statistics
Canada website, in the cube metadata or in the downloaded data files
(see `notebooks/01_data_exploration.ipynb` and
`notebooks/01b_price_volume_exploration.ipynb`), not assumed.
Items marked "to verify" are still open.

Assessment date: 2026-12-16

## Project conventions

- **Language:** the whole project (documents, code, outputs) is in English. The
  English CSV export is used as the source file.
- **Join keys:** tables are joined on language-independent keys (`dguid`,
  `vector`, `coordinate`, NAICS code), never on labels. Labels are only used for
  display. Example of why: the English file writes "Montréal, Quebec" with an
  accent on Montréal but none on Quebec.
- **Bronze layer:** the downloaded file is stored untouched, with its download date.

## Table 1: 20-10-0056-01

### Table description

| Item | Value |
|------|-------|
| Title | Monthly retail trade sales by province and territory (x 1,000) |
| Product ID | 20100056 (replaces table 20-10-0008, cube note 1) |
| Cube status | Active, still updated |
| Frequency | Monthly |
| First period | 2017-01 |
| Last period | 2026-09 (release of 2026-11-20) |
| Distinct periods | 117 |
| Dimensions | 4: Geography, NAICS industry, Sales, Adjustments |
| Geography | 23 members: Canada, 10 provinces, 3 territories, 9 CMAs (Montréal, Quebec, Gatineau, Toronto, Ottawa, Winnipeg, Calgary, Edmonton, Vancouver); each CMA has its province as parent |
| Industry (NAICS) | 30 members, hierarchy of up to 4 levels (44-45, then 3-digit, 4-digit and 5/6-digit codes); includes Statistics Canada groupings 459A and 459B |
| Sales | 2 members: total retail sales; retail e-commerce sales (child of total retail sales) |
| Adjustments | 2 members: unadjusted, seasonally adjusted |
| Unit | Dollars, scalar factor "thousands" (one unit and one scalar factor in the whole file) |
| Decimals | 0 |

### Data file

| Item | Value |
|------|-------|
| File | `data/bronze/20100056.csv` (English export, about 16.6 MB) |
| Rows | 81,648 data rows, 17 columns |
| Format | Comma separated, quoted values, UTF-8 |
| Distinct series (`vector`) | 738 |

Columns (English export), in file order:
`REF_DATE`, `GEO`, `DGUID`, `North American Industry Classification System (NAICS)`,
`Sales`, `Adjustments`, `UOM`, `UOM_ID`, `SCALAR_FACTOR`, `SCALAR_ID`, `VECTOR`,
`COORDINATE`, `VALUE`, `STATUS`, `SYMBOL`, `TERMINATED`, `DECIMALS`.

- `VECTOR` is the unique series identifier.
- `COORDINATE` has 4 parts: geography member id, industry member id, sales member id,
  adjustment member id. Example: `1.14.1.1` is Canada, industry member 14, total
  retail sales, unadjusted. Sales id `2` is e-commerce; adjustment id `2` is
  seasonally adjusted.
- `SYMBOL` and `TERMINATED` are empty in all 81,648 rows.
- `STATUS` carries the quality or availability code (values below).

### Series structure

| Geography group | Series per geography | Months per series | Content |
|-----------------|----------------------|-------------------|---------|
| Canada | 62 | 117 (cannabis: 96) | 30 industries unadjusted, 30 industries seasonally adjusted, plus e-commerce (unadjusted and seasonally adjusted) |
| 13 provinces and territories, Montréal, Toronto, Vancouver | 31 | 117 (cannabis: 96) | 30 industries unadjusted, plus total retail (44-45) seasonally adjusted |
| 6 smaller CMAs (Quebec, Gatineau, Ottawa, Winnipeg, Calgary, Edmonton) | 30 | 93 | 30 industries unadjusted only; history starts in 2019-01 |

Check: 62 + 16 x 31 + 6 x 30 = 738 series. Rows per geography: Canada 7,212; the 16
geographies of the second group 3,606 each; the 6 smaller CMAs 2,790 each (30 x 93);
total 81,648.

The series counts per group match the structure above. Verified: outside Canada, the
only seasonally adjusted series is total retail trade [44-45].

The 6 smaller CMAs: all 180 series have 93 months, from 2019-01 to 2026-09 (no gaps,
verified). Their history starts 24 months later than the other geographies.

### Status codes

| STATUS | Rows | Meaning |
|--------|------|---------|
| (empty) | 39,321 | Value present, no quality code published |
| A | 17,816 | Excellent quality |
| B | 6,775 | Very good |
| C | 4,484 | Good |
| D | 1,944 | Acceptable |
| E | 748 | Use with caution |
| F | 820 | Too unreliable to be published (value empty) |
| x | 9,148 | Confidential (value empty) |
| .. | 592 | Not available for a specific reference period (value empty) |

Legend also contains `p` (provisional), `r` (revised), `t` (terminated), `<LDD`, `0s`
and `...`; these codes do not appear in this file.

Quality codes by year:

- 2017 to 2019: quality codes A to E are not published; the only codes present are
  x, F and "..".
- 2020 to 2022: codes A to E appear progressively; most values still have an empty `STATUS`.
- From 2023: every published value carries a code (A to E); no empty `STATUS` remains.
- Quality indicators are therefore comparable only from 2023.
- x and F occur in every year. ".." occurs in every year except 2022.

### Missing values

- 10,560 rows have an empty `VALUE`. This equals exactly x (9,148) + F (820) + .. (592).
- No row has a value together with a status of x, F or "..".
- No duplicated (`REF_DATE`, `VECTOR`) pair, no negative value and no zero value.

| Status | Rows | Series | Geographies | Industries | First period | Last period |
|--------|------|--------|-------------|------------|--------------|-------------|
| .. | 592 | 14 | 3 | 12 | 2017-06 | 2026-09 |
| F | 820 | 70 | 19 | 15 | 2017-01 | 2026-09 |
| x | 9,148 | 141 | 15 | 29 | 2017-01 | 2026-09 |

Geographies most affected (each geography has 3,606 rows):

| Geography | x | .. | Share of rows without a value (x + ..) |
|-----------|---|----|-----------------------------------------|
| Nunavut | 2,428 | 502 | about 81% |
| Northwest Territories | 2,384 | 45 | about 67% |
| Yukon | 2,143 | 45 | about 61% |
| Prince Edward Island | 899 | 0 | about 25% |

Industry-level analysis for the three territories is therefore mostly unavailable.

### Seasonal adjustment coverage

- 5,478 seasonally adjusted rows out of 81,648 (about 7%).
- Canada: all 30 industries are available seasonally adjusted.
- The 16 other geographies with seasonally adjusted data (13 provinces and territories,
  Montréal, Toronto, Vancouver): only total retail trade [44-45].
- The 6 smaller CMAs: no seasonally adjusted data.
- Consequence: month-over-month growth (seasonally adjusted data only) exists for
  Canada by industry, and for total retail by province, territory and the 3 large CMAs.
  Year-over-year growth can be computed everywhere on unadjusted data.

### E-commerce coverage

- 234 rows = 117 months x 2 adjustments.
- Only Canada and only retail trade [44-45]: no province, no CMA, no other industry.
- Cube note 4: e-commerce covers only online sales by retailers established in
  Canada; purchases from foreign retailers are excluded.
- E-commerce share of total retail sales, Canada, seasonally adjusted, 2026-09: 7.55%
  (last six months: 7.10%, 7.05%, 7.69%, 7.63%, 7.62%, 7.55%, from April to September 2026).
- Visible breaks in the Canada e-commerce series (seasonally adjusted): March 2020
  (+20.7%), April 2020 (+52.7%), January 2021 (+21.2%) and January 2024 (+24.8%).
- In the unadjusted series, the largest monthly increases are April 2020 (+59.6%),
  November 2017 (+41.5%), March 2020 (+40.9%) and November 2018 (+40.8%). The two
  Novembers reflect seasonality, not a break.
- The cube notes do not explain the breaks; to investigate in the analysis phase.

### Industry notes

- NAICS levels are nested: summing all industries double counts. The industry
  dimension needs a level attribute and a parent link.
- Cannabis retailers [459993]: series starts in 2018-10 (2,286 rows). In the 6 smaller
  CMAs it starts with the rest of their history, in 2019-01. Cube note 3: before
  January 2020, values labelled seasonally adjusted for this industry are actually
  unadjusted.

### Consistency checks

- Total retail, seasonally adjusted, 2026-09: Canada 75,311,406; sum of the 13
  provinces and territories 75,311,408; gap of 2 (thousand dollars), caused by rounding.
  Provincial market shares will therefore add up to 100% within rounding.
- The values of the data file match the values displayed on the website (for example
  Canada, 2017-01, e-commerce, seasonally adjusted: 1,236,885).

## Table 2: 20-10-0067-01

### Table description

| Item | Value |
|------|-------|
| Title | Monthly retail sales, price, and volume, seasonally adjusted (x 1,000,000) |
| Product ID | 20100067 |
| Frequency | Monthly |
| First period | 2017-01 |
| Last period | 2026-09 |
| Distinct periods | 117, no missing month |
| Dimensions in the file | 2: NAICS industry, Sales / price / volume (no Adjustments column: the whole table is seasonally adjusted, as its title states) |
| Geography | 1 member: Canada (DGUID 2021A000011124). No province, territory or CMA |
| Industry (NAICS) | 30 members, the same 30 codes as table 1 (verified on codes) |
| Measures | 4 members (see below) |
| Unit | Dollars (7,095 rows) and Index (117 rows); scalar factor "millions" |
| Decimals | 0 for dollar series, 1 for the price index |

### Data file

| Item | Value |
|------|-------|
| File | `data/bronze/20100067.csv` (English export, about 1.5 MB) |
| Rows | 7,212 data rows, 16 columns (same as table 1 without `Adjustments`) |
| Distinct series (`vector`) | 62 |
| Coordinate | 3 parts: geography, industry, measure |

### Measures (Sales, price and volume)

| Measure | Series | Rows | Unit | Scope |
|---------|--------|------|------|-------|
| Retail sales in current prices | 30 | 3,489 | Dollars (millions) | 30 industries |
| Retail sales at 2017 constant prices (Unchained Laspeyres Index) | 30 | 3,489 | Dollars (millions) | 30 industries |
| Retail sales Chained Fisher volume index (scaled to equal 100 in 2017) | 1 | 117 | Dollars (millions) | Total retail [44-45] only |
| Fisher Chained Price Index (scaled to equal 100 in 2017) | 1 | 117 | Index | Total retail [44-45] only |

Check: 4 series for [44-45] + 2 series x 29 other industries = 62 series. Cannabis
retailers [459993] has 96 months (from 2018-10), hence 7,254 - 42 = 7,212 rows.

Observation: the volume series is published in dollars, although its title says
"index". For 2017-01 its value equals the constant-price value (50,138 million).
To verify in the cube notes.

### Status codes and missing values

- Codes present: A, B and C only. None of x, F or ".." appears.
- No empty `VALUE`. No duplicated (`REF_DATE`, `VECTOR`) pair, no negative, no zero value.
- `SYMBOL` and `TERMINATED` are empty in all rows.
- Quality codes by year follow the same pattern as table 1: no code before 2020,
  partial coverage from 2020 to 2022, every value coded from 2023.

### Consistency checks

- Additivity of the constant-price series (Canada, 2026-09): total retail 62,057;
  sum of the nine 3-digit industries 62,056; gap of 1 (million dollars), caused by
  rounding. Constant-price industry values can therefore be added and used for
  real market shares.
- Constant-price total versus table 1 (nominal, seasonally adjusted, converted to
  millions), annual averages of the monthly ratio nominal / constant:

| Year | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 (Jan-Sep) |
|------|------|------|------|------|------|------|------|------|------|----------------|
| Ratio | 1.000 | 1.019 | 1.032 | 1.033 | 1.065 | 1.146 | 1.144 | 1.150 | 1.170 | 1.201 |

  The ratio equals 1.000 in the base year 2017, as expected. It is an implied price
  index; the official Fisher price index is compared with it in the notebook (section 5).
- The table 2 "current prices" series for Canada total, 2017-01 (50,417 million)
  matches table 1 seasonally adjusted (50,417,235 thousand). The full comparison
  over all months and industries is in section 5 of the notebook (to verify).

### Open points for table 2 (to verify)

- Cube notes, in particular the note on the Unchained Laspeyres index, and the exact
  definition of the Fisher series: read `data/bronze/20100067_MetaData.csv`.
- Section 5 of the notebook: full match with table 1 and comparison with the Fisher
  price index.

## Tables 20-10-0056-02 and 20-10-0056-03

| Table ID | Exists? | Title | Content |
|----------|---------|-------|---------|
| 20-10-0056-02 | Not confirmed | n/a | Not needed |
| 20-10-0056-03 | Not confirmed | n/a | Not needed |

Where are e-commerce sales published?
- In table 20-10-0056-01, as a member of the "Sales" dimension (Canada, NAICS 44-45 only).
  Industry sales are in the same table, so no separate table is needed.

## Compatibility between tables

Tables 20-10-0056-01 (table 1) and 20-10-0067-01 (table 2).

| Question | Answer |
|----------|--------|
| Same time coverage? | Yes: 117 months, 2017-01 to 2026-09, identical in both |
| Same geography? | No: table 2 covers Canada only (1 of 23 geographies). Real analysis is national |
| Same industry classification? | Yes: the same 30 NAICS codes |
| Same adjustment type? | Partly: table 2 is seasonally adjusted only; it is compared with the seasonally adjusted series of table 1 |
| Same unit? | No: table 1 is in thousands of dollars, table 2 in millions of dollars (and an index). Converted in Silver |
| Can they be joined? On which keys? | Yes, on `dguid` + NAICS code + `ref_date`, after filtering table 1 on total retail sales and seasonally adjusted. Vectors differ and are not shared |

## Decisions

1. The project is written in English; sources are downloaded in English.
2. Joins use `dguid`, `vector`, `coordinate` and NAICS codes, not labels.
3. Bronze keeps the file untouched, including empty values and status codes.
4. Silver keeps `status` as its own column, converts `value` to a number and leaves it
   null when the status is x, F or "..". Values are never imputed.
5. `symbol` and `terminated` are empty in this release: they are dropped in Silver but
   checked again at every new download.
6. E-commerce analysis is national only (Canada, total retail), as the data show.
7. Seasonal adjustment limits month-over-month growth as described above.
8. Cannabis retailers are not used in seasonally adjusted comparisons before January 2020.
9. Industry-level analysis of Nunavut, the Northwest Territories and Yukon is not
   reliable (most values are confidential or unavailable); territories are analysed at
   total retail level.
10. `dim_industry` gets a level attribute and a parent link; market shares by industry
    are computed only between industries of the same level.
11. Analyses comparing the 6 smaller CMAs with other geographies use only the months
    they have in common (2019-01 to 2026-09).
12. Quality-code indicators are used only from 2023 onward.
13. Real (inflation-adjusted) analysis is national (Canada) and seasonally adjusted only,
    from table 20-10-0067-01. No real series exist by province.
14. Nominal and real series are never mixed in the same indicator. Real growth uses the
    seasonally adjusted real series; the matching nominal comparison uses the
    seasonally adjusted series of table 1.
15. Table 2 keeps its own grain (month x industry x measure, Canada only) and is not
    forced into the main sales fact table. The final modelling choice is made in Phase 6.
16. Both real measures are kept. Intended use, to confirm with the cube notes: the
    constant-price series (additive) for industry contributions and real market shares;
    the Fisher chained volume and price indexes (total retail only) for growth and
    prices of the total.
17. Silver converts values to a common unit (dollars) using the scalar factor, so that
    tables 1 and 2 can be compared. The original unit and scalar columns are kept.
