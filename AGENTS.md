# Working on JEPX Market Analytics

[日本語](docs/ja/AGENTS.md) · [Documentation](docs/README.md) · [Review policy](REVIEW.md)

## Before you start

Read the [scope and assumptions](docs/overview/project.md), [analysis design](docs/design/analysis-design.md), [decision index](docs/reference/decisions.md), [roadmap](docs/reference/roadmap.md) and [review policy](REVIEW.md). For the area you change, consult the [implementation](docs/design/architecture.md), [medallion architecture](docs/design/medallion-architecture.md), [risk measures](docs/design/risk-methodology.md) and [data guide](data/README.md). Follow the [SQL style guide](docs/reference/sql-style.md) for SQL and the [documentation guide](docs/reference/documentation.md) for writing.

Follow the user's latest explicit instructions. Distinguish proposed work from implemented behavior. If a decision changes, update the relevant design documents, decision index and roadmap in the same change.

## Implementation

Apply the [pinned Karpathy Guidelines](https://github.com/multica-ai/andrej-karpathy-skills/blob/64723a49ea6117894304eb491f0d32a60570bf45/skills/karpathy-guidelines/SKILL.md) without copying their text. Prefer `.yml` for YAML. Use the filename a tool expects, including `.pre-commit-config.yaml`.

1. Check assumptions, plausible interpretations and trade-offs before coding.
2. Choose the simplest implementation that meets the request. Introduce abstractions only for a current need.
3. Limit changes to the request and remove code the change makes obsolete.
4. Check acceptance criteria and report verified behavior and gaps.

For each code change, [review the module structure](docs/design/architecture.md#reviewing-the-module-structure). Check placement and dependency direction before editing. Afterwards, classify the changed modules and their neighbors as `KEEP`, `MOVE`, `MERGE` or `SPLIT`. Use the [abstraction checklist](docs/design/architecture.md#abstraction-checklist) to identify repeated reasons to change, invariants and definitions. If restructuring is warranted, do it and reassess before verification and commit. Report the decision, rationale, definitions consolidated and where they live, or boundaries deliberately kept separate.

## Publication and local information

- Track only information needed to understand and reproduce the public analysis. Keep personal instructions, local filenames, absolute paths and internal tool settings out of Git.
- Exclude secrets, private data, conversations and unapproved employer or client details from code, artifacts, logs and documents. Inspect the staged diff for these, credentials and personal identifiers before committing.
- Keep private external material and local settings out of tracked files and implementation decisions. Check external ideas against code, public data, contracts, DuckDB schemas, tests and design documents.

## Cross-agent review

Codex implements changes, Claude Code reviews independently and the user makes final decisions. Base the review on requirements, repository contents, the Git diff and tests. Follow [the review policy](REVIEW.md) and leave project files unchanged unless explicitly asked to fix them. Codex checks each finding against requirements and repository evidence and records `VALID`, `PARTIALLY_VALID` or `INVALID`.

Track `AGENTS.md`, `CLAUDE.md` and `REVIEW.md` as shared instructions. Exclude personal additions, settings and handoffs through generic ignore patterns. Keep their specific names and contents private. Check data sources, acquisition terms, licenses, raw and derived data, results, Git history and agent configuration as well as code before publication. Exclude assets with unresolved terms.

## Scope of analysis

Use JEPX and related public data to study market structure, price spreads, market states and distribution tails. Keep formulas, inputs and run conditions traceable in this unofficial, independent analysis. Study observable market factors without inferring any participant's private positions or profit and loss.

Label 1 MWh as a unit-exposure benchmark. It cannot establish a participant's VaR, earnings or hedge effectiveness. Compare statistical, financial engineering, econometric and machine learning methods on the same data in chronological order. Consider LLMs, additional interfaces, distributed processing, C++ or cloud services when a specific use case or performance issue warrants them.

## Data and analysis

- Distinguish delivery, retrieval, publication and analysis times. Use only information available before the forecast origin in forecasts and conditional models. Record unverified publication times as assumptions and keep them distinct from observations.
- Preserve downloaded bytes for reproducible transformations. Keep raw market data, DuckDB files and run artifacts out of Git.
- Prefer official APIs, then official downloads. Limit page retrieval to what is necessary and permitted. Respect terms, robots.txt and rate limits. Never circumvent authentication, CAPTCHAs or access controls.
- Publish results only when the terms permit publication with source and processing details. Obtain permission first if use is private or the terms are unclear. Consult the user before subscribing to or paying for APIs or data.
- Compare complex models against simple baselines on identical chronological splits. Avoid random K-fold validation for time series. Report synthetic tests separately from market performance.
- JEPX price sensitivity describes a hypothetical price response to a volume change. In risk calculations, `weights_mwh` gives linear exposure coefficients. Reserve Greeks for partial derivatives of derivative valuations with respect to price, volatility, time or other inputs.
- Call parameter perturbations for robustness checks sensitivity analysis. State in mathematical documents that the market factor difference $\Delta\mathbf f_t$ is distinct from the Greek Delta.

## Data pipeline changes

For acquisition, transformation or warehouse updates, start with the [data engineering guide](docs/guides/data-engineering-practice.md), relevant contracts and tests. Distinguish rerunning fixed inputs from adopting corrections. Test changes to quality criteria, preservation of earlier versions, partial failure, blocked reads and recovery with synthetic inputs. Update designs for design changes and operational guides for new procedures. Keep full rebuilds unless there is a practical reason for incremental processing.

## Python

- Put runtime code under `src/jepx_market_analytics/`. Follow the [dependency rules](docs/design/architecture.md#dependency-direction) for `core`, `data`, `warehouse`, `analytics`, `forecasting`, `topology`, `risk` and `presentation`. Reserve `scripts/` for audits, documentation generation and repository maintenance independent of the package.
- Treat length as a weak indicator of complexity. Modules under 300 lines are typical. Cohesive modules of 300–500 lines are acceptable. At 500–700 lines, review growing responsibilities, branches, state and dependencies. At 700–1000, weigh natural boundaries against navigation costs. Over 1000, consider splitting unless a single algorithm, generated code, declarative data or another specific reason justifies keeping the module intact.
- Split along distinct reasons to change, such as market data, warehousing, analytics, risk, presentation, external integrations, persistence, algorithms, dependencies, lifecycles or tests. Keep time and unit conventions, information sets, formulas and their implementations close together. Avoid pass-through modules and single-use factories, interfaces and wrappers. Length alone cannot justify a finding.
- Before adding a module or directory, explain why the work falls outside existing responsibilities. Review the whole package for cross-cutting changes, or the affected modules, direct dependencies and callers for local changes.
- Use type hints, explicit configuration, logging, input validation and specific errors. Test data boundaries, unit conversions, chronology and calculations. Run Ruff, mypy, pytest and a package build after implementation. Track `uv.lock` and use locked dependencies for CI and hooks.
- Document modules, classes and production functions. Only test functions with self-explanatory names can omit docstrings. Explain time boundaries, information availability, formulas, assumptions and decisions. Avoid line-by-line narration and stale comments.
- The target language for docstrings and comments is English. During migration, `tests/unit/test_code_language.py` still requires Japanese text without a final Japanese full stop. Update that check with the corresponding source and tests. Keep coverage of missing docstrings and the exemptions for tool directives.

## SQL

Assign SQL to a named `query` variable before calling `execute` or `executemany`. Bind values with `?` placeholders. Start clauses on separate lines and align expressions vertically with leading commas. Include `ASC` or `DESC` in `ORDER BY` and a final semicolon. See the [SQL style guide](docs/reference/sql-style.md) for formatting and checks.

## Documentation

- Describe this independent work as a project, analysis, implementation or system. Reserve `product` for domain terms such as electricity market products and formal external names.
- Aim for a README of at most 130 lines covering the subject, representative findings, implementation, reproduction and limitations. Assign each document one role from `overview`, `design`, `guides`, `results`, `sources`, `adr` or `reference`. Use Arabic numerals for quantities, order, state counts, dimensions and method counts. Preserve official names, idioms and quotations.
- Put specifications in design documents, calculated values in the relevant reports, important decisions in ADRs and planned work in the roadmap. Document runs with fixed conditions in results. Link to the relevant section elsewhere.
- Write inline TeX as `$...$` and display equations in GitHub-compatible `math` fences. Define symbols on first use. Where interpretation depends on index sets, vector or matrix dimensions or probability ranges, specify them using `\in`, `\subseteq`, maps or set definitions. Avoid redundant domains and unsupported macros. Use `\text` for terms and abbreviations in place of `\operatorname`.
- Write technical reports with concrete subjects, inputs, reasons, observations and limits. Explain how goals, assumptions, methods, results and limitations fit together, why each choice matters and what the results support. Avoid vague assessments, conversational headings, feature inventories and unnecessary English in Japanese prose. Omit credentials, personal data and local absolute paths.

## Readability and Japanese prose

Lead with English and cross-link Japanese editions. Compare conditions, values and limitations. Distinguish input versions, configuration files and run results. Identify what to consult and edit, how to propagate changes and how to resolve discrepancies. Mark unverified procedures explicitly.

Apply this review to data collection, DuckDB, time series, forecasting, risk and reports. Preserve publication times and the information set at each forecast origin. Distinguish observations from assumptions.

### Code review

- Use names and descriptions that distinguish fetching, storing and aggregating, the four timestamps, MW, MWh and kWh, and the three sensitivity concepts above.
- Check types, callers, callees, specifications and tests before reporting misleading names or redundant checks. Validate external data, missing values, revisions, time, units and DuckDB row granularity at runtime. Never silently treat missing values as zero or valid observations.
- Report unknown reasons for thresholds, caps, retries and fallbacks without inventing explanations.
- Check names, comments, test descriptions and complex expressions against behavior. Review branches, variable lifetimes, responsibility boundaries and test setup as needed. Keep clear short expressions and guards.
- Avoid repeating formatter, lint and type diagnostics. During review keep code unchanged and identify the evidence and likely failure or misunderstanding. Put unknowns under `Areas not verified` and preferences under optional suggestions.

### Editing Japanese

Preserve claims, conditions, exceptions, negation, quantities, order, comparisons, certainty and tense. Keep permission, ability, obligation and guarantee distinct. Distinguish completed, current and planned behavior.

Avoid inventing actors, causes, owners, values or intentions. Explain inputs, operations, outputs and conditions concretely. Report unresolved questions outside the reader-facing text. Keep established terms, equations, identifiers, quotations, register, required headings, meaningful punctuation, reasoning, derivations, examples and constraints. Avoid mechanical substitutions and sentence-length targets.

Compare the revised text with the original, supporting material and diff. Check links and headings. Preserve local formatting and comment conventions and the scope of verified guarantees.

See the [readability article](https://qiita.com/ZHAOJIAYI/items/cac18ca08732455c0f7d) and [pinned yomiyasu 2.5.0 revision](https://github.com/nanaism/yomiyasu/blob/8394e099486aaa2e28cf89992e46f5ebe5ed839d/skills/yomiyasu/SKILL.md). Review upstream changes before adoption. Keep external scripts, permissions and full skill text out of this project.

### Before finishing

Review only your changes and draft answer once in this session for readability and preservation of meaning. Leave other work untouched. Make no changes during review-only or planning tasks. This check cannot establish independent review or automatic semantic equivalence. Do not call another AI or external service, read conversations, raw market data or private information, or request another pass on re-entry. Record local setup and activation for each agent in the local handoff.

## Explaining decisions

Before substantial changes, record the purpose, exclusions, expected behavior, failures and acceptance criteria in the existing specification, issue or work record. Investigate available evidence and ask only about consequential unresolved choices, giving a recommendation and impact.

Lead from the [scope](docs/overview/project.md) through [design](docs/design/analysis-design.md), [decisions](docs/reference/decisions.md) and [implementation](docs/design/architecture.md) to the relevant code and tests. Link to detailed procedures. Give each major decision a heading or ID, rationale, alternatives, conditions and supported consequences. Trace information at the forecast origin, delivery and publication times, units, row granularity, baselines, evaluation periods and limits of the results. Leave undocumented reasons unverified.

Identify files and checks in the plan. Compare actual changes with that plan, update explanations with the implementation and report limitations. Help the owner explain the design without assuming understanding. Keep small changes brief. Avoid imposing HTML, long plans, extra hierarchies or fixed review counts. Preserve independent review, permission, publication and commit requirements. Do not automatically add agents or external skills. See [the article on understanding AI-assisted development](https://zenn.dev/avaintelligence/articles/dont-outsource-understanding-to-ai).

## Browser and runtime

Prefer React and TypeScript with explicit API contracts for interactive pages. Evaluate the existing design, user actions, state, figures, tables, failures, checks and deployment before choosing a UI. Do not choose Streamlit by default or base this choice on ease of prototyping alone. Document APIs and necessary persistence without adding unneeded databases or cloud services.

Follow Modern Web Guidance and check types, API contracts, builds and real browser interactions and layout. Compare the analysis code, CLI, saved outputs and static interactive Plotly dashboard. Preserve the static design without a REST API and keep DuckDB, time, unit and information-set contracts intact. Ensure that data retrieval, updates and analysis remain reproducible locally.
