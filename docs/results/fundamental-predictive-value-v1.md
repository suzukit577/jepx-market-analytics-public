# Incremental predictive value of public fundamentals

[日本語](../ja/results/fundamental-predictive-value-v1.md) · [Documentation](../README.md)

Updated 2026-10-16

## How to read this analysis

| Item | Definition |
| --- | --- |
| Purpose | Measure what published demand, weather and generation observations add to day-ahead price forecasts based on market history. |
| Question | Do improvements in daily forecast error persist across feature groups, representations, model settings and evaluation periods? |
| Measures | Differences in daily MAE, 95% intervals, selected model configurations, errors by market condition and changes in input distributions across four non-overlapping evaluation windows. |
| Scope of the conclusion | The results support deterioration for all three models with the full lagged set and derived features. For LightGBM, some demand, weather and prior-week proxy results were indistinguishable from market history alone. They remain candidates for prospective evaluation. |

## Purpose and hypothesis

The earlier experiment added 27 exogenous features at once with fixed settings for each model. It could not distinguish a lack of predictive information from a poor choice of features or settings. This study revisits the same 48 day-ahead slots in Tokyo in three steps.

1. Add demand, weather and generation separately to see which groups affect error.
2. Compare all lagged observations with derived features to distinguish simple inclusion of all columns from nonlinear transformations.
3. Select hyperparameters entirely within the training period for each outer origin, then test on 90 days held out from selection.

The loss difference between candidate $c$ and market-history baseline $b$ on evaluation day $d$ uses the mean absolute error across 48 slots.

```math
\Delta_{c,d}
=
\frac{1}{48}\sum_{s=1}^{48}
\left|y_{d,s}-\widehat y^{(c)}_{d,s}\right|
-
\frac{1}{48}\sum_{s=1}^{48}
\left|y_{d,s}-\widehat y^{(b)}_{d,s}\right|.
```

A value of $\Delta_{c,d}<0$ indicates improvement from the additional features and $\Delta_{c,d}>0$ indicates deterioration. To retain dependence between days, the 95% interval for the mean difference uses 2,000 moving-block bootstrap replicates with seven-day blocks.

## Comparison design

| Feature set | Inputs beyond market history | Available at forecast time? | Effective inputs |
| --- | --- | --- | ---: |
| `weekly_proxy` | Demand, weather and generation seven days earlier | Yes | 59 |
| `demand` | Demand 2, 7 and 14 days earlier | Yes | 53 |
| `weather` | Temperature, wind speed and solar radiation 2, 7 and 14 days earlier | Yes | 59 |
| `generation` | Hydro, coal, gas, oil and other generation 3, 7 and 14 days earlier | Yes | 65 |
| `all_raw` | All lagged observations above | Yes | 77 |
| `all_derived` | Lagged observations, differences over time, nonlinear temperature features and total generation | Yes | 107 |
| `oracle_all` | Actual demand, weather and generation on the target day | No | 59 |

All sets share 50 market and calendar features. The training data alone determined exclusions. Nuclear, solar and wind generation lacked sufficient finite observations for use as model inputs during the study period. The generation features therefore cover only part of the published mix.

`oracle_all` uses same-day observations that are unavailable in operation. Adding variables to a finite sample with a fixed set of candidate models cannot establish a theoretical upper bound on information value. Worse results would rule out neither information in same-day fundamentals nor the usefulness of forecast inputs.

The comparison covers four Ridge penalties and three configurations each for LightGBM and a fully connected neural network. Four non-overlapping 90-day windows form the outer evaluation. Selection uses three 30-day validation windows at the end of each outer training period. The neural network’s outer forecast averages three seeds.

## Aggregate results

The table gives the change in MAE relative to the same model using market history alone. Parentheses show conclusions from the 95% intervals.

