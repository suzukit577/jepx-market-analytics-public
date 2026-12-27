# JEPX price sensitivity data acquisition and quality audit

[日本語](../ja/results/price-sensitivity-v1.md) · [Documentation](../README.md)

Updated 2026-10-13

## How to read this analysis

| Item | Definition |
| --- | --- |
| Purpose | Match JEPX price sensitivity observations to 30-minute market intervals and assess their quality for subsequent analysis. |
| Question | What period do the data cover? How do reference prices differ across releases? As additional sell or buy volume increases, do hypothetical prices move in the expected direction and change monotonically? |
| Measures | Reference price differences, price responses to additional sales and purchases of 500, 1,000 and 5,000 MW, missing values and rows that fail the monotonicity check. |
| Scope of the conclusion | The audit describes hypothetical responses along the published supply and demand curves and identifies data quality issues. It cannot establish actual execution prices, trading costs, causal effects or Greeks. |

## Objective

The audit matched the price sensitivity data published by JEPX to 30-minute day-ahead market observations and measured how hypothetical system prices change with additional sell or buy volume. It records coverage, reference price consistency and the shape of the hypothetical response before classifying market conditions.

Here, price sensitivity means the hypothetical price response to a change in trading volume. Greeks are partial derivatives of the function used to value a derivatives contract. Linear exposure coefficients specify quantities in the risk calculations. The analysis keeps these three concepts separate.

## Inputs and reproducibility

| Item | Value |
| --- | --- |
| Provider | [Japan Electric Power Exchange (JEPX)](https://www.jepx.jp/) |
| Dataset | Fiscal-year price sensitivity CSV files |
| Period | April 1, 2023 to October 3, 2026 |
| Resolution and count | 61,536 intervals of 30 minutes |
| Raw data | Save downloaded bytes and retrieval records locally in `data/raw/`, outside Git. |
| Acquisition configuration | `configs/sources/jepx-price-sensitivity-20261003.toml` |
| Acquisition configuration SHA-256 | `96017e4491fa7b4be9b06f2e7a105121a848e8c1603d171c972cbf270e6ae222` |
| Warehouse configuration SHA-256 | `62af0f3dae451dbe3bb78335b02d8476bdee1532dfb447beb6957029ca3c5ce2` |
| Run ID | `public-market-v1-20261010T120500Z-cb1466e8` |
| Aggregate results SHA-256 | `77ce95ab008f5b29f04a69932398992bfd9216ab5352e73d6b12f7156a10b0da` |
| DuckDB file SHA-256 | `43298890c460ba75140bd742bb11c0623d2fe6879f87738cfc03d40caa68ead8` |
| Logical fingerprint of the input database | `ec0cb663527f771f5450a8b58fcf7490bd83b3f5da5be529c862f23fc9c0b4d6` |
| Frozen results | [Summary JSON](price-sensitivity-v1.json) |

The analysis uses processed data published by the Japan Electric Power Exchange (JEPX).

JEPX states that it normally publishes the data on the delivery date. The files contain no publication timestamp. Chronological evaluations conservatively assume availability at 00:00 on the day after delivery. The actual publication time is unknown.

## Measures

Let $\mathcal T$ be the set of delivery intervals and $\mathcal Q=\{500,1000,5000\}\subset\mathbb N$ the set of additional volumes in MW. For each $t\in\mathcal T$ let $B_t\in\mathbb R$ denote the reference price in the price sensitivity CSV, and $V^{\text{sell}}_t(q),V^{\text{buy}}_t(q)\in\mathbb R$ the hypothetical prices for additional sales and purchases, respectively. All prices are in yen/kWh.

```math
\Delta^{\text{sell}}_t(q)=V^{\text{sell}}_t(q)-B_t,
\qquad
\Delta^{\text{buy}}_t(q)=V^{\text{buy}}_t(q)-B_t,
\qquad
(t,q)\in\mathcal T\times\mathcal Q.
```

Let $P_t\in\mathbb R$ be the system price in yen/kWh in the day-ahead market CSV available at the time of the audit. The difference between the published files is

```math
d_t=B_t-P_t,
\qquad
t\in\mathcal T.
```

The calculation uses $B_t$ as the reference for hypothetical price changes. Substituting $P_t$ would mix differences between releases into the sensitivity measure.

## Results

The table shows mean price changes over the full period. The sign gives the direction of the change relative to the reference price.

| Additional volume $q$ | Mean response to additional sales $\Delta^{\text{sell}}(q)$ | Mean response to additional purchases $\Delta^{\text{buy}}(q)$ |
| ---: | ---: | ---: |
| 500 MW | -0.2512 yen/kWh | 0.2556 yen/kWh |
| 1,000 MW | -0.5107 yen/kWh | 0.5083 yen/kWh |
| 5,000 MW | -2.9282 yen/kWh | 2.5416 yen/kWh |

The reference price $B_t$ differed from the market CSV price $P_t$ in 2,434 intervals (3.9554%). Across the full period, the mean absolute difference was 0.01134 yen/kWh and the maximum absolute difference was 7.00 yen/kWh.

| Fiscal year | Intervals | Mismatches | Mismatch rate | Mean absolute difference | Maximum absolute difference |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 2023 | 17,568 | 0 | 0.000% | 0.00000 yen/kWh | 0.00 yen/kWh |
| 2024 | 17,520 | 163 | 0.930% | 0.00679 yen/kWh | 4.32 yen/kWh |
| 2025 | 17,520 | 2,271 | 12.962% | 0.03304 yen/kWh | 7.00 yen/kWh |
| 2026 (through October 3) | 8,928 | 0 | 0.000% | 0.00000 yen/kWh | 0.00 yen/kWh |

The monotonicity check requires the following inequalities to hold for additional sales and purchases, respectively.

```math
B_t
\ge V^{\text{sell}}_t(500)
\ge V^{\text{sell}}_t(1000)
\ge V^{\text{sell}}_t(5000),
\qquad
t\in\mathcal T.
```

```math
B_t
\le V^{\text{buy}}_t(500)
\le V^{\text{buy}}_t(1000)
\le V^{\text{buy}}_t(5000),
\qquad
t\in\mathcal T.
```

The check failed in 4,714 intervals (7.6606%) on the sell side and 5,068 intervals (8.2358%) on the buy side. The published values alone cannot explain the failures. The audit retained these observations without treating them as missing values or correcting them as outliers.

## Storage in DuckDB

| Layer | Table or view | Contents |
| --- | --- | --- |
| Bronze | `bronze.source_snapshot` | Fiscal year, filename, SHA-256, row count and retrieval source identifier |
| Silver | `silver.price_sensitivity_interval` | Validated 30-minute observations, assumed availability time and input version |
| Gold | `gold.price_sensitivity` | Join with the market CSV, reference price difference and price changes by additional volume |
| Gold | `gold.daily_price_sensitivity` | Daily reference price differences and mean changes for an additional 1,000 MW |

The value at risk (VaR) and expected shortfall calculations currently exclude price sensitivity. After adding interconnector data, the next step is to compare price changes and risk measures across states defined by market splitting, interconnector congestion and price sensitivity.

## Limits of interpretation

- JEPX publishes hypothetical prices from a recalculation of market clearing. They do not measure actual order execution costs or causal effects.
- The three discrete volumes of 500 MW, 1,000 MW and 5,000 MW are insufficient to reconstruct a continuous supply or demand curve or estimate its local derivative.
- The audit records reference price mismatches as differences between releases. These data alone cannot establish the reason for a correction or the calculation process behind it.
- The analysis is retrospective because the publication time cannot be recovered. Chronological forecast evaluations must state the assumed availability time.
