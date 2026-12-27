# Baseline risk estimates for JEPX price changes

[日本語](../ja/results/risk-baseline-v1.md) · [Documentation](../README.md)

Run date 2026-10-04

## How to read this analysis

| Item | Definition |
| --- | --- |
| Purpose | Measure how the assumed distribution changes value at risk (VaR) and expected shortfall (ES) for the same loss on a 1 MWh purchase in Tokyo. |
| Question | How do the tails of the empirical and Gaussian distributions differ? Does Gaussian Monte Carlo agree with the analytical result? |
| Measures | VaR and ES at 95% and 99%, and the differences between the variance–covariance and Gaussian Monte Carlo estimates. |
| Scope of the conclusion | Over the full sample, the Gaussian approximation gives lower estimates of the 99% upper tail than the empirical distribution. The study does not assess future calibration or any actual firm’s losses. |

## Objective

The comparison uses the same observed JEPX prices and unit exposure to assess how historical simulation, the variance–covariance method and Gaussian Monte Carlo estimate the upper tail of the loss distribution.

## Calculation settings

| Item | Value |
| --- | --- |
| Data provider | JEPX |
| Delivery period | 2023-04-01 to 2026-10-03 |
| Observations | 61,488 intervals |
| Factor change | Difference from the same 30-minute interval on the previous day, $\Delta f_t=f_t-f_{t-48}$ |
| Unit exposure | Purchase of 1 MWh in Tokyo |
| Loss unit | Yen |
| Confidence levels | 95% and 99% |
| Monte Carlo | 100,000 scenarios, random seed 20261004 |
| Data configuration SHA-256 | `019e8946dc6ae740b13d47cc6c73c9904f098096823559de6882706b8b2856bb` |
| Risk configuration SHA-256 | `7cf29c376b06970bb4de2b5e09d2e292b09d62d234fbc0c92f8f454e0b77ae56` |
| Run ID | `risk-baseline-v1-20261004T005247Z-774de129` |

The analysis uses processed data published by the Japan Electric Power Exchange (JEPX).

In the table, $f_t\in\mathbb R$ denotes any component of the market factor vector. The index $t\in\mathcal T_\Delta$ ranges over times for which the same interval on the previous day is available. [Notation and domains](../design/risk-methodology.md#notation-and-domains) defines the market factor vector, time sets and domain of the loss function.

## Results

| Method | Level | VaR (yen) | Expected shortfall (yen) |
| --- | ---: | ---: | ---: |
| Historical simulation | 95% | 5,940 | 10,083 |
| Variance–covariance | 95% | 6,529 | 8,186 |
| Gaussian Monte Carlo | 95% | 6,539 | 8,228 |
| Historical simulation | 99% | 12,550 | 17,047 |
| Variance–covariance | 99% | 9,231 | 10,575 |
| Gaussian Monte Carlo | 99% | 9,299 | 10,619 |

Gaussian Monte Carlo and the variance–covariance method use the same mean and covariance, so their estimates are close. The analytical solution provides a check on the conversion from simulated draws to losses. Because both methods share a distributional assumption, their agreement provides no evidence about how well either captures price spikes or serial dependence.

At the 99% level, historical simulation gives a VaR about 36% higher and an ES about 61% higher than the variance–covariance method. For this sample period and loss definition, the Gaussian approximation understates the observed upper tail of price increases.

## Limits on interpretation

These descriptive estimates use the entire sample at once. They do not forecast risk at a future date. Serial dependence in the 30-minute series also precludes treating the 61,488 intervals as independent observations.

The 1 MWh exposure serves as a benchmark for comparing methods. It does not represent the position or profit and loss of any actual firm. The current Gaussian Monte Carlo model does not explicitly capture price spikes, asymmetry or transitions between market states.

The implementation can calculate VaR exceedance rates and the Kupiec test. This analysis omits both because the estimates use observations beyond those available before each evaluation time.

## Reproduction

The repository excludes the raw data. Obtain the official files and verify their SHA-256 hashes against the configuration before running the command.

```sh
uv run --locked jepx-market run-risk configs/risk.toml
```

The [subsequent rolling backtest](risk-backtest-v1.md) moves the estimation window forward through time. It compares the three unconditional methods with two additional methods on the same realized losses. One groups observations by season and time of day. The other filters historical losses using an exponentially weighted moving average (EWMA).
