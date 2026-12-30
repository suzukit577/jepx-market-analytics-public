# JEPX Market Analytics

[日本語](docs/ja/README.md) · [Documentation](docs/README.md) · [Interactive dashboard](https://suzukit577.github.io/jepx-market-analytics-public/) · [Methods](docs/design/methods.md) · [Results](docs/results/findings.md)

**If tomorrow’s electricity prices are easier to predict, are spikes in the daily bill easier to anticipate?** Imagine buying 1 MWh in each of Japan’s 48 half-hour intervals. Even small errors can add up when several prices rise together.

In a [368-day Tokyo comparison](docs/results/forecast-risk-v1.md), Ridge reduced mean absolute price error from 3.110 to 2.855 JPY/kWh. Yet the daily cost increase exceeded its 95% threshold on **82 days**, compared with 32 for the previous-day baseline. Both missed more often than the nominal 5%. A [separate 90-day test](docs/guides/operations.md#recording-the-2027-tokyo-forecasts) is reserved for January–March 2027.

## Quick start

[Open the dashboard](https://suzukit577.github.io/jepx-market-analytics-public/) to compare the nine bidding areas, switch between 95% and 99% risk thresholds and inspect the data sources. Choose **日本語** in the header to switch languages without losing your area or risk threshold. The page uses the published results, including version 3 of the price-curve study.

To build it locally, install Python 3.13, [uv](https://docs.astral.sh/uv/) and Make. The dashboard rule tests in `make check` also require Node.js 20 or later.

```sh
git clone https://github.com/suzukit577/jepx-market-analytics-public.git
cd jepx-market-analytics-public
make sync
make dashboard
```

Open `site/index.html`. You can explore the results without fetching market data or fitting models.

## What you can explore

| Question | Where to start |
| --- | --- |
| When did area prices diverge? | [Market and interconnector results](docs/results/findings.md#regional-prices) |
| What was known when the model made a forecast? | [Timing and baselines](docs/design/methods.md#day-ahead-forecasts) |
| How well did the models capture tail risk? | [Daily losses](docs/results/findings.md#daily-purchase-costs) |
| Where do the numbers come from? | [Source terms](docs/sources/data-sources.en.md), [data flow](docs/overview/data-flow.md) and [data catalog](docs/results/data-catalog-v1.en.md) |

## Study design

The market analysis aligns prices and interconnector flows on the same half-hour clock. The forecasting study compares models on later dates than their training data. The risk study measures changes in the cost of buying 1 MWh in each interval. Its two backtests use different units of observation, a half-hour interval and an entire day. [Methods and assumptions](docs/design/methods.md) explain why the two exceedance rates answer different questions.

| Purpose | Question | Measures | Scope of the conclusion |
| --- | --- | --- | --- |
| Describe regional prices | When do prices separate? | Spread and separation rate by congestion status | Association at the same time |
| Predict the next day | Can a fitted model beat yesterday’s price? | Daily errors across four origins | Historical performance in Tokyo |
| Estimate large cost increases | How often does loss exceed VaR? | Exceedance frequency, runs and distribution scores | Calibration for a fixed purchase |
| Evaluate additional inputs | Do new features reduce error? | Paired differences from forecasts using market history | Limited to the features and time periods tested |

The [project map](docs/overview/project.md#project-structure) groups these studies with the source data and processing steps.

## Main results

- **Regional prices.** Across 13 boundaries, area prices differed in 68.5% of observations classified as congested and 6.0% of uncongested observations. This association does not identify a causal effect.
- **Tokyo forecasts.** Over four consecutive 90-day periods, mean absolute error was 3.058 JPY/kWh for the previous-day baseline, 2.478 for the multilayer perceptron, 2.510 for Ridge and 2.555 for LightGBM. The comparison reuses dates examined during model development.
- **Purchase costs.** At the 95% threshold, daily exceedance rates ranged from 2.72% to 20.11% across five methods. The daily Ornstein–Uhlenbeck model had the lowest mean energy score and the highest exceedance rate. A low average score can coexist with poor estimates of extreme losses.

See the [results tables and supporting reports](docs/results/findings.md) for intervals, model assumptions and earlier versions.

## Additional analyses

Adding all lagged observations of demand, weather and generation together with derived features increased error for all three models. Some smaller feature sets gave inconclusive results. The study did not establish how forecasts available before delivery would perform. Adding persistent homology features to summary statistics also increased error under the one preprocessing scheme tested.

## Reproducing the results

The commands below fetch day-ahead prices and price sensitivity from [JEPX](https://www.jepx.jp/) and interconnector flows from [OCCTO](https://www.occto.or.jp/institution/keitoujouhou/) through 3 October 2026. No credentials are required. Files go to `data/raw/`. Downloads stop if the bytes differ from the pinned hashes. Review the [provider-specific terms](docs/sources/data-sources.en.md) before redistributing any results.

```sh
make validate-config
uv run --locked jepx-market download-jepx configs/sources/jepx-20261003.toml
uv run --locked jepx-market download-price-sensitivity configs/sources/jepx-price-sensitivity-20261003.toml
uv run --locked jepx-market download-interconnector configs/sources/occto-interconnector-20261003.toml
uv run --locked jepx-market run-public-market configs/public-market.toml
uv run --locked jepx-market run-risk configs/risk.toml
uv run --locked jepx-market run-risk-backtest configs/risk-backtest.toml
make data-catalog eda forecast rolling-forecast topology path-risk
make area-comparison figures dashboard experiment-index
```

**Retraining now will not reproduce the version 1 forecasts.** Holiday features increased the number of market inputs from 48 to 50 and the extended set from 75 to 77. Training settings also changed. The dashboard and figures read the published snapshots in `docs/results/`. New runs write separate artifacts.

The market database (`data/public-warehouse/market.duckdb`), downloads, `artifacts/` and `site/` stay outside Git. Use `make db-preview` for a read-only view. The [run guide](docs/guides/getting-started.md) and [operations guide](docs/guides/operations.md) cover optional data, runtime and recovery.

## Software

Python, Pydantic and DuckDB handle input validation and storage. The models use scikit-learn, LightGBM, PyTorch and Optuna. NumPy supports risk simulation, GUDHI and Ripser.py compute topological features, and Matplotlib and Plotly render the figures. See [configurations](configs/README.md) and [implementation notes](docs/design/architecture.md).

## Limitations and next steps

Only Tokyo has a 360-day comparison across forecast origins. The nine-area study uses one split. Each simulated curve covers a single day. A future comparison needs new dates and a model selection procedure fixed in advance. No individual operator’s contracts, positions, costs, physical constraints or hedges are inferred.

## Data and license

The [MIT License](LICENSE) covers original code and documentation. Third-party data remains subject to each provider’s terms. The repository includes aggregates, one day of Tokyo and system prices for a figure, and a [calendar derived from Cabinet Office and JEPX sources](src/jepx_market_analytics/resources/README.md). It excludes annual market CSV files and the database. The [source register](docs/sources/data-sources.en.md) also covers weather and trade statistics.

This independent study has no affiliation with JEPX, OCCTO, the Japan Meteorological Agency, Japan’s Ministry of Finance or other data providers. It comes without warranty and offers no investment, trading, hedging or operational advice.
