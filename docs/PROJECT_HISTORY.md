# Project history

[日本語](ja/PROJECT_HISTORY.md) · [Documentation](README.md)

Updated 2026-10-16

This account of development before publication focuses on the goals, design changes and decisions that shaped the current implementation.

## Original goals

The project initially covered data collection, price forecasting, risk measurement and an API for Japan’s electricity market. The idea was to collect JEPX day-ahead prices and fundamentals such as supply, demand and generation outages, then check the results regularly.

Obtaining a consistent series of an individual operator’s demand, generation, contracts, costs, operating constraints and hedges proved impractical for an independent project. A profit and loss analysis would have blurred the distinction between published observations and assumptions. The analysis now covers information observable from outside a market participant’s business.

## Development milestones

### Data collection and storage

The ingestion pipeline downloads, validates and versions data from the JEPX day-ahead market, HJKS, OCCTO (interconnectors, demand and unit-level generation), Japan Meteorological Agency observations and Ministry of Finance trade statistics. It records the period, input hashes, retrieval history and settings needed to repeat each analysis. The pipeline also supports Tokyo supply and demand data, which the public analysis excludes because of the provider’s terms.

DuckDB stores input versions and provenance in Bronze, validated records in Silver, directions, mappings and thresholds in Reference, and joins and aggregates for analysis in Gold. Raw retains the original bytes. Checks between layers cover format, row counts, dates, time resolution, gaps, duplicates and lineage. Only a validated build atomically replaces the database used for routine queries. Source files, databases and run artifacts stay outside Git. The code and configuration describe how to rebuild them.

### Revising the scope and defining risk

The project narrowed its focus from operator forecasting and risk management to market data with identifiable sources and verifiable terms for public use. It adopted the name JEPX Market Analytics and focused on prices, trading volumes and area spreads.

A 1 MWh purchase in Tokyo serves as a unit exposure for comparing methods. It represents no particular operator’s position. Historical simulation, variance–covariance and Gaussian Monte Carlo use the same loss series to isolate the effect of distributional assumptions.

### Market structure in public data

New DuckDB views align JEPX price sensitivity and OCCTO interconnector flows at 30-minute intervals. Published settings fix the direction of each interconnector and fence. Actual flows and scheduled market allocations are separate. The congestion calculation reconstructs available capacity after margin deductions from scheduled flow and remaining capacity in the same direction. Before publication, the project removed URLs, commands and settings for operator-specific inputs that did not meet the publication criteria.

The analysis compares congestion, directional area spreads and sensitivity to an additional 1,000 MW across 13 boundaries. It records the results in summary JSON, CSV by boundary and technical reports. The static dashboard was redesigned to display these results in place of development progress.

### Exploratory analysis and day-ahead forecasts

Exploratory analyses use the public DuckDB build to calculate Tokyo price distributions, seasonality, autocorrelation, spike intervals and correlations across nine areas. A Markdown catalog describes the structure without committing the data. The official DuckDB UI attaches the market database read-only from a separate catalog.

Day-ahead forecasts compare previous-day, previous-week and same-weekday median baselines with Ridge, LightGBM and a fully connected neural network (MLP) on the same chronological splits. Paired runs of Ridge and LightGBM test features from persistent homology (PH) of the preceding 30 daily market states. A further comparison fits all three learned models over the period covered by public fundamentals, with and without lagged demand, weather and generation. Ripser.py handles the topology calculations. HomCloud remains an option if interpretation requires persistence images or optimal cycles.

Earlier experiments also implemented CatBoost, GRU, TCN and Transformer candidates. CatBoost tested much the same gradient-boosted tree hypothesis as LightGBM on these numerical features, so the public comparison kept one of the two. This decision establishes no superiority for LightGBM. The MLP represents neural networks. The priority is to repeat the same comparisons across nine areas and multiple forecast origins. Revisiting sequence models would require a specific hypothesis and a repeated evaluation design. Their effectiveness in general remains open.


