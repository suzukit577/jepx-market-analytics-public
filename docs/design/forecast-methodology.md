# Day-ahead price forecasts and evaluation

[日本語](../ja/design/forecast-methodology.md) · [Documentation](../README.md)

Updated 2026-12-17

## Overview

| Item | Definition |
| --- | --- |
| Aim | Test whether public market information available before delivery day can reduce errors for the 48 next-day prices relative to simple baselines |
| Forecast unit | 1 price per area, day and half-hour delivery interval. Evaluate all 48 intervals of a day together. |
| Inputs | Calendar and past values of area price, system price, cleared volume and area spread. Only the supplementary Tokyo study adds demand, weather and reported generation. |
| Candidates | Same interval yesterday, same interval last week, median for the weekday and interval, Ridge, LightGBM and a fully connected multilayer perceptron (MLP) |
| Main outputs | Point forecasts and 10th, 50th and 90th percentiles by interval, daily MAE, errors by period and 95% intervals for differences from the baseline |
| Primary decision | Compare each candidate’s daily MAE with the previous-day baseline. Only a 95% interval entirely below zero supports an improvement. |

Mean absolute error (MAE) averages the absolute errors. Lower is better. Quantiles describe price uncertainty. Report interval width alongside coverage because wider intervals can cover more observations by construction. Exclude the final evaluation period from training, standardization and early stopping.

## Objective and forecast origin

Compare simple time-series baselines, linear regression, gradient boosting and a neural network under the same chronological conditions for all 9 JEPX day-ahead areas. A nationwide market-history comparison and a separate Tokyo study with demand, weather and public generation data examine how area, features and model complexity affect out-of-sample error.

Let $\mathcal D$ denote delivery days, $\mathcal H=\{1,\ldots,48\}$ half-hour intervals and $\mathcal A$ target areas. For area $a\in\mathcal A$ on day $d\in\mathcal D$ in interval $h\in\mathcal H$ we write $y_{a,d,h}\in\mathbb R$ for the price. Forecasts use only the information $\mathcal F_{a,d-1}$ available before delivery day and calendar data.

```math
\widehat y_{a,d,h}
=
f_{a,h}(\mathcal F_{a,d-1}),
\qquad
(a,d,h)\in\mathcal A\times\mathcal D\times\mathcal H.
```

