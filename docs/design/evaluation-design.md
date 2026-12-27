# Evaluation design and decision rules

[日本語](../ja/design/evaluation-design.md) · [Documentation](../README.md)

Updated 2026-12-17

## Purpose

This document records the protocol used for additional tests of price forecasts, persistent homology (PH) features and next-day price curve scenarios. Keeping comparators, null hypotheses, primary metrics and decisions separate from results makes evaluation repeatable. Consult [Forecast methodology](forecast-methodology.md), [Persistent homology](topology-methodology.md) and [Risk measurement](risk-methodology.md) for model equations. Record numerical outcomes in the individual reports.

Test whether complex methods beat simple baselines with identical information and test dates. The number of models or libraries carries no weight. Report both lack of improvement and inconclusive results.

## Interpreting decisions

- **95% interval for the error difference.** Subtract daily baseline loss from daily candidate loss. An interval entirely below zero supports improvement, one containing zero is inconclusive, and one entirely above zero supports deterioration.
- **Test p-value.** Under the null hypothesis, this is the probability of a result at least as extreme as the observation. Reject the specified null below 5%.
- **Failure to reject.** This does not establish that the model is correct. Consider test power when the sample or number of exceedances is small.
- **Descriptive measures.** Means, rankings, interval widths and losses on exceedances help explain behavior. No measure without a prespecified rule can determine adoption by itself.

## Common evaluation protocol

Let $\mathcal D$ denote delivery days and $\mathcal H=\{1,\ldots,48\}$ the intervals in a day. Let $\mathcal R=\{1,\ldots,R\}$ be the rolling origins. For each origin $r\in\mathcal R$ let $\mathcal D_r^{\text{train}}$ denote its training period, $\mathcal D_r^{\text{validation}}$ its validation period and $\mathcal D_r^{\text{test}}$ its test period. Require the following chronological order.

```math
\max \mathcal D_r^{\text{train}}
<
\min \mathcal D_r^{\text{validation}}
\le
\max \mathcal D_r^{\text{validation}}
<
\min \mathcal D_r^{\text{test}}.
```

Apply these requirements to every comparison.

1. Pin the input snapshot SHA-256, logical DuckDB fingerprint, settings, dependency versions and artifact SHA-256 hashes for each run.
2. Match dates, targets, missing-data exclusions and metrics within each comparison.
3. Exclude each origin’s test period from column selection, scaling, threshold setting, iteration counts and hyperparameter selection.
4. Construct observational features for forecast day $d$ only from data preceding $d$ and available at the forecast origin.
5. Exclude forecast days with insufficient history. Leave gaps visible instead of interpolating a continuous history.
6. Fix random seeds, resample counts, block lengths and origins in configuration before seeing results.
7. Prespecify the main comparison. Label extra models, metrics and subperiod comparisons as exploratory.

Errors exhibit intraday dependence and weekly structure. Resampling rows as independent, identically distributed observations could understate uncertainty. Use a paired moving-block bootstrap on daily aggregates for inference, keeping blocks within each origin.

## Rolling-origin price forecast comparison