### Comparing and displaying results across nine areas

To limit extrapolation from Tokyo, each area uses the same market-history forecast design and rolling VaR for a 1 MWh purchase. All nine areas use the three simple baselines, Ridge, LightGBM and the MLP. Demand, generation and weather inputs are confined to the Tokyo case study, which matches their coverage.

A selector in the static dashboard displays the saved forecast and risk results for each area. The first charts used HTML, CSS and SVG alone. As the analyses grew, Matplotlib began generating SVGs from saved JSON, and the dashboard adopted a bundled copy of Plotly for interactive charts. The README and dashboard draw on the same machine-readable results.

### Uses of persistent homology

The first forecast comparison added summaries of Rips PH to standard features using a nine-dimensional point cloud of the previous 30 daily market states. Later analyses distinguish their inputs and filtrations explicitly. They cover cubical PH in dimension 0 for daily curves of 48 slots, Rips PH in dimension 1 for delay embeddings, the incremental forecast value of daily curve PH, and Rips PH in dimension 0 for distances derived from correlations across nine areas.

GUDHI handles daily curves and bottleneck distances. Ripser.py computes Rips PH on point clouds and distance matrices. Synthetic curves and periodic signals provided sanity checks. The published results include the real-data forecast comparison in which PH failed to improve accuracy.

### Hypotheses, repeated evaluation and experiment tracking

The evaluation specifications now document the main hypotheses, metrics and decision rules for forecasts, PH features and price paths separately from the results. They specify what each experiment tests and which baseline it uses. In Tokyo, four non-overlapping 90-day evaluation windows each involve refitting Ridge, LightGBM, the MLP and three simple baselines. A paired moving-block bootstrap compares daily loss differences.

A baseline with price range, ramps, autocorrelation, spectral and harmonic statistics was run with and without daily curve PH on identical time splits. The first day-ahead curve comparison recalibrated daily vector resampling and four parametric methods on the 365 days preceding each evaluation date. A review found that the parametric methods treated the 48 delivery slots as successive time steps. The revised set comprises multiplicative, additive and EWMA daily vector resampling, a Gaussian factor model and a daily OU model for each slot. The same 368-day evaluation covers VaR and expected shortfall for cumulative purchase losses, price intervals for all 48 slots, CRPS and the energy score. Results include failures to improve and shortfalls in interval coverage.

Earlier reports called these “price paths.” A review of the definition established that the 48 slots form a joint price curve for the next day as seen from one forecast origin. A trajectory observed over multiple days would be a different object. Public labels now refer to “day-ahead price curve scenarios.” Analysis IDs and internal module names retain `path` for compatibility.

Each run saves its inputs, settings, random seeds and artifact hashes in an immutable directory. After checking artifact integrity, a local DuckDB registry indexes runs, artifacts, parameters and metrics in normalized tables. The registry can be rebuilt from the artifacts, which remain available for inspection.

The first fundamentals experiment added 27 lagged demand, weather and generation features together to three models with fixed hyperparameters. To distinguish information content from feature representation and tuning, the next version split the comparison into eight conditions. These cover market history, a prior-week proxy, demand, weather, generation, all lagged observations, derived features and an oracle using same-day observations. Ridge, LightGBM and MLP configurations are selected using only three chronological origins inside each outer training period. For each of four outer windows the run stores daily loss differences, confidence intervals, errors by market condition, missingness, distribution shifts and selected columns. The oracle diagnoses what happens in this sample with same-day observations. It provides neither a deployable forecast nor a theoretical upper bound.

LightGBM and the MLP also use Optuna’s TPE search to check whether the observed accuracy loss depends on a small set of hand-picked candidates. The objective uses only chronological origins within each outer training period. Manual candidates run first. Ridge retains an explicit one-parameter grid. The Optuna runs provide an exploratory robustness check on previously observed periods.

