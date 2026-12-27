# Comparing scenarios for the 48 next-day prices

[日本語](../ja/results/path-risk-v1.md) · [Documentation](../README.md)

Updated 2026-10-13

> This historical v1 comparison treated the 48 delivery intervals as sequential steps. The current method has changed. Use the pinned revision below to reproduce v1.

## How to read this analysis

| Item | Definition |
| --- | --- |
| Purpose | Compare early methods for jointly generating the next day’s 48 prices and specify how to evaluate cumulative purchase losses and price distributions. |
| Question | How do tail behavior and calibration change when a method preserves daily change vectors or generates the 48 intervals sequentially? |
| Measures | Value at risk (VaR) and expected shortfall (ES) of cumulative losses, pointwise coverage, continuous ranked probability score (CRPS) and energy score. |
| Scope of the conclusion | Daily resampling outperformed the 4 sequential methods in this historical comparison. The v1 methods used different state definitions, so the results cannot determine which current method to adopt. |

## Objective

The study generated prices jointly for the next day’s 48 delivery intervals. It compared VaR and ES for the cumulative increase in purchase costs and checked calibration of the price distribution itself. The benchmark assumes a purchase of 1 MWh in each 30-minute interval. All 48 prices refer to a single delivery day. A 48-day forecast horizon falls outside the scope of this comparison.

The 5 methods were a baseline that resamples whole historical daily change vectors, geometric Brownian motion (GBM), Ornstein–Uhlenbeck (OU) mean reversion, jump diffusion and a 2-state regime model. The 4 parametric methods generated intervals in sequence. Daily resampling directly preserves changes from the same interval on the previous day and dependence across intervals.

For day $d$ let $\mathbf P_d\in\mathbb R_{>0}^{48}$ denote the price curve. Daily resampling uses the following log changes and next-day scenarios.

```math
\mathbf r_d
=
\log \mathbf P_d-\log \mathbf P_{d-1}
\in\mathbb R^{48},
\qquad
\mathbf P_{D+1}^{(s)}
=
\mathbf P_D\odot\exp\!\left(\mathbf r_{b_s}\right).
```

The index $b_s$ is drawn with replacement from observation days in the preceding 365 days. The symbol $\odot$ denotes elementwise multiplication.

## Risk at a fixed forecast origin

| Method | 95% VaR (million JPY) | 95% expected shortfall (million JPY) |
| --- | ---: | ---: |
| Daily vector bootstrap | **0.284** | 2.462 |
| OU mean reversion | 0.949 | **1.368** |
| 2-state regime model | 12.590 | 20.393 |
| GBM | 13.021 | 20.877 |
| Jump diffusion | 16.491 | 24.462 |

Even with the same reference purchase cost, VaR varied substantially with the state definition. GBM, jump diffusion and the regime model accumulated 48 successive 30-minute changes. The resulting accumulation of variance was especially apparent in their daily loss estimates.

![Next-day price scenarios and pointwise quantile bands for 5 methods](../assets/path-behavior-v1.svg)

## Rolling backtest over 368 days

For each evaluation day, each method was recalibrated on the preceding 365 days and generated 2,000 curves.

| Method | 95% VaR exceedance rate | 95% pointwise coverage | Mean CRPS | Energy score | Kupiec p-value at 95% |
| --- | ---: | ---: | ---: | ---: | ---: |
| Daily vector bootstrap | 2.72% | 92.12% | **2.629** | **3.708** | 0.0284 |
| OU mean reversion | 0.27% | 97.28% | 3.542 | 4.166 | <0.0001 |
| 2-state regime model | 0.00% | 98.56% | 5.964 | 7.768 | <0.0001 |
| GBM | 0.00% | 98.37% | 6.397 | 8.021 | <0.0001 |
| Jump diffusion | 0.00% | 98.58% | 6.655 | 8.960 | <0.0001 |

CRPS evaluates each interval’s marginal distribution. The energy score evaluates the 48-dimensional joint distribution. Lower values are better for both. The daily vector bootstrap had the lowest scores and the loss exceedance rate closest to the nominal 5%. However, the Kupiec test rejected correct coverage at 95%. The estimate remained conservative.

At 99%, daily resampling produced 3 exceedances. The Kupiec p-value was 0.713 and the conditional coverage p-value was 0.912. Failure to reject does not prove correct calibration. The 4 other methods were rejected at both 95% and 99%, which suggests a benefit from preserving joint changes across all 48 intervals in the empirical distribution.

![Differences between observed and nominal rates for VaR and pointwise price intervals](../assets/path-risk-backtest-v1.svg)

## Score definitions

For interval $h$ let $\mathrm{CRPS}_h$ denote CRPS for its empirical distribution. The report averages this score across the 48 intervals. For the joint distribution, the energy score compares the realized curve $\mathbf y$ with scenarios $\mathbf X,\mathbf X'\in\mathbb R^{48}$ as follows.

```math
\mathrm{EScore}
=
\mathbb E\!\left[\frac{\lVert\mathbf X-\mathbf y\rVert_2}{\sqrt{48}}\right]
-
\frac{1}{2}
\mathbb E\!\left[\frac{\lVert\mathbf X-\mathbf X'\rVert_2}{\sqrt{48}}\right].
```

The calculation approximates the second term with fixed cyclic pairs in generation order. This keeps computational cost consistent across runs and makes the approximation reproducible.

## Interpretation and limits

- Using 48-dimensional daily changes aligned with the daily loss definition substantially improved distribution scores over all 4 sequential processes.
- The unusually wide loss distributions of those 4 methods reflect a mismatch in state definitions as well as market-specific model risk.
- Daily resampling also failed the 95% calibration check. These results do not justify operational use as a calibrated probabilistic forecast.
- The next priority is to condition on time-varying variance and temporal dependence between daily curves before expanding the set of models.

## Provenance and archive integrity

- Run ID `path-risk-v1-20261011T140035Z-0432565a`
- Logical fingerprint of the input database `ec0cb663527f771f5450a8b58fcf7490bd83b3f5da5be529c862f23fc9c0b4d6`
- Configuration SHA-256 `c15c8816228493c9f1dd351e9c635b816b98a885398c21b3a7e74f408292945a`
- Archived results include the [summary JSON](path-risk-v1.json) and [fixed-origin CSV](path-risk-v1.csv).

The public history does not include the implementation used for this run. To check the archived summary, run the following command from the repository root. It verifies the file bytes without rerunning the historical model. The current `make path-risk` runs v3.

```sh
python -c "import hashlib, pathlib, sys; sys.exit(hashlib.sha256(pathlib.Path('docs/results/path-risk-v1.json').read_bytes()).hexdigest() != '287ae6f631ba8acbd527530e7f11d3b644a35a3bdad8b2912cdf26f962120173')"
```

The analysis uses processed data published by the Japan Electric Power Exchange (JEPX).
