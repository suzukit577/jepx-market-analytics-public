# Forecasts and risk across nine areas

[日本語](../ja/results/area-comparison-v1.md) · [Documentation](../README.md)

Updated 2026-10-13

## How to read this analysis

| Item | Definition |
| --- | --- |
| Purpose | Check whether Tokyo’s forecast and risk results hold under the same conditions across nine areas. |
| Question | With the features, candidates, date splits and loss definition held fixed, do improvements over the baseline and regional differences in errors and exceedance rates persist? |
| Measures | MAE, RMSE, spike MAE, differences from the previous-day baseline and VaR exceedance rates for a 1 MWh purchase by area. |
| Scope of the conclusion | All three learned models beat the same-slot previous-day baseline in every area on the fixed split. The differing v1 objectives and single evaluation period limit any inference about rankings. |

## Purpose and conditions

The comparison applies the same features, models and date splits to nine areas from Hokkaido to Kyushu to see if the Tokyo findings hold elsewhere. Each area has its own fitted models with identical candidate sets and settings.

This exploratory comparison uses one fixed split. The key measure is how far each common method improves on the same slot a day earlier. In v1 the MLP targets the conditional median, while Ridge and LightGBM target the conditional mean. Differences in MAE rankings cannot be attributed solely to architecture.

The saved results use only weekday, annual cycle and weekend calendar features. The current code adds Cabinet Office holidays, so a new run uses different inputs.

## MAE by area

| Area | Same slot one day earlier | Ridge | LightGBM | MLP | Lowest MAE among learned models |
| --- | ---: | ---: | ---: | ---: | --- |
| Hokkaido | 3.495 | 3.035 | 3.005 | **2.934** | MLP |
| Tohoku | 3.112 | **2.749** | 2.751 | 2.770 | Ridge |
| Tokyo | 3.110 | **2.573** | 2.586 | 2.674 | Ridge |
| Chubu | 3.138 | 2.586 | 2.583 | **2.511** | MLP |
| Hokuriku | 2.989 | 2.608 | 2.625 | **2.555** | MLP |
| Kansai | 2.946 | 2.544 | 2.609 | **2.531** | MLP |
| Chugoku | 2.759 | 2.449 | 2.486 | **2.438** | MLP |
| Shikoku | 3.032 | 2.942 | 2.950 | **2.910** | MLP |
| Kyushu | 2.504 | 2.362 | 2.385 | **2.297** | MLP |

The unweighted nine-area mean MAE in JPY/kWh was 3.009 for the previous-day baseline, 2.650 for Ridge, 2.664 for LightGBM and 2.625 for the MLP. The MLP had the lowest MAE in seven areas and Ridge in two. All three methods beat the baseline in every area.

![Change in MAE against the previous-day baseline by model and area](../assets/area-comparison-v1.svg)

## Interpretation

- Market history contains predictive information across all nine areas on this split, extending beyond Tokyo.
- The relative performance of the MLP varies by area. Win counts over one period are insufficient to select a model for each area.
- Choosing a single model family nationwide requires daily losses from rolling evaluations on the same calendar dates in all areas.

The [machine-readable results](area-comparison-v1.json) include estimates for the five risk methods. Applying Tokyo’s 1 MWh purchase to each area gives a common benchmark with no claim to represent actual volumes or hedged profits.

## Provenance and archive integrity

- Run ID `area-comparison-v1-20261011T135421Z-073c4bbc`
- Configuration SHA-256 `474f06094f565c9a70d6f79f6d6072bd6534951600a1ebe440da0dcfc46dbbf2`
- Forecast configuration SHA-256 `c4a1729d4bec2c414a412c41479738ff97adbf1e8a34dba4b263021b8daea47a`
- Saved results in [summary JSON](area-comparison-v1.json)

The public history does not include the implementation used for this run. To check the archived summary, run the following command from the repository root. It verifies the file bytes without rerunning the historical model.

```sh
python -c "import hashlib, pathlib, sys; sys.exit(hashlib.sha256(pathlib.Path('docs/results/area-comparison-v1.json').read_bytes()).hexdigest() != '3349726f681b51d9d4360f9eef39751eb91dfc6a0b581fdeaf3a7fa0ab6c5326')"
```

At the current HEAD, `make area-comparison` runs `area-comparison-v2` with revised objectives and seeds.

Derived from data published by the Japan Electric Power Exchange (JEPX).
