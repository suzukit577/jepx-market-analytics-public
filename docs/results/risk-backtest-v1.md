# Rolling VaR backtest for JEPX price changes

[日本語](../ja/results/risk-backtest-v1.md) · [Documentation](../README.md)

Updated 2026-10-13

## How to read this analysis

| Item | Definition |
| --- | --- |
| Purpose | Backtest value at risk (VaR) for a 1 MWh purchase in Tokyo in chronological order, using only the 365 days before each evaluation date for estimation. |
| Question | How close are exceedance rates to their nominal targets? Do exceedances become less persistent, less concentrated under specific conditions, or less severe? |
| Measures | Exceedance rates at 95% and 99%, consecutive exceedance episodes, transition rates, conditional exceedance rates, the amount by which losses exceed VaR, and expected shortfall (ES) residuals. |
| Scope of the conclusion | EWMA improved exceedance frequency and severity relative to unconditional historical simulation. Dependence among the 48 intervals in each day prevents us from establishing calibration from interval-level p-values. |

## Objective

The backtest compares three unconditional methods, historical simulation by season and time of day, and historical simulation filtered with an exponentially weighted moving average (EWMA). It follows changes in the price of a 1 MWh purchase in Tokyo from one day to the next for the same delivery interval. Each VaR and ES estimate uses only the preceding 365 days. The forecasts exclude future realized prices, area price separation, and interconnector congestion.

The calendar-based method groups months into four seasons and divides each day into four 6-hour periods. It calculates the threshold using only past intervals in the same season and time period as the forecast interval. The EWMA method standardizes past losses using the variance at the time and rescales them to the variance at the end of the estimation window. The two benchmarks account for known calendar differences and recent variance levels, respectively.

## Calculation settings

| Item | Value |
| --- | --- |
| Data providers | JEPX, OCCTO |
| Factor construction period | 2023-04-01 to 2026-10-03 |
| Evaluation period | 2024-04-01 to 2026-10-03 |
| Evaluation days and intervals | 916 days, 43,968 intervals |
| Estimation window | 365 days immediately before each evaluation date |
| Unconditional sample size | 17,520 intervals |
| Conditional sample size | 1,080–1,104 intervals in the same season and 6-hour period |
| EWMA | 30-day half-life, 30-day initialization period |
| Factor change | Difference from the previous day for the same 30-minute interval |
| Unit of comparison | 1 MWh purchase in Tokyo |
| Confidence levels | 95%, 99% |
| Monte Carlo | 100,000 scenarios per date, base random seed 20261004 |
| JEPX data configuration SHA-256 | `019e8946dc6ae740b13d47cc6c73c9904f098096823559de6882706b8b2856bb` |
| Backtest configuration SHA-256 | `61bebf9ade1a82248b8b9fde68657ad52059d6636f41890d98a037685c6e8711` |
| Logical fingerprint of the input database | `ec0cb663527f771f5450a8b58fcf7490bd83b3f5da5be529c862f23fc9c0b4d6` |
| Frozen results JSON SHA-256 | `1131874454799203b1579dbad50f394929d5320180145886e8172aafb3bc9f77` |
| Run ID | `risk-backtest-v1-20261010T121027Z-fc547837` |

The analysis uses data published by the Japan Electric Power Exchange (JEPX) and the Organization for Cross-regional Coordination of Transmission Operators, Japan (OCCTO).

## Unconditional coverage

The expected exceedance rate is 5% for 95% VaR and 1% for 99% VaR. The table shows observed rates and, for reference, the Kupiec test under the assumption that each interval is an independent Bernoulli trial. The 48 intervals of a day share a VaR threshold in the daily models, and exceedances occur in runs. This dependence rules out using the asymptotic distribution of the test statistic as a formal basis for selecting a method.

| Method | Level | Mean VaR (yen) | Mean ES (yen) | Exceedances | Observed rate | Kupiec test, $p$ (reference) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Historical simulation | 95% | 5,365 | 8,825 | 2,688 | 6.11% | $3.46\times10^{-25}$ |
| EWMA-filtered historical simulation | 95% | 6,219 | 10,009 | 2,248 | 5.11% | 0.279 |
| Historical simulation by season and time of day | 95% | 5,142 | 7,515 | 2,798 | 6.36% | $1.81\times10^{-36}$ |
| Variance–covariance | 95% | 5,733 | 7,188 | 2,455 | 5.58% | $3.46\times10^{-8}$ |
| Gaussian Monte Carlo | 95% | 5,732 | 7,187 | 2,460 | 5.59% | $1.89\times10^{-8}$ |
| Historical simulation | 99% | 10,764 | 14,308 | 695 | 1.58% | $1.60\times10^{-29}$ |
| EWMA-filtered historical simulation | 99% | 12,071 | 16,129 | 524 | 1.19% | $8.75\times10^{-5}$ |
| Historical simulation by season and time of day | 99% | 9,094 | 11,274 | 727 | 1.65% | $2.47\times10^{-36}$ |
| Variance–covariance | 99% | 8,106 | 9,286 | 1,433 | 3.26% | $2.97\times10^{-311}$ |
| Gaussian Monte Carlo | 99% | 8,106 | 9,286 | 1,431 | 3.25% | $3.30\times10^{-310}$ |

