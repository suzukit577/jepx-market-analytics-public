# Exploratory analysis of JEPX Tokyo area prices

[日本語](../ja/results/market-eda-v1.md) · [Documentation](../README.md)

Updated 2026-10-13

## How to read this analysis

| Item | Definition |
| --- | --- |
| Purpose | Identify the distribution, seasonality and serial dependence that day-ahead forecasts and risk estimates need to capture in Tokyo. |
| Question | Which patterns can simple calendar and lag baselines explain, and which require separate assessment of tails or persistence? |
| Measures | Half-hourly price curves, quantiles, skewness, seasonal and intraday summaries, autocorrelation and correlations between areas. |
| Scope of the conclusion | Prices show a long right tail, seasonal differences and strong daily and weekly dependence. The analysis cannot explain the causes of high prices or regional differences. |

## Scope and purpose

This retrospective analysis examines the distribution, seasonality, serial dependence and cross-area correlations of Tokyo day-ahead prices from April 1, 2023 through October 3, 2026. Before introducing forecast models, it identifies patterns a simple baseline should capture and aspects that require separate metrics.

- Run ID `market-eda-v1-20261010T121019Z-92065e50`
- 1,282 days
- 61,536 half-hour slots
- Input database logical fingerprint `ec0cb663527f771f5450a8b58fcf7490bd83b3f5da5be529c862f23fc9c0b4d6`
- Configuration SHA-256 `9fc020a82d383a04f7dc474cdf3c1fbf045a6f7ce7ff86930f87d1fd3dc2ff56`
- Saved results in [summary JSON](market-eda-v1.json), [seasonality CSV](market-eda-seasonality-v1.csv) and [area correlations CSV](market-eda-area-correlation-v1.csv)
- Derived from data published by the Japan Electric Power Exchange (JEPX).

## A day in 48 slots before aggregation

Monthly and full-period figures obscure the granularity of the input. A fixed rule selects October 3, 2026, the last complete delivery day in the study, regardless of the shape of its price curve. The left panel shows 48 unaggregated half-hour prices for Tokyo and the system. The right panel shows the longer series averaged by calendar month.

![A day of 48 JEPX slots and the monthly average system price](../assets/market-eda-v1.svg)

Tokyo prices ranged from 0.01 to 26.10 JPY/kWh and stood at 0.01 JPY/kWh in slots 20–27. The system price also reached 0.01 JPY/kWh in slots 19–28. Both series then rose. The chart illustrates the unaggregated profile without identifying why prices fell.

## Price distribution

| Metric | Tokyo area price | System price | Tokyo area spread |
| --- | ---: | ---: | ---: |
| Mean | 13.892 | 12.134 | 1.757 |
| Standard deviation | 5.426 | 5.162 | 2.727 |
| Median | 12.840 | 11.490 | 0.950 |
| 95th percentile | 23.200 | 20.610 | 7.150 |
| 99th percentile | 32.010 | 29.803 | 11.947 |
| Maximum | 64.280 | 52.940 | 41.780 |
| Skewness | 1.323 | 0.760 | 2.758 |

Prices and spreads are in JPY/kWh. Tokyo prices and spreads both have long right tails. A few high-price slots can dominate mean squared error, so forecasts are evaluated separately on MAE, RMSE and MAE during spikes.

Using the full-sample 99th percentile of 32.01 JPY/kWh as an inclusive retrospective threshold gives 620 spike slots in 228 runs. The longest lasted 16 slots, or eight hours. High prices can persist across multiple slots.

## Seasonality

September had the highest monthly mean (16.646 JPY/kWh) and spike rate (4.08%). Spike rates reached 2.09% from 12:00 to 18:00 and 1.45% from 18:00 to 24:00, compared with 0.05% from 00:00 to 06:00. Wednesday prices averaged 14.748 JPY/kWh and Sunday prices 12.307 JPY/kWh.

These differences motivated including slot, weekday and annual cycle as basic features. Separate samples by day or month would leave few upper-tail observations. Tree and neural models therefore share the training sample and condition on the calendar.

## Serial dependence

| Series | One slot | One day | One week |
| --- | ---: | ---: | ---: |
| Price level | 0.948 | 0.732 | 0.652 |
| After subtracting slot means | 0.944 | 0.686 | 0.590 |

Autocorrelation persists after subtracting the mean for each slot. Calendar features alone leave part of this pattern unexplained. Forecast inputs include prior-day, prior-week and multi-day lags and rolling statistics. The same slots one day and one week earlier provide benchmarks for testing whether more complex models exploit this dependence any better.

## Relationships across areas

Contemporaneous correlations with Tokyo were 0.863 for Chubu, 0.771 for Tohoku, 0.768 for Hokuriku, 0.762 for Kansai, 0.694 for Chugoku, 0.644 for Hokkaido, 0.639 for Kyushu and 0.540 for Shikoku. Correlations were relatively high in nearby areas but varied across Japan.

Correlation does not measure the causal effect of interconnector constraints. Forecasts use past Tokyo and system prices to represent common movements and Tokyo-specific spreads. They exclude target-day observations from other areas. Adding interconnector features would require schedules already published at the forecast origin, since realized delivery flows would arrive too late.

## Running the analysis

```sh
make eda
```

Aggregation reads only the specified public DuckDB build and writes CSV and JSON to `artifacts/`. The summary JSON retains the selected day’s 48 slots to reproduce the figure. Git excludes annual CSVs, the full half-hour history and DuckDB.

## Limitations

The distribution and correlations summarize the entire period without isolating rule changes or structural shifts by year. The full-period 99th percentile defines spikes for this study and has no operational alert role. The analysis cannot attribute seasonality to particular causes without controlling for temperature, fuel prices, demand and outages.
