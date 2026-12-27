# Topological analysis of JEPX spot prices

[日本語](../ja/results/market-topology-v1.md) · [Documentation](../README.md)

Updated 2026-10-13

## How to read this analysis

| Item | Definition |
| --- | --- |
| Purpose | Test whether persistent homology (PH) contributes information beyond standard price curve statistics in each application. |
| Question | With the inputs, normalization, filtration and chronological evaluation held fixed, does adding PH reduce forecast loss? What does PH capture in other applications? |
| Measures | Distances between similar days, intervals for paired regression and classification loss differences, delay embedding metrics and monthly merge distances for nine areas. |
| Scope of the conclusion | The current daily curve PH summaries showed no additional predictive value over standard statistics. This leaves open the value of PH for similar-day searches, regimes, area structure and other uses. |

## Scope and settings

The study covers the JEPX day-ahead market from April 1, 2023 through October 3, 2026. One public DuckDB build supplied the Tokyo daily price curves, 14-day delay embeddings, comparison of extra forecast features and monthly correlations for nine areas. All 1,282 days had 48 slots in all nine areas. No day was excluded.

Each day’s curve was standardized separately using z-scores. The delay embedding used 14 days, four dimensions, a lag of four slots and every fourth point. Forecast evaluation used five expanding chronological splits. See [definitions of persistent homology](../design/topology-methodology.md) for the formulas and uses and [evaluation design and decision rules](../design/evaluation-design.md) for statistical inference.

## Finding similar days

The three query dates represent a low-price day with many slots at 0.01 JPY/kWh, an ordinary day and the day with the highest price in the sample. The search used the larger of the bottleneck distances for valleys and peaks.

| Query day | Price profile | Nearest day | Distance |
| --- | --- | --- | ---: |
| 2023-06-04 | Daily mean 5.48 JPY/kWh, 17 slots at the floor | 2025-04-27 | 0.270 |
| 2024-01-15 | Daily mean 10.95 JPY/kWh | 2024-02-20 | 0.559 |
| 2026-04-28 | Daily maximum 64.28 JPY/kWh | 2026-04-20 | 0.345 |

After z-score normalization the ranking reflects the relative depth of valleys and prominence of peaks. It gives no distance in original price units.

## Adding forecast features

The comparison adds ordinary curve statistics, daily curve PH or both to the basic features. The statistics summarize range, ramps, lag-one autocorrelation, spectral entropy and harmonic power ratios. Only the previous day and the preceding seven-day average enter as inputs. Target-day prices are excluded.

The saved comparison uses weekday, annual cycle and weekend indicators. It predates the Cabinet Office holiday features. The current code shares a market calendar with the day-ahead forecasts. The published numbers retain their original feature definitions.

| Feature set | Daily maximum MAE | Daily maximum RMSE | Spike Brier score | Spike ROC AUC |
| --- | ---: | ---: | ---: | ---: |
| Basic features | 3.267 | 4.763 | 0.100 | 0.822 |
| Basic + curve statistics | 3.435 | 4.941 | 0.111 | 0.793 |
| Basic + daily curve PH | 3.596 | 5.065 | 0.142 | 0.799 |
| Basic + curve statistics + daily curve PH | 3.741 | 5.235 | 0.147 | 0.777 |

Regression errors are in JPY/kWh. Basic features alone ranked first on all four metrics. To isolate the incremental value of PH, the primary comparison adds PH to the baseline that already includes ordinary curve statistics.

![Effect of adding daily curve PH to ordinary curve statistics](../assets/topology-ablation-v1.svg)

## Intervals for the incremental value of PH

Pair daily absolute regression errors and daily Brier losses on identical evaluation dates. The 1,045 days from five splits were pooled. Seven-day moving blocks stayed within split boundaries. The 95% confidence intervals for mean differences use 2,000 resamples with seed 577. Subtracting loss with ordinary statistics from loss with statistics and PH makes positive differences indicate deterioration.

| Task | Baseline loss | With PH | Mean difference | 95% confidence interval |
| --- | ---: | ---: | ---: | ---: |
| Next-day maximum price regression, absolute error | 3.435 | 3.741 | +0.306 | [+0.191, +0.445] |
| Spike classification, Brier loss | 0.1110 | 0.1468 | +0.0358 | [+0.0205, +0.0535] |

Both intervals had lower bounds above zero. Under the [evaluation rules](../design/evaluation-design.md), this supports an increase in loss for the study period, normalization, summaries and estimators used here. PH provided no detectable gain either alongside the basic features or conditional on ordinary curve statistics.

This conclusion covers only dimension-zero PH of daily curves summarized by the previous day and seven-day mean for Ridge and logistic regression. It does not establish the ineffectiveness of PH generally, similar-day retrieval, delay embeddings, other areas or other vectorizations.

## Regime indicators from delay embeddings

Sliding a 14-day window forward one day at a time produced dimension-one PH indicators for 1,269 days. On April 28, 2026, the day of the sample’s highest price, maximum dimension-one lifetime was 0.590 against a preceding seven-day average of 0.493. Despite the increase, the day fell outside the top five.

The maximum was 2.232 on February 19, 2024. This metric describes the strength of a periodic geometric structure. It measures neither price level nor anomaly severity directly. Retrospective event selection also precludes a claim of predictive power. January 2021 lies outside the input period and was not tested.

## Monthly structure across nine areas

The run produced 43 months. Excluding partial October 2026 left 42 months for comparison. Constant series invalidated none. The largest distance at which all nine areas finally merged was 0.575 in November 2023. Hokkaido and Tohoku merged early at 0.008 that month. Their component joined the component on the Chubu side at 0.575.

Tokyo had the largest nearest-neighbor distance that month at 0.281. Final merge distance and isolation measured by nearest-neighbor distance have different definitions and need not describe the same phenomenon. Correlation distance cannot establish a causal effect of interconnector constraints.

## Reproduction

```sh
uv run --locked jepx-market validate-topology configs/topology.toml
make topology
```

The saved run ID is `market-topology-v1-20261010T121019Z-aae95543`, the logical input database fingerprint is `ec0cb663527f771f5450a8b58fcf7490bd83b3f5da5be529c862f23fc9c0b4d6` and the configuration SHA-256 is `4ffedab04a3c2f5e99e5a6180617692cc55387835fc3860e8e35221b091ff662`. Full persistence diagrams, similar days, split-level evaluations, daily regime indicators and monthly minimum spanning trees remain in run artifacts outside Git. The report publishes aggregates only.

Machine-readable [summary JSON](market-topology-v1.json)

Derived from data published by the Japan Electric Power Exchange (JEPX).
