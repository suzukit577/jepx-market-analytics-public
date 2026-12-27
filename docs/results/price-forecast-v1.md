# Tokyo day-ahead price forecasts on a fixed time split

[日本語](../ja/results/price-forecast-v1.md) · [Documentation](../README.md)

Updated 2026-10-13

## How to read this analysis

| Item | Definition |
| --- | --- |
| Purpose | Forecast Tokyo’s 48 next-day prices from public market history and measure the gain from fitted models over simple baselines. |
| Question | In a fixed chronological evaluation period, do point and quantile forecasts improve on the baselines? Do persistent homology (PH) features add value? |
| Measures | Mean absolute error (MAE), root mean squared error (RMSE), spike MAE, pinball loss, 10–90% interval coverage and quantile crossing rate. |
| Scope of the conclusion | Ridge improved on the previous-day baseline in this period. The study found no incremental benefit from PH. Differences in training objectives limit model rankings, and the findings may not generalize to future periods. |

## Objective and evaluation conditions

The study forecast the 48 next-day prices in the Tokyo area using public market history. It compared 3 fitted models with baselines that require no training. The evaluation covered 368 days and 17,664 delivery intervals from 2025-10-01 through 2026-10-03.

The inputs were limited to area prices, system prices, cleared volumes, area spreads and calendar information known before the forecast day. A single selection step retained columns with finite, varying values during training. Ridge, LightGBM and a fully connected neural network (multilayer perceptron, MLP) all received the same columns. The validation period determined the number of LightGBM iterations and MLP epochs. Refitting on the combined training and validation periods kept those counts fixed.

In published v1, LightGBM used squared error to target the conditional mean and the MLP used pinball loss to target the conditional median. Their MAE difference cannot be attributed solely to model architecture. In the current v2, LightGBM also uses the 0.5 quantile as its point forecast.

The calendar for these archived results included day of week, annual cycles and weekends. It excluded the Cabinet Office holiday features added later. These results retain their original calendar definition. The common calendar with holidays applies starting with the next rerun and prospective evaluation.

| Period | Dates |
| --- | --- |
| Training | 2023-05-01 through 2025-03-31 |
| Validation | 2025-04-01 through 2025-09-30 |
| Evaluation | 2025-10-01 through 2026-10-03 |

## Results

| Model | PH | MAE | RMSE | Spike MAE |
| --- | --- | ---: | ---: | ---: |
| Ridge | No | **2.573** | **4.244** | 5.771 |
| Ridge | Yes | 2.583 | 4.256 | **5.769** |
| LightGBM | No | 2.586 | 4.295 | 6.047 |
| LightGBM | Yes | 2.610 | 4.338 | 6.319 |
| MLP | No | 2.674 | 4.472 | 6.955 |
| Previous day, same interval | No | 3.110 | 5.387 | 6.213 |
| Previous week, same interval | No | 3.521 | 5.723 | 7.013 |
| Median for the same weekday and interval | No | 5.334 | 7.512 | 14.528 |

Errors are in JPY/kWh. Spikes are observed evaluation prices above the training period’s 99th percentile. Ridge had the lowest MAE, 17.3% below the previous-day baseline. In this period the added complexity of the nonlinear models yielded no improvement over Ridge.

Adding PH features raised MAE by 0.4% for Ridge and 0.9% for LightGBM. The result applies to the specified preprocessing and period. It does not rule out benefits from PH under other conditions.

## Quantile forecasts

| Model | Mean pinball loss | 10–90% coverage | Mean interval width | Quantile crossing rate |
| --- | ---: | ---: | ---: | ---: |
| MLP | **0.885** | **76.18%** | 6.867 | **0.000%** |
| LightGBM with PH | 0.995 | 69.73% | **6.251** | 0.102% |
| LightGBM | 1.010 | 71.00% | 6.449 | 0.023% |

The target coverage is 80%. The MLP came closest, but all 3 configurations fell short. The uncalibrated intervals cannot provide a probability guarantee.

## Interpretation and limits

- Public market history contained day-ahead predictive information beyond carrying forward the previous day’s price.
- Ridge outperformed LightGBM and the MLP on this fixed period.
- PH features showed no incremental value under the same comparison conditions.
- Generalizing the ranking requires multiple time splits and evaluation in other areas.

## Provenance and archive integrity

- Run ID `price-forecast-v1-20261011T135009Z-0b86f34b`
- Logical fingerprint of the input database `ec0cb663527f771f5450a8b58fcf7490bd83b3f5da5be529c862f23fc9c0b4d6`
- Configuration SHA-256 `c4a1729d4bec2c414a412c41479738ff97adbf1e8a34dba4b263021b8daea47a`
- Forecast CSV SHA-256 `26a1a0b4a85f66be7cfb03c3f10e00b5e198bbe792434213d4af3a5c6d34df93`
- Archived results include the [summary JSON](price-forecast-v1.json) and [evaluation metrics CSV](price-forecast-metrics-v1.csv).

The public history does not include the implementation used for this run. To check the archived summary, run the following command from the repository root. It verifies the file bytes without rerunning the historical model.

```sh
python -c "import hashlib, pathlib, sys; sys.exit(hashlib.sha256(pathlib.Path('docs/results/price-forecast-v1.json').read_bytes()).hexdigest() != '238c30ac98334c65ecc653d5c8930c6bbb8503e21b1dc3acf4fe987b80a83808')"
```

At the current HEAD, `make forecast` runs `price-forecast-v2` with holiday features, 5 seeds and a median forecast for LightGBM. It will not reproduce these archived results.

This evaluation period had already been examined before the candidate models were revised. Treat the results as an exploratory reanalysis. The [operations guide](../guides/operations.md#prospective-forecast-evaluation) describes the prospective evaluation protocol.

The analysis uses processed data published by the Japan Electric Power Exchange (JEPX).
