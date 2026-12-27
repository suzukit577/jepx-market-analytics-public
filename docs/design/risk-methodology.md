# Risk measurement

[日本語](../ja/design/risk-methodology.md) · [Documentation](../README.md)

Updated 2026-11-15

## Overview

### Objective

Assume a buyer purchases 1 MWh in Tokyo in each interval. Compare how the choice of loss distribution changes value at risk (VaR) and expected shortfall (ES). Then test chronologically whether estimates based only on observations before each evaluation day match subsequent outcomes.

VaR is an upper quantile of loss. It does not measure the probability of incurring a loss. A calibrated 95% VaR should be exceeded about 5% of the time under repeated comparable conditions. A **VaR exceedance** occurs when realized loss strictly exceeds VaR.

| Term or test | Meaning | Question |
| --- | --- | --- |
| VaR | Upper loss quantile at confidence level $\alpha$ | How closely does the observed exceedance rate match the $1-\alpha$ target? |
| Expected shortfall | Mean loss in the tail beyond VaR | How well does it capture exceedance severity? The current diagnostic is descriptive and supplies no formal ES test. |
| Kupiec test | Unconditional coverage test using only the total exceedance count | Are the rates consistent with about 5% at 95% confidence and 1% at 99%? |
| Christoffersen independence test | Test of the sequence of exceedances | Is an exceedance more likely to follow another? |
| Conditional coverage test | Joint test of rate and independence | Are both frequency and timing consistent with the model? |

A p-value below 5% rejects the null under the fixed model and test conditions. This formal interpretation requires treating the exceedance indicators as independent trials. In an interval backtest, the 48 intervals share a daily VaR and prices are dependent, violating that assumption. Treat interval-level Kupiec and Christoffersen p-values as descriptive and exclude them from adoption decisions. Give priority to observed rates, daily exceedance episodes and, in future, a day-level block bootstrap. A p-value of 5% or more does not prove the model correct.

### Fixed parameters

| Parameter | Setting | Purpose |
| --- | --- | --- |
| Unit exposure | Purchase of 1 MWh per interval in Tokyo | Compare methods in yen without assigning a position to an actual firm |
| Price change | Same interval one day earlier, lag 48 | Convert the daily change for a fixed delivery time into loss |
| Confidence levels | 95% and 99% | Expected exceedance rates of 5% and 1%, respectively |
| Rolling estimation window | 365 days immediately before each test day | Exclude test-day and subsequent information |
| EWMA half-life | 30 days | Give recent variance more weight. No optimization on the evaluation results. |
| Baseline Monte Carlo | 100,000 scenarios, seed 20261004 | Check agreement with the analytical Gaussian result |
| Full-sample curve comparison | 5 methods, 100,000 curves each, seed 20261008 | Compare the effects of daily resampling and distributional assumptions on the next 48 prices |
| Rolling curve evaluation | 2,000 curves per test day and method | Recalibrate on 365 prior days and test on the following day |
| Price range | 0.01–1,000 yen/kWh | Bound prices to prevent numerical divergence |
| Daily state model | Additive changes, 30-day EWMA half-life, 5 factors | Generate all 48 intervals jointly without accumulating variance across intervals |

### Further detail