Distinguish the 4 historical periods from a single prospective period fixed in advance. For the latter, freeze the design before 10:00 JST on the day before first delivery. Use the standard bidding deadline in Article 16 of the [Japan Electric Power Exchange](https://www.jepx.jp/) trading rules even if the exchange temporarily extends bidding hours. Reject recorded freeze times at or after the deadline both when saving and when loading for scoring.

This check establishes only the order of the recorded freeze time and the deadline. Without archived input vintages and daily forecasts, scores computed later in a batch cannot demonstrate real-time operating performance.

### Question and hypotheses

Can Ridge, LightGBM and MLP trained on public market data alone consistently predict the 48 next-day prices better out of sample than `naive_previous_day`, which repeats yesterday’s corresponding interval? Also report the same interval last week and the weekday-interval median, while retaining `naive_previous_day` as the primary comparator. Use the same 3 fitted models and 3 baselines in all 9 areas. Repeat the fitting in Tokyo over 4 non-overlapping tests.

For test day $d\in\mathcal D_r^{\text{test}}$ and model $m$ let $P_{d,h}\in\mathbb R_{\ge0}$ denote actual prices and $\widehat P_{m,d,h}\in\mathbb R$ the corresponding predictions. Define daily absolute error as follows.

```math
\ell_{m,d}^{\text{MAE}}
=
\frac{1}{48}
\sum_{h\in\mathcal H}
\left|P_{d,h}-\widehat P_{m,d,h}\right|.
```

Let $b$ denote the baseline and $m$ the candidate. The paired difference $D_{m,d}=\ell_{m,d}^{\text{MAE}}-\ell_{b,d}^{\text{MAE}}$ defines the primary hypotheses below.

```math
H_0:\mathbb E[D_{m,d}]\ge0,
\qquad
H_1:\mathbb E[D_{m,d}]<0.
```

### Primary measures and decision rules

Report MAE across all test days and the mean daily MAE difference, candidate minus baseline. Include a paired moving-block bootstrap 95% confidence interval. Each interval covers an individual comparison. There is no adjustment for the 5 simultaneous comparisons. Use RMSE, pinball loss, quantile interval coverage and width, and metrics by origin as diagnostics.

- An upper endpoint below $0$ supports an improvement over the baseline.
- An interval containing $0$ is inconclusive regardless of the mean.
- A lower endpoint above $0$ supports deterioration.
- Record gains concentrated in a subset of origins as period-dependent. They cannot establish general superiority.

Rankings alone do not determine adoption. At each origin, use only earlier training data and keep test periods disjoint to prevent leakage and double counting. Choose LightGBM and MLP iteration counts on that origin’s validation set, then refit for those counts on pooled training and validation data. Apply any additional primary competitor to all areas and the same origins. Report the full comparison.

The recorded results are an **exploratory reanalysis** because the candidate set and refitting procedure changed after inspection of the same periods. Chronological computation prevents direct leakage but cannot undo the analyst’s prior knowledge. For confirmation, use unseen data collected after freezing candidates and settings under the [operations guide](../guides/operations.md#prospective-forecast-evaluation). Record candidate history and aggregate outcomes in the [candidate trial ledger](../results/forecast-candidate-ledger-v1.csv).

### Future feature selection protocol

This proposed protocol for a future 9-area, multi-period comparison has not been implemented or applied to existing results, including the 4 Tokyo origins. Let $\mathcal M=\{\text{Ridge},\text{LightGBM},\text{MLP}\}$ be the model set and order the recipes by increasing complexity as follows.

```math
\mathcal C
=
\left(
\text{daily\_weekly},
\text{short\_biweekly},
\text{multiscale}
\right).
```

For each origin $r$ let the outer training period $\mathcal D_r^{\text{train}}$ contain $N_r$ days. Place 3 expanding inner origins entirely inside this period. Each validation window, test window and spacing between origins is 90 days. Require $N_r>360$ and fix initial training length as follows.

```math
N_{r,\text{initial}}
=
N_r-
\left\{(3-1)\times90+90+90\right\}
=
N_r-360.
```

Exclude outer validation and test periods from recipe construction, selection and tie-breaking. The 3 inner test periods must also be disjoint. For model $m\in\mathcal M$ with recipe $c\in\mathcal C$ on inner test day $d$ let $\ell_{m,c,d}$ denote daily MAE and $\overline\ell_{m,c}$ its mean over the 270 pooled test days. Compare recipes only on matched dates.

For model $m$ let $c_m^*$ minimize mean daily MAE. If several recipes tie, choose the simplest among them by scanning $\mathcal C$ from left to right and taking the first minimizer as $c_m^*$ for that model. Define the paired difference of each candidate $c$ from the best recipe as follows.

```math
D_{m,c,d}
=
\ell_{m,c,d}
-
\ell_{m,c_m^*,d}.
```

Use 2,000 moving-block bootstrap replicates with 7-day blocks and seed 577. Keep each block within 1 of the 3 inner test periods. Denote the resampled mean differences by $\overline D_{m,c}^{*(b)}$ for $b\in\{1,\ldots,2000\}$ and estimate the standard error of the mean difference $\widehat{\text{SE}}_{m,c}$ by their sample standard deviation.

```math
\widehat{\text{SE}}_{m,c}
=
\text{sd}
\left(
\overline D_{m,c}^{*(1)},
\ldots,
\overline D_{m,c}^{*(2000)}
\right).
```

The 1-standard-error rule here uses a separate standard error for each candidate’s paired loss difference.

```math
\mathcal A_m
=
\left\{
c\in\mathcal C
\mathrel{}
\middle|
\mathrel{}
\overline\ell_{m,c}
\le
\overline\ell_{m,c_m^*}
+
\widehat{\text{SE}}_{m,c}
\right\}.
```

Scan $\mathcal C$ from left to right and take the first recipe in $\mathcal A_m$ as the selection for model $m$ in this origin. The best recipe has zero difference and standard error, so the set cannot be empty. After selection, choose LightGBM and MLP iteration counts on outer validation, then refit for those counts on pooled outer training and validation. Score the outer test period once. Save candidate feature groups, inner splits, daily losses, resampling settings and selection decisions with the run.

Introducing candidates or rules after viewing outer results makes a reanalysis exploratory even if computation respects time boundaries. Do not interpret improvement over existing dates as new confirmatory evidence until verified on an unused period.

### Decision rules for the incremental value of fundamentals

Fix feature recipes in advance and tune only model settings within each recipe using 3 inner origins inside outer training. Score every recipe on the same 4 outer tests. Outer test dates play no role in choosing hyperparameters, columns or early stopping counts.

The primary hypotheses for model $m$ and feasible recipe $c$ are given below. The paired difference $D_{m,c,d}$ equals daily candidate MAE minus daily market-baseline MAE.

```math
H_{0,m,c}
:
\mathbb E[D_{m,c,d}]\ge 0,
\qquad
H_{1,m,c}
:
\mathbb E[D_{m,c,d}]<0.
```

Each outer test spans 90 days without overlap. Pool all 4 periods but keep 7-day moving blocks within origins. A 95% interval from 2,000 resamples supports incremental improvement for that model and period only if its upper endpoint is negative. A positive lower endpoint supports deterioration. An interval containing zero is inconclusive. Show relative MAE differences for context, but make decisions on differences in yen/kWh because small baseline values can inflate ratios.

Demand, weather, generation, prior-week proxies, all lagged observations and derived representations test separate hypotheses. Without multiplicity adjustment each interval describes an exploratory comparison. Do not generalize from the best recipe alone. `oracle_all` uses same-day observations unavailable in practice, so exclude it from adoption hypotheses for feasible inputs. Forcing additional variables into candidate models on a finite sample cannot establish a theoretical upper bound on information value.

Daily MAE difference is primary. Diagnose the mean difference with RMSE, MAE for intervals at or above the training 99th percentile, time of day, season, weekday category and price regime. Save missing rates by column, standardized mean differences, fractions of test values outside training ranges and names of dropped columns. If subgroup or shift diagnostics inspire new features, save same-period results as a separate exploratory run.

## Incremental value of PH features

### Comparison

The baseline already contains standard curve statistics in addition to calendar terms and price lags. Include the price range, mean and maximum absolute ramps, ramp reversal rate, lag-1 autocorrelation, spectral entropy and power shares of the first 2 harmonics. The candidate adds degree-zero PH summaries of daily price curves.

Use only previous-day values and trailing 7-day means known before the forecast date. Daily z-score normalization and persistence diagrams use only the relevant historical day’s 48 prices. Exclude prices on the forecast day.

### Hypotheses

Regression targets the next day’s maximum price. Classification targets a next-day spike above a quantile determined in training. Define the 2 feature sets as follows.

```math
\mathcal X_{\text{reference}}
=
\mathcal X_{\text{base}}
\cup
\mathcal X_{\text{curve}},
\qquad
\mathcal X_{\text{candidate}}
=
\mathcal X_{\text{reference}}
\cup
\mathcal X_{\text{PH}}.
```

Use daily absolute error for regression and Brier loss for classification. Let $D_d$ denote the paired difference, candidate minus baseline. Test the following for each task.

```math
H_0:\mathbb E[D_d]\ge0,
\qquad
H_1:\mathbb E[D_d]<0.
```

### Primary measures and decision rules

MAE is primary for regression and the Brier score for classification. ROC AUC and average precision describe ranking and cannot replace the Brier score, which also reflects calibration. Within each time split, use the same Ridge or logistic regression estimator for both feature sets so changes in estimators cannot confound the PH comparison.

Pool matched daily differences across splits and construct a 95% paired moving-block bootstrap interval without crossing split boundaries. As in the price comparison, only an upper endpoint below $0$ supports incremental value. Restrict a gain seen in just 1 task to that task. Comparisons with a baseline lacking conventional curve statistics provide a supplementary breakdown and cannot isolate the contribution of PH.

Derive the spike threshold from training targets in each split and fit scaling on that training subset. Do not tune the threshold using test-period spike rates, curve statistics or PH distributions.

## Rolling evaluation of probabilistic price curves

### Question and loss

Do tail losses, pointwise price intervals and distribution scores agree with observations for the joint next-day distributions from multiplicative, additive and EWMA-filtered resampling of daily change vectors, Gaussian factors and daily OU by interval? All methods generate 48 prices jointly as a daily state. These are neither multi-day paths nor sequential intraday processes. The smallest VaR or best average score alone cannot decide the comparison.

Calibration for evaluation day $d$ uses only the preceding $W=365$ days, with yesterday’s prices as the reference curve. For quantity $q=1\ \text{MWh}$ per interval, define the realized change in cumulative next-day purchase cost as

```math
L_d
=
1{,}000q
\sum_{h\in\mathcal H}
\left(P_{d,h}-P_{d-1,h}\right)
\in\mathbb R.
```

For each model $m$ and level $\alpha\in\{0.95,0.99\}$ let $V_{m,\alpha,d}$ denote VaR and $E_{m,\alpha,d}$ expected shortfall. Use $I_{m,\alpha,d}=\mathbf 1(L_d>V_{m,\alpha,d})$ as the exceedance indicator.

### Hypotheses and metrics

The null hypothesis for unconditional VaR coverage is

```math
H_0^{\text{uc}}:
\mathbb P(I_{m,\alpha,d}=1)=1-\alpha.
```

The null hypothesis for independent exceedances is

```math
H_0^{\text{ind}}:
\mathbb P(I_{m,\alpha,d}=1\mid I_{m,\alpha,d-1})
=
\mathbb P(I_{m,\alpha,d}=1).
```

Use the VaR exceedance rate, Kupiec unconditional coverage test, Christoffersen independence test and conditional coverage test as primary measures. Rejection of any null at 5% indicates miscalibration at that confidence level. At 99%, few tail observations limit power. Report a failure to reject as such without certifying the model.

Expected shortfall has no fixed exceedance probability analogous to VaR. There is no reason to expect $1-\alpha$ of realized losses to exceed ES. Report the residual between realized loss and $E_{m,\alpha,d}$ on VaR exceedance days as a diagnostic. Until a formal ES regression backtest is added, this residual alone cannot establish adequacy.

For each interval form a central $\alpha$ prediction interval and report the fraction of actual prices it covers. Dependence among 48 intervals and adjacent days precludes a simple binomial test. Diagnose deviations from nominal coverage and variation over time. Assess coverage separately from VaR and ES because pointwise coverage does not guarantee a correct cumulative-loss tail.

For the full distribution, average the continuous ranked probability score (CRPS) over 48 marginals and use the energy score for the joint distribution. Lower scores reward closeness to outcomes while penalizing excessive spread. These relative comparisons cannot override poor VaR coverage solely because a model has the lowest score.

### Supplementary v3 diagnostics

Use the same 368 Tokyo days as v2, 2025-10-01 through 2026-10-03, retaining the preceding 365 days, 2,000 curves per method, quantities, price bounds and seeding rule. This reanalysis corrects OU innovation covariance and cannot confirm performance on unseen data. The primary adoption rules remain the VaR coverage tests above.

Follow the [definitions of dependence and high-price days](risk-methodology.md#diagnostics-for-dependence-and-high-price-days) to record the order-0.5 variogram score, mean correlation between simulated intervals and count of valid pairs, and predicted and realized high-price frequencies. Aggregate these with day counts, VaR exceedance counts and rates, pointwise coverage, CRPS and energy score for the full period, calendar quarters and seasons. Use December–February for winter, March–May for spring, June–August for summer and September–November for autumn.

Fix periods before recalculation and keep the short final quarter of 2026. Seasonal subsets can contain nonconsecutive dates. Avoid testing them as continuous sequences and show only descriptive statistics by period. Report how many origins have defined average correlations and preserve missing values. These diagnostics cannot justify reselecting periods or methods, significant differences in mean-score rankings or ES adequacy.

### Leakage prevention and interpretation

Use calibration interval $[d-W,d)$ for each test day, excluding that day’s prices. Derive the seed from each day–model pair so the same day is reproducible under different evaluation ranges. Apply common quantities, floor and ceiling, scenario counts and confidence levels. The evaluation concerns the statistical measure $\mathbb P$ of observed prices. It does not test the risk-neutral measure $\mathbb Q$ used in derivative pricing.

Ceiling truncation, a finite Monte Carlo sample, EWMA half-life and factor count affect outcomes. Good coverage only measures agreement of the next-day distribution under these fixed assumptions. It cannot identify the true price process.

## When to revise a conclusion

Record a new experiment whenever the input snapshot, test period, features, model settings, bootstrap conditions or decision rules change. Preserve previous results and link settings to outcomes through run manifests and artifact hashes. Label any comparison based on hypotheses or primary measures revised after inspecting results as exploratory.

## Tokyo forecasts and purchase costs

Test whether Ridge improves both price predictions and the 95% purchase cost threshold in Tokyo. The exploratory test reuses 1 October 2025 to 3 October 2026. Reserve 1 January to 31 March 2027 for a separate 90-day evaluation. Freeze the code commit, configuration, dependency lock and historical database before 10:00 JST on 31 December 2026. A missing forecast, incomplete day, changed input or late record invalidates a complete prospective comparison. Never fill a missed day after the deadline.

The primary contrast is Ridge with its own errors minus previous-day carry with its own errors. Use the 95% quantile loss on daily cost increases. Compare MAE, CRPS and energy score separately. Use paired 7-day moving blocks, 2,000 draws and seed 577. A 95% interval below zero supports lower loss, one above zero higher loss, and overlap with zero is inconclusive. Intervals are marginal. Report coverage, widths, variograms, exceedance counts, 99% tails and calendar-quarter variation descriptively. These checks cannot establish calibration or causality.