EWMA brought the observed rates to 5.11% at the 95% level and 1.19% at the 99% level. Only the 95% EWMA result has a reference p-value of at least 5%. The independence assumption fails, so this result cannot establish unconditional coverage. The calendar-based method reduced the concentration of exceedances in particular groups, although its overall 99% VaR exceedance rate was 1.65%.

Gaussian Monte Carlo draws from the Gaussian distribution obtained by projecting the factors onto the linear loss. Its agreement with the variance–covariance method confirms computational consistency. Both methods use the same distributional model.

### Sensitivity to the EWMA half-life

The analysis fixed the 30-day half-life before evaluation to capture changes in variance on a monthly scale. The sensitivity analysis varied only the half-life, using 14 and 60 days with the same 30-day initialization period.

| Half-life | 95% exceedance rate | 95% Kupiec test, $p$ (reference) | 99% exceedance rate | 99% Kupiec test, $p$ (reference) |
| ---: | ---: | ---: | ---: | ---: |
| 14 days | 5.13% | 0.202 | 1.11% | 0.0179 |
| 30 days | 5.11% | 0.279 | 1.19% | $8.75\times10^{-5}$ |
| 60 days | 5.22% | 0.0339 | 1.30% | $1.77\times10^{-9}$ |

At 99%, the rate for 14 days was closer to the target than the rate for 30 days. Choosing the half-life on this evaluation period would introduce selection bias. The main setting therefore remains 30 days. The table describes parameter sensitivity only.

## Persistence of exceedances

At the 99% level, the Christoffersen independence statistic was 3,465 for unconditional historical simulation, 2,812 for EWMA, and 2,851 for the calendar-based method. Under the independent-trials assumption, the reference p-values were all numerically zero.

These results reflect both serial dependence in 30-minute price changes and the use of a common forecast threshold across 48 intervals in a day or 12 intervals in a 6-hour period. A decrease in the likelihood ratio alone cannot establish model validity.

An episode is a run of VaR exceedances at consecutive 30-minute intervals. A gap in the data ends an episode. The table reports episode lengths and the amount by which realized losses exceeded VaR at the 99% level.

| Method | Episodes | Mean length (intervals) | Longest (intervals) | Share of exceedances in multi-interval episodes | Mean excess over VaR (yen) | Maximum excess over VaR (yen) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Historical simulation | 224 | 3.10 | 20 (10 hours) | 85.5% | 4,311 | 35,460 |
| EWMA-filtered historical simulation | 169 | 3.10 | 17 (8.5 hours) | 85.9% | 3,485 | 23,683 |
| Historical simulation by season and time of day | 299 | 2.43 | 20 (10 hours) | 79.1% | 3,769 | 28,950 |
| Variance–covariance | 394 | 3.64 | 22 (11 hours) | 89.1% | 4,138 | 39,458 |
| Gaussian Monte Carlo | 394 | 3.63 | 22 (11 hours) | 89.1% | 4,136 | 39,455 |

EWMA reduced the number of exceedances and the maximum excess over VaR. Even so, 85.9% of exceedances belonged to multi-interval episodes. Even after adjusting for time-varying variance, periods of high volatility may persist or intervals within a day may remain dependent.

To check whether this persistence occurs at both confidence levels, the analysis compares exceedance transitions at 95% and 99%. The estimates $\hat\pi_{01}$ and $\hat\pi_{11}$ give the exceedance rate in the next interval following a non-exceedance and an exceedance, respectively.

| Method | Level | Share of exceedances in multi-interval episodes | $\hat\pi_{01}$ | $\hat\pi_{11}$ |
| --- | ---: | ---: | ---: | ---: |
| Historical simulation | 95% | 90.1% | 1.70% | 73.9% |
| EWMA-filtered historical simulation | 95% | 88.7% | 1.48% | 72.6% |
| Historical simulation by season and time of day | 95% | 86.0% | 2.12% | 68.8% |
| Historical simulation | 99% | 85.5% | 0.52% | 67.8% |
| EWMA-filtered historical simulation | 99% | 85.9% | 0.39% | 67.7% |
| Historical simulation by season and time of day | 99% | 79.1% | 0.69% | 58.9% |

Even with EWMA, an exceedance was followed by another in 72.6% of cases at the 95% level and 67.7% at the 99% level. The pattern persists across thresholds and survives variance rescaling.

These figures alone cannot establish the existence of latent regimes. Sharing a threshold across a day or a 6-hour period also affects episode length. A model of persistent states would need to improve results in a chronological backtest before adoption.

## Conditional exceedance rates for 99% VaR

### Season

