# Getting started

[日本語](../ja/guides/getting-started.md) · [Documentation](../README.md)

## Environment

Use Python 3.13, uv and Node.js 20 or later. Node.js is required by `make check` to test JavaScript decision rules for the static dashboard.

```sh
make sync
make hooks-install
make validate-config
make check
make security
```

`make security` runs Bandit on `src/` and `scripts/` and uses pip-audit to check third-party dependencies synchronized from `uv.lock` for known vulnerabilities. The editable local package itself is excluded from the dependency audit. GitHub Actions runs the same command.

On macOS, if LightGBM cannot load OpenMP, run `brew install libomp` once. Continue to sync Python dependencies from `uv.lock`.

### Dependency audit on 2026-12-27

The audit found 2 vulnerabilities without patched releases on PyPI.

- [LightGBM 4.7.0](https://github.com/advisories/GHSA-fhjh-xqqj-cjf5) can corrupt memory during SHAP prediction with a malformed text model. The [forecast test](../../tests/unit/forecasting/test_models.py) checks that both forecasts and candidate comparisons train without an initial model and predict with `pred_contrib=False`.
- [Pillow 13.0.0](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) can crash during integer division or remainder operations in ImageMath. Matplotlib depends on Pillow. The [figure test](../../tests/unit/presentation/test_figures.py) generates the 14 public SVGs and fails if they use ImageMath binary operations.

The [audit check](../../scripts/check_dependency_audit.py) reports only `CVE-2026-137940` in Pillow 13.0.0 and `CVE-2026-92786` in LightGBM 4.7.0 as warnings. Each exception applies through January 31, 2027 (Japan time) and ends earlier if `pip-audit` lists a fixed version for that finding. Any other finding or an incomplete audit fails the check.

The tests only cover the forecasts and figures described here. When patched releases are available, update `uv.lock` and rerun `make check` and `make security`.

## Retrieve public data

Configuration pins filenames and SHA-256 hashes. Verify complete files for finished fiscal years and original bytes through `source_end` for the current fiscal year. Ignore intervals appended after the cutoff. A correction or format change within the fixed period causes a hash mismatch and stops the run.

```sh
uv run --locked jepx-market download-jepx configs/sources/jepx-20261003.toml
uv run --locked jepx-market download-price-sensitivity configs/sources/jepx-price-sensitivity-20261003.toml
uv run --locked jepx-market download-interconnector configs/sources/occto-interconnector-20261003.toml
```

Retrieve interconnector flows by month from OCCTO’s official bulk download page. April 2025 through 2026-10-03 covers about 1.86 million rows. The downloader saves each original monthly CSV and checks its 16-column structure, 5-minute timestamps, link names, numeric values, duplicates, missing data and SHA-256.

## Public warehouse

Build DuckDB from only JEPX day-ahead prices, price sensitivity and OCCTO interconnector flows. This workflow excludes the HJKS snapshot that cannot be retrieved again and Tokyo Electric Power data awaiting clearance for public use.

```sh
uv run --locked jepx-market validate-public-market configs/public-market.toml
uv run --locked jepx-market run-public-market configs/public-market.toml
```

The run writes artifacts to `artifacts/public-market-v1-<run_id>/` and the routine copy to `data/public-warehouse/market.duckdb`. After building, check required relations, Silver-to-Bronze lineage, half-hour granularity and Reference mapping counts. Save the results in `warehouse_validation.json`. Only runs passing every check qualify for atomic replacement of the routine copy. See [Medallion architecture](../design/medallion-architecture.md) for layer contracts and failure handling. Keep original data, DuckDB and run artifacts out of Git.

If the DuckDB CLI is available, inspect the database as follows.

```sh
duckdb data/public-warehouse/market.duckdb
```

```sql
SELECT
    market_interval_start
    , boundary_label
    , average_planned_utilization
    , congestion_state
    , is_congested
    , direction_aligned_price_spread_yen_per_kwh
FROM
    gold.interconnector_market_state
WHERE
    is_analysis_eligible
ORDER BY
    market_interval_start DESC
    , interconnector_code ASC
LIMIT 10
;
```

## DuckDB inspection and the GitHub catalog

Generate a Markdown catalog of the public DuckDB structure, counts, dates and column definitions. This makes the warehouse inspectable on GitHub without adding the data itself to Git.

```sh
make data-catalog
```

The output goes to `docs/results/data-catalog-v1.md`. After building the extension, use `make fundamentals-data-catalog` for the separate fundamentals catalog. Launch the official DuckDB UI for interactive SQL.

```sh
make db-preview
```

Open `http://localhost:4213` and choose `market` under Databases on the left. The market database connects in `READ_ONLY` mode. Notebook metadata goes separately into the untracked `data/.preview/` directory. For the fundamentals database run `uv run --locked jepx-market preview-db data/fundamentals-warehouse`. The first launch retrieves the official UI extension. Press `Ctrl-C` in the launching terminal to quit.

## Risk measurement and backtests

Use separate commands for full-period distribution comparisons and chronological evaluation using only the preceding 365 days.

```sh
uv run --locked jepx-market validate-risk configs/risk.toml
uv run --locked jepx-market run-risk configs/risk.toml
uv run --locked jepx-market validate-risk-backtest configs/risk-backtest.toml
uv run --locked jepx-market run-risk-backtest configs/risk-backtest.toml
uv run --locked jepx-market validate-path-risk configs/path-risk-v3.toml
make path-risk
```

Backtests estimate through the day preceding each test date. The 3 unconditional methods and EWMA-filtered historical simulation apply one daily VaR to all 48 intervals. The seasonal and time-of-day method applies a threshold to each 6-hour band of 12 intervals. EWMA standardizes past losses using their historical variances, then rescales them to the end-of-window variance before forming an empirical distribution. `risk_backtest_summary.json` records Kupiec and Christoffersen tests and exceedance rates by season, time band, area price separation and congestion at Tokyo’s adjacent boundaries. Observed congestion enters only retrospective diagnostics and never the VaR forecast.

`make path-risk` runs corrected `path-risk-v3`. It compares 100,000 next-day curves per method calibrated on the full period and recalibrates 5 generators on the preceding 365 days at each test date. The rolling study simulates 2,000 curves per day and method, saving cumulative purchase-loss VaR and expected shortfall, daily exceedances and price interval coverage across 48 delivery intervals. `path_backtest.csv` stores daily distribution scores, cross-interval correlations and high-price diagnostics. `path_period_diagnostics.csv` summarizes full-period, quarterly and seasonal results. The 48 prices represent next-day contracts at one origin and do not form a multi-day trajectory. Preserve published `path-risk-v2` settings and results as historical records. Do not reuse that ID with current code.

## Exploratory analysis and day-ahead forecasts

Pin the public warehouse SHA-256 in configuration before running EDA or forecasting. If a different build replaces DuckDB, a mismatch stops execution.

```sh
uv run --locked jepx-market validate-eda configs/eda.toml
make eda
uv run --locked jepx-market validate-forecast configs/forecast-v2.toml
make forecast
uv run --locked jepx-market validate-rolling-forecast configs/forecast-rolling-v2.toml
make rolling-forecast
```

EDA saves distributions, seasonality, autocorrelation, spike intervals and area correlations in `artifacts/market-eda-v1-<run_id>/`. For the last complete day, `observed_day_price.csv` retains 48 unaggregated intervals so the public JSON and figure show intraday variation. The forecast comparison fits 6 candidates on one chronological split, covering the same interval yesterday, the same interval last week, the weekday-interval median, Ridge, LightGBM and a fully connected multilayer perceptron (MLP). The rolling comparison refits the same 6 candidates for 4 non-overlapping 90-day tests and saves moving-block bootstrap intervals for daily MAE differences. Keep complete predictions out of Git. Publish only validated aggregates and the single sample day.

MLP also runs on CPU, with no GPU requirement. Repeat the same candidates across 9 areas and multiple origins to test stability before expanding the model set.


## Compare and display 9 areas

Use the same history, splits and features across areas. Run all 3 simple baselines, Ridge, LightGBM and MLP everywhere. In the same run, aggregate rolling VaR for a 1 MWh purchase in each area under 5 methods and 2 confidence levels.

```sh
uv run --locked jepx-market validate-area-comparison configs/area-comparison-v2.toml
make area-comparison
make figures
make dashboard
```

Current runs go to `artifacts/area-comparison-v2-<run_id>/`. Published v1 aggregates remain in `docs/results/area-comparison-v1.json` with the historical [9-area forecast and risk report](../results/area-comparison-v1.md). Generate the README figure at `docs/assets/area-comparison-v1.svg` and the local dashboard at `site/index.html`. Switch areas to inspect forecasts and VaR without any external API.

## Experiment registry

Analysis runs leave immutable artifacts in `artifacts/`. Rebuild the searchable DuckDB registry after verifying each manifest and all SHA-256 hashes. Keep the original artifacts intact.

```sh
make experiment-index
make experiment-list
uv run --locked jepx-market compare-experiments artifacts/experiment-registry.duckdb RUN_ID_A RUN_ID_B
```

Both registry and artifacts stay outside Git. See [Experiment management](../design/experiment-management.md) for schemas, handling of corrupt and incomplete runs, and limits on comparisons.

## Public fundamentals

Retrieve Tokyo demand and unit-level generation from OCCTO, Tokyo observations from the Japan Meteorological Agency and fuel import statistics from the Ministry of Finance via their official pages. Add these to a validated copy of the core market database. Keep original CSVs out of Git and save provider, period, retrieval time and SHA-256 in the manifest.

```sh
make acquire-fundamentals
make fundamentals
make fundamentals-data-catalog
make fundamentals-eda
make forecast-fundamentals
uv run --locked jepx-market validate-fundamental-study configs/forecast-fundamental-study-v1.toml
make fundamental-study
uv run --locked jepx-market validate-fundamental-study configs/forecast-fundamental-study-optuna-v1.toml
make fundamental-study-optuna
```

Retrieve infrequently by month or year. Leave at least 1 second between requests for OCCTO unit generation. If the provider’s interface or terms change, stop automation and update `docs/sources/data-sources.md` and its [English translation](../sources/data-sources.en.md) before continuing.

Store the extension at `data/fundamentals-warehouse/market.duckdb` and run outputs in `artifacts/`. Check 24 hours of daily demand, 48 intervals per unit-day, Bronze lineage and Gold joins after building. Replace files atomically only for passing builds. The fixed version occupies about 710 MB. A personal computer’s CPU can complete both a full rebuild and the forecast comparison.

`make forecast-fundamentals` reproduces the historical comparison with all lagged observations added under fixed settings. `make fundamental-study` separates feature groups and representations on identical dates. It selects settings for Ridge, LightGBM and MLP using only 3 chronological inner origins within each outer training window. One run records inner candidate losses, errors by each of 4 outer origins, daily paired differences, 95% intervals, errors by time band, season and price regime, missing rates, distribution shifts and selected model columns.

`make fundamental-study-optuna` keeps the same outer evaluation and runs 20 TPE trials each for LightGBM and MLP. Retain the 4 explicit Ridge penalties for its single tuning variable. The Optuna objective reads only 3 inner MAEs within outer training. It uses neither outer validation nor outer evaluation for proposals or pruning. Begin with the manual candidates to check whether the original conclusion depended on that narrow set. Refitting every combination on CPU takes longer than the standard `make fundamental-study`.

`oracle_all` uses target-day demand, weather and generation observations unavailable in operation. This finite-sample diagnostic cannot establish a theoretical information bound or the performance of day-ahead forecast inputs. Reusing previously inspected periods makes the study exploratory. Confirmatory adoption requires unseen dates after freezing the settings.

## Persistent homology

Compute daily curves, forecast features, 14-day delay embeddings and monthly 9-area correlations from the same pinned DuckDB.

```sh
uv run --locked jepx-market validate-topology configs/topology.toml
make topology
```

GUDHI computes degree-zero PH and bottleneck distances for daily curves. Ripser.py handles Rips PH for point clouds and distance matrices. All diagrams and daily measures go to `artifacts/market-topology-v1-<run_id>/`. The pinned version takes about 20 seconds on CPU and needs no GPU. Exclude incomplete days without interpolation and record dates in `topology_summary.json`. See [Equations and the 4 applications](../design/topology-methodology.md).

## Local extensions

`configs/warehouse.toml` configures local validation with a fixed HJKS snapshot and Tokyo area supply and demand. The same HJKS vintage cannot be retrieved again. Results based on Tokyo supply and demand are excluded from publication. Run the following only if this configuration is required.

```sh
uv run --locked jepx-market validate-market configs/warehouse.toml
uv run --locked jepx-market run-market configs/warehouse.toml
uv run --locked jepx-market data-status configs/warehouse.toml
```

See [Data sources and eligibility](../sources/data-sources.en.md) to distinguish inputs permitted in public results from those restricted to local tests.