The forecasting code and the daily curve PH comparison originally calculated weekdays, annual cycles and weekends separately. They now use a shared market calendar with a fixed 2023–2027 snapshot based on the Cabinet Office holiday CSV and annual JEPX schedules. Separate columns track demand-side weekends and holidays and dates excluded from delivery for JEPX daytime forward contracts. These delivery exclusions do not imply spot market closures. Published v1 forecasts retain the earlier calendar without holiday features.

### Code organization and quality checks

The Python package separates ingestion, storage, analysis, forecasting, risk measurement and presentation across `core`, `data`, `warehouse`, `analytics`, `forecasting`, `topology`, `risk`, `studies` and `presentation`. The CLI registers commands and handles common exceptions. The packages implement the operations.

Line counts flag Python modules for closer inspection. Splits follow distinct reasons for change, including data contracts, dependency direction, execution stages and test boundaries. SQL conventions cover reserved words, aliases, indentation, placeholders, identifier validation and testing. Quality checks use Ruff, mypy, pytest, pre-commit and GitHub Actions.

## Design decisions

- Focus on official data that is free to download without authentication and whose terms for publishing derived results can be verified.
- Use the system price and the nine area spreads against it to distinguish movements common to Japan from regional variation.
- Define VaR and expected shortfall separately from the models that produce loss distributions or scenarios.
- Derive congestion from scheduled flows and remaining capacity. Track actual flow divided by operating capacity as a separate measure.
- Keep original bytes in Raw, input versions in Bronze, validated data in Silver, definitions in Reference and aggregates for analysis in Gold.
- Record input versions, settings, random seeds and results together to make runs reproducible.
- Use chronological splits and restrict forecast inputs to information available before the forecast day.
- Track holidays and dates excluded from JEPX daytime forward delivery separately in a shared calendar.
- Use non-overlapping rolling origins and paired daily loss differences for the main comparisons across origins.
- Test the incremental forecast value of topological features in paired comparisons with ordinary features. Their presence alone does not identify a market regime.
- Keep run artifacts immutable and rebuild the DuckDB search index from runs whose hashes pass verification.
- Maintain separate artifacts and interpretations for daily curve PH, delay embeddings, forecast features and area correlations.

## Approaches left out

- The current analysis excludes risk estimates based on assumed operator demand, generation, contracts or hedges because the underlying observations are unavailable.
- A persistent REST API and a server-hosted web application would add maintenance before a recurring use case and output contract had been established. The public release includes a static dashboard that reads saved results.
- Python performance at the current data volume permits validation without C++ acceleration.
- GUDHI and Ripser.py can compute the diagrams and distances used today. Reconsider HomCloud if cycle representatives need visualization or inverse analysis.
- The pipeline can retrieve and store Tokyo supply and demand data. The published analyses exclude these data under the provider’s terms.

## Implemented features

