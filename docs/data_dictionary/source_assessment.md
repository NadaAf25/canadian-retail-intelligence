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

Legend also contains `p` (provisional), `r` (revised), `t` (terminated), `<LOD`, `0s`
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
| Product ID | 20100067 (replaces table 20-10-0078, cube note 1) |
| Cube status | Active (current) |
| Survey | Retail Trade Survey (Monthly), survey code 2406 |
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

Observations:

- The volume series is published in dollars, although its title says "index". For
  2017-01 its value equals the constant-price value (50,138 million).
- The price index has unit "Index" but still carries the scalar factor "millions"
  (example: 100.6 in 2017-01). The scalar factor must therefore be applied to
  dollar series only, never to the index.
- Cube notes (verified in `20100067_MetaData.csv`): note 2 says only "Compiled using
  Laspeyres index formula" and is attached to the constant-price member. The two
  Fisher members have no note and no definition: they are described by their titles
  only.

### Cube notes and hierarchy (verified in the cube metadata)

- Cube note 1: the table replaces 20-10-0078. No correction is listed for the cube.
- Member note 3 (cannabis retailers [459993]): before January 2020 the data for this
  industry are presented in an unadjusted form, because the seasonal pattern was still
  developing. Same note as in table 1, so real series for cannabis before 2020 are
  not seasonally adjusted either.
- Member note 4 (459A and 459B): the code is an aggregation of NAICS industries defined
  by the Monthly Retail Trade Survey, not a standard NAICS code.
- Industry hierarchy (parent links): 44-45 is the root; the nine 3-digit industries
  (441, 444, 445, 449, 455, 456, 457, 458, 459) are its children; 4-digit and 5-digit
  industries follow the NAICS nesting. 459A and 459B are children of 459, and cannabis
  retailers [459993] is a child of 459B. Hierarchy depth: 44-45 = 1, 441 = 2, 4411 = 3,
  44111 = 4, 459A and 459B = 3, 459993 = 4.
- Coordinate of table 2: geography id, industry id, measure id (1 current prices,
  2 Fisher volume index, 3 Fisher price index, 4 constant prices). Example: `1.1.4` is
  Canada, total retail, constant prices.
- Symbol legend: same as table 1 (A to F, x, "..", "...", p, r, t, 0s, <LOD).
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
  index (nominal divided by a fixed-base volume).
- Table 2 "current prices" versus table 1 (Canada, seasonally adjusted, total retail
  sales, converted to millions): 3,489 matching (month, industry) pairs, none missing
  on either side. The largest absolute difference is 0.5 million dollars, which is
  rounding (table 2 is rounded to millions). The table 2 current-price series is
  therefore a rounded copy of the table 1 seasonally adjusted series.
- Implied price index versus the official Fisher price index (2017 = 100), annual
  averages:

| Year | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 (Jan-Sep) |
|------|------|------|------|------|------|------|------|------|------|----------------|
| Implied (nominal / constant) | 100.0 | 101.9 | 103.2 | 103.3 | 106.5 | 114.6 | 114.4 | 115.0 | 117.0 | 120.1 |
| Fisher price index | 100.0 | 102.0 | 103.2 | 103.4 | 106.7 | 115.1 | 115.1 | 115.9 | 118.0 | 121.3 |

  The two indexes agree in 2017 to 2021 and drift apart slowly afterwards (1.2 points
  in 2026). The Fisher index is slightly higher, which is consistent with how the two
  index formulas relate (an implied index of this type usually sits below a Fisher index).
- Real growth of total retail, annual change of the yearly average (%), constant-price
  Laspeyres series versus Fisher chained volume:

| Year | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 (Jan-Sep average) |
|------|------|------|------|------|------|------|------|------|------------------------|
| Laspeyres | 1.79 | 0.66 | -1.09 | 8.61 | 0.69 | 2.04 | 2.19 | 1.89 | 1.79 |
| Fisher | 1.75 | 0.67 | -1.19 | 8.61 | 0.34 | 1.94 | 1.97 | 1.84 | 1.66 |

  Laspeyres growth is higher than Fisher growth in 7 of 9 years (equal in 2021, 0.01
  point lower in 2019). From 2017 to the 2026 average the cumulative real growth is
  +19.9% (Laspeyres) versus +18.7% (Fisher). The choice of measure matters for the
  growth of the total (see decisions 16 and 18).

### Open points for table 2

- The Fisher series have no definition in the cube notes. Their method is only known
  from their titles. If needed, check the methodology of survey 2406 on the Statistics
  Canada website.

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
8. Cannabis retailers are not used in seasonally adjusted comparisons, nominal or real,
    before January 2020 (cube note 3, tables 1 and 2).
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
16. Both real measures are kept in Bronze and Silver. The constant-price Laspeyres
    series (additive) is used for industry contributions and real market shares. The
    Fisher chained volume and price indexes (total retail only) are used for the real
    growth and the price level of the total.
17. Silver converts values to a common unit (dollars) using the scalar factor, so that
    tables 1 and 2 can be compared. The original unit and scalar columns are kept.
18. Real growth of total retail uses the Fisher chained volume series, not the fixed-base
    Laspeyres series. The Fisher series updates its weights and the data show the
    Laspeyres series growing slightly faster in most years (+1.2 points cumulative by 2026).
    This choice rests on index-number properties; the cube notes give no guidance.
    Industry-level real growth can only use the Laspeyres series, which is stated
    wherever it is shown.
19. Silver applies the scalar factor only to rows whose unit is Dollars. The Fisher price
    index (unit Index) carries a scalar factor but is not scaled.
20. The table 2 current-price series is not loaded as a source of nominal sales. Nominal
    sales come from table 1 (thousands, not rounded). The table 2 series is kept as a
    reconciliation test: the absolute difference with table 1 must not exceed 0.5 million.
