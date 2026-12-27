# Changelog

This changelog covers user-facing changes since the first public commit.

## Unreleased

- The dashboard now reports daily purchase risk from the v3 backtest. The table shows the number and percentage of days on which losses exceeded each threshold.
- Added a seeded, sequential Optuna robustness study for LightGBM and MLP hyperparameters inside the nested rolling-origin boundary while retaining the explicit Ridge grid and prior manual candidates.
- Added fixed results and a publication figure for nested rolling-origin analysis of demand, weather, generation, derived, and same-day diagnostic fundamentals across Ridge, LightGBM, and MLP, with paired inference and distribution-shift diagnostics.
- Added a versioned Japanese market-calendar master that combines Cabinet Office holidays with JEPX's published forward daytime-delivery exclusions without treating them as spot-market closures.
- Added holiday and JEPX-calendar snapshot provenance to forecasts, topology analysis, area studies, and the forward-evaluation lock.
- Replaced flattened sequential price paths with five joint 48-slot daily-state models and published the rerun v2 calibration results.
- Added clean-commit forward-spec freezing, five-seed MLP ensembles, common provenance capture, HTTP retry policy, and safe artifact pruning.
- Consolidated duplicated warehouse profiles, TOML loading, HTTP acquisition, and pipeline provenance boundaries.
- Added a repository map linking each analytical question to its inputs, calculations, public outputs, and current conclusion.
- Added a pre-specified evaluation contract covering rolling forecasts, incremental PH value, and rolling price-path risk validation.
- Added four non-overlapping forecast origins with paired moving-block bootstrap intervals against the previous-day benchmark.
- Compared daily-curve PH against classical curve statistics and retained the statistically adverse result.
- Added 368-origin rolling calibration and coverage tests for GBM, OU, jump-diffusion, and regime-switching price paths.
- Added a hash-verifying DuckDB experiment registry for searchable runs, artifacts, parameters, and metrics.
- Added operational documentation for immutable snapshots, validation gates, atomic publication, failure states, and recovery.
- Added generated figures and dashboard summaries for rolling forecasts and rolling price-path validation.
- Migrated data-driven README figures to Matplotlib and added a self-contained Plotly bundle for interactive dashboard charts.
- Added an analysis-flow figure, a fixed market-input and EDA figure, and reading guidance to the README figures.
- Added README figures for rolling VaR coverage and Persistent Homology feature-addition comparison, generated from fixed public results.
- Formalized abstraction reviews around shared definitions, lifecycle contracts, and change boundaries.
- Consolidated model execution, JEPX area identifiers, statistics, and artifact-run lifecycle contracts.
- Separated TDA computation orchestration from artifact persistence.
- Added a fixed nine-area comparison of market-only forecasts and rolling VaR backtests.
- Added generated nine-area figures to the README and static dashboard.
- Stabilized the LightGBM native boundary and fixed all 13 market-only forecast results.
- Added a public-only JEPX and OCCTO warehouse build.
- Formalized Raw, Bronze, Silver, Reference, Gold, and artifact contracts with runtime validation and atomic publication.
- Added 365-day rolling VaR backtests with Kupiec and Christoffersen tests.
- Added seasonal, intraday, area-separation, and Tokyo-boundary diagnostics.
- Added a season-and-time-conditioned historical VaR benchmark.
- Added an EWMA filtered-historical VaR benchmark and half-life sensitivity analysis.
- Added Expected Shortfall residual diagnostics on VaR exceedances.
- Added VaR exceedance episode-length and threshold-overshoot diagnostics.
- Added reproducible market EDA for distributions, seasonality, serial dependence, spikes, and area correlations.
- Narrowed day-ahead price benchmarks to three naive baselines, Ridge, LightGBM, and a fully connected neural network, using the same candidate set across nine areas and four Tokyo rolling origins.
- Added rolling Persistent Homology features and paired model comparisons.
- Added separate TDA workflows for daily curves, similar days, forecast feature comparison, delay embeddings, and monthly area structure.
- Added GUDHI cubical persistence and bottleneck distances alongside Ripser.py Rips persistence.
- Added a generated DuckDB data catalog and a read-only local DuckDB UI command.
- Added low-frequency acquisition, validation, and medallion storage for OCCTO demand and unit generation, JMA weather, and customs fuel imports.
- Added fundamentals EDA and lagged-feature comparisons against the full forecasting benchmark.
- Added GBM, seasonal OU, jump-diffusion, and two-state regime price paths with a configurable Samuelson-type volatility scale.
- Extended the static dashboard with forecast, fundamentals, and price-path results.
- Added acquisition, validation, and DuckDB integration for JEPX price sensitivity and OCCTO interconnector data.
- Added direction-aware congestion, area-price spread, and price-sensitivity analysis for 13 boundaries.
- Replaced the dashboard progress view with a fixed-result technical report.

## 0.1.0 - 2026-10-04

- Established the initial publication baseline in the private repository.
