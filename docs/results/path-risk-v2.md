# Comparing daily state models for the 48 next-day prices

[日本語](../ja/results/path-risk-v2.md) · [Documentation](../README.md)

Updated 2026-10-13

> **Warning about the historical results.** In v2, the daily Ornstein–Uhlenbeck (OU) model generated independent innovations for the 48 intervals. This specification systematically understated the tail of cumulative losses. The OU values for CRPS, energy score, VaR and expected shortfall, and comparisons based on those values, are invalid. The corrected `path-risk-v3` estimates a 48-dimensional innovation covariance matrix. The recalculation was unpublished at the time of this v2 report. See the [subsequent v3 evaluation](path-risk-v3.md).

## How to read this analysis

| Item | Definition |
| --- | --- |
| Purpose | Compare methods that treat the next day’s 48 prices as one daily state, evaluating both cumulative purchase losses and the joint price distribution. |
| Question | With a common 365-day calibration window and a 48-dimensional state, can the methods reproduce tail coverage, interval-specific ranges, marginal distributions and dependence between intervals? |
| Measures | Exceedance rates for 95% and 99% cumulative loss VaR, pointwise coverage, continuous ranked probability score (CRPS), energy score and correlation of innovations across intervals. |
| Scope of the conclusion | Historical bootstrap results remain descriptive. Independent innovations in daily OU invalidated comparisons across methods. A choice of method had to await recalculation in v3. |

## Objective

The study generated the next day’s 48 delivery prices as a single 48-dimensional state. It compared value at risk (VaR) and expected shortfall for the cumulative change in the cost of buying 1 MWh per interval, a unit-exposure benchmark, and assessed calibration of the price distribution. The study dropped geometric Brownian motion (GBM), sequential OU, jump diffusion and regime switching from v1. Each treated delivery intervals as a 48-step time series, a state definition that did not match the evaluation target.

The 5 methods were multiplicative and additive resampling of daily vectors, resampling with an exponentially weighted moving average (EWMA) filter, a 5-factor Gaussian model and daily OU by interval. The 3 bootstrap methods and the Gaussian factor model generated the 48-dimensional change from one day to the next jointly. Only daily OU in the published v2 generated independent innovations by interval, violating the conditions for comparing joint distributions.

The multiplicative bootstrap applies growth factors derived from a single historical day’s 48 log changes to the previous day’s prices. A large log change from a low-price day applied to a high reference curve amplifies the absolute change. A few upper-tail paths can then raise expected shortfall. Sensitivity of the tail to the 0.01 JPY/kWh price floor and 1,000 JPY/kWh analytical ceiling remains untested.

| Fixed parameter | Value |
| --- | ---: |
| Scenarios for the full-sample comparison | 100,000 |
| Rolling scenarios per evaluation day and method | 2,000 |
| Calibration window | 365 days |
| EWMA half-life | 30 days |
| EWMA initialization | 20 days |
| Factor count | 5 |
| Price floor | 0.01 JPY/kWh |
| Analytical ceiling | 1,000 JPY/kWh |

## Risk at a fixed forecast origin

| Method | 95% VaR (million JPY) | 95% expected shortfall (million JPY) |
| --- | ---: | ---: |
| Multiplicative bootstrap | 0.284 | 2.462 |
| Additive bootstrap | 0.169 | 0.226 |
| EWMA bootstrap | 0.280 | 0.388 |
| Gaussian factor model | 0.163 | 0.204 |
| Daily OU | 0.063 | 0.072 |

The 95% VaR estimates of 12–16 million JPY from the v1 parametric models did not recur. Much of that difference reflected the accumulation of variance across 48 sequential steps. The choice of process alone cannot explain it.

![Next-day price scenarios and pointwise quantile bands for 5 methods](../assets/path-behavior-v2.svg)

## Rolling backtest over 368 days

For each evaluation day, each method was recalibrated on the preceding 365 days and generated 2,000 curves.

| Method | 95% VaR exceedance rate | 95% pointwise coverage | Mean CRPS | Energy score | Kupiec p-value at 95% |
| --- | ---: | ---: | ---: | ---: | ---: |
| Multiplicative bootstrap | 2.72% | 92.12% | 2.629 | 3.708 | 0.0284 |
| Additive bootstrap | 6.25% | 89.44% | 2.469 | 3.332 | 0.2888 |
| EWMA bootstrap | 4.08% | 92.99% | 2.384 | 3.189 | 0.4015 |
| Gaussian factor model | 7.61% | 88.28% | 2.449 | 3.280 | 0.0324 |
| Daily OU | 46.20% | 87.87% | **2.297** | **3.089** | <0.0001 |

Lower CRPS and energy scores are better. Daily OU’s minima here arose from a misspecified model that omitted correlation between interval innovations. They do not characterize OU models generally. The energy score can be insensitive to dependence errors in high dimensions. Decisions about OU therefore require the v3 cumulative loss coverage and dependence diagnostics. This table alone cannot support adoption or rejection.

The additive bootstrap produced 23 exceedances at 95% and 7 at 99%. The corresponding daily Kupiec p-values were 0.289 and 0.122. The daily test also failed to reject unconditional coverage for the EWMA bootstrap at either 95% or 99%. The Gaussian factor model had 28 exceedances at 95% and 15 at 99% and was rejected at both levels. Failure to reject does not establish that a model is correct.

![Differences between observed and nominal rates for VaR and pointwise price intervals](../assets/path-risk-backtest-v2.svg)

## Interpretation and limits

- Representing all 48 intervals as a daily state removed the extremely wide loss distributions of the earlier sequential models.
- The additive bootstrap improved both CRPS and energy score over the multiplicative bootstrap. Tests did not reject cumulative loss VaR coverage at 95% or 99%.
- EWMA resampling improved both distribution scores further relative to additive resampling. Its 95% VaR exceedance rate was 4.08%.
- Independent innovations caused the published v2 daily OU implementation to understate the tail substantially. This result cannot support a general assessment of OU models.
- These findings apply only to Tokyo with the preceding 365-day window, fixed EWMA half-life and fixed factor count. They do not justify adoption as a calibrated probabilistic forecast.

## Provenance and archive integrity

- Run ID `path-risk-v2-20261012T025100Z-5d810ffc`
- Logical fingerprint of the input database `ec0cb663527f771f5450a8b58fcf7490bd83b3f5da5be529c862f23fc9c0b4d6`
- Configuration SHA-256 `5d8d4f349b53374f1c1c237882ce3ddecd63e09721b24c88b5e509cc76d221e9`
- Archived results include the [summary JSON](path-risk-v2.json) and [fixed-origin CSV](path-risk-v2.csv).

The public history does not include the implementation used for this run. To check the archived summary, run the following command from the repository root. It verifies the file bytes without rerunning the historical model.

```sh
python -c "import hashlib, pathlib, sys; sys.exit(hashlib.sha256(pathlib.Path('docs/results/path-risk-v2.json').read_bytes()).hexdigest() != '78d463c38e60b1850f4933cb2cbc44dc4fbc5d688a9ab024b98bb58a5fa8b549')"
```

At the current HEAD, `make path-risk` runs the corrected `path-risk-v3` and will not reproduce these archived values.

The analysis uses processed data published by the Japan Electric Power Exchange (JEPX).
