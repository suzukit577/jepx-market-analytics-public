# Reassessing next-day price scenarios after correcting the OU model

[日本語](../ja/results/path-risk-v3.md) · [Documentation](../README.md)

Updated 2026-11-15

## How to read this analysis

| Item | Definition |
| --- | --- |
| Purpose | Correct the innovation covariance across 48 intervals in the daily Ornstein–Uhlenbeck (OU) model. Reassess calibration of prices and cumulative purchase losses over the same 368 days. |
| Question | After correcting dependence across intervals, do problems remain in the frequency and clustering of value at risk (VaR) exceedances, marginal distributions or seasonal fit? |
| Measures | Daily 95% and 99% VaR exceedances, coverage tests, pointwise interval coverage, continuous ranked probability score (CRPS), energy score, variogram score, correlations in generated curves and predicted probabilities of high-price days. |
| Scope of the conclusion | The correction reduced OU tail underestimation, but calibration remained poor at both levels. Full-period tests did not reject the additive and EWMA bootstraps. They cannot establish seasonal stability or fit of expected shortfall (ES). |

## Conditions and comparability with v2

The study preserved [v2](path-risk-v2.md) and reevaluated the same 368 Tokyo delivery days from 2025-10-01 through 2026-10-03. Only daily OU had generated the 48 innovations independently. The correction draws them jointly using the covariance estimated from the immediately preceding calibration window. See [risk measurement](../design/risk-methodology.md#comparing-next-day-price-curve-scenarios) for equations and [evaluation design](../design/evaluation-design.md#rolling-evaluation-of-probabilistic-price-curves) for decision rules.

| Fixed condition | Value |
| --- | --- |
| Market and loss | Tokyo. The unit-exposure benchmark buys 1 MWh in each of the next day’s 48 intervals. Loss is the cumulative change in purchase cost from the previous day’s prices in the same intervals. |
| Rolling calibration | 365 calendar days immediately before each evaluation day, 2,000 curves per method |
| Fixed-origin comparison | Calibrate on 2023-04-01 through 2026-10-03 and generate 100,000 next-day curves per method |
| EWMA and Gaussian factors | Exponentially weighted moving average (EWMA) with a 30-day half-life and 20-day initialization, 5 factors for the Gaussian model |
| Price bounds | Floor of 0.01 JPY/kWh, analytical ceiling of 1,000 JPY/kWh |
| Randomness | Base seed 20261008, fixed by delivery day and method in rolling runs |
| Supplementary diagnostics | Variogram score of order 0.5, average correlation across all interval pairs and probability of exceeding the preceding window’s 95th percentile of daily maximum prices |

Every rolling summary statistic for the 3 bootstrap methods matched v2. For the Gaussian factor model, exceedance counts, coverage, distribution scores and test results also matched. Differences in monetary aggregates were below $10^{-10}$ JPY and attributable to floating-point rounding. Conditions for these 4 methods were unchanged. Comparing the old and corrected OU results measures the effect of the implementation change on the same data. It provides no evidence of improvement in a previously unseen period.

## Full-period calibration

The number of days exceeding the OU 95% VaR fell from 170 (46.20%) in v2 to 74 (20.11%). The exceedance rate still far exceeded the nominal 5%. Even at 99% VaR, 30 days (8.15%) exceeded the estimate. Preserving dependence alone did not capture the tail of daily purchase losses adequately.

| Method | 95% VaR exceedance rate | 99% VaR exceedance rate | 95% pointwise coverage | CRPS | Energy score | Variogram score |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Multiplicative bootstrap | 2.72% | 0.82% | 92.12% | 2.629 | 3.708 | 1.714 |
| Additive bootstrap | 6.25% | 1.90% | 89.44% | 2.469 | 3.332 | 1.121 |
| EWMA bootstrap | 4.08% | 1.63% | 92.99% | 2.384 | 3.189 | 1.107 |
| Gaussian factor model | 7.61% | 4.08% | 88.28% | 2.449 | 3.280 | 1.143 |
| Daily OU | 20.11% | 8.15% | 87.91% | 2.296 | 3.039 | 0.948 |

All 3 distribution scores are in JPY/kWh. Lower scores are better. OU had the lowest average score on each measure, yet its pointwise coverage fell short of 95% and its cumulative loss distribution remained poorly calibrated. A high ranking on mean scores cannot establish tail fit. The study did not test differences between methods’ scores for statistical significance.

| Method | Level | Exceedance days | Kupiec p-value | Independence p-value | Conditional coverage p-value |
| --- | ---: | ---: | ---: | ---: | ---: |
| Multiplicative bootstrap | 95% | 10 | 0.0284 | 0.454 | 0.0684 |
| Multiplicative bootstrap | 99% | 3 | 0.713 | 0.824 | 0.912 |
| Additive bootstrap | 95% | 23 | 0.289 | 0.68 | 0.523 |
| Additive bootstrap | 99% | 7 | 0.122 | 0.602 | 0.264 |
| EWMA bootstrap | 95% | 15 | 0.401 | 0.258 | 0.371 |
| EWMA bootstrap | 99% | 6 | 0.265 | 0.655 | 0.487 |
| Gaussian factor model | 95% | 28 | 0.0324 | 0.919 | 0.101 |
| Gaussian factor model | 99% | 15 | 8.29e-06 | 0.258 | 2.56e-05 |
| Daily OU | 95% | 74 | 1.9e-24 | 2.16e-07 | 3.56e-29 |
| Daily OU | 99% | 30 | 4.24e-18 | 0.0071 | 1.25e-18 |

At 5% significance, the tests indicated miscalibration at both 95% and 99% for OU and the Gaussian factor model and at 95% for the multiplicative bootstrap. The tests also rejected independence of OU exceedances at both levels. No test rejected the additive or EWMA bootstrap at either level. The expected number of exceedance days was just 3.68 at 99%, so failure to reject is particularly weak evidence of fit there. The JSON retains ES residuals on exceedance days. Formal assessment of ES fit remains pending.

## Dependence and high-price days

Correlations were defined for all 1,128 interval pairs at every origin for every method. The means below describe the generated distributions. They do not measure agreement with observed correlations. All methods share the same observed high-price frequency of 47 days out of 368 (12.77%).

| Method | Mean correlation between intervals | Mean predicted probability of a high-price day |
| --- | ---: | ---: |
| Multiplicative bootstrap | 0.243 | 25.12% |
| Additive bootstrap | 0.248 | 15.67% |
| EWMA bootstrap | 0.275 | 17.61% |
| Gaussian factor model | 0.228 | 14.03% |
| Daily OU | 0.308 | 5.07% |

The corrected OU now generates curves with positive correlation across intervals, but its mean predicted probability of a high-price day falls below the observed frequency. The multiplicative bootstrap shows a large gap in the opposite direction. The threshold is the 95th percentile of daily maximum prices in the preceding 365 days. That definition does not force an observed rate of 5%. Average predicted and observed frequencies alone cannot establish conditional calibration.

## Diagnostics by quarter and season

The tables count days exceeding 95% daily VaR. Each row uses a common denominator for all methods. All periods are retained, including the last 3 days.

| Quarter | Days | Multiplicative | Additive | EWMA | Gaussian factor | OU |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2025-Q4 | 92 | 0 | 1 | 1 | 1 | 1 |
| 2026-Q1 | 90 | 4 | 8 | 9 | 8 | 11 |
| 2026-Q2 | 91 | 6 | 10 | 2 | 12 | 36 |
| 2026-Q3 | 92 | 0 | 4 | 3 | 7 | 26 |
| 2026-Q4 | 3 | 0 | 0 | 0 | 0 | 0 |

| Season | Days | Multiplicative | Additive | EWMA | Gaussian factor | OU |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Winter (December–February) | 90 | 0 | 2 | 3 | 2 | 2 |
| Spring (March–May) | 92 | 10 | 16 | 8 | 17 | 35 |
| Summer (June–August) | 92 | 0 | 1 | 1 | 3 | 25 |
| Autumn (September–November) | 94 | 0 | 4 | 3 | 6 | 12 |

OU had 36 exceedance days out of 91 in 2026 Q2 and 26 out of 92 in Q3. The additive and EWMA bootstraps also had different exceedance frequencies in spring and summer. Full-period non-rejection cannot establish seasonal stability. OU had the lowest CRPS from 2025 Q4 through 2026 Q2. In 2026 Q3, the Gaussian factor model, EWMA and additive methods all had lower CRPS. The [period summary CSV](path-risk-v3-periods.csv) contains every metric by period.

Quarters and seasons partition the same 368 days in different ways. They are descriptive diagnostics with no independent replication. Autumn includes both ends of the evaluation period. The study did not join noncontiguous days within a season for independence tests or draw conclusions from the final 3-day period.

## Interpretation and remaining tests

The reevaluation separates the old implementation’s independent innovations from the remaining problems in the corrected model’s distributional assumptions. Although the full-period tests did not reject VaR coverage for additive or EWMA resampling, every method fell short of nominal 95% pointwise coverage. Calibration by season and market state, formal ES testing and sensitivity to price bounds, EWMA half-life, factor count and scenario count remain untested.

The study has not linked these scenarios to a point forecast model. The [published v1 forecasts](price-forecast-rolling-v1.md) retain the limitations of their different objectives and exploratory reanalysis. Mean absolute errors from point forecasts with different periods or loss definitions cannot establish an improvement in daily purchase losses. The next steps in the [roadmap](../reference/roadmap.md#comparing-forecast-based-scenarios) are to consolidate existing findings and test the connection under common information cutoffs and evaluation dates.

## Provenance and reproduction

- Run ID `path-risk-v3-20261114T234722Z-3779a04f`
- Logical fingerprint of the input database `ec0cb663527f771f5450a8b58fcf7490bd83b3f5da5be529c862f23fc9c0b4d6`
- Configuration SHA-256 `6edc5faed3abfdb045ec316d89c63efdf6f69111fdd1859fcf8a2a235d897f59`
- Dependency lockfile SHA-256 `9383abf850c432f4b23240a7c5ebaa0b10e15bd1b87157ced79f6c9d12b2d799`
- Base commit `bfc8f35e294febd3b8e6b7c74c863460eeacfeb9`. The run used an uncommitted working tree after the diagnostics were added. The summary JSON records the SHA-256 of every package file. The base commit alone cannot reproduce the added diagnostics.
- The run used Python 3.13.6. Repeating it reproduced the SHA-256 hashes of all 5 numerical artifacts.
- Archived artifacts include the [summary JSON](path-risk-v3.json), [fixed-origin CSV](path-risk-v3.csv) and [period CSV](path-risk-v3-periods.csv). They exclude raw market data and daily and interval-level detail.

```sh
make path-risk
```

The existing v2 figures and static dashboard show historical results. Use this report and its linked JSON and CSV files for the archived v3 values.

The analysis uses processed data published by the [Japan Electric Power Exchange (JEPX)](https://www.jepx.jp/). See [data sources](../sources/data-sources.en.md#jepx) and the configuration for terms of use and input versions.
