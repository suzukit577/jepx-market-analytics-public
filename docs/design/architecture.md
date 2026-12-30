# Implementation architecture

[日本語](../ja/design/architecture.md) · [Documentation](../README.md)

Updated 2026-10-16

This document describes module responsibilities and dependencies. To find code by research question, input, method or published result, see the [repository map](../overview/repository-map.md).

## Repository layout

The main directories and configuration files tracked in Git are organized as follows.

```text
.
├── .github/
│   └── workflows/             GitHub Actions quality checks
├── configs/
│   └── sources/               Study settings and pinned input versions
├── data/
│   └── README.md              Storage and Git rules for raw data, DuckDB and outputs
├── docs/
│   ├── adr/                   Major design decisions
│   ├── assets/                Figures embedded in public documents
│   ├── design/                Current technical specifications and mathematical definitions
│   ├── guides/                Setup and execution
│   ├── overview/              Scope and data flow
│   ├── reference/             Conventions, decisions and roadmap
│   ├── sources/               Data providers and terms of use
│   └── results/               Results under fixed conditions
├── scripts/                   Standalone audits and repository maintenance
├── src/
│   └── jepx_market_analytics/ Runtime Python package
├── tests/
│   ├── integration/           CLI and pipeline integration tests
│   └── unit/                  Unit and contract tests by domain
├── Makefile                   Development and analysis commands
├── pyproject.toml             Package, dependencies and tool settings
└── uv.lock                    Locked dependencies
```

Raw data, DuckDB files, run artifacts and the static site are generated locally and excluded from Git. See [Data flow](../overview/data-flow.md) and [Getting started](../guides/getting-started.md) for paths and build instructions.

## Artifact storage and publication

| Stage | Location | Tracked in Git | Purpose |
| --- | --- | --- | --- |
| Run settings | `configs/` | Yes | Pin input versions, dates, models and evaluation conditions |
| Original data and analytical databases | `data/` | Only `README.md` | Store raw files, layered DuckDB databases and the local experiment registry |
| Run details | `artifacts/` | No | Preserve predictions, metrics, configuration, environment and completion manifest unchanged |
| Published results | `docs/results/` | Yes | Allow review of conclusions, settings, frozen JSON and CSV files, and provenance |
| Published figures | `docs/assets/` | Yes | Embed SVGs that can be regenerated from the recorded results |
| Static dashboard | `site/` | No | Explore the same published results in Plotly |
| Distribution | `dist/` | No | Build the sdist and wheel during verification |

Public documents do not reference `artifacts/` directly. Store selected summaries in `docs/results/` and record the input version, configuration, run ID and artifact hashes in each report. This keeps detailed local files separate from the public artifacts available for review on GitHub.

### Reading an experiment configuration

Several published results and other configurations identify a TOML file by its SHA-256 digest. Even changing a comment changes that digest. Keep those files intact when reproducing an experiment. For a new variant, use a separate configuration and verify the files it references. Keep the original settings and hashes with earlier results.

| Files under `configs/` | What the settings control |
| --- | --- |
| `sources/`, `warehouse.toml`, `public-market.toml` | Source versions and coverage. The local warehouse includes HJKS outages. The public build uses JEPX and OCCTO. |
| `eda.toml`, `fundamentals*.toml` | Price distribution, seasonality, dependence and descriptive comparisons of Tokyo prices with market fundamentals. |
| `forecast.toml`, `forecast-v2.toml`, `forecast-rolling*.toml`, `area-comparison*.toml` | Tokyo day-ahead forecasts, rank stability across disjoint periods and comparisons of nine areas using public market data. |
| `forecast-fundamental*.toml` | Availability of lagged demand, weather and generation at bidding time. The Optuna study includes the manual candidates. |
| `risk.toml`, `risk-backtest.toml` | Three tail risk estimates for a 1 MWh Tokyo purchase and rolling VaR with a 365-day window. The 30-day half-life is fixed before comparing results. |
| `path-risk*.toml`, `forecast-risk-v1.toml` | Next-day costs across 48 slots, simulation counts for fixed and rolling windows, and the forecast-based comparison. |
| `topology.toml` | Daily price curves, forecasting features, market regimes and cross-area structure. |
| `forward/forecast-2026q4.toml` | Historical example only. Its calendar version postdates the first bidding deadline and cannot establish preregistration. |

