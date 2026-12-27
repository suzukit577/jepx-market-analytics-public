# Project scope and assumptions

[日本語](../ja/overview/project.md) · [Documentation](../README.md)

Updated 2026-12-17

## Perspective

This independent study analyzes JEPX prices and trading volumes alongside public data on demand, generation, grids, weather and fuel imports.

It makes no estimates of a particular firm’s demand, generation, costs, contracts, hedges or operating constraints. Without those inputs, the estimates cannot describe actual profits, losses or risks for retailers, generators or aggregators.

## Research questions

How accurately can public information available at forecast time predict tomorrow’s electricity prices? How well can the same information estimate the risk of a large increase in purchase costs over yesterday? [ADR 0005](../adr/0005-analysis-story-and-prospective-validation.md) explains the choice and order of studies addressing these questions.

The analysis tests which additional inputs reduce forecast error. The data workflow asks whether it can consistently archive the versions available at each origin and reproduce those inputs later. Point forecasts based on market history and price curve scenarios have been evaluated separately. The effect of combining them remains untested.

### Main study

| Chapter | Main question | Evidence and limits | Next question |
| --- | --- | --- | --- |
| 1. Price patterns and variability | Which features must forecasts and risk models capture? | [Market EDA](../results/market-eda-v1.md), [area differences](../results/area-comparison-v1.md) and [interconnector states](../results/interconnector-market-state-v1.md) describe periodicity, persistence of high prices and regional differences. Contemporaneous associations establish neither causality nor pre-delivery predictive value. | How far can market history alone predict tomorrow’s prices? |
| 2. Day-ahead forecasts from market history | Does fitting a model improve on simple baselines across periods and areas? | The [multiple-origin study](../results/price-forecast-rolling-v1.md) measures baseline differences and period dependence. Different objectives in published v1 and the exploratory reanalysis limit generalization of rankings. | Are external information or alternative features worth adding? |
| 3. Incremental information and representations | Which additions to market history improve forecasts? | Compare [demand, weather and generation](../results/fundamental-predictive-value-v1.md) as external information and [persistent homology (PH)](../results/market-topology-v1.md) as a different representation of market history. Distinguish deterioration from inconclusive evidence. Results for lagged observations cannot establish performance with forecasts. | How should sharp increases in purchase costs be assessed alongside average error? |
| 4. Probabilities of higher purchase costs | Do price distributions and cumulative cost tails agree with observations? | [Price curve scenarios v3](../results/path-risk-v3.md) separately assesses marginals, dependence across intervals and daily losses. Miscalibration persists after correcting OU dynamics and varies by period. Mean scores alone cannot justify adoption. | What changes when scenarios incorporate the information used for price forecasts? |
| 5. Linking forecasts and cost risk | Does using forecast information to generate scenarios also improve estimates of distributions and cost increases? | Untested. Compare point forecasts, price distributions and purchase cost increases with identical information cutoffs and dates. Report gains, deterioration, inconclusive differences and period dependence separately. | Test the fixed method on unseen dates, then examine transfer across areas. |