The reference time is 10:00 JST on the preceding day, the usual bidding deadline. Historical comparisons approximate what was known then. A forecast for day $d$ uses day-ahead auction results for delivery on day $d-1$ or earlier. The fixed historical data omit actual release times, so assume results were available at midnight JST on their delivery date. All 48 previous-day prices are cleared prices. They do not use evening demand or weather observations in advance. Later corrections may differ from the values available at the time. Future comparisons have a separate [deadline for freezing the design](evaluation-design.md#rolling-origin-price-forecast-comparison).

For each probability level $q\in\mathcal Q=\{0.1,0.5,0.9\}$ the model estimates $\widehat y_{a,d,h}^{(q)}$ as the conditional quantile. The current implementation predicts the next 48 intervals. Multi-day paths belong to a separate risk study.

## Data and time splits

The implementation supports 2 input sets.

| Input set | Data | Use |
| --- | --- | --- |
| Market baseline | Area price, system price, cleared volume and calendar | Compare all 9 areas over the same full period |
| Fundamentals comparison | Market baseline plus Tokyo demand, weather and publicly reported generation by unit | Test the additional information in lagged external observations |

Actual congestion becomes known after delivery and is excluded. Current inputs also exclude weather forecasts, demand forecasts and generation schedules. The fundamentals comparison lags published observations to approximate availability. It has not checked individual publication or revision times against the deadline, even for demand and weather 2 days earlier or generation 3 days earlier.

| Use | Market baseline | Fundamentals comparison |
| --- | --- | --- |
| History starts | 2023-04-01 | 2024-04-01 |
| Training | 2023-05-01 to 2025-03-31 (701 days) | 2024-05-01 to 2025-03-31 (335 days) |
| Validation and early stopping | 2025-04-01 to 2025-09-30 (183 days) | Same dates |
| Final test | 2025-10-01 to 2026-10-03 (368 days) | Same dates |

Reserve the first 30 days for topological feature history. Use chronological training, validation and test sets without randomized cross-validation. From the common inputs at each origin, keep columns with finite values and positive variance in training alone. Ridge, LightGBM and MLP use the same selected columns and training-only scaling estimates. Save inclusion decisions, selected names and names of columns first populated outside training in the run artifacts.

Calculate weekday medians from training and validation observations known at the origin. Select iterations or epochs for LightGBM and MLP on validation data, then refit for that fixed count on the pooled training and validation sample. The test set plays no role in column selection, scaling, early stopping or refitting decisions.

The fixed 9-area split and rolling Tokyo study share the same 6 candidates, comprising the previous-day, previous-week and weekday-interval median baselines, Ridge, LightGBM and MLP. In Tokyo, start with 792 training days, 90 validation days and 90 test days. Use 4 origins spaced 90 days apart, expanding the training window with no overlap between tests. Exclude fundamentals here to evaluate incremental information separately.

For model $m$ on test day $d$ let $\ell_{m,d}$ denote daily MAE. Use the previous-day forecast as the primary baseline $b$ and compute $D_{m,d}=\ell_{m,d}-\ell_{b,d}$ for each matched pair. Resample moving 7-day blocks within each origin 2,000 times for a 95% interval on the mean difference. Only an interval entirely below zero supports improvement under these conditions. Blocks cannot cross origins, and aggregation cannot count a test day twice. See [Evaluation design and decision rules](evaluation-design.md) for the primary hypothesis and decision rules.

## Features

The base set contains 50 variables in 6 disjoint groups for each interval. The 4 market series are area price, system price, cleared volume and area spread. Follow the [market calendar](market-calendar.md). For spot forecasts use only demand-side weekends and holidays, excluding eligibility for delivery under daytime JEPX forward contracts.

| Group | Count | Variables | Rationale |
| --- | ---: | --- | --- |
| Calendar | 9 | Sine and cosine of interval, weekday and annual cycle, weekend and holiday indicators and their union | Intraday, weekday and seasonal differences seen in EDA and a candidate measure of holiday demand outside weekends |
| Previous day | 9 | All 4 series in the same interval yesterday, previous-day mean, standard deviation, maximum and minimum of area price, maximum absolute area spread | Previous-day autocorrelation and the level and range of the latest curve |
| Short term | 4 | Same interval 2 days earlier in all 4 series | Possible short persistence beyond yesterday |
| Weekly | 12 | Same interval 7 days earlier and mean and standard deviation for that interval over the preceding 7 days, for all 4 series | Weekly cycle and recent level and variation |
| 2 weeks | 4 | Same interval 14 days earlier in all 4 series | Possible dependence at multiples of the weekly period |
| 4 weeks | 12 | Same interval 28 days earlier and mean and standard deviation for that interval over the preceding 28 days, for all 4 series | Candidate measures of level and variation over roughly 4 weeks |

[Market EDA](../results/market-eda-v1.md) and the [9-area comparison](../results/area-comparison-v1.md) directly established only marginal autocorrelation at 1 and 7 days. They do not establish incremental value conditional on the calendar or other lags. The 2-, 14- and 28-day lags, previous-curve summaries and 7- and 28-day rolling statistics were included as candidates without selecting an optimal combination. The existing results measure all 6 groups together and cannot isolate the gain from any lag or group.

The area spread $b_{a,d,h}=y_{a,d,h}-p_{d,h}^{\text{system}}$ measures the difference between area and system prices. Rolling features for day $d$ use observations from day $d-1$ and earlier.

### Proposed validation of feature recipes

This design remains unimplemented and does not apply to existing results. In a future multi-period comparison across 9 areas, consider 3 nested recipes for Ridge, LightGBM and MLP. Change only the columns passed from a common 50-variable data set. Fix forecast dates, targets and the first date satisfying the longest history requirement across all recipes.

| ID | Label | Groups | Variables | Increment under test |
| --- | --- | --- | ---: | --- |
| `daily_weekly` | Daily and weekly | Calendar, previous day, weekly | 30 | Smallest recipe using the observed 1- and 7-day autocorrelation scales. The contribution of curve summaries and 7-day statistics remains untested. |
| `short_biweekly` | Add short term and 2 weeks | Daily and weekly plus short term and 2 weeks | 38 | Joint contribution of 2- and 14-day features |
| `multiscale` | Multiple scales | Previous recipe plus 4 weeks | 50 | Joint contribution of the 28-day lag and rolling statistics |

Place 3 expanding inner origins within each outer training window. Select each model’s recipe by daily MAE on its inner test days. Inner validation, inner testing and origin spacing each span 90 days. Initial training lasts the outer training length minus 360 days. See [Evaluation design and decision rules](evaluation-design.md#future-feature-selection-protocol) for the paired standard-error rule, resampling and recipe priority. After selection, use outer training to determine columns and model settings. Select iterations for LightGBM and MLP on outer validation, refit for those counts on pooled outer training and validation, and reserve the outer test for final scoring.

Results for the existing 4 periods have already been inspected. Applying this procedure to them would be exploratory reanalysis. Confirmation requires unseen dates after fixing the candidates, selection rule and splits. Feature ablations test incremental accuracy and cannot establish causal contributions.

The fundamentals specification adds demand, temperature, wind speed and solar radiation lagged 2, 7 and 14 days, and reported generation by fuel lagged 3, 7 and 14 days. The different minima reflect an assumed longer delay for generation updates. Select fuel series and lag columns by finiteness and variance in training alone. Missing test data cannot change a historical feature schema. If a selected column is missing after training, drop that day from every comparison, including the market baseline, and record excluded counts and column names. Missing generation does not indicate zero output during an outage. Monthly national fuel import prices are excluded because of publication frequency and unavailable historical vintages.

### Isolating the incremental value of fundamentals

A single fixed comparison adding all 27 columns cannot distinguish uninformative external data from a poor match of representation, regularization or test dates. The `fundamental-predictive-value-v1` study evaluates these information sets separately with Tokyo forecast dates and targets held constant.

| Recipe | Additional information | Available at forecast time? | Question |
| --- | --- | --- | --- |
| `market` | None | Yes | What is the error with market history alone? |
| `weekly_proxy` | Demand, weather and generation 7 days earlier | Approximated by lag | Is last week’s observation informative by itself? |
| `demand` | Demand 2, 7 and 14 days earlier | Approximated by lag | What does measured demand add? |
| `weather` | Temperature, wind speed and solar radiation 2, 7 and 14 days earlier | Approximated by lag | What do weather observations add? |
| `generation` | Generation by fuel 3, 7 and 14 days earlier | Approximated by lag | What does generation at reporting units add? |
| `all_raw` | All the lagged observations above | Approximated by lag | Do the level features interact? |
| `all_derived` | All lagged observations, lag differences, nonlinear temperature features and total reported generation | Approximated by lag | Does a richer representation improve accuracy? |
| `oracle_all` | Observations from the target day | No | How do unavailable same-day observations affect this finite sample? |

Inputs to a feasible recipe $c$ belong to the information set $\mathcal F_{d-1}$ available before delivery day. Only `oracle_all` includes the observations $\mathcal G_d$ from the delivery day itself.

```math
\mathcal X_{c,d}
\subseteq
\mathcal F_{d-1}
\quad
(c\ne\mathrm{oracle\_all}),
\qquad
\mathcal X_{\mathrm{oracle},d}
\subseteq
\mathcal F_{d-1}\cup\mathcal G_d.
```

Lower `oracle_all` error does not imply achievable forecast performance. Forcing extra variables into candidate models on a finite sample does not give a theoretical upper bound on information value either. A failure to improve diagnoses only this combination of fields, facilities, resolution, models and dates. It says nothing directly about using actual demand forecasts, weather forecasts or generation schedules.

Use 4 outer origins spaced 90 days apart, with 365 training days, 90 validation days and 90 test days. Each outer training period contains 3 inner origins with 30 days each for validation and scoring. For each model $m$ with recipe $c$ and candidate settings $\theta\in\Theta_m$ we use $\ell_{m,c,\theta,k,d}$ to denote daily MAE in the inner evaluation. Select candidates without looking at outer results.

```math
\theta_{m,c}^{*}
=
\underset{\theta\in\Theta_m}{\arg\min}
\frac{1}{\lvert\mathcal K\rvert}
\sum_{k\in\mathcal K}
\frac{1}{\lvert\mathcal D_k^{\mathrm{inner}}\rvert}
\sum_{d\in\mathcal D_k^{\mathrm{inner}}}
\ell_{m,c,\theta,k,d}.
```

Vary the Ridge penalty, LightGBM leaf count, minimum child sample size, column sampling fraction, L2 penalty and learning rate, and MLP hidden width, learning rate and weight decay. Use chronological validation for early stopping of LightGBM iterations and MLP epochs, then refit selected candidates on the outer training and validation sample. A few presets span differing tendencies to overfit without attempting exhaustive search.

| Model | Candidate settings |
| --- | --- |
| Ridge | $\alpha\in\{0.1,1,10,100\}$ |
| LightGBM | 3 combinations of 15 or 31 leaves, minimum child size 40 or 120, column fraction 0.7–0.9, L2 penalty 1–30 and learning rate 0.02 or 0.03 |
| Fully connected MLP | 3 combinations of width 32 or 64, learning rate 0.0005 or 0.001 and weight decay 0.0001 or 0.001 |

Use seed 577 for the inner MLP comparison and average 3 outer models with seeds 577, 578 and 579 for the selected settings. Apply all 24 model–recipe combinations at all 4 origins without selectively omitting groups for individual models.

The separate `fundamental-predictive-value-optuna-v1` configuration tests dependence on the narrow manual search. Hold the outer and inner periods, objective and recipes fixed. Run 20 tree-structured Parzen estimator (TPE) trials per model for LightGBM and MLP only, using seed 577. Start with each model’s 3 existing candidates and propose subsequent settings within the ranges below. Keep the explicit 4-point comparison for Ridge because only its penalty varies.

| Model | Optuna search space |
| --- | --- |
| LightGBM | 200–800 trees, learning rate 0.01–0.08, 15–63 leaves, minimum child size 20–160, column fraction 0.6–0.95 and L2 penalty 0.1–100 |
| Fully connected MLP | Width 32, 64 or 128, learning rate 0.0002–0.003 and weight decay from $10^{-6}$ to $10^{-2}$ |

Fix 2 hidden layers, GELU activation and dropout 0.1. Searching layer counts and sequence architectures at the same time would confound feature testing with architecture selection and allow too much flexibility for about 1,280 daily observations. Run TPE serially for reproducible proposal order given the same seed and inputs. Inner origins differ in date and training size, so intermediate losses are not on a common iteration scale. Disable Optuna pruning. Save every trial’s parameters, MAE by origin and selected settings.

Optuna uses the same 4 previously examined outer periods and remains an exploratory robustness check. A better inner optimum from more trials does not establish a gain on unseen dates or the information value of external features. Compare manual and Optuna searches on outer loss, computation time and selection stability. Confirm the resulting conclusions on unseen data after freezing the design.

Compare each model’s outer losses with `market` on matched dates. On day $d$ let $L_{m,c,d}$ denote MAE over 48 intervals. Define the effect of adding features as follows.

```math
D_{m,c,d}
=
L_{m,c,d}-L_{m,\mathrm{market},d}.
```

A negative mean difference favors the added features and a positive value indicates deterioration. Report a 95% moving-block bootstrap interval with 7-day blocks confined to each origin. An upper endpoint below zero supports improvement, a lower endpoint above zero supports deterioration and all other intervals are inconclusive. Save breakdowns by time of day, season, weekday or weekend and price regime defined by training quantiles of daily maximum prices. These diagnostics locate differences and cannot replace the primary decision after seeing the results.

Each run saves candidate inner losses, selected settings, outer metrics by origin, daily losses, paired intervals, regime errors, missing rates and shifts by column, and lists of included, excluded and extrapolated columns. This supports investigation of deterioration by information group, availability, representation, tuning, distribution shift and evaluation regime. The dates have already been analyzed, so this comparison is exploratory. Confirmatory adoption requires unseen data after the freeze.

## Candidate models

The simple baselines use the same interval yesterday, the same interval last week and the training median for the same weekday and interval.

```math
\widehat y_{d,h}^{\text{day}}=y_{d-1,h},
\qquad
\widehat y_{d,h}^{\text{week}}=y_{d-7,h}.
```

| Model | Hypothesis | Outputs |
| --- | --- | --- |
| Ridge | Are linear lagged and seasonal effects sufficient? | Point forecast |
| LightGBM | Do nonlinearities and interactions help with tabular features? | 3 quantiles |
| Fully connected MLP | Is a smooth nonlinear mapping useful when each interval is an independent sample? | 3 quantiles |

LightGBM represents gradient boosting. Inputs are numerical, so the study prioritizes additional areas and origins over another gradient-boosted tree library testing the same tabular nonlinearities. Minimize pinball loss separately for each $q\in\{0.1,0.5,0.9\}$ and use the 0.5 quantile as the point forecast. Choose the iteration count on validation and refit for that count on pooled training and validation data. Both LightGBM and MLP then target the conditional median, aligned with the primary MAE criterion. Ridge targets the conditional mean under squared error, so differences in objectives still affect MAE rankings involving Ridge.

Published v1 used a squared-error LightGBM point model and the 0.5 quantile for MLP. Their MAE difference cannot be attributed solely to model architecture. The aligned objective applies from `price-forecast-v2` onward.

The fully connected MLP represents neural networks. It processes each interval as an independent tabular sample without explicitly modeling sequential dependence among the 48 prices. Excluding sequence architectures from this comparison does not rule out their usefulness. To test order dependence or local temporal structure as a distinct hypothesis, first specify a common evaluation across 9 areas and multiple origins.

Let $F$ be the input feature count. The current market baseline has $F=50$ inputs and the fundamentals version has $F=77$ inputs. Predict 3 quantiles $q\in\{0.1,0.5,0.9\}$ per interval, using the 0.5 quantile as the point forecast. The conditional median minimizes expected absolute error, aligning the MLP with MAE. Published v1 predates the holiday features and used 48 and 75 columns. Preserve those historical results without recomputing them.

| Model | Input | Layers | Receptive field |
| --- | --- | --- | --- |
| Fully connected MLP | $F$ variables per interval | $F\to64$ with GELU and dropout 0.1, then $64\to64$ with GELU, then $64\to3$ | Each interval processed independently |

Train with AdamW using a learning rate of $10^{-3}$ and weight decay of $10^{-4}$ for at most 40 epochs. Set early stopping patience to 5, hidden width to 64 and batch size to 4,096 intervals. Use seeds 577–581. Fix the DataLoader generator for each seed and reshuffle the training examples every epoch. Transform inputs and targets using training means and standard deviations. Select the epoch minimizing validation pinball loss separately for each seed. Refit each MLP from scratch for that count using transformations recomputed on training plus validation. Average point and quantile forecasts arithmetically over the 5 seeds and save the standard deviation of point forecasts across seeds. Published v1 used a single seed and fixed sample order. Ensembling and per-epoch reshuffling start with v2.

The pinball loss for quantile $q$ and error $u=y-\widehat y^{(q)}$ is

```math
\rho_q(u)
=
\max\{qu,(q-1)u\},
\qquad
q\in(0,1).
```

Fix the seeds, training counts, batch size and early stopping in configuration. Before adding a neural network candidate, specify its distinct hypothesis, required sample size and evaluation origins.

## Persistent homology

This section defines the 9-dimensional daily state point cloud over the previous 30 days used in `price-forecast-v1`. The later [4 applications of persistent homology](topology-methodology.md) use separate definitions for daily 48-interval curves, delay embeddings, incremental forecasting tests and 9-area correlations. Do not interpret them through this earlier point cloud.

Persistent homology tracks connected components and holes as a distance threshold increases, avoiding a single scale for the shape of a point cloud. Means and variances summarize levels and dispersion for individual variables. Topological features describe clustering, separation and loop-like structures in a set of multivariate market states.

Let $X\subset\mathbb R^m$ be a finite point cloud and $\epsilon\ge 0$ a distance threshold. The Vietoris–Rips complex contains a simplex for every finite subset whose pairwise distances lie within the threshold.

```math
\text{VR}_{\epsilon}(X)
=
\left\{
\sigma\subseteq X
\;\middle|\;
\lVert \boldsymbol{x}-\boldsymbol{x}'\rVert_2\le\epsilon,
\ \boldsymbol{x},\boldsymbol{x}'\in\sigma
\right\}.
```

As $\epsilon$ increases, degree-zero homology $H_0$ tracks how separate components merge and degree-one homology $H_1$ tracks how loops appear and fill in. For feature $i$ with birth threshold $b_i$ and death threshold $d_i$ the persistence $\ell_i=d_i-b_i$ measures the range over which it survives. Structures that survive over a wider range receive more weight.

The study does not assume this geometry predicts prices. Comparing the same model with and without the features tests whether the geometry adds information about the conditional distribution of future prices beyond standard lags.

## Application to daily market states

Summarize the 48 intervals of each day with a state vector $\boldsymbol{x}_d\in\mathbb R^9$ containing 9 variables.

```math
\boldsymbol{x}_d
=
\left(
\overline y_d,
 s_d(y),
 \max_h y_{d,h},
 \overline p_d^{\text{system}},
 s_d(p^{\text{system}}),
 \max_h p_{d,h}^{\text{system}},
 \overline{|b|}_d,
 \max_h|b_{d,h}|,
 \overline v_d
\right)^{\mathsf T}.
```

Here $s_d(\cdot)$ denotes the intraday standard deviation and $v_{d,h}$ denotes cleared volume. The point cloud for forecast day $d$ uses only the preceding 30 days.

```math
X_d
=
\left\{
\boldsymbol{z}_{d-30},\ldots,\boldsymbol{z}_{d-1}
\right\}
\subset\mathbb R^9.
```

$\boldsymbol{z}$ is the standardized value of $\boldsymbol{x}$ using each 30-day window’s own mean and standard deviation. Exclude the target day and later data even from standardization. Scaling within each window prevents unit differences between price and volume from dominating Euclidean distance.

Use Ripser to compute persistence diagrams for $H_0$ and $H_1$ and reduce them to 6 variables.

| Degree | Features | Interpretation |
| --- | --- | --- |
| $H_0$ | Sum and maximum of finite lifetimes | Distances at which clusters of market states from the last 30 days merge |
| $H_1$ | Loop count, sum and maximum of lifetimes, persistence entropy | Number, strength and dispersion of loop-like structures in the market state point cloud |

Exclude the final $H_0$ component that survives indefinitely. For $H_1$ persistence entropy, let $L=\sum_i\ell_i$ denote the sum of finite lifetimes.

```math
E_1
=
-\frac{1}{\log n}
\sum_{i=1}^{n}
\frac{\ell_i}{L}
\log\left(\frac{\ell_i}{L}\right),
```

If $n\le 1$ or $L=0$ holds, set entropy to zero. Assign the same 6 features to all 48 intervals of a day. Compare base-feature models with `_ph` variants for Ridge and LightGBM, holding the model, training, validation, evaluation periods and seed fixed within each pair. This incremental comparison covers tabular linear models and gradient boosting. MLP receives no topological features.

```mermaid
flowchart LR
  A[Daily market states for the preceding 30 days] --> B[Within-window standardization]
  B --> C[Vietoris–Rips filtration]
  C --> D[H0 and H1 persistence diagrams]
  D --> E[6 topological summaries]
  E --> F[Assign to all 48 intervals of each day]
  F --> G[Matched comparison with base features]
```

## Library choice

Use [Ripser.py](https://github.com/scikit-tda/ripser.py) for rolling features. It focuses on Vietoris–Rips persistence and its MIT License is compatible with this repository. The [HomCloud Rips tutorial](https://homcloud.dev/py-tutorial/rips_en) also uses Ripser for this computation, so adding HomCloud offers little benefit for the current 6 summaries.

HomCloud supports persistence images, visualization and optimal cycles for locating topological structures. It is currently outside the dependency set. Consider it in a separate exploratory environment if the features show stable gains and representative windows require interpretation.

## Metrics

Compare point forecasts using MAE, root mean squared error (RMSE) and MAE for prices above the training 99th percentile. For quantile forecasts record mean pinball loss, coverage and average width of the 10–90% interval, and the quantile crossing rate.

Target coverage is 80%. Report mean width alongside it because wider intervals alone can raise coverage. Price spikes are rare, so spike MAE alone cannot determine the model choice.

## Interpretation limits

The point cloud represents a set of 30 days without directly encoding their order. A loop need not indicate a price cycle or physical market regime. With 30 points in 9 dimensions, window length, variable choice and standardization also affect the result.

The 9-area comparison, topological features and Tokyo fundamentals study each use a single chronological test from October 2025 to October 2026. Only 6 Tokyo candidates undergo repeated testing at multiple origins. Do not generalize the Tokyo loss-difference intervals to other areas or additional features. Even 4 origins cover only 360 test days. Longer market regimes and forecast interval calibration require further evaluation.

## Tokyo forecasts and purchase costs

Fit a separate intercept and two slopes per half-hour by Ridge regression with penalty 1 on unscaled previous-day and previous-week prices, using 1 April 2023 through 30 September 2024 and dropping the first 7 days. Freeze coefficients and collect 365 daily 48-slot errors per method from 1 October 2024 through 30 September 2025. Compare yesterday, last week and Ridge with the same lags available before the normal bid deadline. This small regression differs from the earlier feature-rich Ridge.
