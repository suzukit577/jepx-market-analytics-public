# Persistent homology of JEPX spot prices

[日本語](../ja/design/topology-methodology.md) · [Documentation](../README.md)

Updated 2026-10-09

## Scope

Persistent homology (PH) records when connected components and holes appear and disappear as a filtration threshold changes. The resulting persistence diagram contains birth–death pairs. A longer lifetime means a feature survives over a wider range of thresholds.

The implementation separates 4 applications by input and filtration. Degree-zero PH of daily price curves, degree-one PH of delay embeddings, tests of incremental predictive features and degree-zero PH of 9-area correlation distances do not describe a single market regime. The 9-dimensional point cloud of daily market states used in the earlier [day-ahead study](../results/price-forecast-v1.md) is a separate method. Its results cannot be substituted for these 4 analyses.

## 1. Daily curves and similar days

Configure daily curves and delay embeddings to use the system price or any of the 9 areas. Recorded results use Tokyo. Let $\mathcal D$ denote delivery days and $\mathcal S=\{1,\ldots,48\}$ the set of half-hour indices. Define a daily price curve as the vector

```math
\mathbf p_d=(p_{d,1},\ldots,p_{d,48})^{\mathsf T}\in\mathbb R^{48},
\qquad
d\in\mathcal D.
```

Let $f_d:\mathcal S\to\mathbb R$ be the preprocessed 1-dimensional function. Connect only adjacent intervals with edges. The sublevel set at threshold $u\in\mathbb R$ includes these vertices.

```math
K_d(u)
=
\{s\in\mathcal S\mid f_d(s)\leq u\}.
```

As the threshold rises, a degree-zero component is born at a trough and dies at the saddle where it joins the component of a deeper trough. Apply the same operation to the sign-reversed function $-f_d$ to study peaks. Define separate diagrams for troughs and peaks.

```math
D_d^{\text{valley}}=\text{PH}_0(f_d),
\qquad
D_d^{\text{peak}}=\text{PH}_0(-f_d).
```

One degree-zero component survives indefinitely on a 1-dimensional interval. Cap its death at the function’s intraday maximum to keep distances between days finite. Exclude points with equal birth and death and thus zero lifetime.

Choose `raw`, `log`, `mean_ratio`, `zscore` or `rank` preprocessing. The recorded shape search uses daily z-scores.

```math
f_d(s)
=
\frac{p_{d,s}-\bar p_d}{\sigma_d},
\qquad
\bar p_d=\frac{1}{48}\sum_{s\in\mathcal S}p_{d,s}.
```

Raw prices retain level differences. Z-scores and ranks discard them. The choice depends on the search objective, so record preprocessing in the artifacts.

For each pair of days, compute separate bottleneck distances for troughs and peaks. Take the larger as the whole-curve distance so averaging cannot dilute a difference confined to one side.

```math
d_{\text{curve}}(d,e)
=
\max\left\{
 d_B\!\left(D_d^{\text{valley}},D_e^{\text{valley}}\right),
 d_B\!\left(D_d^{\text{peak}},D_e^{\text{peak}}\right)
\right\}.
```

For each configured query date, return the 5 closest other days. Synthetic curves with 1 peak, 2 peaks and small added noise test point counts and principal lifetimes.

## 2. Diagnosing periodicity with delay embeddings

Let $x_t\in\mathbb R$ denote the Tokyo price series in chronological order. The delay coordinates for embedding dimension $m\in\{3,\ldots,6\}$ and delay $\tau\in\mathbb N$ form the point

```math
\mathbf y_t
=
(x_t,x_{t-\tau},\ldots,x_{t-(m-1)\tau})^{\mathsf T}
\in\mathbb R^m.
```

Recorded results use the last 14 days, $m=4$ and a delay of $\tau=4$ intervals. Normalize using only the mean and standard deviation of each historical window and subsample every fourth point. Each window contains 165 points. Apply the Vietoris–Rips filtration and calculate the degree-one persistence diagram.

```math
D_d^{(1)}=\text{PH}_1(X_d),
\qquad
X_d=\{\mathbf y_t\mid t\text{ falls in the 14 days ending on day }d\}
\subset\mathbb R^4.
```

The main measure is maximum lifetime.

```math
I_d
=
\max_{(b_j,e_j)\in D_d^{(1)}}(e_j-b_j)
\in\mathbb R_{\geq0}.
```

