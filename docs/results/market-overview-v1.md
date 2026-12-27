# Overview of the JEPX day-ahead market

[日本語](../ja/results/market-overview-v1.md) · [Documentation](../README.md)

Run date 2026-10-04

## How to read this analysis

| Item | Definition |
| --- | --- |
| Purpose | Establish the scale, price levels and regional differences in the day-ahead market for subsequent analyses. |
| Question | What range of prices and cleared volumes is observed, and how far do prices in the nine areas depart from the system price? |
| Measures | Half-hourly prices and cleared volumes, monthly trends, and mean signed and absolute spreads by area. |
| Scope of the conclusion | The figures describe price levels and regional differences during the study period. They cannot establish an official market split or identify the cause of interconnector congestion. |

## Objective

This overview summarizes system prices, cleared volumes and area spreads in the JEPX day-ahead market for use in market structure and risk studies.

## Calculation settings

| Item | Value |
| --- | --- |
| Provider | JEPX |
| Delivery period | 2023-04-01 to 2026-10-03 |
| Observations | 61,536 slots |
| Time resolution | 30 minutes |
| Prices | System and nine area prices |
| Aggregation | Full period, month and area |

Derived from data published by the Japan Electric Power Exchange (JEPX).

## Market totals

| Metric | Results |
| --- | ---: |
| Mean system price | 12.13 JPY/kWh |
| Minimum system price | 0.01 JPY/kWh |
| Maximum system price | 52.94 JPY/kWh |
| Mean cleared volume per slot | 16,364 MWh |
| Share of slots with an area difference | 94.2% |

This share counts slots in which at least one area price differs from the system price. It does not reproduce the official JEPX market splitting decision and cannot measure the frequency of interconnector congestion.

October 2026 includes only the first three days. Allow for the shorter observation period when comparing monthly results.

## Area summaries

| Area | Mean price | Mean spread | Mean absolute spread |
| --- | ---: | ---: | ---: |
| Hokkaido | 12.25 JPY/kWh | 0.11 JPY/kWh | 2.28 JPY/kWh |
| Tohoku | 12.40 JPY/kWh | 0.27 JPY/kWh | 1.82 JPY/kWh |
| Tokyo | 13.89 JPY/kWh | 1.76 JPY/kWh | 1.91 JPY/kWh |
| Chubu | 12.88 JPY/kWh | 0.75 JPY/kWh | 1.38 JPY/kWh |
| Hokuriku | 11.57 JPY/kWh | -0.57 JPY/kWh | 1.52 JPY/kWh |
| Kansai | 11.41 JPY/kWh | -0.73 JPY/kWh | 1.56 JPY/kWh |
| Chugoku | 11.01 JPY/kWh | -1.12 JPY/kWh | 1.65 JPY/kWh |
| Shikoku | 9.88 JPY/kWh | -2.25 JPY/kWh | 2.63 JPY/kWh |
| Kyushu | 10.34 JPY/kWh | -1.80 JPY/kWh | 2.09 JPY/kWh |

The spread is the area price minus the system price. Its average sign indicates the relative price level over the period. It cannot identify market splits or flow directions in individual slots.

## Published data

The [saved dashboard results](dashboard-public-analysis-v2.json) contain machine-readable monthly and regional aggregates, risk estimates and input hashes. Git excludes the source CSVs, individual slots from this analysis and the DuckDB database.

To generate the static dashboard, run the following command.

```sh
make dashboard
```
