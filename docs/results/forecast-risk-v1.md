# Does a more accurate price forecast give a better cost warning?

[日本語](../ja/results/forecast-risk-v1.md) · [Results](README.md) · [All five methods and quarterly estimates](forecast-risk-v1.json)

## How to read this analysis

| Item | Definition |
| --- | --- |
| Purpose | Test the link between interval prices and the risk of a jump in daily spending. |
| Question | Does a lower average price error translate into more accurate forecasts of the 95th percentile of the daily cost increase? |
| Measures | Mean absolute error (MAE), marginal and joint distribution scores, quantile loss and threshold exceedances. |
| Scope of the conclusion | A retrospective comparison in Tokyo on 368 previously examined days. It cannot establish causality, future calibration or the risk faced by a particular buyer. |

## From an interval to a day

Suppose a buyer takes 1 MWh in each of tomorrow’s 48 intervals. A forecast can be close in most intervals and still miss a day when several prices jump together. An error of 1 JPY/kWh in the same direction across all 48 intervals changes the daily bill by 48,000 yen.

[Regional prices](interconnector-market-state-v1.md) motivate the choice of a single area. [Earlier point forecasts](price-forecast-rolling-v1.md) beat the previous-day baseline on average. [Lagged fundamentals](fundamental-predictive-value-v1.md) gave no consistent additional gain, and the [price-curve study](path-risk-v3.md) found that a low average distribution score could coexist with too many large losses. Those studies used different comparisons. Here every method faces the same 368 days, 1 October 2025 to 3 October 2026.

## What changed

For each half hour, Ridge uses the same interval yesterday and a week earlier. Each forecast gets 365 possible daily errors drawn from a separate calibration year, each with weight 1/365. Moving all 48 errors together preserves their dependence. Reusing the previous-day errors with Ridge isolates the shift in the point forecast while holding the error sample fixed. EWMA rescales daily changes as recent volatility changes.

| Method | MAE | CRPS | Energy score | 95% quantile loss (yen) | Days above 95% / 99% thresholds |
| --- | ---: | ---: | ---: | ---: | ---: |
| Previous day with additive changes | 3.110 | 2.504 | 3.395 | 15,018 | 32 / 11 |
| Previous week with its own errors | 3.521 | 2.763 | 3.603 | 21,920 | 39 / 24 |
| Ridge with its own errors | 2.855 | 2.244 | 2.972 | 20,011 | 82 / 34 |
| Ridge with previous-day errors | 2.855 | 2.242 | 2.954 | 17,019 | 69 / 12 |
| Previous day with EWMA | 3.110 | 2.381 | 3.190 | 14,310 | 14 / 9 |

Lower scores are better. The first three scores use JPY/kWh. CRPS measures each interval’s distribution and the energy score measures the whole curve. Quantile loss penalizes an underestimate of the 95th percentile more heavily than an overestimate. The loss is a scoring rule, not money paid by a buyer.

Ridge with its own errors reduced MAE by 0.255 JPY/kWh (paired 95% interval for Ridge minus previous day −0.392 to −0.113). CRPS and energy score also fell. **The mean 95% quantile loss increased by 4,993 yen** (1,328 to 9,173). Actual cost increases exceeded the Ridge threshold on 82 of 368 days, far above the nominal 5%. The baseline also missed too often. Holding the previous-day errors fixed left 69 exceedances. Changing the error sample alone cannot account for the entire difference.

The direction varied by period. Ridge reduced mean quantile loss by 3,043 yen in January–March 2026 and increased it by 21,303 yen in July–September. The final calendar quarter contains only 3 days. No method earns a general recommendation from these observations.

## A controlled check on dependence

Take 100 equally likely 48-slot paths. Each slot has a price of 8 or 12 JPY/kWh with equal probability. The reference and point forecast are 10. The observed price is 11 throughout. For 1 MWh per slot, the observed daily increase is 48 × 1,000 × (11 − 10) = 48,000 yen.

| Pairing within each path | Slot MAE and CRPS (JPY/kWh) | Daily 95% threshold (yen) | Exceeded | 95% quantile loss (yen) |
| --- | ---: | ---: | --- | ---: |
| All prices rise or fall together | 1 and 1 | 96,000 | No | 2,400 |
| Reverse the scenario order in alternating slots | 1 and 1 | 0 | Yes | 45,600 |

The second construction gives every day 24 high and 24 low prices. It preserves each slot's distribution. Only the dependence changes. To find where the warning changes, let $k$ paths stay high all day, $k$ stay low and the rest alternate in opposite pairs. Across all 51 choices of $k$ from 0 to 50, the 95th smallest increase stays at zero through the first six cases (0 to 5). At $k=5$ the largest five increases already average 96,000 yen. At $k=6$ the 95th increase reaches 96,000 yen too. The threshold and the mean of the upper tail answer different questions.

This counterexample does not explain the cause of the historical exceedances. Run `uv run --locked pytest tests/unit/studies/test_forecast_risk.py -k equal_slot` to check both sets of paths with the study's daily scorer. The experiment uses synthetic prices and leaves the registered study unchanged.

## Reproduction and limits

After [building the pinned public warehouse](../guides/operations.md), run `make forecast-risk`. Compare the resulting `artifacts/forecast-risk-v1-*/summary.json` with the [published summary](forecast-risk-v1.json). Each run also saves daily scores, settings, dependency versions and a manifest locally. The [configuration](../../configs/forecast-risk-v1.toml) pins the input fingerprint and date ranges. The [forecast](../design/forecast-methodology.md#tokyo-forecasts-and-purchase-costs), [risk](../design/risk-methodology.md#tokyo-forecasts-and-purchase-costs) and [evaluation](../design/evaluation-design.md#tokyo-forecasts-and-purchase-costs) protocols define the calculation. The energy score uses all ordered pairs of the 365 curves because neighboring calibration days are dependent. This design differs from the rolling v3 simulations.

Historical availability of yesterday’s prices is assumed. The [separate prospective check](../guides/operations.md#recording-the-2027-tokyo-forecasts) requires 90 timely forecasts and all outcomes. Its result is pending. The [registration dated 27 December 2026](forecast-risk-2027q1-registration.json) records the code revision, configuration and dependency hashes, and historical input fingerprint.

Source: processed day-ahead market data from the [Japan Electric Power Exchange](https://www.jepx.jp/electricpower/market-data/spot/).
