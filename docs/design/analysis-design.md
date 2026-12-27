# Analysis design

[日本語](../ja/design/analysis-design.md) · [Documentation](../README.md)

Updated 2026-11-15

## How to use this document

Each research question determines the data, unit of observation, comparison and evaluation criteria. This document explains why each study is needed and what evidence would change its conclusions. Consult the methodology documents for equations, the result reports for measured values and the data source documents for terms of use.

[Project scope and assumptions](../overview/project.md) describes what an outside observer can study. [Evaluation design and decision rules](evaluation-design.md) specifies the primary hypotheses and inference procedures. The [decision log](../reference/decisions.md) records the choices already made.

The [main study](../overview/project.md#research-questions) covers market structure, point forecasts, additional information, increases in purchase costs and the link between forecasts and scenarios. The current studies evaluate point forecasts and daily scenarios separately. The combined experiment still needs an implementation and an evaluation protocol. After refining the [comparison proposed in the roadmap](../reference/roadmap.md#comparing-forecast-based-scenarios), record the final specifications in the methodology and evaluation documents.

## Common procedure

Follow these steps in order.

1. Identify each provider, the conditions for publishing results and the version retrieved.
2. Check missing values, duplicates, timestamps, units and ranges.
3. Describe the distributions and time dependence to identify what a model must explain.
4. Fix simple baselines and compare alternatives using the same inputs and evaluation dates.
5. Evaluate chronologically to avoid look-ahead bias and overfitting to the evaluation period.
6. Retain unsuccessful methods and their settings. Keep the assumptions fixed after seeing the results.
7. Distinguish conclusions supported by the recorded results from questions requiring more data.

Choosing a complex model first makes it hard to disentangle the effects of data quality, seasonality, time-varying variance and the model itself.

## Research questions and tests

Define each purpose and question before choosing measures and specifying what conclusions they support. The sections below and the methodology documents define the observations, comparisons and equations.

| Analysis | Purpose | Question | Measures | Scope of the conclusion | Status |
| --- | --- | --- | --- | --- | --- |
| Market structure | Separate national price movements from local spreads | Does price separation differ by congestion status within the same sample of observations with measurable capacity? | Rates by state for each boundary and half-hour, spreads, price responses | Contemporaneous association only. No causal or pre-delivery predictive effect follows. | Implemented |
| Market risk | Compare loss distributions and curve assumptions under a common unit exposure | Do estimates based on past data reproduce tail frequencies, magnitudes and dependence? | VaR, expected shortfall, exceedance rates and episodes, interval coverage, CRPS, energy score | Relative differences between assumptions and out-of-sample calibration. No inference about an actual firm. | Rolling evaluation implemented |
| Exploratory analysis of fundamentals | Identify usable public market factors and how they move with prices | Can the series be compared while respecting their resolution, missing values and publication times? | Counts, missingness, daily and monthly Pearson correlations | Co-movement and candidate data only. No causal or predictive inference. | Implemented |
| Incremental value of fundamentals | Isolate the day-ahead information that published lagged observations add to market history | Do loss differences persist across feature groups, representations, availability times, tuning choices and periods? | Inner selection loss, outer intervals for daily MAE differences, errors by regime, distribution shifts, same-day diagnostics | Incremental value for Tokyo, the specified dates and candidates. No causal conclusions or evidence about forecast inputs. | Implemented with recorded results |
| Day-ahead price forecasts | Test whether public data can outperform simple time-series baselines | Do gains persist across areas and origins under common chronological splits? | MAE, RMSE, pinball loss, interval coverage, intervals for paired loss differences | Differences from baselines for the selected areas, dates and objectives. No universal winner. | Multiple origins implemented |
| Topological analysis | Test whether each topological summary adds information beyond conventional curve statistics | With inputs and filtration fixed, does adding persistent homology (PH) reduce chronological test loss? | Diagram distances, intervals for daily loss differences, delay-embedding measures, monthly merge distances | Incremental value of these PH summaries only. Other PH applications remain open. | Statistical inference implemented |
| Daily state models | Compare the joint distribution of 48 next-day prices and cumulative purchase loss under a common state definition | Do the models reproduce the marginals, dependence across intervals and the tail of cumulative losses? | VaR coverage, pointwise coverage, CRPS, energy score, variogram score, correlations in simulated curves | Tail miscalibration persists after the v3 correction to OU dependence. Mean scores alone cannot justify adoption. | Recorded v3 results and diagnostics by period |

## Market structure

Analyze the system price separately from the 9 area spreads. Combining national movements and local deviations in one factor would obscure the relationship with interconnector constraints.

Map 6 five-minute OCCTO observations to each JEPX half-hour delivery interval. Leave missing observations and rows of uncertain direction unresolved. Counting interpolated values as measured flows could create a spurious association between congestion rates and spreads.

Compare congestion and spreads descriptively at the same time. Actual congestion becomes known after delivery, so this comparison establishes neither causality nor predictive power before delivery. A forecasting study would need to reconstruct the schedules published by each forecast origin.

See [Interconnector congestion and area spreads](../results/interconnector-market-state-v1.md) for equations, boundary orientations and thresholds.

## Market risk

The detailed analysis uses a hypothetical purchase of 1 MWh in Tokyo. Apply the same methods to a 1 MWh purchase in each of the 9 areas to isolate differences in distributional assumptions without assigning volumes to a real firm.

The market factors are the system price and 9 area spreads. Measure changes from the same interval a day earlier. Differences between adjacent half-hours would introduce strong intraday movements into losses, obscuring changes for a given delivery interval. The MWh weights on the factors are linear exposure coefficients. They are distinct from Greeks.

Use a single full-sample estimate only to check implementation consistency and distributional differences. To evaluate forecasts of future risk, estimate on the preceding 365 days at each origin and backtest both the frequency and clustering of VaR exceedances.

Introduce methods in response to diagnostics.

- Historical simulation preserves observed asymmetry and price spikes as a baseline.
- The variance–covariance and Gaussian Monte Carlo methods compare the analytical and simulated results for the same normal distribution.
- Stratifying by season and time of day reveals whether exceedances cluster under specific calendar conditions.
- Exponentially weighted moving averages (EWMA) reflect recent variance while retaining the full sample.
- Compare multiplicative, additive and EWMA resampling, a Gaussian factor model and daily interval-specific Ornstein–Uhlenbeck (OU) dynamics for the same next-day purchase. Their spread shows how assumptions about curve generation affect results.
- Recalibrate all 5 generators on the preceding 365 days at each origin. Check cumulative purchase-loss VaR exceedances and coverage across 48 intervals. OU tails remain poorly calibrated in [corrected v3](../results/path-risk-v3.md), so mean scores alone cannot justify adoption. Retain published v2 as a historical result with a known flaw in the independent innovations.

The 48 intervals form a joint next-day curve viewed from a single origin. They do not form a multi-day price path. Sequential generation of adjacent intervals approximates within-curve dependence without modeling a trading process that updates market information at each step. The [roadmap](../reference/roadmap.md#extensions) treats multi-day surfaces and synthetic portfolios as separate future studies.

See [Risk methodology](risk-methodology.md) for VaR, expected shortfall, statistical tests and loss equations.

## Day-ahead price forecasts

The market-history study targets all 48 next-day intervals in each of 9 areas. It uses the same dates and definitions of price, cleared volume and calendar features throughout. Coverage of public fundamentals limits the additional comparison to Tokyo. It uses sufficiently lagged demand, weather and reported generation. Actual congestion, same-day observations and monthly fuel statistics finalized after the daily auction are unavailable at forecast time.

Use the same interval on the previous day, the same interval a week earlier and the median for the same weekday and interval as baselines. Strong daily and weekly cycles make beating these baselines a prerequisite for a useful improvement.

Ridge represents additive linear relationships, LightGBM nonlinear interactions among tabular features, and a fully connected multilayer perceptron (MLP) a smooth nonlinear mapping. Using 1 gradient boosting method and 1 neural network leaves more computation for checking reproducibility across areas and periods than testing multiple implementations of the same hypothesis.

Split training, validation and final evaluation by date. Exclude the final test period from standardization, spike thresholds, early stopping and hyperparameter selection. Evaluate quantile intervals alongside point forecasts and report both coverage and width. Simply widening an interval can increase coverage.

A win at 1 origin does not establish general superiority. Use the same 6 candidates in all 9 areas, comprising the 3 baselines, Ridge, LightGBM and MLP. In Tokyo, refit for 4 non-overlapping 90-day tests and compare daily losses against the previous-day baseline. A fixed candidate set prevents differences in area or origin coverage from distorting model comparisons. Reconsider sequence networks under a separate hypothesis with the same multiple-origin design. Their exclusion here says nothing about their general merit. See [Forecast methodology](forecast-methodology.md).

## Fundamentals

Preserve the original resolution and timestamp semantics of demand, weather and generation by unit before joining them to Tokyo half-hourly prices. Map each hourly demand value to 2 intervals and use the observation end time for weather. Distinguish blank generation values from zero and retain counts of reporting and missing units by fuel.

For coal, crude oil and LNG, divide national import value by quantity in the Ministry of Finance trade statistics to obtain a monthly proxy for unit cost including insurance and freight (CIF). This differs from spot fuel prices, prices per unit of energy and individual plant costs. Monthly release delays and limited historical vintages preclude use in the current day-ahead forecasts.

Exploratory data analysis (EDA) describes contemporaneous correlations and patterns of missing data. Before drawing causal conclusions or adopting predictive features, separately examine trends, seasonality, information timing and performance across origins. See [Public fundamentals and Tokyo prices](../results/fundamentals-eda-v1.md) for the recorded results.

The `fundamental-predictive-value-v1` study tests incremental predictive value separately from EDA correlations. On the same Tokyo dates, compare market history alone with additions of prior-week proxies, demand, weather, generation, all lagged observations and derived representations. Same-day observations contain future information. Use them only as a finite-sample diagnostic and exclude them from operational candidates.

Use the same Ridge, LightGBM and fully connected MLP implementations for each feature recipe. Select regularization and complexity using only time splits within each outer training period, then evaluate on 4 non-overlapping outer windows. Start with a small, interpretable set of candidates. A separate robustness check uses Optuna’s TPE with the same inner objective. For each model and recipe, retain mean error, settings and inner losses for all trials, errors by origin, paired daily differences, confidence intervals, errors by regime, feature distribution shifts and selected columns. A single run with all columns and fixed hyperparameters cannot establish the value of external information in general.

The study estimates changes in forecast error for the specified public observations, lags, publication cutoffs, candidate models and dates. It cannot establish causal effects, performance with forecast inputs, or contributions to a particular firm’s supply, demand or earnings. See [Forecast methodology](forecast-methodology.md#isolating-the-incremental-value-of-fundamentals) and [Evaluation design](evaluation-design.md#decision-rules-for-the-incremental-value-of-fundamentals) for equations, decision rules and information sets.

## Topological analysis

Treat the 4 applications of persistent homology separately because their inputs and filtrations differ.

| Application | Input | Filtration | Question |
| --- | --- | --- | --- |
| Daily curve | 48 interval prices | 1-dimensional cubical sublevel | Where and how deep are the peaks and troughs? Which days are similar? |
| Forecast features | Past summaries of daily curve diagrams | Same as daily curve | Is there additional information beyond standard features? |
| Regime indicator | Delay embedding of the time series | Vietoris–Rips | How persistent are recurring market patterns? |
| Area structure | Correlation distances across 9 areas | Vietoris–Rips | At what distances and in what order do areas merge? |

Separate synthetic checks from tests of usefulness on real data. Recovering the expected loop from a synthetic sine wave does not establish predictive power for market prices. Compare forecasts with and without topological data analysis (TDA) features on identical time splits and retain results even when they show no improvement.

[Persistent homology methodology](topology-methodology.md) defines each application, its preprocessing and the information cutoff.

## Forward term structure

Model the Samuelson effect as a possible decline in volatility as time to delivery $\tau=T-t$ increases. A parameterization allows simulation but supplies no evidence for the decay rate.

Label results based on assumed parameters as sensitivity analysis. Empirical validation requires forward or futures price histories that track the same contract at multiple times to delivery. The 48 day-ahead intervals represent different delivery times and cannot supply that history for a single contract.

Use a daily state of 48 prices for next-day scenarios. Do not apply Samuelson multipliers by spot interval order. To test the effect, establish a separate data contract for forward or futures observations of the same contract at different maturities.

## Adoption criteria

Include a new data set or method in the public analysis only if all of the following hold.

- The provider, acquisition procedure, publication terms and input version can be documented.
- Information available at the time under study can be distinguished from later observations.
- The observation unit, target, comparator and evaluation period can be recorded in configuration and artifacts.
- A comparison with existing simple baselines is possible under identical conditions.
- The report can state whether performance improved, with supporting measures and interpretive limits.

An improvement alone is insufficient. If multiple settings were tried, record the search space and selection procedure. Report gains confined to a particular area or period as conditional on that area or period.

## Reproducibility

Save input SHA-256 hashes, settings, dates, random seed, dependencies and run ID with each run. Keep original data, DuckDB files and run artifacts out of Git. Publish the sources, aggregation rules, recorded results and commands for rerunning the analysis.

See [Data flow](../overview/data-flow.md) for storage and timing from acquisition through analysis and [Getting started](../guides/getting-started.md) for commands.
