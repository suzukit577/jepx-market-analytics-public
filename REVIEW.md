# Code review policy

[日本語](docs/ja/REVIEW.md) · [Working instructions](AGENTS.md)

## Scope and inputs

Review JEPX Market Analytics independently against requirements, implementation, data provenance, statistical and risk calculations, SQL and publication limits. Leave project files unchanged during review.

Start with the requirements and acceptance criteria, the base and head revisions or Git diff, relevant designs, configuration, data sources and reports. Identify checks already run and what remains unverified.

## Review questions

1. **Requirements.** Do normal operation and failures match the request?
2. **Provenance.** Can the reader trace the provider, dataset, source URL, retrieval time, version and hash and distinguish raw and derived data?
3. **Time.** Do delivery, publication, retrieval and analysis times remain distinct? Do forecasts exclude future information and later revisions?
4. **Data contracts.** Check row granularity, keys, units, time zones and handling of missing values, duplicates, revisions and extreme prices.
5. **Statistics.** Do the population, target, window, baseline, validation, uncertainty and distributional assumptions support the claims?
6. **Risk and finance.** Check loss signs, currency, MW, MWh, kWh, VaR, Expected Shortfall, exposure, valuation dates and scenarios.
7. **Warehouse.** Follow the [SQL guide](docs/reference/sql-style.md). Check parameter binding, row granularity, join cardinality, transactions and Bronze, Silver and Gold responsibilities.
8. **Implementation.** Check Pydantic contracts, exceptions, file I/O, cleanup and numerical stability.
9. **Structure.** Follow the [module review](docs/design/architecture.md#reviewing-the-module-structure) and [abstraction checklist](docs/design/architecture.md#abstraction-checklist) for changed modules and their neighbors. Review responsibilities, reasons to change, dependency direction, data contracts, test boundaries and the choice of `KEEP`, `MOVE`, `MERGE` or `SPLIT`. For repeated terminology, formulas, defaults, model lists and artifact lifecycles, identify specific changes that would require synchronized edits and name the files. Length and resemblance alone are insufficient. Check who validates each repeated contract at a trust boundary.
10. **Tests.** Check expected results, boundaries, failures, revisions, time zones, units, SQL injection protection and regressions.
11. **Documentation.** Compare the README, configuration, run instructions, result reports and implementation.
12. **Scope.** Exclude unrelated features, refactoring, formatting and data artifacts.
13. **Privacy.** Look for credentials, personal and employer details, private positions and datasets, and local paths.

## Reruns and recovery

Use the [data engineering guide](docs/guides/data-engineering-practice.md) to check input versions and logical results, preservation of the previous version on quality failures, blocked reads during database and ledger changes, and consistency after republishing. Distinguish end-to-end coverage from publisher-only tests. Injected exceptions cannot establish behavior under forced termination, power loss, continuous service or cloud operation.

## Publication readiness

Apply these checks when publishing, releasing or adding external data, models, images or documents.

- Inventory code, raw and derived data, databases, models, results, notebook output, images, documents and agent settings separately.
- Check the original provider or author, URL, retrieval date, version, acquisition method, license or terms, attribution and redistribution conditions.
- Evaluate access, publication of derived results and redistribution of raw inputs separately. Follow links from the README to acquisition commands, storage locations, Git exclusions and the provider's terms.
- Check the tree, history, tags, releases and Git LFS for credentials, private data and restricted assets. Mark unresolved assets `Blocked／unknown` and exclude them from publication.

## Findings

Report ID, severity (`BLOCKER`, `MAJOR` or `MINOR`), file and line, category, problem, failure scenario, evidence, proposed direction and confidence. Summarize the overall assessment, requirements and tests checked, unverified areas and remaining uncertainty. Prioritize results, reproducibility, safety and publication eligibility over preferences.

## Review artifact

Claude Code saves each completed review to `.ai/reviews/current.md` even when it finds no defects. Complete the independent analysis using repository evidence, requirements, the Git diff and test results before reading prior artifacts.

Move any previous report to `.ai/reviews/archive/<YYYY-MM-DD-HHMM>.md` without relying on its contents. Record the review time, base and head or diff, requirements, documents and tests checked, summary, findings, gaps and residual uncertainty. Mark each finding `Codex validation: UNREVIEWED`.

Keep these temporary files local and untracked. Exclude credentials, personal absolute paths, private data and unnecessary source listings. Codex appends `VALID`, `PARTIALLY_VALID` or `INVALID`, evidence, response, verification and resolution commit. Record lasting decisions in architecture documents, decision records, specifications or tests.

## Verification

```sh
make validate-config
make validate-docs
make check
git diff --check
```

Codex classifies each finding and makes the smallest change that resolves the verified problem.

## Readability and accuracy

Follow [the editing guidelines](AGENTS.md#readability-and-japanese-prose) within existing scope and severity criteria. Explain how misleading names, comments or test descriptions can cause errors using the call path and specification. Separate uncertainties and style suggestions from findings.

Compare claims, conditions, negation, quantities, certainty, permissions, obligations, guarantees and tense with the original. Keep correctness, safety and numerical checks.

## Evidence for design decisions

Follow [the explanation guidelines](AGENTS.md#explaining-decisions). Trace the summary to reasons and evidence. Check information at forecast time, delivery and publication times, units, row granularity, baselines, evaluation periods and limitations against specifications, code and tests. Identify deviations from the plan, unsupported statements and untested work marked complete. Review the evidence independently of the explanation. Document length, missing diagrams or HTML and unanswered questions about understanding alone do not establish a defect.
