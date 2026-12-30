# Evaluation roadmap

[日本語](../ja/reference/roadmap.md) · [Documentation](../README.md)

Updated 2026-12-27

[Project scope and assumptions](../overview/project.md#research-questions) describes the questions and chapters. [ADR 0005](../adr/0005-analysis-story-and-prospective-validation.md) explains their selection. This roadmap distinguishes implementation from validation as of the update date and records prerequisites for the next steps.

## Current status

The [Python instructions](../../AGENTS.md#python) and their Japanese edition describe the same checks. Run `make validate-code-language` for docstrings and comments. The CLI integration tests cover English help and status messages.

The code can retrieve all JEPX market series and bid curves cleared for public analysis, OCCTO supply and demand, generation, reserve margins and grid constraints across 10 areas, observations at 10 representative weather stations and forecasts with issue times, and Ministry of Finance fuel imports. The core and extended warehouses are separate. Contracts cover Raw, Bronze, Silver, Reference, Gold and analysis artifacts. Additional Raw files do not enter existing results implicitly. Only studies with a defined Silver contract for information timing can use them.

The following capabilities are implemented.

- Price distributions, seasonality, autocorrelation and correlations among 9 areas
- Interconnector congestion, directional spreads and JEPX price sensitivity
- Rolling VaR with 5 methods and Kupiec and Christoffersen tests
- Day-ahead forecasts across 9 areas with 3 shared simple baselines, Ridge, LightGBM and a fully connected MLP
- The same 6 candidates at 4 Tokyo origins with non-overlapping test windows
- Persistent homology for daily curves, delay embeddings, predictive features and area correlations
- Exploratory analysis of demand, weather, public generation by fuel and import unit prices
- Incremental value of demand, weather and generation under 8 information sets, with 3 models, 4 outer origins and inner model selection
- Next-day curves using multiplicative, additive and EWMA daily vector resampling, Gaussian factors and interval-specific daily OU, including fixed sample curves and pointwise quantiles across 48 intervals
- Rolling calibration of 5 methods over 368 days and checks of cumulative purchase losses, coverage over 48 intervals, CRPS and energy score
- A local DuckDB registry indexing immutable run artifacts, parameters and metrics

## Findings to date

In the [rolling VaR backtest](../results/risk-backtest-v1.md), EWMA-filtered historical simulation brought unconditional exceedance frequency closer to its target, but exceedances still clustered. Time-varying variance alone did not adequately explain persistent high volatility.

In the [Tokyo multiple-origin study](../results/price-forecast-rolling-v1.md), Ridge, LightGBM and MLP achieved lower daily MAE than the previous-day baseline over 4 pooled origins. All paired intervals against that baseline ended below zero. MLP had the lowest MAE at 3 origins and LightGBM at 1. The revised candidate set and refitting procedure were applied to dates already examined. This exploratory reanalysis did not test differences among fitted models.

[Adding daily curve PH](../results/market-topology-v1.md) worsened regression and classification losses even after including conventional curve statistics. The current preprocessing and fixed Tokyo period provide no evidence of incremental value.

The [fundamentals EDA](../results/fundamentals-eda-v1.md) found that the short monthly fuel series proxies national CIF import unit prices. Same-month correlations cannot establish causal fuel-cost effects or day-ahead predictive power. Missing public wind and solar unit observations for Tokyo remain missing.

The [incremental fundamentals study](../results/fundamental-predictive-value-v1.md) used feature groups and model settings selected within outer training and evaluated 4 disjoint 90-day periods. All lagged observations together and derived features each supported deterioration for Ridge, LightGBM and the fully connected network. For LightGBM, some demand, weather and previous-week proxies were indistinguishable from market history. They remain candidates for future studies with next-day forecasts or schedules.

The [next-day curve reanalysis](../results/path-risk-v3.md) tested the OU correction to the 48-interval innovation covariance on the same 368 days. OU exceedances fell, but coverage and independence were rejected at 95% and 99%. Additive and EWMA resampling survived the full-period tests, though seasonal exceedance rates and pointwise coverage still raise concerns. Retain dependence diagnostics and period results. The lowest mean score cannot justify adoption by itself.

## Data infrastructure exercise

On 2026-11-22 a [practical guide](../guides/data-engineering-practice.md) was added for input versions, quality checks and publication of validated data. Changes covered publisher unit tests, the guide and links from development and review procedures and the documentation index. Acquisition, transformation and storage specifications and analytical results were unchanged.

Use synthetic inputs to verify repeat publication of a run and protection of the prior version after quality failure. Inject exceptions during database and catalog replacement to test read stoppage and recovery by republication. Completion includes checking document links and existing tests. Existing integration tests cover acquisition through database construction. The user’s ability to explain inputs, failure states and recovery criteria remains unverified.

The guide and 4 cases for republication, prior-version protection and replacement failures were added. All 42 targeted tests, Ruff, mypy and the package build passed. Full rebuilding and publication remain separate operations. This exercise did not run the entire suite, retrieve real data or reproduce forced termination or power loss.

## Next evaluations

### Main study sequence and completion criteria

Proceed from A1 through A4. Published results were computed locally. Prioritize saving inputs at retrieval whenever the version available at the forecast origin cannot be recovered later.

Prospective evaluation must prevent candidate selection after learning the first day’s prices. Reject specifications frozen at or after 10:00 JST the day before first delivery, both on save and load. Score only when every date through the prespecified last day is available. Test just before, at and just after the normal deadline and test a period with at least 90 days but no final day. Preserve past windows and fixed results.

| Task | Objective and scope | Dependencies | Status | Completion criteria and evidence |
| --- | --- | --- | --- | --- |
| A1. Reconcile results and protocols | Explain v1 objective differences and exploratory evaluation, then reevaluate corrected daily OU in v3 | Existing methods, configurations and results | Complete. [Recorded v3 results, dependence diagnostics and period summaries](../results/path-risk-v3.md). Numerical artifact hashes matched across 2 runs. | Preserve earlier versions. Trace corrected results for the same 368 days, dependence, periods, seasons and settings. Keep retrospective reanalysis distinct from confirmation. |
| A2. Synthesize chapters 1–4 | Connect market structure, point forecasts, additional information and cost risk | A1 protocol review and completed reevaluation before using corrected conclusions | The [combined report](../results/forecast-risk-v1.md) connects the first four studies. | Link each chapter to evidence, conclusions, scope and open questions. Mark any unevaluated corrections as pending when closing out the existing studies. |
| A3. Combined experiment for chapter 5 | Link point forecasts to scenarios for Tokyo’s next 48 intervals | A1, A2, common information time, dates and loss definition, prespecified comparisons | [Five methods evaluated over 368 days in Tokyo](../results/forecast-risk-v1.md). | Separately report changes in point predictions, price distributions and higher purchase costs. Distinguish improvement, deterioration, inconclusive results and period dependence. Save candidates, all trials, input versions, settings and results. |
| A4. Prospective and regional evaluation | Test the fixed combined method on unseen dates, then extend to 9 areas | Method fixed in A3, archived inputs and outputs at forecast time, acquisition contracts and history for any added forecasts | [Daily recording for 2027 Q1](../guides/operations.md#recording-the-2027-tokyo-forecasts) implemented. Scoring and regional tests remain pending. | Freeze candidates under the [prospective procedure](../guides/operations.md#prospective-forecast-evaluation). Version any changes made after inspection separately. Compare all 9 areas under common conditions and distinguish Tokyo-only conclusions. |
| C1. Archive forecast-time inputs | Record available vintages and reproduce validated inputs | Check permission, retrieval frequency and publication times | Automated collection untested | Document missed or delayed retrievals, agreement across reruns, recovery steps and actual costs. |

Update status and links to results or checks as each task advances. Distinguish a finished implementation, an experiment yet to run and failed validation. The main study can close once it explains what public data can predict and what uncertainty remains. Completion requires neither an improvement from combining methods nor running every candidate.

### Comparing forecast-based scenarios

The following proposals informed the study. The [protocol](../design/evaluation-design.md#tokyo-forecasts-and-purchase-costs) and [results](../results/forecast-risk-v1.md) specify which comparisons were run.

1. For Tokyo’s 48 next-day intervals, fix the forecast deadline, available inputs, missing-data exclusions, common dates and training, calibration and test periods. Define normal and high-price conditions from training history alone. Label stratification by observed test outcomes as retrospective.
2. Keep daily loss as the [cumulative change in purchase costs from the same intervals yesterday](../design/evaluation-design.md#question-and-loss). Hold each interval’s quantity at 1 MWh. Distinguish high prices, upward forecast errors and higher purchase costs.
3. First try combining point forecasts with 48-interval forecast error vectors from historical chronological tests. Derive residuals from forecasts trained without the corresponding target day. Exclude final test dates from calibration. Specify how to preserve interval dependence and handle price ranges and residual bias in advance.
4. Match residual construction and calibration for simple point baselines and point forecasts learned from market history. Retain additive and EWMA resampling as references under common information limits and dates. Separate changes in point forecasts from changes in error distributions. Differences between combined methods cannot establish the causal effect of MAE improvements.
5. Evaluate price levels with MAE, marginals with CRPS and interval coverage and width, joint distributions with energy score and dependence diagnostics, and higher costs with daily VaR exceedances and tail diagnostics. Prespecify primary comparisons, supplementary checks, sample requirements and inconclusive conditions. Do not certify expected shortfall from diagnostics alone before formal validation is available.
6. Report separately gains in point accuracy only, gains extending to distributions and cost risk, deterioration, indistinguishable results and gains confined to particular periods. Treat selection on existing dates as exploratory and reserve confirmation for A4.
7. Add demand forecasts, weather forecasts and generation schedules only where the original vintage and publication and retrieval times can be verified. Measure the effect of extra information separately against the combined market-history baseline. Do not substitute later observations or unarchived historical versions.

### Additional candidates

Choose the next experiment in light of each stage’s evidence. The list is not a mandatory sequence. A1, A3 and A4 cover forecast comparisons, A1 and A3 probability calibration, and C1 continuous input archiving.

The fundamentals robustness configuration implements 20 Optuna trials each for LightGBM and MLP, including the manual candidates. To test sensitivity to search space, use the same 4 outer periods and record the best inner value, outer loss, differences from manual search, stability of settings across origins and computation time. This remains exploratory. Do not widen the search after seeing results and report only a revised optimum on those dates.

1. Divide the observed 1- and 7-day scales and hypothetical 2-, 14- and 28-day scales among 3 feature recipes. Select using only chronological splits within each outer training period. Label reuse of existing dates as exploratory reanalysis.
2. Extend the fixed Tokyo multi-period design to 9 areas. Save interval forecasts and daily errors. Make the national aggregate primary and area-by-model comparisons supplementary. Avoid switching models by area after seeing scores.
3. Keep sequence networks out of v1. LEAR, Lasso variants and simple fully connected networks can be strong electricity-price baselines. About 3.5 years provide only about 1,280 daily observations, so consistent gains from sequence models cannot be assumed. As a separate hypothesis in a later version, first compare standard LEAR or ElasticNet against Ridge. Then use an MLP predicting all 48 prices jointly from the same history as a baseline. Compare just 1 small LSTM or GRU reading the preceding 14–28 days of 48 intervals directly. Share it across 9 areas, use multiple seeds and retain the current rolling design. Do not add several sequence architectures at once.
4. Use the group comparisons, derived representations, same-day oracle and shift diagnostics to assess demand forecasts, weather forecasts and generation schedules with recoverable issue times. Gains or failures with lagged observations do not establish performance with forecasts.
5. Calibrate quantiles only on validation data. Compare coverage, width and quantile crossing on the test set.
6. For next-day curves, jointly calibrate residuals after removing seasonal and intraday patterns, conditional variance, cumulative loss and intervals for all 48 prices. Add formal tests for expected shortfall.
7. If extending regimes to latent state models, require identifiable states, stable transitions and improvements in coverage and VaR exceedance rates.
8. Prespecify a grid of EWMA half-lives, initialization lengths, factor counts and price ceilings. Keep results for every combination.
9. Specify daily curve PH preprocessing, rolling origins and areas in the evaluation configuration. Recheck incremental value over standard curve statistics and stability.

## Extensions

The first stage details A1 and A3. Stages 2 onward extend the main Tokyo study beyond the next 48 intervals and are outside its completion criteria. Expand the research scope in the order below before adding libraries or increasing model counts.

### 1. Recalibrate next-day price curves

The 48 output prices form a joint next-day curve viewed from one origin. The 5 implemented methods are multiplicative, additive and EWMA resampling, a Gaussian factor model and daily OU. A1 completed the 368-day v3 recalculation with a 48-dimensional innovation covariance and diagnostics for cumulative purchase losses, interval marginals, correlations, variogram score and high-price days. Next consider residuals stripped of intraday seasonality or resampling conditional on market state.

### 2. Market value of public generation profiles

Estimate capture price, the generation-weighted mean price, from half-hourly prices and output. Limit the calculation to fuels with known reporting scope and missingness. Let $\mathcal D$ index delivery days and $G_{d,h}\in\mathbb R_{\ge0}$ denote generation. Include a day only if $\sum_{h\in\mathcal H}G_{d,h}>0$ holds.

```math
\text{CapturePrice}_d
=
\frac{\sum_{h\in\mathcal H}P_{d,h}G_{d,h}}
{\sum_{h\in\mathcal H}G_{d,h}},
\qquad
d\in\mathcal D.
```

Use the daily mean price $\overline P_d=48^{-1}\sum_{h\in\mathcal H}P_{d,h}$ to compute the capture rate. Whenever $\overline P_d\ne0$ holds, report $\text{CaptureRate}_d=\text{CapturePrice}_d/\overline P_d$ alongside the capture price. These measures describe the market value of a published aggregate generation profile. They do not identify plant earnings, fuel costs, outage constraints or hedged profit and loss. Leave missing units or fuels distinct from zero and restrict comparisons to comparable regions and periods.

### 3. Multi-day price surfaces

For $D\in\mathbb N$ delivery days use the matrix $\left(P_{d+k,h}\right)_{k\in\{0,\ldots,D-1\},h\in\mathcal H}\in\mathbb R^{D\times48}$ to represent future prices. Begin with a moving-block bootstrap of daily curves preserving adjacent days and weekly cycles. Then compare models separating a few intraday factors, calendar effects, conditional variance and spike states. Start with $D=7$ and test interval distributions, cross-day autocorrelation, spike persistence and coverage of cumulative multi-day costs before extending to $D=30$ or more.

### 4. Synthetic portfolios

Keep quantities and contracts unavailable in public data out of implicit market assumptions. Configure synthetic demand or generation portfolios separately, distinguishing physical and contractual constraints, probabilistic price and volume assumptions and decision rules. Add volume risk, intraday shape risk, area basis, fuel, outages and hedges to the profit-and-loss mapping in stages. Compare unhedged, simply hedged and constrained policies on common scenarios. Current Tokyo 1 MWh estimates provide a unit benchmark only. They cannot represent portfolio VaR for this stage.

### 5. Forwards and derivatives

For each combination of observation time $t$ and delivery time $T$ record the forward price $F(t,T)$ alongside contract, delivery period, load profile, cleared price, volume and availability. For the retrieved full JEPX forward history, specify treatment of no-trade observations, contract continuity and time to maturity in Silver. Describe spot convergence and liquidity within the observable range. Separate $\mathbb P$ for forecasting and risk from $\mathbb Q$ for pricing derivatives. If free historical data or permission is missing, leave financial futures bids, asks, settlement prices and open interest unavailable. Do not substitute JEPX trades or proxies.

## Candidate models and adoption criteria

For a candidate decomposition into seasonal, mean-reverting residual and spike components, let $\mathcal T$ index the times of the future model. Write the components as

```math
P_t,S_t,X_t,J_t\in\mathbb R,
\qquad
P_t=S_t+X_t+J_t,
\qquad
t\in\mathcal T.
```

| Diagnostic finding | Candidate | Check before adoption |
| --- | --- | --- |
| Intraday, weekly and seasonal patterns | Deterministic seasonal terms, conditional mean | More stable chronological coverage than stratification |
| Changes in conditional variance | Variance model or volatility regimes | Separation from seasonality and improvement in tail risk |
| Heavy tails and isolated spikes | Jump process or extreme value theory | Threshold stability and effective sample size |
| Half-hour dependence | Block bootstrap of daily curves | Forecast horizon and cumulative loss definition |
| Mean reversion after seasonal adjustment | Ornstein–Uhlenbeck process | Stationarity, reversion speed and residual structure |
| Persistent state changes | Regime switching | State identification and transition stability |

Gaussian Monte Carlo supplies a single-period Gaussian loss benchmark and generates no price curves. Rolling tests are implemented for multiplicative, additive and EWMA daily vector resampling, Gaussian factors and daily OU by interval. Because mean distribution scores and tail calibration yield different conclusions, treat these 5 methods as a scenario comparison until the adoption criteria above are met.

## Data requirements for the Samuelson effect

For a forward with delivery time $T$ and observation time $t$ the difference $\tau=T-t\in\mathbb R_{\ge0}$ measures time to delivery. A candidate exponential decay for volatility by maturity is

```math
\sigma(\tau)
=
\sigma_{\text{long}}
+
\sigma_{\text{near}}e^{-\kappa\tau},
\qquad
\sigma_{\text{long}},\sigma_{\text{near}}\in\mathbb R_{\ge0},
\quad
\kappa\in\mathbb R_{>0}.
```

$\sigma_{\text{long}}$ is the long-maturity volatility, $\sigma_{\text{near}}$ the additional volatility near delivery and $\kappa$ the decay rate. Report $h=\log 2/\kappa$ as the half-life. This is the initial candidate in preference to pure $\sigma_0e^{-\kappa\tau}$ because it allows nonzero volatility at long maturities.

The current daily state model applies no Samuelson multiplier by interval order because interval order does not measure how much time $T-t$ remains until delivery. Calibration requires price histories for the same contract at different maturities, delivery categories and liquidity data. Day-ahead data do not repeatedly observe a single contract as maturity declines, so do not estimate $\kappa$ from current spot prices.
