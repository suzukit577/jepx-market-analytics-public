# What the backtests found

[Overview](../../README.md) · [Methods](../design/methods.md) · [Report index](README.md) · [日本語の分析レポート一覧](../ja/results/README.md)

## Regional prices

At least one area price differed from the system price in 94.2% of 61,536 intervals. Starting on 1 April 2025, the interconnector analysis covered 13 boundaries. Of 262,584 boundary and interval pairs, 7,148 had zero available capacity. Among the 255,436 classified pairs, price separation occurred in 68.5% of congested cases and 6.0% of uncongested cases. The measures are simultaneous and cannot identify which factors caused the difference.

The [market overview](market-overview-v1.md), [price distribution](market-eda-v1.md), [price sensitivity](price-sensitivity-v1.md), [interconnector inputs](interconnector-data-v1.md) and [boundary study](interconnector-market-state-v1.md) document the underlying series and exclusions.

## Tokyo forecasts

The rolling study covered 29 September 2025 through 23 September 2026. Each fitted model had lower mean absolute error than the previous-day baseline in all four 90-day periods. All errors and differences below are in JPY/kWh.

| Forecast | Mean absolute error | Difference from previous day | Individual 95% interval for the difference |
| --- | ---: | ---: | ---: |
| Previous day, same interval | 3.058 | 0 | Reference |
| Multilayer perceptron | 2.478 | −0.580 | [−0.799, −0.431] |
| Ridge | 2.510 | −0.548 | [−0.740, −0.411] |
| LightGBM | 2.555 | −0.503 | [−0.702, −0.357] |
| Previous week, same interval | 3.444 | +0.387 | [+0.089, +0.719] |
| Median for the same weekday and interval | 5.143 | +2.085 | [+1.431, +2.692] |

The multilayer perceptron led in three periods and LightGBM in one. In version 1 the neural network targeted a conditional median while Ridge and LightGBM targeted conditional means. Differences in loss functions and prior use of the evaluation period limit what we can infer about the model architectures.

The [rolling study](price-forecast-rolling-v1.md) and the [single-split forecast](price-forecast-v1.md) use different evaluation designs. The [nine-area comparison](area-comparison-v1.md) uses a single split and found no single winner across all areas.

## Daily purchase costs

From 1 October 2025 through 3 October 2026, each method generated next-day curves for 368 days in Tokyo. The first two columns of percentages report how often daily losses exceeded the estimated thresholds. The third shows coverage for individual intervals.

| Method | 95% VaR exceedances | 99% VaR exceedances | 95% pointwise coverage | CRPS | Energy score | Variogram score |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Multiplicative bootstrap | 2.72% | 0.82% | 92.12% | 2.629 | 3.708 | 1.714 |
| Additive bootstrap | 6.25% | 1.90% | 89.44% | 2.469 | 3.332 | 1.121 |
| EWMA bootstrap | 4.08% | 1.63% | 92.99% | 2.384 | 3.189 | 1.107 |
| Gaussian factor model | 7.61% | 4.08% | 88.28% | 2.449 | 3.280 | 1.143 |
| Daily Ornstein–Uhlenbeck | 20.11% | 8.15% | 87.91% | 2.296 | 3.039 | 0.948 |

Modeling correlations between the 48 innovations reduced 95% exceedances for the daily Ornstein–Uhlenbeck model from 170 to 74 days on the same sample. At 99%, there were still 30 exceedances. The model scored best on all three average distribution measures. The study did not test differences between those scores for statistical significance. The additive and EWMA methods passed some full-period diagnostics but still showed seasonal bias.

The [original scenarios](path-risk-v1.md), [previous model](path-risk-v2.md) and [current results](path-risk-v3.md) record each version. The [interval estimates](risk-baseline-v1.md) and [interval backtest](risk-backtest-v1.md) measure a different exposure. In the latter, the EWMA method’s 95% threshold was exceeded in 5.11% of intervals, often in clusters.

## Additional inputs

The [exploratory correlations](fundamentals-eda-v1.md) compare contemporaneous values. The [extended forecast](price-forecast-fundamentals-v1.md) and [feature comparison](fundamental-predictive-value-v1.md) examine predictive value. Adding all lagged and derived features increased MAE for Ridge, LightGBM and the neural network. For LightGBM the differences for demand, weather and prior-week proxies were inconclusive. These results do not establish the value of actual next-day forecasts.

In the [Tokyo topology study](market-topology-v1.md), adding persistent homology features increased next-day maximum price MAE by 0.306 JPY/kWh and the spike classification Brier score by 0.0358. This result applies to the preprocessing tested.