## Package layout

```text
src/jepx_market_analytics/
├── core/         Area IDs, market calendar, shared settings types, runs and hashes
├── data/         Official data acquisition, parsing and format checks
├── warehouse/    DuckDB builds, aggregation, catalogs and read-only previews
├── analytics/    Market factors, shared market frame and exploratory analysis
├── forecasting/  Time-ordered features, forecasts, legacy topology features and evaluation
├── topology/     Daily curve PH, similar days, predictive gains, delay embeddings and area structure
├── risk/         Loss series, VaR, expected shortfall and tests
├── studies/      Studies combining multiple domains under fixed conditions
├── experiments/  Artifact checks, searchable DuckDB index and cross-run metric comparisons
├── presentation/ Static dashboard built from recorded results
└── cli.py        Command registration and exit codes
```

`core/calendar.py` combines Cabinet Office holidays with the JEPX delivery exclusions for daytime forward contracts. The package includes the pinned official holiday CSV and normalized non-weekend exclusions from JEPX annual schedules in `resources/`, together with sources, transformations and hashes. `forecasting/` and `topology/` use the same demand calendar fields. A separate column stores delivery eligibility for future forward studies.

Separating acquisition, storage and analysis allows retrieval changes without modifying calculations. Additional methods can reuse the existing input readers. [Medallion architecture](medallion-architecture.md) specifies the warehouse layers, transformations, checks and publication steps.

In `data/`, `jepx_archive.py`, `occto_archive.py` and `jma_archive.py` retrieve the full raw archives. Providers differ in display limits, encodings, historical versus snapshot access, schema checks and update frequency. `public_archive.py` only coordinates retrieval order. `raw_snapshot.py` handles exclusive creation of original byte files, SHA-256 and retrieval records. Existing fundamentals downloads follow the same immutable raw-data contract.

`experiments/` reads only run directories and the shared manifests finalized by `core/artifacts.py`. It has no dependencies on individual analysis packages. It normalizes state, hashes, settings and metrics into a local DuckDB database without altering artifacts. [Experiment artifacts and registry](experiment-management.md) defines row granularity, rebuilds and comparisons.

The incremental fundamentals study has dedicated responsibilities in `forecasting/` so that the existing fixed forecast comparison needs no extra branches.

```text
forecasting/
├── fundamental_study_config.py     Recipes, candidates and inner and outer split settings
├── fundamental_recipes.py          Feature sets by availability time and derived representations
├── fundamental_candidate_models.py Candidate fitting and outer refitting for Ridge, LightGBM and MLP
├── fundamental_optimization.py     Optuna search space and inner objective execution
├── fundamental_selection.py        Candidate scoring and selection at inner time origins
├── fundamental_contracts.py        Typed predictions, losses and diagnostics by origin
├── fundamental_diagnostics.py      Paired intervals, regime errors and distribution shifts
├── fundamental_study.py            Execution order for outer origins, recipes and models
└── fundamental_study_pipeline.py   Reading a fixed DuckDB and persisting immutable runs
```

Feature recipes are independent of model implementations, and candidate selection is independent of outer metric aggregation. Only `fundamental_optimization.py` depends on Optuna. Manual and search-generated candidates share the same training function. Diagnostics require no training and can be recomputed from stored predictions and feature arrays. The pipeline connects settings, inputs and artifact manifests without performing the individual calculations. These boundaries allow separate tests for changes to features, search methods, model candidates, statistical inference and storage formats.

Within `warehouse/`, functions with their own schemas, persistence, Gold transformations, checks or catalogs form subpackages.

```text
warehouse/
├── interconnector/            Boundaries, 5-minute storage, half-hour aggregation, states and summaries
├── fundamentals/              Extended demand, generation, weather and fuel database, checks and catalog
├── catalog.py                 Core market catalog generation
├── catalog_contracts.py       Relation contracts shared by both catalogs
├── market_catalog_relations.py Relations in the core market catalog
├── pipeline.py                Market database build, including local use
└── validation.py              Cross-layer checks for the core market database
```

