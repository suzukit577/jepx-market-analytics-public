# Data flow

[日本語](../ja/overview/data-flow.md) · [Documentation](../README.md)

Updated 2026-12-17

## From acquisition to analysis

```mermaid
flowchart TD
  J[JEPX<br/>Market and price sensitivity] --> R[Raw<br/>Original bytes and retrieval records]
  O[OCCTO<br/>Interconnectors, demand and generation] --> R
  W[Japan Meteorological Agency<br/>Tokyo observations] --> R
  F[Ministry of Finance via e-Stat<br/>Fuel imports] --> R
  H[Cabinet Office holidays and JEPX forward exclusions<br/>Fixed market calendar] --> Q
  R --> B[Bronze<br/>Input version, SHA-256 and retrieval time]
  R --> S[Silver<br/>Validated atomic observations]
  B --> S
  C[Configuration<br/>Boundary directions and thresholds] --> Q[Reference]
  S --> G[Gold<br/>Shared joins and aggregates]
  Q --> G
  S --> V[Warehouse validation]
  Q --> V
  G --> V
  V --> P[Atomic publication of validated DuckDB]
  P --> E[Market and fundamentals EDA]
  P --> M[Day-ahead forecasts<br/>Naive, Ridge, LightGBM and MLP]
  P --> T[Persistent homology<br/>4 applications]
  P --> K[Risk<br/>VaR tests and 5 daily state models]
  E --> A[Versioned analysis artifacts]
  M --> A
  T --> A
  K --> A
  P --> Z[9-area comparison]
  M --> Z
  K --> Z
  Z --> A
  A --> I[Local experiment registry<br/>Hash checks and search]
  I --> Y[Run list and common metric comparisons]
  A --> D[Reports, static dashboard and public figures]
```

[Medallion architecture](../design/medallion-architecture.md) specifies responsibilities and checks for Raw, Bronze, Silver, Reference and Gold. Keep original CSVs, DuckDB and run artifacts out of Git. Retain retrieval and transformation code, fixed settings, aggregates and input hashes in the public repository.

Keep each run’s analysis artifacts unchanged. Rebuild the local experiment registry as a searchable index of their manifests, settings, environments and summaries. This registry manages outputs after analysis, outside the market data transformation layers. [Experiment artifacts and registry](../design/experiment-management.md) describes status checks, the grain of its 4 tables, metric comparisons and Git exclusions.

## Two warehouses

The core warehouse and the fundamentals extension serve separate purposes.

| Location | Inputs | Purpose |
| --- | --- | --- |
| `data/public-warehouse/market.duckdb` | JEPX market and price sensitivity data, OCCTO interconnectors | Shortest route to reproducing market structure, baseline EDA, TDA and risk |
| `data/fundamentals-warehouse/market.duckdb` | Core database plus OCCTO demand and generation, weather agency and finance ministry data | Fundamentals EDA and additional forecast features |

To build the extension, copy the checked core database into a new run directory and add Silver and Gold relations. Replace the routine database only after the core and extension checks pass. Most of the roughly 710 MB extended database consists of about 5.92 million unit-level generation rows. A personal computer can rebuild the full data set.

## Main transformations

| Input | Silver | Gold |
| --- | --- | --- |
| JEPX day-ahead market | Half-hour delivery interval, price, bid and cleared volumes | Reshape the 9 areas into long format and aggregate daily |
| JEPX price sensitivity | Reference price and hypothetical prices by volume change | Compute responses relative to the reference price in the same file |
| OCCTO interconnectors | Scheduled and actual 5-minute flows, capacity and remaining capacity | Aggregate to half-hours, align directions, join congestion and spreads |
| OCCTO demand | Hourly energy in Tokyo | Map to both half-hours in that hour |
| OCCTO generation by unit | Facility, half-hour, fuel, output and update time | Aggregate by Tokyo fuel type and retain reporting and missing counts |
| Weather agency observations | Tokyo hourly observations and quality information | Match interval end times to market intervals |
| Ministry of Finance trade statistics | Monthly quantities and values of coal, crude oil and LNG | Join national CIF import unit price proxies to monthly Tokyo prices |