| Additional features | Ridge | LightGBM | Fully connected NN |
| --- | ---: | ---: | ---: |
| Prior-week proxy | +0.61% (worse) | +0.43% (inconclusive) | +1.36% (worse) |
| Demand | +1.14% (worse) | +0.49% (inconclusive) | +1.71% (worse) |
| Weather | +0.28% (inconclusive) | +0.10% (inconclusive) | +0.93% (worse) |
| Generation | +2.67% (worse) | +1.19% (worse) | +3.73% (worse) |
| All lagged observations | +3.51% (worse) | +1.78% (worse) | +5.64% (worse) |
| All lagged observations and derived features | +5.23% (worse) | +2.29% (worse) | +6.30% (worse) |
| Same-day observations, diagnostic only | +9.48% (worse) | +12.04% (worse) | +2.99% (inconclusive) |

![Incremental predictive value of public fundamentals](../assets/fundamental-predictive-value-v1.svg)

## Interpretation

### 1. Tuning alone did not reverse the deterioration

The selected configurations varied by origin and feature set. LightGBM chose `compact_regularized` at three of four origins using only market history and `strong_regularization` at three of four with all lagged observations. The selected neural network also changed. Even after allowing settings to adapt to feature count, aggregate performance deteriorated with the full lagged set and derived features.

### 2. Incremental value varies over time

In the first window, the prior-week proxy and demand improved LightGBM. The prior-week proxy, demand and weather improved the neural network. In the second window all six feature sets improved LightGBM, the prior-week proxy and generation improved the neural network, and generation improved Ridge. In the third window every set worsened all three models. In the fourth, only some sets improved Ridge and LightGBM. Across these four windows the results show no consistent gain, leaving open the possibility of gains in specific periods.

### 3. Gains in particular market conditions do not generalize

Some combinations improved performance during spikes or high prices at one origin and performed much worse during high prices at another. Adding all lagged observations to the neural network reduced MAE by 0.197 JPY/kWh during spikes at the first origin but increased it by 0.572 JPY/kWh during high prices at the third. Given these reversals, averages alone cannot justify adopting a model conditional on market state.

### 4. Input distributions shifted even for market features

In the fourth window, standardized mean differences reached 3.04 for the previous day’s maximum price and 3.31 for its maximum area spread. The latter fell outside the training range on 30% of evaluation days. Even the market baseline experienced distribution shifts, complicating attempts to separate feature value from the choice of period.

## Decision rationale

The standard forecast excludes `all_raw` and `all_derived` for now. LightGBM results for demand, weather and the prior-week proxy were inconclusive. Retest them over a preregistered future period if day-ahead demand and weather forecasts with reconstructible publication times become available. Results for lagged observations cannot establish forecast input performance.

This exploratory reanalysis used previously observed periods to formulate hypotheses and candidates. It uses no multiple-comparison adjustment and covers one area (Tokyo), four origins and a limited set of models. It establishes no causal effect, transfer to other areas or future operational performance.

## Saved artifacts and reproduction

- Run ID `fundamental-predictive-value-v1-20261015T203540Z-3548ec65`
- Input database logical fingerprint `d09c18c3b39242c9da725bbdc4a565f14338a4c35e1de5a600bc16919f9a5cfe`
- Configuration SHA-256 `6eed7f761904d3e5d92f02651ec21dd449c90753052e52fb31e336b18a8539ce`
- Runtime 2,391.98 seconds
- Saved results in [summary JSON](fundamental-predictive-value-v1.json), [paired comparisons CSV](fundamental-predictive-value-comparisons-v1.csv), [metrics by origin CSV](fundamental-predictive-value-origins-v1.csv) and [metrics by market condition CSV](fundamental-predictive-value-slices-v1.csv)

Local artifacts also include 320 inner candidate evaluations, 8,640 daily losses, 96 sets of half-hourly forecasts, missingness and distribution shifts, selected and excluded columns, and standard deviations across neural network seeds. Git excludes individual predictions and large diagnostic tables.

```sh
make fundamental-study
make figures
```

Derived from data published by [JEPX](https://www.jepx.jp/), [OCCTO](https://www.occto.or.jp/institution/keitoujouhou/) and the [Japan Meteorological Agency’s historical weather download service](https://www.data.jma.go.jp/risk/obsdl/).
