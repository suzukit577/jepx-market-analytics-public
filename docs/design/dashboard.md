# Static analysis dashboard

[日本語](../ja/design/dashboard.md) · [Documentation](../README.md)

Updated 2026-12-17

## Purpose

GitHub provides access to both source code and recorded analytical results. The dashboard covers retrospective analysis of public market data. It offers no real-time monitoring, trading interface or firm-specific position management.

The README and reports describe objectives, selected results and reproduction steps. Static figures cover the analysis flow, market inputs and EDA, price sensitivity, interconnector congestion, 9-area forecasts, feature comparisons, fundamentals, VaR backtests, TDA and next-day curve scenarios. The GitHub Pages site combines a market overview, 9-area forecast and risk comparisons, public fundamentals, next-day forecasts, congestion, risk and data eligibility in a technical report. It presents dates, definitions, comparisons, boundary tables and limitations in order, omitting decorative banners, development priorities and progress cards.

Follow the journal conventions in the [visualization guide](../reference/visualization-style.md). Use a white background, thin rules, regular-weight headings and restrained blues and grays. Keep the subject, metric, unit, conditions and limitations next to each figure. Prioritize hierarchy, spacing, common scales, legends and annotation placement over any particular typeface.

`.github/workflows/dashboard-pages.yml` defines the Pages workflow. Pushes to `main` and manual dispatches trigger it. The job builds and deploys only for a public repository. A private repository skips the job and publishes no site. Before release, run `make dashboard` to generate `site/` and manually run `Dashboard preview` in GitHub Actions to inspect the artifact. Keep the generated `site/` out of Git.

## Dashboard contents

1. **Market overview** shows mean and maximum system prices, mean cleared volume and the frequency of area price differences.
2. **Monthly trend** tracks the mean system price each month.
3. **Area spreads** show the mean absolute price difference for each of 9 areas.
4. **9-area comparison** covers price distributions, simple baselines, the best forecast model and rolling VaR tests by area.
5. **Public fundamentals** report daily and monthly observation counts and contemporaneous correlations with price.
6. **Day-ahead forecasts** show MAE, RMSE and interval coverage by common candidate and feature set for 6 candidates, plus ranking stability over 4 Tokyo origins.
7. **Interconnectors** compare price separation rates, spreads and price sensitivity with and without congestion.
8. **Boundary summaries** report utilization, congestion and separation rates for 13 interconnectors and fences.
9. **Risk estimates** give VaR and expected shortfall at 95% and 99%.
10. **Backtests** report rolling VaR exceedance rates, the Kupiec test, runs of exceedances, expected shortfall residuals and concentration by condition.
11. **Next-day price curves** show the joint distribution of 48 prices under 5 daily state models, VaR and expected shortfall of cumulative next-day costs, and rolling validation summaries.
12. **Data eligibility** documents automated retrieval, conditions for publishing processed results and inclusion decisions.

Interconnector totals weight each boundary–half-hour pair equally. For a fence spanning multiple areas, display a boundary price only when the prices on each side agree within that side. Keep the on-screen notes distinguishing concurrence with congestion from causal effects.

## Input contract

Use `docs/results/dashboard-public-analysis-v2.json` for the market overview, interconnectors, Tokyo forecasts, fundamentals and interval risk. Read next-day curves and daily VaR from [corrected v3](../results/path-risk-v3.md). For the national comparison, a separate strict model validates `docs/results/area-comparison-v1.json`, including distributions for 9 areas, 54 combinations of 6 candidates and 9 areas, 90 risk tests across 5 methods and 2 levels, and input hashes. These files contain only publishable aggregates and SHA-256 identifiers for inputs and calculations. Before embedding data in HTML, strict Pydantic models check dates, 9 areas, 13 boundaries, 6 forecast candidates, fundamentals correlations, 5 daily state models and their rolling tests, 4 Tokyo origins, risk methods, 10 backtest combinations and hash formats.

