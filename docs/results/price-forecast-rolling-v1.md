# Tokyo day-ahead price forecasts across 4 evaluation periods

[日本語](../ja/results/price-forecast-rolling-v1.md) · [Documentation](../README.md)

Updated 2026-12-17

## How to read this analysis

| Item | Definition |
| --- | --- |
| Purpose | Check whether improvements in Tokyo day-ahead forecasts from a single fixed period persist at other forecast origins. |
| Question | Across 4 non-overlapping periods with training restricted to past data, does each candidate consistently outperform the previous-day price for the same interval? |
| Measures | Mean absolute error (MAE) at each origin and across origins, ranks, paired differences in daily absolute error and intervals from resampling 7-day blocks. |
| Scope of the conclusion | Aggregating the 4 periods shows improvement over the baseline for all 3 fitted models. Reuse of the evaluation periods and different objectives in v1 preclude a definitive choice of model. |

## Objective

The study forecast the 48 next-day prices in Tokyo over 4 non-overlapping periods to check whether the ranking from a single fixed period persisted. Each split used only past data for column selection and training. After selecting the LightGBM iteration count and the multilayer perceptron (MLP) epoch count on the validation period, the models were refit on the combined training and validation periods.

The historical calendar features covered day of week, annual cycles and weekends. They excluded the Cabinet Office holiday features added later. The effect of the new common market calendar will be measured prospectively after the specification is frozen. Reusing these previously examined periods cannot establish that effect in a confirmatory test.

## Time splits

| Origin | Training | Validation | Evaluation |
| ---: | --- | --- | --- |
| 0 | 2023-05-01 to 2025-06-30 | 2025-07-01 to 2025-09-28 | 2025-09-29 to 2025-12-27 |
| 1 | 2023-05-01 to 2025-09-28 | 2025-09-29 to 2025-12-27 | 2025-12-28 to 2026-03-27 |
| 2 | 2023-05-01 to 2025-12-27 | 2025-12-28 to 2026-03-27 | 2026-03-28 to 2026-06-25 |
| 3 | 2023-05-01 to 2026-03-27 | 2026-03-28 to 2026-06-25 | 2026-06-26 to 2026-09-23 |

## Results

| Model | Mean MAE | Standard deviation across origins | MAE range | Mean rank | Origins with lowest MAE |
| --- | ---: | ---: | ---: | ---: | ---: |
| MLP | **2.478** | 1.194 | 1.094–4.195 | **1.25** | **3** |
| Ridge | 2.510 | **1.175** | 1.155–4.211 | 2.75 | 0 |
| LightGBM | 2.555 | 1.189 | 1.145–4.149 | 2.00 | 1 |
| Previous day, same interval | 3.058 | 1.559 | 1.415–5.394 | 4.00 | 0 |
| Previous week, same interval | 3.444 | 1.692 | 1.444–5.644 | 5.00 | 0 |
| Median for the same weekday and interval | 5.143 | 2.997 | 1.603–8.222 | 6.00 | 0 |

MAE is in JPY/kWh. All 3 fitted models had lower MAE than the previous-day baseline on average over the 4 periods. The MLP had the lowest error in 3 of the 4. Published v1 used different objectives. The MLP targeted the conditional median, while Ridge and LightGBM targeted conditional means. Architecture alone cannot explain the ranking. The same periods had been examined before the candidate set was revised, so they cannot support confirmatory model selection.

![Day-ahead forecast comparison across evaluation periods](../assets/forecast-rolling-v1.svg)

## Paired intervals

For each day, absolute errors were averaged over the 48 intervals. The paired difference is the candidate’s daily error minus the previous-day baseline’s error. The table gives 95% intervals for each comparison using a moving-block bootstrap with 7-day blocks, 2,000 replicates and random seed 577.

| Candidate | Mean difference | 95% interval | Interpretation |
| --- | ---: | ---: | --- |
| MLP | **-0.580** | [-0.799, -0.431] | Lower than baseline |
| Ridge | -0.548 | [-0.740, -0.411] | Lower than baseline |
| LightGBM | -0.503 | [-0.702, -0.357] | Lower than baseline |
| Previous week, same interval | +0.387 | [+0.089, +0.719] | Higher than baseline |
| Median for the same weekday and interval | +2.085 | [+1.431, +2.692] | Higher than baseline |

Each 95% interval is pointwise for one candidate against the baseline. The study applied no family-wise correction for multiple comparisons and did not test differences among the fitted models.

## Why this is an exploratory reanalysis

An earlier comparison of the same 4 evaluation periods included CatBoost, which had the lowest MAE in 3 periods. The revised comparison retained only LightGBM among overlapping gradient-boosted decision tree implementations, added the MLP and changed the refitting procedure. The tables therefore describe an exploratory reanalysis of previously examined periods. The [candidate trial ledger](forecast-candidate-ledger-v1.csv) preserves the comparison history.

The configuration starting on 2026-10-04 was a planning example at the time. A confirmatory conclusion requires scoring at least 90 previously unseen days obtained after the specification is frozen, with a single scoring pass. See [prospective forecast evaluation](../guides/operations.md#prospective-forecast-evaluation) for the freeze deadline and scoring procedure.

## Provenance and archive integrity

- Run ID `price-forecast-rolling-v1-20261011T135208Z-83379468`
- Logical fingerprint of the input database `ec0cb663527f771f5450a8b58fcf7490bd83b3f5da5be529c862f23fc9c0b4d6`
- Configuration SHA-256 `9484f093cc33d972bc604c8524dde074c8e1bf314a8ec6a2ea0c13df4ea7c182`
- Archived results include the [summary JSON](price-forecast-rolling-v1.json) and [paired comparison CSV](price-forecast-rolling-v1.csv).

The public history does not include the implementation used for this run. To check the archived summary, run the following command from the repository root. It verifies the file bytes without rerunning the historical model.

```sh
python -c "import hashlib, pathlib, sys; sys.exit(hashlib.sha256(pathlib.Path('docs/results/price-forecast-rolling-v1.json').read_bytes()).hexdigest() != 'ab336ad017f4a7e821c906e312353daa790c87b05d5b032dfa5454ea4f8f971a')"
```

At the current HEAD, `make rolling-forecast` runs `price-forecast-rolling-v2` with 5 seeds and aligned objectives.

The analysis uses processed data published by the Japan Electric Power Exchange (JEPX).
