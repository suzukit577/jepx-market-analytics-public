# Analysis results

[日本語](../ja/results/README.md) · [Documentation](../README.md)

Updated 2026-11-15

Each report starts with the purpose, question, measures and scope of the conclusion, in that order. Follow the links for definitions, full metrics, run IDs and SHA-256 hashes of inputs and settings. Avoid direct comparisons across different periods. These estimates describe neither a particular operator’s profit and loss nor future performance. The categories follow [scope and assumptions](../overview/project.md#project-structure).

## Main findings

| Category | Question examined | Finding |
| --- | --- | --- |
| Market analysis | Serial dependence and regional differences in prices | Area differences recur often enough that a single national price misses part of each area’s exposure. |
| Market analysis | Congestion and price separation | Interconnector conditions help describe regional spreads. The analysis identifies no causal effect. |
| Forecast evaluation | Learned models versus the same slot a day earlier | All three learned models beat the baseline across four periods in aggregate. The v1 objectives differ, and the analysis reuses previously examined periods. A future v2 evaluation must check the model rankings. |
| Risk evaluation | Frequency and clustering of VaR exceedances | Exceedances clustered. Shared thresholds within a day and serial dependence in prices complicate interpretation. Rejection of independence alone cannot establish how well a method tracks market conditions. |
| Risk evaluation | Day-ahead price curve scenarios | Correcting the OU dependence structure in v3 left poor tail calibration. Failure to reject coverage for additive and EWMA resampling over the full period does not establish seasonal stability. |
| Additional analyses | Public fundamentals and PH | Results do not support adopting the full set of lagged observations, derived features or PH. Some demand and weather results were indistinguishable from the market baseline and warrant further testing. |

![From public data to published results](../assets/analysis-overview-v1.svg)

## Data infrastructure

The pipeline keeps downloaded bytes, validated records and reusable DuckDB aggregates separate. Only builds passing validation replace the working database. Each run records settings, environment, random seeds and artifact hashes.

- [Core data catalog](data-catalog-v1.en.md)
- [Fundamentals data catalog](fundamentals-data-catalog-v1.en.md)
- [Data flow](../overview/data-flow.md)
- [Medallion architecture](../design/medallion-architecture.md)

## Market analysis

| Subject | Summary | Details |
| --- | --- | --- |
| Market overview | Prices, cleared volumes, intraday and seasonal patterns and autocorrelation across 61,536 slots | [Market overview](market-overview-v1.md) and [exploratory analysis](market-eda-v1.md) |
| Price sensitivity | Hypothetical price responses to additional purchases or sales and discrepancies across published versions | [Price sensitivity](price-sensitivity-v1.md) |
| Nine areas | Levels, correlations, forecast errors and VaR exceedances under common conditions | [Nine-area comparison](area-comparison-v1.md) |
| Interconnectors | Spreads with and without congestion at 13 boundaries | [Interconnector data](interconnector-data-v1.md) and [market conditions](interconnector-market-state-v1.md) |

Price sensitivity measures a hypothetical response on supply and demand curves. It gives no order book information, execution costs or Greeks. The interconnector analysis describes simultaneous observations and cannot identify causality.

## Forecast evaluation

| Comparison | Evaluation period | Results |
| --- | --- | --- |
| Six common candidates in nine areas | One fixed period | All three learned models beat the previous-day baseline everywhere. Differences in v1 objectives mean that win counts cannot isolate model architecture. |
| Four 90-day windows in Tokyo | 360 non-overlapping days | Ridge, LightGBM and the MLP each had lower daily MAE than the previous-day baseline. |
| Fundamental features | Four non-overlapping 90-day windows in Tokyo | All lagged observations together and the derived features worsened results for all three models. For LightGBM the prior-week proxy, demand and weather were indistinguishable from market history alone. |
| Initial feature comparison | Fixed Tokyo split | Historical results with 27 lagged features added together. Use the follow-up study for conclusions by feature group after model selection. |
| Dedicated PH comparison | Five chronological splits | Adding PH to ordinary curve statistics increased both regression and classification loss. |

See [forecast methodology](../design/forecast-methodology.md), [evaluation design](../design/evaluation-design.md), [fixed split](price-forecast-v1.md), [rolling origins](price-forecast-rolling-v1.md), [incremental value of fundamentals](fundamental-predictive-value-v1.md) and the [initial feature comparison](price-forecast-fundamentals-v1.md).

The 95% intervals for the four Tokyo origins compare each model separately with the same slot on the previous day. They cannot support simultaneous comparisons among models or selection of a winner.

## Risk evaluation

| Comparison | Measures examined | Results |
| --- | --- | --- |
| Full-sample baseline | Changes in VaR and expected shortfall under different distributional assumptions | At 99%, historical VaR exceeds the Gaussian approximation by about 36% and historical expected shortfall by about 61%. |
| 365-day rolling VaR | Exceedance frequency, independence and losses beyond the threshold | EWMA improved frequency, but exceedances still clustered. |
| Five daily state models | Cumulative purchase loss, 48 slot intervals, distribution scores, dependence and seasonal diagnostics | The v3 OU model had the lowest average scores, yet tests rejected VaR coverage and exceedance independence. The results do not support adopting it. |

See [risk definitions](../design/risk-methodology.md), [baseline](risk-baseline-v1.md), [VaR backtest](risk-backtest-v1.md) and [day-ahead curve scenarios v3](path-risk-v3.md).

VaR is a loss threshold at a specified probability. Expected shortfall measures average loss beyond that threshold. Each curve scenario represents the 48 delivery slots of the next day jointly at one forecast origin. It describes neither a multi-day trajectory nor trading with new information arriving at each slot.

## Additional analyses

| Subject | Question examined | Details |
| --- | --- | --- |
| Public fundamentals | Contemporaneous relationships among demand, generation, weather and fuel imports, and incremental predictive value by group | [Exploratory analysis](fundamentals-eda-v1.md), [incremental predictive value](fundamental-predictive-value-v1.md) and [initial feature comparison](price-forecast-fundamentals-v1.md) |
| Persistent homology (PH) | Can topological summaries of price curve shape and periodicity help identify similar days, construct forecast features or describe area correlations? | [Topological data analysis](market-topology-v1.md) and [PH methodology](../design/topology-methodology.md) |

Contemporaneous correlation cannot identify causal contributions. Forecast results for PH apply only to the normalization, summaries and period tested. The other three uses remain separate questions.

## Findings across studies

1. Prices show strong daily and weekly dependence, sustained high prices across several slots and a long right tail.
2. Regional differences in price levels, forecast errors and VaR exceedances limit extrapolation from Tokyo to the rest of Japan.
3. More complex models and additional features sometimes perform worse. Compare them with simple baselines on the same dates.
4. Assess VaR by checking the frequency, sequence and magnitude of exceedances chronologically as well as the threshold itself.
5. Average distribution scores alone cannot establish that a curve model captures joint dependence or the tail of cumulative loss. Check dependence and stability across periods and seasons in the corrected v3 results.

## Next steps

Organize results and evaluation conditions around the [study chapters](../overview/project.md#main-study), then test a combination of point forecasts and price scenarios for Tokyo’s 48 next-day slots. Its effect remains untested. Prospective evaluation of a fixed method and transfer to other areas follow. The market value of published generation profiles and multi-day price surfaces remain topics for further study. The [evaluation roadmap](../reference/roadmap.md#next-evaluations) gives progress and completion criteria.

## Data provenance and disclaimer

Derived from public data published by the Japan Electric Power Exchange (JEPX), the Organization for Cross-regional Coordination of Transmission Operators, Japan (OCCTO), the Japan Meteorological Agency and the Ministry of Finance (Trade Statistics via e-Stat).

Git excludes the original data, complete slot-level histories, individual facility records and DuckDB files. The reports and [data catalog](data-catalog-v1.en.md) document the saved JSON and CSV results, input versions, SHA-256 hashes and reproduction steps.

The analysis comes without warranty and provides no investment, trading, hedging or facility operating advice.