Market data, price sensitivity, outages and area supply and demand each require only a few persistence, Gold or aggregation functions called directly by the core build. Keep these as modules for now. Reconsider subpackages if they acquire independent schemas, publication steps or validation suites.

## Dependency direction

```mermaid
flowchart LR
  D[data] --> C[core]
  W[warehouse] --> C
  W --> D
  A[analytics] --> C
  A --> D
  F[forecasting] --> C
  F --> A
  T[topology] --> C
  R[risk] --> C
  R --> D
  R --> A
  S[studies] --> C
  S --> D
  S --> A
  S --> F
  S --> R
  X[experiments] --> C
  P[presentation]
  CLI[CLI] --> D
  CLI --> W
  CLI --> A
  CLI --> F
  CLI --> T
  CLI --> R
  CLI --> S
  CLI --> X
  CLI --> P
```

- `core` has no dependencies on other domains. Only `core/areas.py` defines the 9 JEPX area identifiers. Acquisition, analysis, TDA and warehouse code use that same order. `core/artifacts.py` handles run IDs, start and completion times, stored settings, dependencies and Git references, artifact hashes and completion manifests. Each pipeline supplies only its own results and metadata.
- `data` retrieves and checks official market, interconnector, demand, generation, weather and fuel data without importing analytical code. `data/http.py` controls HTTPS spacing, timeouts and retries.
- `analytics` provides the shared frame of validated market observations, factors and exploratory summaries.
- `forecasting` handles chronological features, models, the daily state point-cloud features used in the initial comparison, and evaluation. `forward.py` freezes confirmatory designs and enforces one-time scoring.
- `topology` defines separate contracts for 4 applications with different inputs and filtrations. Only daily curve PH summaries pass to the dedicated incremental forecasting study. `topology/pipeline.py` orders the calculations, while `topology/artifacts.py` defines tabular outputs, summaries and persistence.
- `risk` converts market factors into losses, runs rolling tests and generates next-day price curves.
- `studies` combines public interfaces under fixed conditions, as in the 9-area comparison. It contains no individual algorithms.
- `warehouse` handles storage, aggregation, catalogs and read-only previews. Only differences between the public and local profiles pass to the common build in `pipeline.py`.
- `experiments` classifies runs as complete, incomplete or corrupt and indexes settings and finite numerical metrics without importing domain models. `pruning.py` plans cleanup of completed runs while protecting public references and the latest versions.
- `presentation` reads only recorded public results and data eligibility documentation. It has no acquisition or analysis dependencies. Separate modules generate public figures for market EDA, market states, forecasts, fundamentals, risk and TDA because their inputs and reasons for change differ. `figure_style.py` defines Matplotlib conventions, `figure_output.py` handles SVG export and accessibility, and `figures.py` coordinates batch generation only. `fundamental_value_models.py` validates the fixed JSON for incremental fundamentals figures, which `figure_fundamental_value.py` draws. `figure_overview.py` directly constructs the conceptual analysis flow as an SVG without data coordinates. `builder.py` bundles Plotly assets with the site. Dedicated JavaScript handles interaction for the 9-area comparison.

Tests enforce these dependencies. The root `cli.py` contains only command registration and shared exception handling. Each package implements its own commands.

## Adding models

New methods should use existing market factors and chronological evaluation periods. Save input versions, estimation and test dates, features, missing-data treatment, random seeds and comparators with the results.

Extract shared code once at least 2 implementations follow the same pattern. A possible future use alone does not justify a base class or empty interface.

`runner.py` invokes Ridge, LightGBM and MLP and switches feature settings for standard studies, 9-area comparisons and multiple-origin comparisons. `models.py` implements linear regression and gradient boosting. `neural.py` defines the MLP architecture and prediction interface. `neural_training.py` handles training-only standardization, pinball loss, early stopping and optimization. All areas and origins use the same model implementations without separate candidate branches for each comparison.

## Module boundaries and comments

Line count is a weak signal of complexity. It does not determine acceptance. Fewer than 300 lines is typical and 300–500 lines is acceptable for a cohesive module. Above 500 lines, check whether reasons for change, branching, state or dependencies have grown and weigh them against the extra navigation a split would require.

