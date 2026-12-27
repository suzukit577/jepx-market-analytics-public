# Documentation guide

[日本語](../ja/reference/documentation.md) · [Documentation](../README.md)

Link the English overview to the methods and principal findings. The [Japanese README](../ja/README.md) leads to details of market rules, sources and individual reports.

Updated 2026-10-13

Organize public documentation by what readers need to find and what changes together.

| Directory | Contents |
| --- | --- |
| `overview/` | Goals, scope, mapping of inputs to processing and outputs, data flow |
| `design/` | Implemented technical specifications and mathematical definitions |
| `guides/` | Setup and execution |
| `results/` | Results under fixed conditions and limits on interpretation |
| `assets/` | Static figures generated from recorded results for use in public documents |
| `sources/` | Providers, terms of use and assessments of candidate data |
| `adr/` | Significant decisions, rationale and alternatives considered |
| `reference/` | Decision log, roadmap and conventions |
| `ja/` | Japanese documentation, with a [project overview](../ja/README.md) and [documentation index](../ja/index.md) |

Keep the language links near the start of each document. Most Japanese pages follow the same directory structure under `docs/ja/`. The dashboard reads the Japanese tables in `sources/data-sources.md`, and the two generated catalogs remain in `results/data-catalog-v1.md` and `results/fundamentals-data-catalog-v1.md`. Keep the English translations of these 3 files alongside them with the suffix `.en.md`.

Keep only 2 Markdown files directly under `docs/`. Use `README.md` as the entry point and `PROJECT_HISTORY.md` to summarize changes before publication.

Aim for a README of at most 130 lines. Lead with the scope, findings and links to details. Place equations, complete metric sets, run IDs, hashes and detailed caveats in design documents and individual reports. Keep `results/README.md` a short index without reproducing full numerical tables. Update numerical values in the relevant result report and specifications in the corresponding design document. Link to those locations elsewhere.

Maintain `overview/repository-map.md` as the mapping from project goals and inputs to core computations, public outputs, code and artifacts. Update it alongside new analyses, changes to major inputs or destinations, and changes to package boundaries. Link to reports for numbers.

Start each individual analysis report with a section titled `How to read this analysis`. Present **Purpose**, **Question**, **Measures** and **Scope of the conclusion** in that order. The last entry must state both the supported findings and any limits on causal claims, generalization or adoption. This structure excludes result indexes and data catalogs describing inputs or columns.

When making a change, check the corresponding documents.

- For commands, check `guides/`.
- For study scope or applicability, check `overview/` and the decision log.
- For implementation details or equations, check `design/`.
- For new recorded results, check the relevant report in `results/` and the index.
- For new analyses, inputs, output destinations or major packages, update `overview/repository-map.md`.
- For moved documents, check incoming links, `docs/README.md` and documentation tests.

Preserve accepted ADRs and historical results under their original conditions. Record superseding decisions or results separately and link the versions.

Use TeX with `$...$` inline and GitHub-compatible `math` fences for displays. Define symbols on first use. Where index sets, vector and matrix dimensions or probability ranges affect interpretation, give them explicitly with `\in`, `\subseteq`, mappings or set definitions. Use GitHub-supported macros and `\text` for terms and abbreviations inside equations.

Keep technical terms and explain them plainly on first use. Give each paragraph one main point and proceed from purpose to inputs, methods, results and limitations. Avoid feature inventories, promotional language and repetition. Distinguish observations, assumptions, interpretations and plans.

Summaries should state the finding, give the minimum numerical evidence needed and close with what remains unsupported. Avoid narrating every number in a chart. Give priority to whether gains over baselines persist across dates and areas, whether probabilities remain calibrated out of sample and how readers can use the results. Rankings alone are insufficient.

Open methods documents with the question, inputs, central calculation, outputs and criteria for improvement or misfit. Explain the question each equation answers before displaying it. Expand abbreviations and explain their meaning on first use. For statistical tests specify the null, rejection criteria and why failure to reject does not establish correctness.

Use Arabic numerals for quantities, order, numbers of states, dimensions and method counts. Preserve official names such as the JEPX day-ahead market name, idioms and quotations as written. Enclose code identifiers, settings and commands in backticks.
