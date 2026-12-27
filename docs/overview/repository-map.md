# Repository map

[日本語](../ja/overview/repository-map.md) · [Documentation](../README.md)

Updated 2026-12-17

## Purpose

This project uses public data to study JEPX day-ahead price structure, next-day forecasts and loss distributions. Each result can be traced to a data version, calculation settings, implementation and validation.

Retrieve and check official data, analyze under fixed conditions, evaluate forecasts chronologically and present the results in reports and figures. Only information visible to an outside observer is in scope. There is no interface for firms to enter positions or hedges.

## Three groups of outputs

| Output | What to check | Starting points |
| --- | --- | --- |
| Data infrastructure | Official sources, versions, units and quality criteria | [Data flow](data-flow.md), [Gold data model](../design/gold-data-model.md), [data catalog](../results/data-catalog-v1.en.md) |
| Analysis and evaluation | Market, forecasting and risk methods and test-period results | [Results](../results/README.md) and methodology documents |
| Published figures and reproduction records | Locations of figures, machine-readable results, settings, run IDs and hashes | `docs/results/`, `docs/assets/`, [experiment registry](../design/experiment-management.md) |

Follow the diagram from the inputs to check which data and settings each analysis used. The corresponding reports explain the results and limits.

## From inputs to published results

```mermaid
flowchart LR
  S[Official data] --> C[Fixed settings]
  C --> W[Validated DuckDB]
  W --> A[Market, forecast and risk analysis]
  A --> V[Chronological evaluation and statistical tests]
  V --> R[Immutable run artifacts]
  R --> P[Public reports, JSON, CSV and figures]
  P --> D[Static dashboard]
```

Each run reads its input DuckDB database and settings, then saves calculations and checks in `artifacts/`. Only selected public summaries go into `docs/results/` and `docs/assets/`. The same recorded results generate `site/`. Exclude original CSVs, DuckDB files, complete prediction series and intermediate model artifacts from Git.

All published results were generated locally.

## Research questions, inputs and outputs

| Question | Main inputs | Calculation | Published outputs | Current evidence |
| --- | --- | --- | --- | --- |
| When and how do regional price differences arise? | JEPX half-hour prices and cleared volume, OCCTO interconnector flows | Distributions, autocorrelations, area spreads and congestion-state comparisons | [Market EDA](../results/market-eda-v1.md), [interconnectors and market state](../results/interconnector-market-state-v1.md) | Regional differences are common. Interconnector states help describe spreads without identifying a causal effect. |
| Can market history improve forecasts for the next 48 intervals? | Earlier area and system prices, cleared volume and a fixed market calendar | Chronological comparison of 3 simple baselines, Ridge, LightGBM and MLP | [9-area comparison](../results/area-comparison-v1.md), [multiple origins](../results/price-forecast-rolling-v1.md) | Market history contains predictive information across periods, but no single model consistently wins. |
| Do VaR and curve probabilities match observations? | Tokyo price changes from the same interval yesterday and a hypothetical 1 MWh purchase | VaR, expected shortfall, Kupiec and Christoffersen tests, 5 daily state models | [VaR backtest](../results/risk-backtest-v1.md), [price curve scenarios v3](../results/path-risk-v3.md) | Mean distribution scores and tail calibration disagree and require separate checks. |
| Do new data or topological features add value? | Demand, generation, weather, fuel imports and price curve PH | Contemporaneous correlations, inner model selection by feature group, multiple origins and comparisons with added PH | [Fundamentals EDA](../results/fundamentals-eda-v1.md), [incremental predictive value](../results/fundamental-predictive-value-v1.md), [TDA study](../results/market-topology-v1.md) | Evidence does not support adopting all lagged observations, derived features or PH. Some demand and weather results are indistinguishable from market history and warrant future tests. |

Each report includes the numerical evidence, run ID and SHA-256 hashes for inputs and configuration.

## Artifact locations

| Path | Contents | Tracked in Git | Use |
| --- | --- | --- | --- |
| `configs/` | Input versions, dates, models and evaluation settings | Yes | Check conditions and rerun commands |
| `src/jepx_market_analytics/` | Acquisition, pinned reference data, warehouse, analysis, validation and presentation | Yes | Review calculations and responsibilities |
| `data/` | Raw data, DuckDB and local registers | Only `README.md` | Work locally with original data and checked databases |
| `artifacts/` | Predictions, metrics, settings, environment and manifest by run | No | Reaggregate and compare runs |
| `docs/results/` | Published reports and frozen JSON and CSV | Yes | Review conclusions, conditions and machine-readable summaries |
| `docs/assets/` | SVGs generated from recorded results | Yes | Inspect figures in the README and reports |
| `site/` | Static dashboard with bundled Plotly | No | Preview the public presentation locally |
| `tests/` | Numerical, temporal, dependency and publication safety contracts | Yes | Check quality requirements underlying the results |

Limit JSON and CSV in `docs/results/` to the level of detail needed for publication. The finer-grained files in `artifacts/` support reaggregation but remain separate because of input and environment constraints.

## Reading the code

```text
data          Retrieve official data and check input formats
warehouse     Store, transform and validate raw files through to checked DuckDB databases
analytics     Build the market frame and shared aggregates
forecasting   Construct features, fit models and evaluate in time order
risk          Define losses, VaR, ES, curves and backtests
topology      Run 4 persistent homology studies
studies       Combine domains under fixed conditions, including the 9-area comparison
experiments   Verify artifact integrity and build a searchable run registry
presentation  Generate figures and the static dashboard from recorded results
```

See [Implementation architecture](../design/architecture.md) for dependencies and module boundaries and [Configuration index](../../configs/README.md) for the full mapping of settings to commands.

## Where to start

| Goal | Read first |
| --- | --- |
| Understand the purpose and conclusions in 5 minutes | Root README and [results](../results/README.md) |
| Trace inputs to outputs | This document, [data flow](data-flow.md) and [Gold data model](../design/gold-data-model.md) |
| Check equations and decision criteria | [Analysis design](../design/analysis-design.md) and [evaluation design](../design/evaluation-design.md) |
| Reproduce results locally | [Getting started](../guides/getting-started.md) and [configuration index](../../configs/README.md) |
| Review the implementation | [Implementation architecture](../design/architecture.md), `src/jepx_market_analytics/` and `tests/` |
| Check why data qualify for published analysis | [Data sources and eligibility](../sources/data-sources.en.md) |

For the [Tokyo cost study](../results/forecast-risk-v1.md), `studies/forecast_risk.py` uses the public market DuckDB and `configs/forecast-risk-v1.toml`. The run module `studies/forecast_risk_run.py` saves daily and aggregate results under `artifacts/` and validates prospective records.