Exclude daily demand summary rows, zero placeholders for unpublished fuel months and interconnector records of uncertain direction from atomic observations. Keep blank generation records separate from zero. Where isolated weather gaps are interpolated in historical lags for forecasting, confine interpolation to model inputs.

## Analysis paths

```mermaid
flowchart LR
  G[Gold] --> E1[Price distribution, seasonality and correlation]
  G --> E2[Demand, weather, generation and fuel EDA]
  G --> X[Lags and moving summaries through the preceding day]
  X --> N[Naive, Ridge, LightGBM and MLP]
  G --> PH1[Daily curves, cubical H0]
  G --> PH2[Delay embedding, Rips H1]
  G --> PH3[9-area correlations, Rips H0]
  PH1 --> AB[Incremental predictive value]
  G --> L[Linear loss from the daily change in the same interval]
  L --> BT[365-day rolling VaR]
  BT --> TEST[Kupiec and Christoffersen]
  G --> PATH[Next-day curves<br/>Daily resampling, Gaussian factors and daily OU]
  PATH --> SCENARIO[Curve comparison calibrated on the full sample]
  PATH --> PATHBT[Recalibration in a 365-day window for each test day]
  PATHBT --> TAIL[Cumulative-loss VaR exceedances and coverage over 48 intervals]
```

For each of 9 areas, the market baseline uses only the local price, system price, cleared volume and shared calendar. The calendar distinguishes weekends, Cabinet Office holidays, their union and JEPX daytime forward delivery eligibility. Only demand-related calendar fields known before the target day enter spot forecasts. Apply identical time splits and features across areas without Tokyo-specific fundamentals. The separate fundamentals comparison adds demand and weather lagged at least 2 days and generation lagged at least 3 days. Actual congestion, same-day observations and same-month fuel imports are unknown at the forecast origin.

Topological data analysis (TDA) distinguishes daily curves, delay embeddings, forecast features and area correlations by input, filtration and homology degree. Keep the resulting PH measures separate.

Risk follows 2 paths. Rolling VaR estimates loss from changes relative to the same interval yesterday using only the preceding 365 days, then backtests against realized outcomes. Curve scenarios estimate 48-dimensional daily changes from the same window and generate all 48 next-day prices jointly using multiplicative, additive or EWMA resampling, Gaussian factors or daily OU by interval. Across 368 daily origins, compare the methods on VaR and expected shortfall of cumulative next-day cost and coverage by interval. This path excludes multi-day surfaces and forward curves.

## Timestamps and information availability

Distinguish delivery, provider update, retrieval and analysis timestamps. When publication time is missing, retrieval time cannot establish historical availability.

Let $\mathcal T\subseteq\mathbb Z$ be the set of delivery intervals and $\mathcal A$ the set of areas. The spread between the price in area $a\in\mathcal A$ and the system price is

```math
p_{a,t},p_{\mathrm{system},t},b_{a,t}\in\mathbb R,
\qquad
b_{a,t}=p_{a,t}-p_{\mathrm{system},t},
\qquad
(a,t)\in\mathcal A\times\mathcal T.
```

Define the subset of intervals with an observation in the matching interval one day earlier.

```math
\mathcal T_\Delta
=
\{t\in\mathcal T\mid t-48\in\mathcal T\}
\subseteq
\mathcal T.
```

For any market factor $f_t\in\mathbb R$ the difference $\Delta f_t=f_t-f_{t-48}$ measures the day-over-day change. Exclude comparisons with missing references without interpolating from adjacent intervals.

If historical publication vintages cannot be reconstructed, restrict the latest available values to retrospective analysis. For each prospective forecasting input, determine whether a lag suffices or an archive by publication time is necessary.

## Presentation and APIs

The [core catalog](../results/data-catalog-v1.en.md) and [fundamentals catalog](../results/fundamentals-data-catalog-v1.en.md) expose relations, counts, dates and columns on GitHub without distributing the databases. Connect locally to the DuckDB UI in read-only mode.

Generate the static dashboard and README SVGs from recorded JSON. The dashboard also reads the data eligibility register at build time and contacts neither an analysis API nor providers during viewing. Reproducible personal analysis currently has no external clients needing a stable service interface, so there is no REST API. If external users, authentication, service levels or online predictions become necessary, define an API contract separately from the CLI and internal functions.