Split where responsibilities change independently, such as market data, warehouse, analytics, risk, presentation, external integration, persistence, standalone algorithms, dependencies, life cycles or tests. Keep equations near the data contracts needed to check times, units, information sets, objectives, constraints and evaluation periods. Avoid pass-through modules and single-use factories, interfaces or wrappers solely to shorten files. Review findings need evidence of coupling, cycles, testing difficulty, duplicated invariants or the impact of a change beyond line count.

Document modules, classes and production functions. Use comments to explain decisions the code cannot show, such as time and unit conventions, safeguards against leakage and reasons for selecting formulas. See the [Python instructions](../../AGENTS.md#python) for documentation requirements and checks.

## Reviewing the module structure

Review responsibilities before and after each implementation as part of the code change. Check the need for a new directory or module before creating one.

1. Before editing, identify the responsible package and module, direct dependencies and callers. For each proposed module, explain which independent reasons for change would otherwise coexist.
2. After implementation, examine the Git diff and surrounding tree. Classify the changed and adjacent modules.
   - `KEEP` applies when responsibilities and reasons for change are cohesive and align with dependencies, data contracts and test boundaries.
   - `MOVE` applies when a cohesive responsibility belongs to another package or violates the dependency direction.
   - `MERGE` applies when the cost of reading separate modules outweighs the benefit, as with a forwarding module, a thin wrapper with one caller or duplicate invariants.
   - `SPLIT` applies when independent responsibilities, external dependencies, persistence, algorithms, life cycles or test boundaries make it impossible to localize a change or invariant.
3. For `MOVE`, `MERGE` or `SPLIT`, restructure within the requested scope and reassess. For migrations too broad to complete safely, document the concrete problem, reason for deferral and where to track it.
4. Align imports, public interfaces, configuration, documentation and tests. Run Ruff, mypy, pytest and the package build.
5. Briefly record the scope, final decision and reasons for keeping or changing the structure in the completion report or pull request.

For local changes, check the edited module, its direct dependencies and callers. For new packages, cross-package changes or shared-layer changes, inspect the affected packages throughout the dependency chain. Use size to identify candidates for inspection. Size alone never justifies `MOVE`, `MERGE` or `SPLIT`.

### Abstraction checklist

A useful abstraction allows a specification change to be made in one place. Reducing file count is incidental. Alongside the current diff, identify exactly which files would require editing the next time the same domain requirement changed.

1. **Terms and invariants.** Define area identifiers, units, times, column names, equations, defaults and model lists once. Put shared definitions in the lowest common layer allowed by the dependencies.
2. **Execution paths.** Pass explicit conditions to a shared implementation when different studies use the same models or algorithms. Avoid duplicating argument assembly, branching or output formatting in each study.
3. **Run life cycle.** Share run IDs, timestamps, hashes, manifests, atomic publication and other guarantees common to all runs. Keep study-specific metadata and decisions within the study.
4. **Calculations and side effects.** Separate pure calculations, retrieval, persistence and presentation where they change or require testing independently. Keep a pipeline that controls execution order independent of artifact code that formats tables or writes files.
5. **Deliberate duplication of contracts.** Public artifacts and presentation code may need to validate schemas at the trust boundary instead of importing upstream internal types. Record the local validation responsibility and the dependency this avoids to distinguish it from accidental duplication.
6. **Evidence for abstraction.** Require at least 2 current uses or an invariant shared by multiple runs. Avoid base classes, factories, empty interfaces and argument-forwarding wrappers justified only by hypothetical uses.
7. **Test boundaries.** Test shared definitions and life cycles as common contracts. At each caller, cover only the study-specific inputs, branches and artifacts without replicating tests of the shared behavior.

Consider `MERGE` or `MOVE` when a single specification change would require editing the same enumeration, formula, default or branch in 2 or more places. Consider `SPLIT` for independently changing computation and persistence. Choose `KEEP` and document why validation at different trust boundaries or similar calculations with different mathematical meanings must stay separate. Similar names or code shapes alone do not justify abstraction.

## SQL

Follow the [SQL style guide](../reference/sql-style.md) for embedded SQL. Bind values to placeholders and never concatenate them into query strings.