Delay embeddings of periodic signals often form loops. Maximum lifetime alone cannot establish an economic regime. Treat it as a diagnostic sensitive to fixed parameters, normalization and subsampling. A synthetic test checks that the leading degree-one hole of a sine wave persists longer than that of a random series.

The January 2021 price surge predates the current public DuckDB coverage and remains untested in this version. The recorded study retrospectively examines 2026-04-28, the highest-price day in the available period.

## 3. Incremental value for day-ahead forecasts

Summarize troughs and peaks separately by point count, total lifetime, maximum lifetime and normalized persistence entropy. For day $d$ let $\mathbf h_d\in\mathbb R^8$ denote the resulting 8-dimensional summary. The forecast for day $d+1$ uses the summary for $d$ concatenated with the previous 7-day mean to form a 16-dimensional vector.

```math
\mathbf z_{d+1}
=
\left(
\mathbf h_d^{\mathsf T},
\frac{1}{7}\sum_{j=0}^{6}\mathbf h_{d-j}^{\mathsf T}
\right)^{\mathsf T}
\in\mathbb R^{16}.
```

Targets are the next day’s maximum price and a spike indicator equal to 1 at or above the training 95th percentile. Base features comprise calendar information known before delivery, previous-curve summaries and lagged values and rolling statistics of daily maxima. Exclude the target day’s prices and persistence diagrams.

To check whether PH merely proxies conventional shape measures, compute 8 statistics from the same normalized 48-interval curve.

- Price range, mean absolute ramp, maximum absolute ramp and ramp sign reversal rate
- Lag-1 autocorrelation, spectral entropy and power shares of the first 2 harmonics

Compare 4 sets comprising base features, base plus conventional statistics, base plus PH, and base plus conventional statistics and PH. The primary comparison adds PH to a baseline already containing conventional statistics. The gain from adding PH to base features alone cannot support a claim of distinct value.

Use 5 expanding time-series splits. Fit scaling, Ridge regression, logistic regression and the spike threshold on each training period alone, then compare all 4 sets on identical dates. Use daily absolute error for next-day maxima and daily Brier loss for spike classification. Subtract losses without PH from losses with PH and resample paired differences in moving 7-day blocks 2,000 times for a 95% interval. Only an interval entirely below zero supports incremental value. An interval above zero supports deterioration and one containing zero is inconclusive. Keep results even when topological features do not help.

## 4. Market structure across 9 areas

Recorded results use Pearson correlations of raw prices. Configuration also allows log prices or ranks. For each interval of month $q$ let $\mathbf p_t\in\mathbb R^9$ denote the vector of 9 area prices. The correlation and distance matrices are

```math
R_q\in[-1,1]^{9\times9},
\qquad
(\Delta_q)_{a,b}=1-(R_q)_{a,b}\in[0,2].
```

Rips degree-zero PH on $\Delta_q$ gives the same merge order as single linkage. Use Ripser for the degree-zero diagram and Kruskal’s algorithm for a minimum spanning tree labeled by area. The last merge distance is the threshold needed to connect all 9 areas. Also report which area has the largest distance to its nearest neighbor.

If any series is constant within a month, mark the month invalid without imputing correlations. Flag partial months such as the last month of coverage with `complete_period=false` and exclude them from monthly comparisons. With just 9 points, degree-one holes are outside the primary analysis.

## Missing data and preprocessing

If any observation among 48 intervals and 9 areas is missing, exclude the entire day without interpolation and record the date in the artifacts. Retain observations at 0.01 yen/kWh near the market floor. Log transforms require positive prices.

The PH stability theorem limits changes in bottleneck distance under small perturbations of functions or distances. It does not automatically discard price spikes as outliers. Different preprocessing and filtrations yield distinct measures and must be compared accordingly.

## Libraries

Use [GUDHI](https://gudhi.inria.fr/) 3.13 for daily cubical complexes and bottleneck distances and [Ripser.py](https://ripser.scikit-tda.org/) 0.6 for Rips PH of delay embeddings and area distances. Both use the MIT License. GUDHI 3.13 provides a Python 3.13 wheel.

Reconsider HomCloud when detailed representative cycles or visualization become necessary. The current scope is to reproduce numerical diagrams, distances and incremental forecast comparisons without duplicating the same calculation in 2 PH engines.
