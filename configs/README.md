# Configuration files

[日本語](../docs/ja/configs/README.md) · [Documentation](../docs/README.md)

Moving these files would require editing their relative references, changing the SHA-256 hashes recorded with published results. Use the tables below to find a configuration at its original path. Files in `sources/` pin the input versions to download. Files at the top of this directory control database builds and analysis runs. The ID comes from `source_id`, `build_id` or `analysis_id` in the file.

Each link in the last column leads to a published result that used the configuration for its inputs or run settings. Git excludes raw files, DuckDB databases and run artifacts.

## Downloads and warehouses

| Configuration | ID | Purpose | Full command | Module | Published result |
| --- | --- | --- | --- | --- | --- |
| `sources/jepx-20261003.toml` | `jepx-spot-20261003` | Fetch the pinned JEPX day-ahead data | `uv run --locked jepx-market download-jepx configs/sources/jepx-20261003.toml` | `data` | [Market overview](../docs/results/market-overview-v1.md) |
| `sources/jepx-price-sensitivity-20261003.toml` | `jepx-price-sensitivity-20261003` | Fetch the pinned JEPX price sensitivity data | `uv run --locked jepx-market download-price-sensitivity configs/sources/jepx-price-sensitivity-20261003.toml` | `data` | [Price sensitivity and quality checks](../docs/results/price-sensitivity-v1.md) |
| `sources/occto-interconnector-20261003.toml` | `occto-interconnector-20261003` | Fetch the pinned OCCTO interconnector flows | `uv run --locked jepx-market download-interconnector configs/sources/occto-interconnector-20261003.toml` | `data` | [Interconnector data and quality checks](../docs/results/interconnector-data-v1.md) |
| `sources/public-data-archive-20261012.toml` | `public-data-archive-20261012` | Fetch all raw JEPX, OCCTO and JMA inputs for the four research questions | `uv run --locked jepx-market acquire-public-archive configs/sources/public-data-archive-20261012.toml` | `data` | [Input coverage and definitions](../docs/sources/data-intake-inventory.md) |
| `warehouse.toml` | `warehouse-baseline-v1` | Build the market database with a historical HJKS snapshot that can no longer be downloaded | `uv run --locked jepx-market run-market configs/warehouse.toml` | `warehouse` | — (local only) |
| `public-market.toml` | `public-market-v1` | Build the core market database from eligible public inputs | `uv run --locked jepx-market run-public-market configs/public-market.toml` | `warehouse` | [Public market catalog](../docs/results/data-catalog-v1.en.md) |
| `fundamentals.toml` | `market-fundamentals-v1` | Fetch demand, generation, weather and fuel data and build the extended database | `make acquire-fundamentals fundamentals` | `data`, `warehouse` | [Fundamentals catalog](../docs/results/fundamentals-data-catalog-v1.en.md) |
| `interconnector-boundaries.toml` | — | Define interconnector boundaries and flow directions in the reference layer | — (read during the warehouse build) | `warehouse` | [Interconnector data and quality checks](../docs/results/interconnector-data-v1.md) |

