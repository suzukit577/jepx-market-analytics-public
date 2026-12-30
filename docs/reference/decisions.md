# Decision log

[日本語](../ja/reference/decisions.md) · [Documentation](../README.md)

Updated 2026-12-17

The table records adopted analysis policies and decisions needed to understand the implementation. See the [roadmap](roadmap.md) for future candidates.

| Decision | Rationale |
| --- | --- |
| Study how well tomorrow’s prices and the risk of higher purchase costs can be estimated | Evaluate additional information separately through point errors, distribution forecasts and the frequency of large losses. See [ADR 0005](../adr/0005-analysis-story-and-prospective-validation.md). |
| [Compare Tokyo point forecasts with daily cost thresholds](../results/forecast-risk-v1.md) and reserve 2027 Q1 | Average price errors on previously examined dates cannot establish prospective tail performance. |
| Archive each input vintage available at the forecast origin | Prevent later revisions from leaking into forecasts. |
| Freeze prospective specifications before 10:00 JST on the day before first delivery | Candidates adjusted with information available at or after the [standard bidding deadline](../design/evaluation-design.md#rolling-origin-price-forecast-comparison) cannot count as tested on unseen data. |
| Use the name JEPX Market Analytics | Keep the scope open to studies beyond a single method such as price forecasting. |
| Focus on public market data | An individual can retrieve them repeatedly and others can check inputs and results. |
| Analyze as an outside observer | Avoid inferring participant-specific volumes, costs, contracts or hedges from public information. |
| Use only eligible data in published results | Free access can still require permission to publish processed results. |
| Benchmark unit exposure with a 1 MWh Tokyo purchase | Compare methods in yen while distinguishing the benchmark from an actual firm’s VaR or earnings. |
| Distinguish JEPX price sensitivity, linear exposure coefficients, Greeks and parameter sensitivity analysis | Hypothetical price responses, held quantities, partial derivatives of valuations and robustness to settings play different mathematical roles. |
| Use system price and 9 area spreads as market factors | Separate nationwide variation from area-specific changes. |
| Calculate sensitivity relative to the reference price in the same CSV | Prevent differences in release vintage from affecting hypothetical changes and retain the gap to the current market CSV as a quality measure. |
| Pin OCCTO interconnector flows by month and aggregate 5-minute data to half-hours | Control retrieval load within the 150,000-row limit and align with JEPX prices. |
| Leave blank and missing 5-minute flow records uninterpolated | Record changes in reporting arrangements and provider gaps as quality information without inventing observations. |
| Derive congestion from scheduled flows and available headroom in the same direction | Exclude the margin reflected in headroom from market-available capacity. |
| Leave a fence price undefined when areas on the same side disagree | Averaging would create a fictitious boundary price. |
| Begin with historical simulation, variance–covariance and Gaussian Monte Carlo | Compare standard assumptions on a common loss series. |
| Use the preceding 365 days for backtests and one daily VaR across 48 intervals for each of 3 unconditional methods | Exclude future data and test whether unconditional distributions can capture intraday differences. |
| Use only historical data from the same season and 6-hour band in the stratified method | Test whether conditions known before delivery change the concentration of exceedances in spring and daytime. |
| Fix a 30-day half-life and 30-day initialization for EWMA-filtered historical simulation | Preserve empirical tails and allow monthly variance changes without optimizing on the evaluation period. |
| Store runs of consecutive half-hour VaR exceedances and their magnitudes | Distinguish isolated jumps from persistent volatility before adding models. |
| After time-varying variance, investigate persistent regimes before isolated jumps | EWMA improved frequency but repeat exceedances immediately after a breach remained frequent at both 95% and 99%. |
| Diagnose Tokyo congestion at boundary codes 02 and 03 | Persistent congestion unrelated to the exposure could skew the classification. |
| Keep Raw outside DuckDB and separate Bronze, Silver, Reference and Gold | Distinguish original bytes, input register, validated atomic data, human-defined mappings and reusable aggregates. |
| Publish only completed builds passing the warehouse contract, using atomic file replacement | Keep broken lineage, inconsistent grain, invalid reference data and partial builds out of the routine database. |
| Review directory and module boundaries with each implementation and split by distinct responsibilities | Keep equations, times, units and data contracts together. Separate code only for different reasons for change, dependencies, life cycles or tests. |
| Migrate docstrings and explanatory comments to English | The previous Japanese convention helped readers check formulas and timestamps in the code. English aligns these explanations with the default documentation. Retain the Japanese guides. |
| Split training, validation and testing chronologically and use public market information only through the preceding day | Prevent leakage from randomized splits and observed congestion. |
| Keep Cabinet Office holidays and JEPX daytime forward exclusions in separate calendar columns | Preserve JEPX-specific other exclusions without implying a spot market closure. |
| Use 4 non-overlapping Tokyo tests and a paired moving-block bootstrap | Distinguish ranking in one fixed split from gains across periods. |
| Add demand, weather and generation to a separate fundamentals warehouse | Keep large unit-level inputs outside core reproduction while reusing the market database contract. |
| Test fundamentals by group, derived representation and same-day oracle | Adding all columns together cannot distinguish information, representation, tuning and publication-time effects. |
| Choose fundamentals model settings using only 3 chronological origins inside each outer training period | Avoid overstating incremental value by tuning to the same evaluation dates. |
| Label the same-day oracle an infeasible finite-sample diagnostic | Actual observations are neither day-ahead inputs nor a theoretical information bound in the absence of demand and weather forecasts. |
| Pin public JEPX, OCCTO and weather agency data for 4 research objectives in an immutable Raw archive | Obtain actual prices, quantities, curves, supply and demand, grid and weather data through official channels for price formation, day-ahead forecasts, market risk and forward structure. |
| Classify historical search results separately from retrieval-time snapshots | Pages that ignore past dates or return only final versions cannot establish which vintage was available at a past origin. |
| Use national CIF import unit price proxies for monthly fuel EDA and exclude them from day-ahead forecasts | Frequency, vintage availability and units are unsuitable for both next-day prediction and plant marginal costs. |
| Generate a next-day curve as a 48-dimensional daily state | Accumulating variance over 48 sequential steps would mismatch the target and state definition and distort comparisons. |
| Evaluate curves with CRPS and energy score, retaining dependence, high-price and period diagnostics in v3 | Averages can conceal poor tail coverage or period-specific failures. See [Risk methodology](../design/risk-methodology.md#diagnostics-for-dependence-and-high-price-days) for fixed conditions. |
| Fit daily OU autoregressive coefficients by interval and draw joint innovations from a 48-dimensional covariance | Independent interval shocks systematically understate the variance and tails of cumulative loss. |
| Do not select a joint distribution on minimum energy score alone | The score can miss high-dimensional dependence errors. Also report cumulative loss coverage and cross-interval dependence. |
| Describe next-day intervals separately from multi-day price paths | These are jointly evaluated delivery contracts. No new market information arrives at each simulation step. |
| Treat a Samuelson shape as an assumed parameterization | Day-ahead observations lack histories of the same contract at different maturities and cannot empirically calibrate the effect. |
| Assess forecasts and risk scenarios under the statistical measure $\mathbb P$ and separate them from derivative valuation under the risk-neutral measure $\mathbb Q$ | Forecasting observed prices and calculating arbitrage-free values have different purposes and data needs. |
| Compare 3 simple baselines, Ridge, LightGBM and a fully connected MLP | Test whether learning helps and contrast additive linear effects, nonlinear tabular interactions and neural mappings with minimal duplication. |
| Use the 0.5 quantile for LightGBM and MLP point forecasts and evaluate daily MAE | Target the conditional median in both to separate architecture from objective. Annotate the different historical v1 objectives. |
| Select columns using training data at each origin and share them across models | Exclude test-period missingness and variance from feature decisions and prevent preprocessing from confounding comparisons. |
| Choose iterations on validation data for LightGBM and MLP, then refit on training plus validation | After selecting training length, use all observations available before testing in the final fit. |
| Limit Optuna to serial fundamentals robustness checks inside chronological outer training windows | Assess the narrow manual search without outer leakage, nondeterministic parallel proposals or post hoc search expansion. |
| Compare 6 market-history forecasts and unit-exposure VaR under common conditions across 9 areas | Examine regional differences in price structure and validation directly before generalizing Tokyo results. |
| Treat existing 1-, 2-, 7-, 14- and 28-day lags as a fixed multiscale setting without claiming optimality | EDA directly supported only 1 and 7 days. Chronological inner evaluation must isolate the other lags. |
| Derive initial forecast PH from daily market states over the prior 30 days and restrict inference to paired base-feature comparisons | Preserve historical results without declaring that those features identify market regimes. |
| Separate PH contracts for daily curves, delay embeddings, prediction features and area correlations | Inputs, filtrations, homology degrees and interpretations differ. |
| Test daily curve PH against a baseline that already includes conventional curve statistics | Avoid attributing shape information from ranges, ramps, autocorrelation and harmonics to PH alone. |
| Use GUDHI for 1-dimensional cubical PH and diagram distances and Ripser.py for Rips PH | MIT licensing and Python 3.13 support were checked. The project need not maintain its own PH algorithms. |
| Defer HomCloud until interpretation requires representative cycles | GUDHI and Ripser.py already reproduce current diagrams, distances and summaries. |
| Recalibrate next-day curves on 365 prior days and assess VaR exceedances and pointwise coverage | Full-sample scenario magnitudes alone cannot establish agreement with future loss distributions. |
| Preserve run artifacts unchanged and rebuild the experiment registry after hash checks | Keep inputs, settings and results linked and the cross-run search index separate from original outputs. |
| Connect the official UI to the public DuckDB read-only and publish generated catalogs on GitHub | Support local exploration and browser inspection of database structure without distributing the database. |
| Generate public results as a self-contained static site | Regenerate from the same snapshots without exposing original data or an always-on API. |
| Generate public data figures as Matplotlib SVGs and use bundled Plotly for major dashboard charts | Preserve reproducible figures and provide hover, zoom and series toggles without an external CDN. |
| Apply common technical report conventions to static and interactive charts | Make neutral titles, panel labels, units, references, estimation conditions and uncertainty visible without decorative UI elements. |
| Publish 48 JEPX prices from 1 day selected by a fixed rule | Monthly aggregates hide intraday movements and runs at the floor. Exclude raw files and the full half-hourly history. |
| Deploy the public dashboard to GitHub Pages | Track source, verification and publication URL on GitHub without a separate persistent service. |
| Omit a REST API for now | Personal use relies on recorded outputs, CLI and DuckDB without a service boundary for authentication, SLAs or online prediction. |
| Use Python, DuckDB and native library implementations | A personal CPU can build the roughly 710 MB extension and run forecasts. There is no current justification for custom C++. |
| Run analyses, training, Optuna searches, backtests and figure generation on a local PC | Current volumes fit on CPU. Changes in experiment counts can be accounted for separately from data update costs. |

Before publication the candidate list also included CatBoost, GRU, TCN and Transformer. CatBoost duplicated the gradient-boosted tree hypothesis for current numerical inputs. Its removal implies no unique superiority of LightGBM. MLP represents neural networks. Apply every candidate across 9 areas and 4 Tokyo origins. Reconsider sequence networks when order dependence or local time structure can be tested as a dedicated hypothesis under the same repeated evaluation. Their current exclusion does not reject sequence networks in general.

[ADR 0001](../adr/0001-analysis-scope-and-real-data-boundary.md) records the rationale and alternatives for focusing on public market factors. [ADR 0002](../adr/0002-observer-viewpoint-and-data-eligibility.md) covers the observer perspective, eligibility of public data and boundaries with forward analysis and firm-level earnings models.
