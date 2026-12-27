# Do public fundamentals improve day-ahead price forecasts?

[日本語](../ja/results/price-forecast-fundamentals-v1.md) · [Documentation](../README.md)

Updated 2026-10-13

> This report preserves the initial fixed-split results. The [subsequent study of incremental predictive value](fundamental-predictive-value-v1.md) separated feature groups, selected model settings within each outer training period and evaluated 4 non-overlapping 90-day periods.

## How to read this analysis

| Item | Definition |
| --- | --- |
| Purpose | Measure the incremental value of public demand, weather and generation observations for day-ahead forecasts based on market history. |
| Question | With the information cutoff and evaluation period held fixed, do the additional features improve forecast errors or interval coverage for each model? |
| Measures | Mean absolute error (MAE), root mean squared error (RMSE), spike MAE and interval coverage with and without external features, plus distribution shifts in the inputs. |
| Scope of the conclusion | The lagged public observations did not improve MAE for any of the 3 models in this period. They cannot substitute for forecasts or plans available at day-ahead bidding time. |

## Objective

For Tokyo’s 48 next-day intervals, the study measured the change in forecast performance when demand, weather and public generation observations were added to market history. The target and comparison period stayed fixed. The results include cases in which adding features increased errors.

## Information cutoff and preprocessing

Training ran from 2024-05-01 through 2025-03-31, validation from 2025-04-01 through 2025-09-30 and evaluation from 2025-10-01 through 2026-10-03. Demand and weather used only lags of 2, 7 and 14 days. Generation used only lags of 3, 7 and 14 days.

The original definition included 48 market features and 27 external features, for a total of 75, before holidays were added. The current common market calendar yields 50 market features and would produce 77 columns with the same external features. The historical results retain their original definitions without recalculation. Published v1 used squared error to target the mean with LightGBM and pinball loss to target the median with the multilayer perceptron (MLP). Their MAE ranking cannot be attributed solely to model architecture.

Only the training period determined which series to keep. The study excluded 6 wind and solar columns containing nonfinite values and 3 nuclear generation columns that were always zero during training. It retained 27 external features. The evaluation period played no part in this selection. Under the comparison rules, a later day missing any retained feature is excluded for all models. This run excluded 0 evaluation days.

## Results

| Configuration | MAE | RMSE | Spike MAE | 10–90% coverage |
| --- | ---: | ---: | ---: | ---: |
| `ridge_ph` | **2.605** | **4.260** | **6.470** | — |
| `ridge` | 2.613 | 4.269 | 6.540 | — |
| `lightgbm_ph` | 2.636 | 4.305 | 6.708 | 68.69% |
| `lightgbm` | 2.660 | 4.320 | 6.785 | 71.03% |
| `mlp` | 2.716 | 4.524 | 7.691 | 77.09% |
| `mlp_fundamentals` | 2.765 | 4.558 | 7.762 | **79.53%** |
| `lightgbm_fundamentals` | 2.953 | 4.782 | 9.046 | 61.45% |
| `ridge_fundamentals` | 3.055 | 4.803 | 8.472 | — |
| Previous day, same interval | 3.110 | 5.387 | 6.639 | — |

Errors are in JPY/kWh. Adding external features changed MAE by +16.9% for Ridge, +11.0% for LightGBM and +1.8% for the MLP. None of the 3 improved on its market-history-only counterpart.

![Effect of adding public fundamentals to day-ahead forecasts](../assets/forecast-feature-comparison-v1.svg)

## Interpretation and limits

- Excluding nuclear generation columns that were constant during training eliminated the extreme widening of the MLP intervals.
- The lagged public observations still did not improve day-ahead MAE.
- Of the 75 retained input columns, 56 had evaluation values outside their training range. This indicates substantial distribution shift without implying leakage of future information.
- Public observations help describe market conditions. They cannot replace demand forecasts or generation plans available when day-ahead bids are submitted.

## Provenance and archive integrity

- Run ID `price-forecast-fundamentals-v1-20261011T135107Z-da9e6930`
- Logical fingerprint of the input database `d09c18c3b39242c9da725bbdc4a565f14338a4c35e1de5a600bc16919f9a5cfe`
- Configuration SHA-256 `5e41f34db3c5cb263fd94098ad1fbbf2295f8aa8a586e4e78d43e1bbb6bec2ae`
- Forecast CSV SHA-256 `7f780e06def0b461de8eca5aaa0a34a694b63e9b0bcd3e96c5e6d5852cc6c513`
- Archived results include the [summary JSON](price-forecast-fundamentals-v1.json) and [CSV of all metrics](price-forecast-fundamentals-metrics-v1.csv).

The public history does not include the implementation used for this run. To check the archived summary, run the following command from the repository root. It verifies the file bytes without rerunning the historical model.

```sh
python -c "import hashlib, pathlib, sys; sys.exit(hashlib.sha256(pathlib.Path('docs/results/price-forecast-fundamentals-v1.json').read_bytes()).hexdigest() != '1b25ca41d760a85385f446b1a380fb1b170d6b07006f461c5158669778e56514')"
```

At the current HEAD, `make forecast-fundamentals` runs `price-forecast-fundamentals-v2`.

The analysis uses processed data published by the Japan Electric Power Exchange (JEPX), the Organization for Cross-regional Coordination of Transmission Operators, Japan (OCCTO), and the Japan Meteorological Agency.