Use `price-forecast-fundamentals-v1.json` for forecasts, `fundamentals-eda-v1.json` for fundamentals, `path-risk-v3.json` for next-day curves and `price-forecast-rolling-v1.json` for multiple-origin forecasts. A next-day curve describes the joint distribution of 48 prices. Retain v2 inputs for regenerating historical figures.

At build time verify the v3 SHA-256 and load the fixed-origin estimates alongside all 5 methods and 2 levels of rolling evaluation. Check the daily test period, exceedance counts, days observed and rates for each method, configuration and source hashes against `path-risk-v3.json`. Stop before replacing the existing site if a version differs or data are missing. Distinguish the original market aggregation run date from the daily risk evaluation period and identify the latter as a reanalysis of the same 368 days.

Read rolling backtest results from `docs/results/risk-backtest-v1.json`. The dashboard JSON stores SHA-256 hashes for this file and `configs/risk-backtest.toml`.

Read interconnector results from `docs/results/interconnector-market-state-v1.json` and `docs/results/interconnector-boundary-summary-v1.csv`. Record hashes of both files and the direction settings in the dashboard JSON to prevent inconsistent manual entries.

Each dashboard build reads the 2 eligibility tables in `docs/sources/data-sources.md`. See [Data sources and eligibility](../sources/data-sources.en.md) for the English translation. The build generates the corresponding JSON and HTML, so there is no need to maintain separate copies there.

```mermaid
flowchart LR
    A[Recorded derived results] --> D[Input validation]
    A2[9-area comparison] --> D
    B[Data source eligibility register] --> D
    C[HTML, CSS and JavaScript] --> E[Static site build]
    D --> E
    E --> F[site/]
    F --> G[Preview artifact]
    F -. Public repository only .-> H[Pages artifact]
    H --> I[GitHub Pages]
```

## Build and verification

```sh
make figures
make dashboard
make validate-dashboard
```

Open `site/index.html` directly. Area changes, hover, zoom and series toggles use embedded aggregates without network requests. Generate 13 public SVGs in `docs/assets/`. In addition to the analysis flow, Matplotlib draws the market overview and 1 unaggregated day of 48 intervals, price sensitivity, interconnector states, 9-area comparison, feature additions, rolling-origin forecasts, fundamentals, rolling VaR, TDA, curve risk comparison, fixed samples of curves and pointwise distributions for 5 methods, and rolling scenario evaluation from recorded JSON. Embedding the data in HTML avoids contact with local APIs or providers when browsing. Check data contracts, eligibility table parsing, static file layout and the absence of absolute local paths and nonpublic providers.

## Publication procedure

1. Complete the release review before making the repository public.
2. In GitHub `Settings > Pages` select `GitHub Actions` as the publishing source.
3. Run `Dashboard Pages` manually and confirm build, validation, deployment and the published URL.
4. Add the URL to the README and GitHub About. Subsequent pushes to `main` update the site with the same workflow.

A visibility change alone does not trigger the workflow, so the first run is manual. Even a manual run before publication skips jobs whose public-repository requirement is unmet.

## Publication limits

Pages contains only HTML with validated JSON, CSS, JavaScript and bundled `plotly.min.js`. Exclude original CSVs, DuckDB, retrieval responses, full-history interval data and unit details. Plotly supports inspecting values and series for monthly prices, area spreads, 9-area forecasts and VaR. The build extracts the library from its Python package and bundles it locally, with no external CDN, web fonts or analysis API.

Round displayed values while retaining validated numbers in embedded JSON. Normally publish aggregates only. The exception is a reproducibly selected day of 48 JEPX prices, shown as sample market input after rechecking the terms. Exclude full-period half-hour prices, original CSVs and DuckDB. Before adding new data, update `docs/sources/data-sources.md` and its [English translation](../sources/data-sources.en.md). Include only fields cleared for publication in the input contract.

For the Tokyo cost comparison, check the [five-method summary](../results/forecast-risk-v1.json) and edit the table in `presentation/templates/index.html`. Run `test_cost_comparison_matches_archived_study` to verify both rows and rebuild with `make dashboard`.
