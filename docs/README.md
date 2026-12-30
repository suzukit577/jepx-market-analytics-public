# Documentation

[日本語](ja/index.md) · [Overview](../README.md) · [Methods](design/methods.md) · [Results](results/findings.md)

Use the [repository map](overview/repository-map.md) to trace the inputs, calculations and saved results for each analysis. See [scope and assumptions](overview/project.md#project-structure) for the types of analysis and their limits. The reports in `results/` give numerical results under specified conditions.

## Where to start

| Purpose | Document |
| --- | --- |
| Goals, inputs, processing and outputs | [Repository map](overview/repository-map.md) |
| Research question, chapter outline, perspective and scope | [Scope and assumptions](overview/project.md) |
| Sequence, status and completion criteria for the main study and ongoing collection | [Evaluation roadmap](reference/roadmap.md#next-evaluations) |
| Follow the main findings to individual reports | [Analysis results](results/README.md) |
| Set up the environment and rerun the analyses | [Run guide](guides/getting-started.md) |

## Data infrastructure

| Topic | Document |
| --- | --- |
| Eligibility decisions and reasons for including or excluding each source | [Data sources](sources/data-sources.en.md) |
| Role and coverage of public data | [Public data and their uses](sources/data-landscape.md) |
| Coverage, definitions, timing and quality requirements by use case | [Input coverage and definitions](sources/data-intake-inventory.md) |
| Definitions of holidays and delivery dates for JEPX daytime forwards | [Market calendar](design/market-calendar.md) |
| Processing from Raw to Gold | [Medallion architecture](design/medallion-architecture.md) |
| Entity relationships, granularity, logical keys and joins in Gold | [Gold data model](design/gold-data-model.md) |
| Run artifacts, hashes and search index | [Experiment tracking](design/experiment-management.md) |
| DuckDB schema and row counts | [Core catalog](results/data-catalog-v1.en.md) and [fundamentals catalog](results/fundamentals-data-catalog-v1.en.md) |
| Updates, completion checks and recovery | [Operations guide](guides/operations.md) |
| Test data contracts, repeat runs and storage failures with synthetic inputs | [Data engineering practice](guides/data-engineering-practice.md) |

## Market analysis

Start with the [analysis design](design/analysis-design.md), then explore [market statistics](results/market-eda-v1.md), [price sensitivity](results/price-sensitivity-v1.md), the [nine-area comparison](results/area-comparison-v1.md) and [interconnectors and market conditions](results/interconnector-market-state-v1.md).

## Forecast evaluation

The [forecast methodology](design/forecast-methodology.md) and [evaluation design](design/evaluation-design.md) specify the methods and information available at forecast time. Reports cover [nine areas](results/area-comparison-v1.md), a [fixed split for Tokyo](results/price-forecast-v1.md), [rolling origins in Tokyo](results/price-forecast-rolling-v1.md) and [additional features](results/price-forecast-fundamentals-v1.md).

## Risk evaluation

See the [risk methodology](design/risk-methodology.md) for formulas and loss definitions and the [evaluation design](design/evaluation-design.md) for decision rules. Results cover the [baseline](results/risk-baseline-v1.md), [VaR backtest](results/risk-backtest-v1.md) and [day-ahead curve scenarios v3](results/path-risk-v3.md).

## Additional analyses

| Subject | Method | Results |
| --- | --- | --- |
| Public fundamentals | [Analysis design](design/analysis-design.md#fundamentals) | [Exploratory analysis](results/fundamentals-eda-v1.md) and [feature comparison](results/price-forecast-fundamentals-v1.md) |
| Persistent Homology | [PH methodology](design/topology-methodology.md) | [Topological data analysis](results/market-topology-v1.md) |

## Implementation, presentation and conventions

See the [working instructions](../AGENTS.md), [review policy](../REVIEW.md) and [Claude Code review procedure](../CLAUDE.md).

| Topic | Document |
| --- | --- |
| Packages, dependency direction and module boundaries | [Architecture](design/architecture.md) |
| How settings and commands correspond to published results | [Configuration index](../configs/README.md) |
| Static site | [Dashboard](design/dashboard.md) |
| Conventions for static charts | [Visualization style](reference/visualization-style.md) |
| Decisions in effect | [Decision log](reference/decisions.md) |
| Further evaluation | [Evaluation roadmap](reference/roadmap.md) |
| Development before publication | [Project history](PROJECT_HISTORY.md) |
| How to update the documentation | [Documentation guidelines](reference/documentation.md) |

Record major decisions in `adr/` and current specifications in `design/`. Each report in `results/` gives the numerical results for its stated conditions.
