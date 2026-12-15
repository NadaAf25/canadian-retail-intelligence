# Source Assessment

Assessment of the Statistics Canada tables considered for the Canadian Retail
Intelligence Platform. Everything in this document is verified directly on the
Statistics Canada website, in the downloaded cube metadata or in the data file,
not assumed. Items marked "to verify" are still open.

Assessment date: 2026-12-15

## Table 1: 20-10-0056-01

| Item | Value |
|------|-------|
| Title | Ventes mensuelles du commerce de détail par province et territoire (x 1 000) |
| Product ID | 20100056 (replaces table 20-10-0008, note 1) |
| Cube status | Active, still updated |
| Frequency | Monthly |
| First period | 2017-01 |
| Last period | 2026-09 (release of 2026-11-20) |
| Number of dimensions | 4: Geography, NAICS industry, Sales, Adjustments |
| Geography | 23 members: Canada, 10 provinces, 3 territories, 9 CMAs (Montréal, Québec, Gatineau, Toronto, Ottawa, Winnipeg, Calgary, Edmonton, Vancouver); each CMA has its province as parent |
| Industry (NAICS) | 30 members, hierarchy of up to 4 levels (44-45, then 3-digit, 4-digit, 5/6-digit codes); includes Statistics Canada groupings 459A and 459B |
| Sales | 2 members: total retail sales; retail e-commerce sales (child of total retail sales) |
| Seasonal adjustment | 2 members: not seasonally adjusted, seasonally adjusted |
| Unit and scalar factor | Dollars, scalar factor "milliers" (thousands), confirmed in the data file |
| Status and quality symbols | A to F (quality), .. (unavailable), x (confidential), p (provisional), r (revised), t (terminated), <LDD, 0s, ... |
| Data file | 81,648 data rows, 17 columns, semicolon separated, UTF-8, quoted values, French column names |
| Contains e-commerce? | Yes, as a member of the "Ventes" dimension (not a separate table) |

Columns of the data file (French export):
PÉRIODE DE RÉFÉRENCE, GÉO, DGUID, Système de classification des industries de
l'Amérique du Nord (SCIAN), Ventes, Ajustements, UNITÉ DE MESURE, IDENTIFICATEUR
D'UNITÉ DE MESURE, FACTEUR SCALAIRE, IDENTIFICATEUR SCALAIRE, VECTEUR,
COORDONNÉES, VALEUR, STATUS, SYMBOLE, TERMINÉ, DÉCIMALES.

Observations:
- The web page shows a filtered view; the full table contains many more dimension members than displayed.
- Quality symbol and value are separate columns in the data file (STATUS, VALEUR). STATUS and SYMBOLE are empty for early rows such as 2017-01 (to verify across the whole file).
- COORDONNÉES encodes the series as Geography.Industry.Sales.Adjustment member IDs (for example 1.14.1.1 is Canada, NAICS 4453, total sales, not seasonally adjusted). VECTEUR is the unique series identifier.
- The sum of provinces and territories matches Canada within 2 (thousand dollars) for September 2026 (total retail sales, seasonally adjusted).
- NAICS levels are nested: summing all industries would double count. The industry dimension needs a level attribute and a parent link.
- The cube is sparse: about 167,000 rows would exist if every combination were present, against 81,648 in the file.
- E-commerce (seasonally adjusted, NAICS 44-45) is shown for Canada only on the web page: all provinces and territories show ".." for every month from 2017-01 to 2026-09. In the sample of the data file, e-commerce rows exist only for NAICS 44-45. Other industries and CMAs to verify.
- Note 4: e-commerce covers only online sales by retailers established in Canada; purchases from foreign retailers are excluded.
- Note 3: for cannabis retailers [459993], data before January 2020 labelled seasonally adjusted are actually not seasonally adjusted. Start date of this series to verify.
- Quality symbols (A/B/C) are absent for 2017-2019 e-commerce values on the web page and present from 2020.
- Visible breaks in the Canada e-commerce series (seasonally adjusted): April 2020 (+53% vs March 2020) and January 2024 (+25% vs December 2023). The table notes do not explain them; to investigate.
- The legend includes provisional (p) and revised (r) symbols, so recent values can be revised between releases. Each extraction must be stored with its download date.
- E-commerce share of total retail sales, Canada, September 2026 (seasonally adjusted): about 7.5% (5,682,489 / 75,311,406).

## Table 2: 20-10-0067-01

| Item | Value |
|------|-------|
| Title | to verify |
| Frequency | to verify |
| First period | to verify |
| Last period | to verify |
| Geography values | to verify |
| Industry (NAICS) values | to verify |
| Seasonal adjustment | to verify |
| Unit and scalar factor | to verify |
| Status and quality symbols | to verify |
| Contains e-commerce? | to verify |

Observations:
- Not assessed yet.

## Tables 20-10-0056-02 and 20-10-0056-03 (to verify)

| Table ID | Exists? | Title | Content |
|----------|---------|-------|---------|
| 20-10-0056-02 | to verify | | |
| 20-10-0056-03 | to verify | | |

Where are e-commerce sales published?
- In table 20-10-0056-01, as a member of the "Ventes" dimension (NAICS 44-45, Canada, in the data checked so far).

## Compatibility Between Tables

| Question | Answer |
|----------|--------|
| Same time coverage? | to verify |
| Same geography? | to verify |
| Same industry classification? | to verify |
| Same adjustment type? | to verify |
| Same unit? | to verify |
| Can they be joined? On which keys? | to verify |

## Decisions

- E-commerce analysis will be limited to the national level unless other geographies or industries are confirmed to have data.
- Seasonally adjusted series are not used for cannabis retailers before 2020.