| Season | Unconditional historical simulation | EWMA | Historical simulation by season and time of day |
| --- | ---: | ---: | ---: |
| Spring | 4.01% | 2.43% | 2.04% |
| Summer | 0.89% | 0.57% | 1.84% |
| Autumn | 0.79% | 0.72% | 1.45% |
| Winter | 0.27% | 1.03% | 1.08% |

Compared with unconditional historical simulation, EWMA reduced the spring exceedance rate from 4.01% to 2.43%, still above the 1% target. Rates in summer and autumn were already below 1% and fell further. The [seasonal results](risk-backtest-v1.json) record exceedance counts and rates, so they cannot establish how the thresholds themselves changed. The calendar-based method narrowed seasonal differences further, but its overall exceedance rate moved farther from the target.

### Time of day

| Time of day | Unconditional historical simulation | EWMA | Historical simulation by season and time of day |
| --- | ---: | ---: | ---: |
| 00–06 | 0.09% | 0.09% | 1.33% |
| 06–12 | 2.27% | 1.94% | 1.65% |
| 12–18 | 3.22% | 2.33% | 1.72% |
| 18–24 | 0.75% | 0.41% | 1.92% |

EWMA lowered the morning and daytime exceedance rates, with differences between time periods still apparent. The calendar-based method narrowed these differences, but every period exceeded 1%. Combining known calendar effects with recent variance levels warrants further study.

### Congestion on interconnectors adjacent to Tokyo

OCCTO data were available from April 1, 2025. For that period only, the analysis classified each interval after the fact as congested if either the Tohoku–Tokyo or the Tokyo–Chubu interconnector was congested.

| Status | Unconditional historical simulation | EWMA | Historical simulation by season and time of day |
| --- | ---: | ---: | ---: |
| Congested | 2.57% | 1.72% | 2.31% |
| Uncongested | 0.69% | 0.66% | 1.36% |

Even under EWMA, the exceedance rate during congestion remained above the target. The forecasts exclude realized congestion. This comparison describes co-occurrence and cannot establish predictive power or a causal effect of congestion.

## Expected shortfall diagnostics for losses above VaR

For each interval in which the loss exceeded 99% VaR, the analysis subtracted the corresponding ES forecast from the realized loss. A positive mean residual means the ES forecasts underestimated the mean loss during exceedances. A negative one means they overestimated it.

| Method | Mean loss during exceedances (yen) | Mean ES forecast during exceedances (yen) | Mean ES residual (yen) |
| --- | ---: | ---: | ---: |
| Historical simulation | 15,391 | 14,922 | +469 |
| EWMA-filtered historical simulation | 14,218 | 14,402 | -185 |
| Historical simulation by season and time of day | 12,967 | 11,631 | +1,337 |
| Variance–covariance | 12,510 | 9,591 | +2,919 |
| Gaussian Monte Carlo | 12,512 | 9,593 | +2,919 |

For EWMA, the mean ES forecast exceeded the mean loss during VaR exceedances by 185 yen. All other methods underestimated the mean loss, with the largest gaps for the Gaussian methods. This result reflects how EWMA retains the empirical tails while adjusting to recent variance.

The residual measures the size of losses during exceedances. It provides no test of statistical significance. Some VaR exceedance rates differ from their targets, and the excess losses exhibit serial dependence. A formal ES test would need standard errors or a resampling method that accounts for dependence.

## Decision

Keep EWMA-filtered historical simulation as a benchmark for time-varying variance. The decision rests on descriptive improvements in observed exceedance rates, maximum excess over VaR, and ES residuals relative to unconditional historical simulation. Failure to reject the interval-level Kupiec test cannot justify the decision. Keep the 30-day half-life fixed and separate from the sensitivity analysis to avoid optimizing it on the same evaluation period. Before treating the model as calibrated, reassess uncertainty with day-level clustering or a block bootstrap.

Unconditional coverage at 99%, independence at both levels, and concentration in spring and during daytime hours remain unresolved. The next comparison should examine a full-sample calendar adjustment combined with recent variance, or a model of persistent volatility regimes. Consider isolated jumps and mean reversion after inspecting the adjusted residuals.

Block bootstrapping can generate paths that preserve serial dependence or cumulative losses over multiple intervals. Resampling individual interval losses from blocks leaves the marginal empirical distribution unchanged, so it would give no distinct method for the current VaR calculation.

## Limits of interpretation

The analysis saved ES forecasts and statistically backtested VaR. A separate test of loss severity during VaR exceedances is needed to evaluate ES.

The results concern public market factors and a unit exposure of 1 MWh purchased in Tokyo. They do not describe the positions or profit and loss of any actual business. The analysis assigns MWh quantities through linear exposure coefficients and does not calculate Greeks.

## Reproduce the analysis

```sh
uv run --locked jepx-market run-public-market configs/public-market.toml
uv run --locked jepx-market run-risk-backtest configs/risk-backtest.toml
```

The [frozen results JSON](risk-backtest-v1.json) contains machine-readable results for every method and condition.
