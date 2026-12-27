# Public fundamentals and Tokyo area prices

[日本語](../ja/results/fundamentals-eda-v1.md) · [Documentation](../README.md)

Updated 2026-10-13

## How to read this analysis

| Item | Definition |
| --- | --- |
| Purpose | Join public fundamentals to Tokyo prices and describe coverage and contemporaneous movements. |
| Question | Can the series be compared while respecting each provider’s frequency, coverage, missing observations and publication timing? |
| Measures | Dates, counts and missing observations by source, Pearson correlations with daily prices and monthly fuel import unit cost proxies. |
| Scope of the conclusion | The data describe concurrent movements and coverage for potential forecast inputs. They establish no causal effects, day-ahead predictive value or plant profitability. |

## Purpose

The study joins JEPX Tokyo area prices with demand, unit-level generation, weather and fuel import statistics after checking publication terms and automated retrieval methods. Pearson correlations summarize the available observations and how the series move together. They cannot identify causes, demonstrate forecasting power or measure a plant’s profitability.

## Coverage

| Dataset | Granularity | Rows | Period |
| --- | --- | ---: | --- |
| OCCTO area demand | Tokyo, hourly | 21,984 | 2024-04-01 to 2026-10-03 |
| OCCTO unit-level generation | Unit and 30-minute slot | 5,918,304 | 2024-04-01 to 2026-10-03 |
| JMA observations in Tokyo | Station and hour | 21,984 | 2024-04-01 to 2026-10-03 |
| Ministry of Finance fuel imports | Fuel and calendar month | 96 | 2024-01 to 2026-08 |
| Daily comparison for Tokyo | Delivery day | 916 | 2024-04-01 to 2026-10-03 |

Each hourly demand reading maps to both half-hour slots in that hour. JMA hourly timestamps mark the end of the observation interval when joined to JEPX slots. Blank unit generation fields remain missing, distinct from a zero indicating a shutdown. Gold sums reported generation by fuel and records counts of reported and missing values.

The published Tokyo unit records provided no wind or solar series for this period. The correlation table shows zero observations and `insufficient_observations`, leaving the values missing.

## Daily associations

| Factor | Correlation with daily mean price | Correlation with daily maximum price |
| --- | ---: | ---: |
| Demand | 0.237 | 0.120 |
| Temperature | 0.289 | 0.308 |
| Solar radiation | -0.068 | 0.137 |
| Reported gas generation | 0.214 | 0.109 |
| Reported coal generation | 0.175 | 0.003 |
| Reported nuclear generation | 0.666 | 0.661 |
| Reported hydro generation | 0.258 | 0.315 |

The high contemporaneous correlation with nuclear generation may reflect parallel changes over time in prices and the operation of plants covered by the disclosures. Without controls for season, trend, demand and plant coverage, this does not show that nuclear generation raised prices. The [daily correlation CSV](fundamentals-eda-daily-correlations-v1.csv) contains every series.

## Fuel import unit cost proxy

For fuel $c$ in month $m$ the proxy uses national import value and volume from Ministry of Finance Trade Statistics.

```math
u_{c,m}
=
\frac{1{,}000\,V_{c,m}}{Q_{c,m}},
\qquad
V_{c,m},Q_{c,m}\in\mathbb R_{>0}.
```

The reported value $V_{c,m}$ is in thousands of yen. Units are JPY/MT for coal and LNG and JPY/KL for crude oil. The proxy estimates national CIF import unit cost. It cannot stand in for spot fuel prices, exchange-rate-adjusted prices, delivered plant prices, prices per unit of heat or marginal generation costs.

Across the 29 months from April 2024 through August 2026, correlations with the same month’s Tokyo daily average price were 0.334 for coal, 0.806 for crude oil and 0.664 for LNG. Correlations with the monthly maximum were 0.049, 0.555 and 0.262 respectively. The sample spans only 29 months and retains common trends, currency effects and seasonality. The analysis therefore avoids forecasting prices or estimating fuel contributions from these correlations.

## Uses and limitations

- Explore concurrent relationships to identify candidate features and patterns of missing data.
- To respect the information available at forecast time, day-ahead comparisons used demand and weather lags of at least two days and generation lags of at least three days.
- The current day-ahead forecasts exclude monthly fuel statistics because publication delays and revision histories cannot be reconstructed.
- The study makes no estimates of individual facilities’ capacity, efficiency, fuel contracts or reasons for outages.

## Reproducing the results

```sh
make acquire-fundamentals
make fundamentals
make fundamentals-data-catalog
make fundamentals-eda
```

Download the [summary JSON](fundamentals-eda-v1.json), [daily correlations CSV](fundamentals-eda-daily-correlations-v1.csv), [fuel correlations CSV](fundamentals-eda-fuel-correlations-v1.csv) and [monthly values CSV](fundamentals-eda-monthly-fuel-v1.csv). See the [data catalog](fundamentals-data-catalog-v1.en.md) for the schema.

Derived from public data from the Japan Electric Power Exchange (JEPX) and the Organization for Cross-regional Coordination of Transmission Operators, Japan (OCCTO), Japan Meteorological Agency observations (https://www.data.jma.go.jp/risk/obsdl/) and Ministry of Finance Trade Statistics via the e-Stat portal (https://www.e-stat.go.jp/).