- JEPX day-ahead market and price sensitivity downloads with hash, format, value and timestamp checks
- Monthly OCCTO interconnector downloads, validation of five-minute observations and construction of half-hourly market states for 13 boundaries
- Raw retrieval records and DuckDB relations for Bronze, Silver, Reference and Gold
- Market factors derived from the system price and spreads for nine areas
- Congestion, directional spreads and price sensitivity by period and boundary
- A loss series for a 1 MWh purchase in Tokyo
- VaR and expected shortfall from historical simulation, EWMA-filtered historical simulation, seasonal and time-of-day historical simulation, variance–covariance and Gaussian Monte Carlo
- Retrieval and storage of HJKS outage reports and Tokyo supply and demand data
- Exploratory analysis of price distributions, seasonality, autocorrelation, spike intervals and correlations across nine areas
- Day-ahead price forecasts for nine areas with three simple baselines, Ridge, LightGBM and a fully connected network (MLP)
- Four non-overlapping rolling forecast origins in Tokyo with the same six candidates and intervals for daily loss differences
- Retrieval, validation and DuckDB integration of OCCTO demand and unit-level generation, JMA observations and Ministry of Finance fuel imports
- Descriptive statistics for public fundamentals and paired comparisons of Ridge, LightGBM and the MLP with and without lagged features
- Incremental value and distribution shifts across eight information sets, three models, four outer origins and three inner origins
- Day-ahead curves for 48 slots using multiplicative, additive and EWMA daily vector resampling, Gaussian factors and daily OU models for individual slots
- Rolling calibration of five daily state models over 368 days, VaR and expected shortfall for cumulative purchase losses, and coverage checks for 48 price intervals
- A versioned, hashed market calendar combining Cabinet Office holidays with JEPX delivery exclusions for daytime forward contracts
- Paired tests of the original PH features computed over the previous 30 days with Ripser.py
- Daily curve PH and similar days with GUDHI, plus PH of delay embeddings and nine-area correlations with Ripser.py
- Incremental value of daily curve PH for next-day maximum prices and spike classification, conditional on ordinary curve statistics, with intervals for daily loss differences
- A DuckDB catalog for GitHub and a local read-only UI
- Run artifacts linking inputs, settings, random seeds and results, with a DuckDB registry for searching and comparing runs after hash verification

## Limitations and open work

The nine-area comparison uses a single fixed split. Only Tokyo has multiple origins, so repeated evaluation across all nine areas takes priority over extrapolating from Tokyo. The incremental value analysis of fundamentals now covers four outer origins in Tokyo. It reuses periods already inspected and remains exploratory. It uses no demand forecasts, weather forecasts or generation plans. A confirmatory decision requires an unseen period after the specification is frozen.

In the fixed comparison controlling for ordinary curve statistics, daily curve PH significantly worsened both next-day maximum price prediction and spike classification. This finding applies to Tokyo, one preprocessing scheme and one period. A broader assessment of PH requires robustness checks that specify the areas, preprocessing and rolling origins.

Rolling VaR uses the previous 365 days alongside the full-sample estimates. Conditioning historical simulation on season and time of day alone failed to improve unconditional coverage. EWMA filtering brought exceedance frequency closer to its expected value, but exceedances still clustered. See the [rolling VaR backtest](results/risk-backtest-v1.md) for estimates and test results. Next candidates include a baseline combining known calendar effects with recent variance and models of persistent volatility regimes.

The day-ahead comparison treats each of five methods as a 48-dimensional daily state model. A subsequent review found that only the daily OU model in the published v2 results omitted cross-slot innovation correlations. Version 3 draws innovations jointly from their covariance matrix. Wait for the corrected run before interpreting the OU distribution scores or tails as evidence about the method. The daily VaR coverage results for additive and EWMA resampling also warrant seasonal stability checks and expected shortfall diagnostics.

The 48 JEPX spot slots do not track time to maturity for a single forward contract. Calibrating the Samuelson effect requires a continuous forward history identifying contracts, delivery periods, observation times and liquidity. The analysis excludes this effect until such data are available.

## Checks before publication

The following checks covered the release candidate as of 2026-10-04, before the first public commit. They document release preparation and provide no independent security audit or guarantee about future changes.

- The review covered tracked files, the candidate Git history and the Python distribution for credentials, private keys, personal information and absolute local paths.
- Ignore rules were checked for source data, DuckDB databases, run artifacts, virtual environments and local settings.
- [Data sources and terms of use](sources/data-sources.en.md) records acquisition methods, attribution, individual endpoints and publication scope for each provider.
- A fresh clone reproduced the published figures using the JEPX download and risk commands in the [quick start](guides/getting-started.md).
- The checks [`make check` and `make validate-config`](../Makefile) ran locally. [GitHub Actions](https://github.com/suzukit577/jepx-market-analytics-public/actions/workflows/ci.yml) runs the same checks.

The initial public commit consolidates earlier development. This document records the design decisions from that period. The [changelog](../CHANGELOG.md) and public Git history track subsequent changes.