Chapters 1–4 describe what the existing evidence can support. An integrated report and a fresh evaluation are still separate tasks. The method for chapter 5 remains a proposal. Consult individual reports for results and methodology documents for protocols. The [evaluation roadmap](../reference/roadmap.md#next-evaluations) tracks status and completion criteria.

### Three meanings of an increase

A high price concerns the price level. An upward forecast error measures how far an observed price exceeds its forecast. An increase in purchase cost measures the cost difference from a fixed reference price. The main study keeps these outcomes separate.

In chapters 4 and 5, daily loss is the total change in the cost of buying 1 MWh in each next-day interval relative to the same intervals yesterday. Keep quantities and reference prices fixed when changing forecast models. A trained model’s forecast error cannot replace that benchmark. See [Evaluation design](../design/evaluation-design.md#question-and-loss) for formulas, units and confidence levels.

The combined experiment starts with Tokyo’s 48 next-day intervals. Existing results across 9 areas document regional variation. Testing the combined method across regions comes later. [Extensions](../reference/roadmap.md#extensions) cover the market value of public generation profiles, multi-day price surfaces, synthetic portfolios, forwards and derivatives.

### Ongoing data collection

Historical tests using demand or weather forecasts require separate records of publication time, retrieval time and revisions. Later observations and revised values cannot serve as inputs available at the original origin. A version that was never stored and cannot be retrieved again cannot be reconstructed.

All published analyses ran locally. They used no automated collection, and continuous acquisition remains untested.

## Project structure

The 5 categories describe the roles of the studies. Their order carries no implication about confidence in the conclusions.

| Category | Question | Coverage |
| --- | --- | --- |
| Data infrastructure | Can each run be traced to its input versions and settings and repeated? | Official downloads, medallion layers, quality checks, atomic replacement and experiment registry |
| Market analysis | When and how do price patterns and regional differences arise? | Distributions, seasonality, price sensitivity, 9-area spreads and interconnector congestion |
| Forecast evaluation | Can a model reduce out-of-sample error relative to simple baselines? | Fixed 9-area split, 4 Tokyo tests of 90 days each and feature comparisons |
| Risk evaluation | Do loss and price scenario probabilities match observations? | VaR, expected shortfall, exceedance tests and next-day curves |
| Additional analyses | Do additional data or representations contribute new information? | Public fundamentals and topological features from persistent homology |

### Data infrastructure

Track retrieved versions, times, units, missing data and SHA-256 hashes. Build validated DuckDB databases and immutable run artifacts. The infrastructure establishes provenance from inputs to outputs. It provides no evidence of forecast accuracy by itself.

### Market analysis

Describe price distributions, intraday and seasonal variation, differences among 9 areas, price sensitivity and price separation during interconnector congestion. The interconnector comparison describes contemporaneous relationships without identifying causal effects.

### Forecast evaluation

Compare 3 simple baselines, Ridge, LightGBM and MLP on the same chronological splits. The 9-area comparison uses 1 fixed period. Only Tokyo has 4 tests at different origins. Those periods were revisited after changing candidates and are therefore exploratory. In prospective evaluation, any change to candidates after inspecting results requires another unseen period for confirmation.

### Risk evaluation

Use a Tokyo purchase of 1 MWh as a common unit for comparing VaR, expected shortfall and 5 next-day curve generators. Look beyond estimate size to out-of-sample exceedance frequency, clustering and prediction interval coverage. Version 3 corrected the cross-interval innovation covariance of daily Ornstein–Uhlenbeck (OU) dynamics and reevaluated the same 368 days. Mean distribution scores and tail calibration lead to different conclusions. OU remains miscalibrated after the correction.

### Additional analyses

Test whether demand, generation, weather, fuel imports and PH features add information to market history or standard curve statistics. Single splits, limited regional coverage and unavailable publication histories restrict conclusions to the given input conditions.

See [Analysis design](../design/analysis-design.md) for questions and comparisons and [Evaluation design and decision rules](../design/evaluation-design.md) for hypotheses, information boundaries and decisions.

## Terminology and unit exposure

A Tokyo purchase of 1 MWh provides a unit exposure for converting price changes into yen and comparing methods under identical conditions. Assign MWh quantities to market factors as linear exposure coefficients. This represents no actual trade, demand or generation schedule.

The study distinguishes 4 concepts.

- **JEPX price sensitivity** is the hypothetical system price response to changing sell or buy volume by 500, 1,000 or 5,000 MW.
- **Linear exposure coefficients** are MWh quantities that convert changes in market factor prices into loss. The vector $\mathbf w$ collects these coefficients.
- **Greeks** are partial derivatives of a valuation function, such as an option value, with respect to underlying price, volatility, time, interest rates or other variables. The current implementation does not calculate them.
- **Parameter sensitivity analysis** tests robustness by varying settings such as EWMA half-life or factor count. This differs from calculating Greeks.

The benchmark describes changes in market price factors and the loss distribution under an assumed unit exposure. Firm-specific risk would require that firm’s volumes, contract prices, fuel costs, operating constraints and hedges.

## Time horizons and probability measures

Current results are retrospective analyses of observed spot market outcomes. Independence from a specific position alone does not turn them into forward market studies or forecasts of future performance.

A probabilistic scenario represents a joint curve for the 48 next-day delivery intervals as viewed from a single origin. Interval order is delivery order. No new market information arrives sequentially during simulation. This distinguishes the curve from multi-day paths and forward curves.

Forward analysis requires both the observation time $t$ and the delivery time $T$ for each price $F(t,T)$ along with histories of contracts, delivery periods, quotes or trades, volume, liquidity and publication times. To estimate future price distributions, use only information published by each evaluation time.

Evaluate forecasts and risk scenarios under the statistical measure $\mathbb P$ for observed prices. The implementation has no risk-neutral measure $\mathbb Q$ for arbitrage-free derivative valuation. The measures are distinct.

Future extensions retain 3 separate layers.

1. **Market.** Describe and forecast prices, volumes, area differences and generation profiles using public observations.
2. **Scenarios.** Generate next-day curves and eventually multi-day price surfaces. Test probabilities against outcomes chronologically.
3. **Portfolios.** Map market scenarios to explicitly synthetic demand or generating assets. Evaluate profit and loss under separate assumptions about volume, shape, location, fuel and hedging.

Public data alone cannot reproduce the portfolio layer of an actual firm. Any future portfolio study must distinguish synthetic conditions from observed market data.

## Intended audience

Readers interested in electricity price structure, the terms governing public data or risk measurement can trace a study across its inputs, equations, implementation and validation. The analysis assumes no particular type of market participant.

This independent personal project does not represent JEPX, utilities, OCCTO or any other provider. Results offer no guarantee for trading, investment, hedging or plant operation decisions.

## Interpretation limits

Public data support descriptions of market price distributions and differences between areas, as well as loss calculations for specified unit exposures. Correlations and before-and-after differences alone cannot establish causality.

VaR and expected shortfall summarize loss distributions. The method used to construct the distribution, whether historical simulation, a Gaussian model or a time-series process, determines how it can represent spikes and mean reversion.

Restrict observations with unrecoverable publication histories to retrospective analysis. Automated bidding, order submission and investment advice are outside scope.

## Implementation and results

| Category | Implementation and design | Recorded results |
| --- | --- | --- |
| Data infrastructure | [Data flow](data-flow.md), [medallion architecture](../design/medallion-architecture.md), [Gold data model](../design/gold-data-model.md), [experiment registry](../design/experiment-management.md) | [Core catalog](../results/data-catalog-v1.en.md), [fundamentals catalog](../results/fundamentals-data-catalog-v1.en.md) |
| Market analysis | [Analysis design](../design/analysis-design.md) | [Market EDA](../results/market-eda-v1.md), [price sensitivity](../results/price-sensitivity-v1.md), [interconnectors and market state](../results/interconnector-market-state-v1.md) |
| Forecast evaluation | [Forecast methodology](../design/forecast-methodology.md), [evaluation design](../design/evaluation-design.md) | [9-area comparison](../results/area-comparison-v1.md), [Tokyo rolling forecasts](../results/price-forecast-rolling-v1.md), [feature comparison](../results/price-forecast-fundamentals-v1.md) |
| Risk evaluation | [Risk methodology](../design/risk-methodology.md), [evaluation design](../design/evaluation-design.md) | [VaR backtest](../results/risk-backtest-v1.md), [price curve scenarios](../results/path-risk-v3.md) |
| Additional analyses | [PH methodology](../design/topology-methodology.md), [public data survey](../sources/data-landscape.md) | [TDA study](../results/market-topology-v1.md), [fundamentals EDA](../results/fundamentals-eda-v1.md) |

The same historical HJKS outage files cannot be retrieved again. Restrict them to local retrospective studies using archived snapshots. Operator-specific terms also preclude using individual transmission and distribution operators’ supply and demand data in published results. Public fundamentals come from official OCCTO, Japan Meteorological Agency and Ministry of Finance channels.