| Question | Sections |
| --- | --- |
| How are loss, VaR and ES calculated? | [Loss series](#loss-series), [VaR and expected shortfall](#var-and-expected-shortfall), [3 full-sample methods](#3-methods-compared-over-the-full-sample) |
| How do multiplicative, additive and EWMA resampling, the Gaussian factor model and daily OU generate the 48 prices? | [Comparing next-day price curve scenarios](#comparing-next-day-price-curve-scenarios) |
| How are probabilities assessed out of sample? | [Backtesting](#backtesting), [Kupiec unconditional coverage test](#kupiec-unconditional-coverage-test), [Christoffersen independence test](#christoffersen-independence-test) |

## Notation and domains

Let $\mathcal J$ index market factors and $\mathcal T\subseteq\mathbb Z$ index observed half-hour intervals consecutively. The system price and 9 area spreads give $d=|\mathcal J|=10$ factors. Restrict comparisons to intervals for which the previous day’s corresponding observation exists.

```math
\mathcal T_\Delta
=
\{t\in\mathcal T\mid t-48\in\mathcal T\}
\subseteq
\mathcal T.
```

At time $t$ let $\mathbf f_t$ denote the market factor vector, $\Delta\mathbf f_t$ its daily change and $\mathbf w$ the linear exposure coefficients in MWh. A day contains 48 half-hour intervals. The domains and loss units are

```math
\Delta\mathbf f_t
=
\mathbf f_t-\mathbf f_{t-48},
\qquad
\mathbf f_t=(f_{j,t})_{j\in\mathcal J}\in\mathbb R^d,\qquad
\Delta\mathbf f_t,\mathbf w\in\mathbb R^d,
\qquad
L_t\in\mathbb R,
\qquad
t\in\mathcal T_\Delta.
```

$\mathbf f_t$ and $\Delta\mathbf f_t$ are in yen/kWh. The linear exposure coefficients $\mathbf w$ are in MWh, and loss $L_t$ is in yen.

## Price sensitivity, exposure coefficients and Greeks

JEPX price sensitivity is the published hypothetical response of the system price to a specified MW change in buy or sell volume. It measures a discrete response of market supply and demand curves. The current loss calculation does not use it directly.

$\mathbf w$ maps held quantities to market factor columns as linear exposure coefficients. These quantities do not come from differentiating a valuation model. For a derivative with value $V$ at underlying price $S$ and volatility $\sigma$ the following partial derivatives are examples of Greeks.

```math
\text{Delta}=\frac{\partial V}{\partial S},
\qquad
\text{Gamma}=\frac{\partial^2 V}{\partial S^2},
\qquad
\text{Vega}=\frac{\partial V}{\partial\sigma}.
```

The implementation contains no derivative valuation function and computes no Greeks. In the expression $\Delta\mathbf f_t$ the symbol $\Delta$ denotes a day-over-day difference, distinct from Greek delta. Varying the EWMA half-life or another setting is parameter sensitivity analysis, also distinct from Greeks.

## Loss series

Treat an increase in the price of a market factor as a loss and define loss in yen as

```math
L_t = 1{,}000 \cdot \mathbf{w}^{\mathsf{T}} \Delta\mathbf{f}_t.
```

A factor with a positive exposure coefficient increases loss when its price rises. For a Tokyo purchase of 1 MWh, set the system price and Tokyo spread coefficients to 1 MWh each. The 2 factors sum to the Tokyo price. In this case $L_t$ is the Tokyo price change converted to yen.

This benchmark compares methods. It excludes the demand, generation, contracts, hedges and imbalance charges of any real firm.

## What the estimates measure

The estimates benchmark market price factors under unit exposure. They cannot quantify a firm’s portfolio VaR, earnings risk or hedged profit and loss.

VaR and ES summarize a given loss distribution. The construction of that distribution and its scenarios determines whether they capture spikes, mean reversion and time-varying variance.

## VaR and expected shortfall

On the probability space $(\Omega,\mathcal F,\mathbb P)$ consider the real-valued loss $L:\Omega\to\mathbb R$ and let $\alpha\in(0,1)$ denote the confidence level. VaR is the $\alpha$ quantile of loss. The implementation restricts the confidence level to $\alpha\in(0.5,1)$ to focus on the upper tail.

```math
\text{VaR}_{\alpha}(L)
=
\inf\{l\in\mathbb R\mid\mathbb P(L\le l)\ge\alpha\}.
```

Define expected shortfall as the average of quantiles above the VaR level.

```math
\text{ES}_{\alpha}(L)
=
\frac{1}{1-\alpha}
\int_{\alpha}^{1}
\text{VaR}_{u}(L)\,du.
```

For a continuous loss distribution, $\mathbb E[L\mid L\ge\text{VaR}_{\alpha}(L)]$ gives the same result.

Let $n\in\mathbb N$ be the valid loss sample size. Historical simulation uses nearest-rank VaR and averages the largest $n-\lfloor\alpha n\rfloor$ observations for ES. The implementation and reports fix this convention because interpolation choices can change the estimates.

## 3 methods compared over the full sample

### Historical simulation

Use the empirical distribution of observed $L_t$ directly. This retains observed asymmetry and spikes but cannot generate losses of unobserved magnitude and weights older and recent observations equally.

### Variance–covariance method

Let $\mu_L\in\mathbb R$ denote mean loss and $\sigma_L\in\mathbb R_{\ge 0}$ its standard deviation. Use $L\sim\mathcal{N}(\mu_L,\sigma_L^2)$ as the normal approximation to the distribution of losses. For the symmetric positive semidefinite sample covariance matrix $\Sigma\in\mathbb R^{d\times d}$ of market factor changes, the loss variance is

```math
\sigma_L
=
1{,}000\sqrt{\mathbf{w}^{\mathsf T}\Sigma\mathbf{w}}.
```

Let $z_\alpha$ denote the standard normal quantile and $\phi$ the standard normal density. The risk measures are

```math
\text{VaR}_{\alpha}=\mu_L+z_{\alpha}\sigma_L,
```

```math
\text{ES}_{\alpha}
=
\mu_L+\sigma_L\frac{\phi(z_{\alpha})}{1-\alpha}.
```

This calculation is fast and makes factor contributions easy to trace. A Gaussian distribution has difficulty representing electricity price spikes, skewness and shifts over time.

### Gaussian Monte Carlo

Let $S\in\mathbb N$ be the number of scenarios and $\mathcal S=\{1,\ldots,S\}$ their index set. Using the sample mean $\hat{\boldsymbol\mu}\in\mathbb R^d$ and sample covariance $\hat\Sigma\in\mathbb R^{d\times d}$ of market factor changes, generate each scenario $s\in\mathcal S$ as follows.

```math
\Delta\mathbf{f}^{(s)}
\sim
\mathcal{N}(\hat{\boldsymbol\mu},\hat\Sigma).
```

Apply the same loss formula to every draw. Because the distributional assumption matches the variance–covariance method, similar estimates support computational consistency. Monte Carlo alone cannot improve tail representation.

Each scenario independently draws a single-period factor change from the same multivariate Gaussian. This method produces no price curves. Its objective and calibration target differ from the next comparison.

## Comparing next-day price curve scenarios

Let $d$ be the delivery day and $\mathcal H=\{1,\ldots,48\}$ the set of half-hour intervals. At origin $t_d$ each scenario $s\in\mathcal S$ is a joint price vector for the 48 next-day contracts.

```math
\mathbf P_d^{(s)}
=
\left(P_{d,h}^{(s)}\right)_{h\in\mathcal H}
\in
[P_{\min},P_{\max}]^{48}.
```

The price bounds $P_{\min}$ and $P_{\max}$ must satisfy $0<P_{\min}<P_{\max}$ throughout the simulation. The index $h$ orders delivery intervals. It does not represent observation times when new market information arrives every half-hour during simulation. Public reports therefore call these outputs **next-day price curve scenarios**. All methods generate the 48 intervals jointly as a daily state without treating interval order as a time evolution.

Scenarios cover a single delivery day. For a horizon of $D\in\mathbb N$ days, the implementation generates neither a surface $\left(P_{d+k,h}\right)_{k\in\{0,\ldots,D-1\},h\in\mathcal H}$ nor a forward curve with observation time $t$ and delivery time $T$ as arguments of $F(t,T)$ for each contract. The name `path` in internal study IDs, CLI commands and modules preserves compatibility with existing artifacts and does not extend the scope.

The 5 rules are multiplicative, additive and exponentially weighted moving average (EWMA) filtered resampling of daily change vectors, a Gaussian factor model and daily Ornstein–Uhlenbeck (OU) dynamics by interval. Generate equal numbers of curves from each $m\in\mathcal M_{\text{curve}}$ in the following set.

```math
\mathcal M_{\text{curve}}
=
\{\text{MultiplicativeBootstrap},\text{AdditiveBootstrap},
\text{FilteredBootstrap},\text{FactorGaussian},\text{DailyOU}\}.
```

For consecutive delivery days $u-1,u$ in the calibration window, form the 48-dimensional vector of log changes between matching intervals.

```math
\mathbf r_u
=
\left(
\log P_{u,h}-\log P_{u-1,h}
\right)_{h\in\mathcal H}
\in\mathbb R^{48}.
```

For each scenario select one observed $\mathbf r_u$ and apply its multiplicative changes interval by interval to the preceding day’s curve.

```math
P_{d,h}^{(s)}
=
P_{d-1,h}\exp\left(r_{u_s,h}\right),
\qquad
u_s\sim\text{Uniform}(\mathcal D_{\text{calibration}}).
```

Resampling the entire vector retains empirical dependence across intervals and day-over-day changes at matching times. Log changes can be large near 0.01 yen/kWh, so also compare additive changes. Define the additive vector as $\Delta\mathbf P_u=\mathbf P_u-\mathbf P_{u-1}$ and generate prices as follows.

```math
\mathbf P_d^{(s)}
=
\mathbf P_{d-1}+\Delta\mathbf P_{u_s}.
```

EWMA-filtered resampling subtracts the calibration-window mean change $\bar{\boldsymbol\Delta}$ and updates a scalar daily variance $v_u$ with a 30-day half-life. Calculate standardized residuals for day $u$ before incorporating the current change into $v_u$ to avoid looking ahead in the scale estimate.

```math
\mathbf z_u
=
\frac{\Delta\mathbf P_u-\bar{\boldsymbol\Delta}}{\sqrt{v_{u-1}}},
\qquad
v_u
=
\lambda v_{u-1}
+
(1-\lambda)\frac{1}{48}
\lVert\Delta\mathbf P_u-\bar{\boldsymbol\Delta}\rVert_2^2.
```

For forecasts, resample observed $\mathbf z_u$ and restore the most recent scale.

```math
\mathbf P_d^{(s)}
=
\mathbf P_{d-1}
+
\bar{\boldsymbol\Delta}
+
\sqrt{v_D}\mathbf z_{u_s}.
```

The Gaussian factor model takes the leading $k=5$ factors from a singular value decomposition of the centered additive change matrix. Generate factor scores and interval residuals from independent normal distributions. Let $B\in\mathbb R^{48\times k}$ denote the loading matrix, $\boldsymbol\sigma_f$ the factor scales and $\boldsymbol\sigma_e$ the residual scales.

```math
\mathbf P_d^{(s)}
=
\mathbf P_{d-1}
+
\bar{\boldsymbol\Delta}
+
B\left(\boldsymbol\sigma_f\odot\boldsymbol\varepsilon_f^{(s)}\right)
+
\boldsymbol\sigma_e\odot\boldsymbol\varepsilon_e^{(s)}.
```

Daily OU subtracts each interval’s mean $m_h$ across days and fits a separate AR(1) to the daily series of residuals $X_{u,h}=P_{u,h}-m_h$ for that interval. Each interval has its own autoregressive coefficient. Generate the 48 innovations jointly as a daily vector using the covariance matrix $\Sigma_\eta$ estimated in the calibration window.

```math
X_{d,h}^{(s)}
=
\theta_h
+
\phi_h\left(X_{d-1,h}-\theta_h\right)
+
\eta_h^{(s)},
\qquad
0\le\phi_h<1,
\qquad
\boldsymbol\eta^{(s)}\sim\mathcal N(\mathbf 0,\Sigma_\eta).
```

Mean reversion operates across days for a fixed delivery interval. Clip negative eigenvalues to zero to store a positive semidefinite innovation covariance, avoiding the understatement of cumulative loss variance caused by independent interval shocks. Clip all methods’ final outputs to the price bounds. Resampling is unconditional on season and market state. The factor count and EWMA half-life remain fixed. This scenario analysis shows model risk from generation assumptions and does not replace rolling VaR.

Calibration and testing use the statistical probability measure $\mathbb P$ based on the empirical distribution of observed prices. There is no conversion to the risk-neutral measure $\mathbb Q$ used in derivatives valuation. These distributions cannot be read as option prices or arbitrage-free forward prices.

Constrain prices to a market floor of $P_{\min}=0.01$ yen/kWh and an analytical ceiling of $P_{\max}=1{,}000$ yen/kWh. The ceiling is an assumption to prevent numerical divergence. Always report it and flag sensitivity to it as untested. See the [corrected next-day curve evaluation](../results/path-risk-v3.md) and the retained [historical v2](../results/path-risk-v2.md).

### Rolling evaluation of price curves

Separately from the full-sample comparison, recalibrate all 5 methods for each test day $d$ using only the preceding 365 calendar days. Require consecutive days with all 48 intervals and exclude prices from the test day onward. Each method generates 2,000 curves per day with a fixed seed for each day–method pair.

Set the uniform purchase quantity to $v=1$ MWh per interval and use the previous day’s observed prices $P_{d-1,h}$ as the reference curve. Define cumulative next-day purchase loss for the observed curve and scenario $s$ as follows.

```math
L_d^{\text{realized}}
=
1{,}000v\sum_{h\in\mathcal H}(P_{d,h}-P_{d-1,h})
\in\mathbb R,
```

```math
L_{m,d}^{(s)}
=
1{,}000v\sum_{h\in\mathcal H}
(P_{m,d,h}^{(s)}-P_{d-1,h})
\in\mathbb R,
\qquad
s\in\mathcal S.
```

Estimate VaR and ES from each day’s simulated losses. Pass the daily indicator of whether realized cumulative loss exceeded VaR to the Kupiec and Christoffersen tests. Retain the difference between observed loss and predicted ES on exceedance days as a descriptive diagnostic only. It supplies no formal ES test.

To examine curve shape, for each interval $h$ construct a central prediction interval of level $\alpha$ from the simulated prices and calculate the share of the 48 prices covered each day. This target differs from cumulative-loss VaR. Average pointwise coverage near the target does not guarantee valid VaR for cumulative purchases.

Coverage cannot compare location errors and distribution width together. Average the continuous ranked probability score (CRPS) over 48 intervals, comparing each empirical distribution $F_h$ with the corresponding realized price $y_h$ for that interval. Let $X_h,X_h'$ be independent draws from $F_h$ for the same interval.

```math
\mathrm{CRPS}(F_h,y_h)
=
\mathbb E|X_h-y_h|
-
\frac{1}{2}\mathbb E|X_h-X_h'|.
```

Evaluate the 48-dimensional joint distribution $F$ with the energy score. When comparing scenario curves $\mathbf X,\mathbf X'\in\mathbb R^{48}$ and the realized curve $\mathbf y\in\mathbb R^{48}$ divide Euclidean distances by $\sqrt{48}$ for a per-interval scale.

```math
\mathrm{EScore}(F,\mathbf y)
=
\mathbb E\left[\frac{\|\mathbf X-\mathbf y\|_2}{\sqrt{48}}\right]
-
\frac{1}{2}
\mathbb E\left[\frac{\|\mathbf X-\mathbf X'\|_2}{\sqrt{48}}\right].
```

Lower CRPS and energy scores are better. Use all scenarios for empirical CRPS. Approximate the second energy-score term with fixed pairs obtained by circularly shifting generation order one position to avoid quadratic cost. The energy score can be insensitive to misspecified high-dimensional dependence, so its minimum alone cannot justify adoption. Report cumulative purchase-loss coverage, the variogram score and the correlation diagnostics below. See [Evaluation design and decision rules](evaluation-design.md) for assessment and adoption criteria.

### Diagnostics for dependence and high-price days

The v3 reanalysis adds the variogram score of [Scheuerer and Hamill (2015)](https://doi.org/10.1175/MWR-D-14-00269.1). Fix order 0.5 and equal weights across all 1,128 distinct interval pairs. With $S=|\mathcal S|$ scenarios, write the price of scenario $s$ in interval $h$ as $x_h^{(s)}$ and average over the pairs.

```math
\text{VS}_{0.5}
=\frac{1}{\binom{48}{2}}
\sum_{h<k,\ h,k\in\mathcal H}
\left(
|y_h-y_k|^{0.5}
-\frac{1}{S}\sum_{s\in\mathcal S}|x_h^{(s)}-x_k^{(s)}|^{0.5}
\right)^2.
```

The score is in yen/kWh and lower is better. Use it alongside CRPS and cumulative-loss tests because it cannot identify price shifts common to all intervals. Do not adjust the order or pair weights after seeing results.

For each evaluation day, average the Pearson correlations of interval pairs across simulated scenarios. Use curves after price clipping. Exclude pairs with a constant interval as undefined and save the count of valid pairs. Return missing if none are valid. This describes simulated dependence without scoring the fit to observations. Subtracting each interval’s previous-day reference price leaves correlations unchanged because it is fixed across scenarios.

A high-price day has a maximum strictly above the empirical 95th percentile of daily maxima over the preceding 365 days. Compute the quantile by linear interpolation and save the threshold, predicted exceedance probability and observed indicator. All models share the threshold and exclude the test day in its calculation. This event concerns the price level and differs from a VaR exceedance for purchases relative to yesterday. Use the gap between forecast probability and observed frequency only as a supplementary diagnostic.

## Backtesting

### Chronological estimation

Let the test dates be $\mathcal D_{\text{test}}$ and the estimation window $W=365$ days. For each $d\in\mathcal D_{\text{test}}$ use only losses with delivery dates in the interval $[d-W,d)$ preceding the test date. Exclude realizations on and after the test date.

```math
\mathcal T_{\text{train},d}
=
\{t\in\mathcal T_\Delta\mid d-W\le \text{date}(t)<d\},
\qquad
|\mathcal T_{\text{train},d}|=365\times48=17{,}520.
```

For each method $m\in\mathcal M$ and confidence level $\alpha\in\{0.95,0.99\}$ estimate the daily forecast $V_{m,\alpha,d}\in\mathbb R$ from the estimation sample. In the current unconditional baseline all 48 intervals on a day share that value.

```math
I_{m,\alpha,t}
=
\mathbf 1(L_t>V_{m,\alpha,\text{date}(t)}),
\qquad
t\in\mathcal T_{\text{test}}.
```

#### Historical simulation by season and time of day

Condition only on calendar month and delivery time, both known at the origin. Let $\mathcal K$ denote the set of seasons and $\mathcal H$ the set of 6-hour bands. Their Cartesian product $\mathcal G=\mathcal K\times\mathcal H$ contains all combinations, with $g(t)\in\mathcal G$ denoting the condition at each time.

The estimation sample for test day $d$ and condition $g\in\mathcal G$ is restricted to the following subset.

```math
\mathcal T_{\text{train},d,g}
=
\{t\in\mathcal T_{\text{train},d}\mid g(t)=g\}
\subseteq
\mathcal T_{\text{train},d}.
```

Conditional historical VaR is the nearest-rank quantile of losses in the subset. At evaluation time $t$ apply the threshold corresponding to the condition $g(t)$ known before delivery.

```math
V_{\text{season-time},\alpha,d,g(t)}
=
\text{VaR}_{\alpha}
\left(\{L_s\mid s\in\mathcal T_{\text{train},d,g(t)}\}\right).
```

A 365-day window contains 1,080–1,104 intervals for each season and 6-hour band. No future price or congestion enters selection. Only about 11–12 observations remain in the 99% tail, so assess the instability introduced by stratification alongside the results.

#### EWMA-filtered historical simulation

Preserve historical spikes and asymmetry in empirical residuals while adjusting only the loss scale to the variance at the window end. For day $d$ write training losses in chronological order as $L_{d,i}$ with indices $\mathcal I_d=\{1,\ldots,n\}$ covering all $n=17{,}520$ observations. Define the training mean $\bar L_d$ and centered losses $x_{d,i}$ as follows.

```math
\bar L_d
=
\frac{1}{n}\sum_{i\in\mathcal I_d}L_{d,i},
\qquad
x_{d,i}=L_{d,i}-\bar L_d\in\mathbb R.
```

Set both half-life and initialization to 30 days, or $h=q=30\times48=1{,}440$ half-hours. Use $\lambda=2^{-1/h}\in(0,1)$ as the EWMA decay factor. For the first $q$ intervals let $v_{d,q}\in\mathbb R_{>0}$ denote the unbiased sample variance.

```math
\bar x_{d,q}
=
\frac{1}{q}\sum_{i=1}^{q}x_{d,i},
\qquad
v_{d,q}
=
\frac{1}{q-1}\sum_{i=1}^{q}(x_{d,i}-\bar x_{d,q})^2.
```

Calculate standardized residuals in the following order.

```math
z_{d,i}
=
\frac{x_{d,i}}{\sqrt{v_{d,q}}},
\qquad
1\le i\le q,
```

```math
z_{d,i}
=
\frac{x_{d,i}}{\sqrt{v_{d,i-1}}},
\qquad
v_{d,i}
=
\lambda v_{d,i-1}+(1-\lambda)x_{d,i}^{2},
\qquad
q<i\le n.
```

Incorporate each $x_{d,i}$ into variance only after calculating $z_{d,i}$ so an interval’s loss cannot adjust its own scale. Rescale residuals to the final window variance $v_{d,n}$ to create a scenario set.

```math
\widetilde L_{d,i}
=
\bar L_d+\sqrt{v_{d,n}}z_{d,i},
\qquad
\widetilde{\mathcal L}_d
=
\{\widetilde L_{d,i}\mid i\in\mathcal I_d\}
\subseteq\mathbb R.
```

Estimate $V_{\text{EWMA},\alpha,d}$ and expected shortfall from the nearest-rank quantile and upper-tail mean of $\widetilde{\mathcal L}_d$ respectively. Apply the same values to all 48 intervals of the test day. Hold the mean fixed across the 365-day window and use EWMA only to track variance.

The main half-life of 30 days represents changes on a monthly scale. The implementation does not select it based on test performance. Report the 14-, 30- and 60-day comparison as sensitivity analysis without using it for model selection.

For Gaussian Monte Carlo, draw univariate normal losses using the sample mean and variance after projection onto linear loss. A linear transformation of a multivariate normal is normal, yielding the same loss distribution at lower cost than simulating 10 factor columns daily. Fix each random stream by base seed and test day so changing the evaluation date range cannot alter the forecast on a shared day.

### Kupiec unconditional coverage test

Let $N=|\mathcal T_{\text{test}}|\in\mathbb N$ be the observation count and $x=\sum_t I_{m,\alpha,t}$ the exceedance count. Write $p_0=1-\alpha$ for the expected rate and $\hat p=x/N$ for the observed rate. The Kupiec test evaluates the null hypothesis $H_0:\hat p=p_0$ using the following likelihood ratio statistic.

```math
\text{LR}_{\text{uc}}
=-2\log
\left(
\frac{(1-p_0)^{N-x}p_0^x}
{(1-\hat p)^{N-x}\hat p^x}
\right)
\xrightarrow[]{H_0}
\chi^2_1.
```

This test considers only frequency and ignores whether exceedances occur consecutively.

### Christoffersen independence test

Let $n_{ij}\in\mathbb N_0$ count transitions between consecutive exceedance indicators, where $i,j\in\{0,1\}$ denote the preceding and current states. Estimate state-specific and pooled exceedance probabilities as follows.

```math
\hat\pi_{01}=\frac{n_{01}}{n_{00}+n_{01}},
\qquad
\hat\pi_{11}=\frac{n_{11}}{n_{10}+n_{11}},
\qquad
\hat\pi=\frac{n_{01}+n_{11}}{n_{00}+n_{01}+n_{10}+n_{11}}.
```

Let $\mathcal L_0$ be the likelihood of an independent Bernoulli sequence and $\mathcal L_1$ that of a first-order Markov sequence. The independence test statistic is

```math
\text{LR}_{\text{ind}}
=-2\log\left(\frac{\mathcal L_0}{\mathcal L_1}\right)
\xrightarrow[]{H_0}
\chi^2_1.
```

The conditional coverage statistic $\text{LR}_{\text{cc}}=\text{LR}_{\text{uc}}+\text{LR}_{\text{ind}}$ has an asymptotic chi-square distribution with 2 degrees of freedom. The implementation requires strict inequality $L_t>V_t$ and excludes ties.

### Exceedance runs and magnitudes

A run is a maximal sequence of VaR exceedances spaced 30 minutes apart. For method $m$ and confidence level $\alpha$ let $\mathcal C_{m,\alpha}$ denote the set of runs and $C_k\in\mathcal C_{m,\alpha}$ a single run. Missing observations break runs. Define $K_{m,\alpha}$ as the run count, $r_k$ as run length and $q_{m,\alpha}$ as the proportion of exceedances belonging to multi-interval runs.

```math
K_{m,\alpha}
=
|\mathcal C_{m,\alpha}|
\in\mathbb N_0,
\qquad
r_k
=
|C_k|
\in\mathbb N.
```

```math
q_{m,\alpha}
=
\frac{
\sum_{C_k\in\mathcal C_{m,\alpha}}
r_k\mathbf 1(r_k>1)
}{
|\mathcal E_{m,\alpha}|
}
\in[0,1].
```

Also retain the mean and maximum excess above VaR.

```math
\overline D_{m,\alpha}
=
\frac{1}{|\mathcal E_{m,\alpha}|}
\sum_{t\in\mathcal E_{m,\alpha}}
(L_t-V_{m,\alpha,t}),
\qquad
D^{\max}_{m,\alpha}
=
\max_{t\in\mathcal E_{m,\alpha}}
(L_t-V_{m,\alpha,t}).
```

This diagnostic distinguishes isolated exceedances from persistence across intervals. Applying a constant threshold for a day or a 6-hour band also affects run length, so the diagnostic cannot test for latent regimes.

### Expected shortfall diagnostics on exceedances

The set of VaR exceedance times for method $m\in\mathcal M$ and confidence level $\alpha$ is

```math
\mathcal E_{m,\alpha}
=
\{t\in\mathcal T_{\text{test}}\mid I_{m,\alpha,t}=1\}
\subseteq
\mathcal T_{\text{test}}.
```

Let $E_{m,\alpha,t}\in\mathbb R$ denote the ES forecast at each time. Aggregate the mean ES residual as follows.

```math
\overline R_{m,\alpha}
=
\frac{1}{|\mathcal E_{m,\alpha}|}
\sum_{t\in\mathcal E_{m,\alpha}}
\left(L_t-E_{m,\alpha,t}\right).
```

A positive residual mean $\overline R_{m,\alpha}>0$ indicates that predicted ES understates average loss on VaR exceedances. This describes loss severity without providing a significance test that disentangles VaR coverage error and serial dependence.

### Conditional diagnostics

Season and time of day are known before delivery and enter the conditional historical forecast. Classify area price separation from realized market prices and interconnector congestion from OCCTO observations after the fact. For a 1 MWh Tokyo purchase, configure the Tohoku–Tokyo and Tokyo–Chubu boundaries connected to Tokyo for diagnostics. Neither price separation nor observed congestion enters VaR forecasts. Use them only to identify states where exceedances concentrate.

See the [rolling VaR backtest](../results/risk-backtest-v1.md) for recorded results. Save ES for each forecast condition as well. Current statistical tests cover only VaR.

## Tokyo forecasts and purchase costs

Add each of the 365 uncentered daily error vectors to its method’s point forecast with equal mass, preserving bias and within-day dependence. Previous-day errors give additive resampling. Also shift that same bank to Ridge and filter the additive bank by EWMA (20-day initialization, 30-day half-life, updating only the scale after calibration). Clip prices to 0.01–1,000 JPY/kWh. Each day costs 1,000 times the sum of its 48 prices in yen for 1 MWh per interval. Subtract yesterday’s cost. For realized increase x and nearest-rank threshold q, score (x − q) times 0.95 when x ≥ q and −0.05 otherwise. Count only strict exceedances.
