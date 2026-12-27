# How the forecasts and risk estimates were tested

[Overview](../../README.md) · [Results](../results/findings.md) · [日本語の分析設計](../ja/design/analysis-design.md)

## Time and location

Prices are in yen per kilowatt-hour and each delivery day has 48 half-hour intervals. For each area and interval, subtract the system price from the area price to get the basis. A nonzero basis measures a price difference. It does not identify an official market split.

The interconnector comparison pairs each boundary with each interval. The analysis classifies a row as congested when scheduled flow reaches 99% of capacity after the margin deduction. Zero available capacity leaves that ratio undefined, so those rows have their own count. Where a side spans several areas with different prices, the study does not choose a single price for that side. Each eligible boundary and interval pair has equal weight. See the [boundary definitions](../results/interconnector-market-state-v1.md).

## Day-ahead forecasts

Let $p_{d,h}$ be the Tokyo price on day $d$ in interval $h$ of the day. The previous-day baseline uses $p_{d-1,h}$ as its prediction. For each model, calculate the mean absolute error for a day before comparing models.

```math
\mathrm{MAE}_d=\frac{1}{48}\sum_{h=1}^{48}|\hat p_{d,h}-p_{d,h}|.
```

The Tokyo study moves the evaluation origin forward by 90 days at a time. Each of four non-overlapping test periods follows its own training and validation periods. For each candidate, subtract the baseline’s daily MAE from the candidate’s daily MAE. Negative differences favor the candidate. Resample the paired differences in moving blocks of seven days, using 2,000 replicates and seed 577. The reported 95% intervals apply separately to each comparison with the baseline. They cannot establish a ranking among the fitted models.

The historical study assumes prices become available at midnight on the delivery day. It does not reconstruct original publication times or versions before corrections. It also reuses dates seen when revising the candidate set and the retraining procedure. See the [exact time splits](../results/price-forecast-rolling-v1.md) and [forecast methodology](forecast-methodology.md).

The current [calendar](market-calendar.md) combines Cabinet Office holidays with JEPX delivery exclusions for daytime forward contracts. A forward exclusion does not mean the spot market closes. Published version 1 forecasts predate these features.

## Purchase costs and tail risk

For a purchase of 1 MWh, the extra cost in yen over the same interval yesterday is

```math
L_{d,h}=1{,}000(p_{d,h}-p_{d-1,h}),\qquad
L_d=\sum_{h=1}^{48}L_{d,h}.
```

A positive loss means the buyer pays more. The daily calculation assumes 48 MWh in total. Value at risk (VaR) at level $q$ estimates a loss quantile. A calibrated 95% threshold should be exceeded about 5% of the time. Expected shortfall describes the size of losses in the upper tail.

- **Interval test.** Estimate a threshold from the preceding 365 days. The 48 intervals on a given day share that threshold. Count exceedances and consecutive runs. Treat the interval-level Kupiec and Christoffersen p-values as descriptive because the observations are dependent.
- **Daily test.** Fit each method to the preceding 365 calendar days, simulate 2,000 next-day curves and calculate a total cost change for each curve. Compare the actual daily total with quantiles of the simulated totals. Each evaluation day contributes one observation. The separate fixed-origin comparison uses 100,000 curves per method.

Version 3 draws the 48 daily Ornstein–Uhlenbeck innovations jointly using the covariance estimated in the preceding calibration window. Version 2 drew them independently. Both versions use the same evaluation days. CRPS evaluates the marginal distributions, the energy score evaluates whole curves, and the variogram score assesses differences across intervals. Lower scores are preferable. None of these averages by itself measures how often daily losses exceed VaR.

For model equations, simulation bounds, seeds and coverage tests, see [risk methodology](risk-methodology.md), [evaluation design](evaluation-design.md) and the [version 3 report](../results/path-risk-v3.md).