`warehouse.toml` requires a local copy of historical HJKS outages that can no longer be retrieved. The public repository omits settings and URLs for downloading individual transmission and distribution operators’ data. Use `public-market.toml` to reproduce the analysis with public inputs alone. See the [run guide](../docs/guides/getting-started.md#public-warehouse) for download conditions and the order of operations.

## Analyses

| Configuration | ID | Purpose | Full command | Module | Published result |
| --- | --- | --- | --- | --- | --- |
| `eda.toml` | `market-eda-v1` | Describe the structure of the market | `make eda` | `analytics` | [Exploratory market analysis](../docs/results/market-eda-v1.md) |
| `forecast-v2.toml` | `price-forecast-v2` | Compare models on a fixed Tokyo split with holiday indicators, five seeds and a median objective | `make forecast` | `forecasting` | — (not run) |
| `forecast.toml` | `price-forecast-v1` | Historical configuration. Use the revision in the report to reproduce the published result | — | `forecasting` | [Tokyo forecasts from market history](../docs/results/price-forecast-v1.md) |
| `forecast-rolling-v2.toml` | `price-forecast-rolling-v2` | Compare the main models in Tokyo across four evaluation periods using the current definitions | `make rolling-forecast` | `forecasting` | — (not run) |
| `forecast-rolling.toml` | `price-forecast-rolling-v1` | Published historical configuration | — | `forecasting` | [Rolling forecast evaluation](../docs/results/price-forecast-rolling-v1.md) |
| `forward/forecast-2026q4.toml` | `price-forecast-forward-v1` | Historical example for prospective evaluation | See the [operations guide](../docs/guides/operations.md#prospective-forecast-evaluation) for setting a new period and running `freeze-forecast-spec` followed by `score-forward-forecast` | `forecasting` | — (example) |
| `area-comparison-v2.toml` | `area-comparison-v2` | Compare all nine areas using the current forecast definitions | `make area-comparison` | `studies` | — (not run) |
| `area-comparison.toml` | `area-comparison-v1` | Published historical configuration | — | `studies` | [Forecasts and risk across nine areas](../docs/results/area-comparison-v1.md) |
| `forecast-fundamentals-v2.toml` | `price-forecast-fundamentals-v2` | Add public fundamentals to the current forecast specification | `make forecast-fundamentals` | `forecasting` | — (not run) |
| `forecast-fundamental-study-v1.toml` | `fundamental-predictive-value-v1` | Measure the added predictive value of external data across feature groups, model selection rules and forecast origins, with same-day actuals as a diagnostic | `make fundamental-study` | `forecasting` | [Incremental predictive value of public fundamentals](../docs/results/fundamental-predictive-value-v1.md) |
| `forecast-fundamental-study-optuna-v1.toml` | `fundamental-predictive-value-optuna-v1` | Check hyperparameter sensitivity with Optuna using only inner time-series splits | `make fundamental-study-optuna` | `forecasting` | — (not run) |
| `forecast-fundamentals.toml` | `price-forecast-fundamentals-v1` | Published historical configuration | — | `forecasting` | [Model and feature comparisons](../docs/results/price-forecast-fundamentals-v1.md) |
| `fundamentals-eda.toml` | `fundamentals-eda-v1` | Explore demand, generation, weather and fuel data | `make fundamentals-eda` | `analytics` | [Public fundamentals and Tokyo prices](../docs/results/fundamentals-eda-v1.md) |
| `risk.toml` | `risk-baseline-v1` | Compare risk estimates over the full sample | `uv run --locked jepx-market run-risk configs/risk.toml` | `risk` | [Baseline risk estimates](../docs/results/risk-baseline-v1.md) |
| `risk-backtest.toml` | `risk-backtest-v1` | Backtest VaR with a rolling 365-day window | `uv run --locked jepx-market run-risk-backtest configs/risk-backtest.toml` | `risk` | [Rolling VaR backtest](../docs/results/risk-backtest-v1.md) |
| `path-risk-v3.toml` | `path-risk-v3` | Check rolling calibration for five methods after correcting the OU innovation covariance | `make path-risk` | `risk` | [OU correction and reassessment](../docs/results/path-risk-v3.md) |
| `path-risk.toml` | `path-risk-v2` | Historical configuration with a known defect in the daily OU dependence model | — | `risk` | [Model risk in next-day price curves](../docs/results/path-risk-v2.md) |
| `topology.toml` | `market-topology-v1` | Explore four uses of persistent homology and their added value | `make topology` | `topology` | [Topological analysis of JEPX spot prices](../docs/results/market-topology-v1.md) |

Run `make validate-config` to check the configuration format alone. Each analysis checks a logical fingerprint of the relation columns, types and rows, excluding retrieval times. Downloading the same release later yields the same fingerprint. If an analysis value changes, the run stops. A separate SHA-256 hash of the DuckDB file checks the integrity of published copies and run artifacts.
