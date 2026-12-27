# ADR 0005 – Focus on day-ahead forecasts and upside risk using public information

[日本語](../ja/adr/0005-analysis-story-and-prospective-validation.md) · [Documentation](../README.md)

Date 2026-11-15

Status accepted

## Context

The project has results for market structure, price forecasts, additional features and price curve scenarios. Separate evaluations of point forecasts and daily scenarios leave one question open. Does predicting prices more accurately also help quantify increases in purchase costs? The earlier roadmap listed research questions, candidate methods and extensions to time periods and exposures together.

Identify what the results establish and which experiments should follow. Keep collecting the versions of public information available at forecast time for future evaluation.

## Decision rationale

The main study asks how well public information available at forecast time predicts next-day electricity prices and captures the risk of higher purchase costs.

1. The chapters cover market patterns and variability, forecasts using market history, additional information and representations, purchase cost increases, and the link between forecasts and scenarios.
2. Chapters 1–4 present existing findings and limitations. Chapter 5 addresses an untested combination. Start by combining point forecasts and price scenarios for Tokyo’s 48 next-day slots. Specify the method before evaluating it on an unused period, then test whether it transfers to other areas.
3. Retain 1 MWh per slot and measure the daily change in purchase costs relative to the same slots on the previous day. Keep the loss definition distinct from forecast error. Evaluate point forecasts, price distributions and the tail of cumulative loss separately.
4. Improvement, deterioration, inconclusive results and period dependence all answer the research question. Completing the study requires neither an improvement from combining methods nor a run of every candidate.
5. Ongoing collection is an engineering task that preserves data versions as of each forecast origin for future tests. Measure operational stability, repeatability, equivalence of results, recovery and cost.
6. Leave the market value of generation profiles, multi-day price surfaces, synthetic portfolios, forwards and derivatives for further study. Retain the five existing analysis categories to classify documents by purpose.

## Alternative structures

- A focus solely on incremental value for point forecasts would simplify the account of existing results but leave their relationship to price scenarios and rising purchase costs unexplained.
- Focusing solely on whether better point forecasts improve risk estimates would make the study depend heavily on an experiment yet to run.
- The chosen structure assesses information in both point and probabilistic forecasts. It connects existing results and further work to the same question.

## Consequences and documentation

[Scope and assumptions](../overview/project.md#research-questions) describes the research objective and chapters. The [evaluation roadmap](../reference/roadmap.md#next-evaluations) records the experiment sequence, progress and completion criteria.

When this decision was made, the combined experiment and ongoing collection of forecast inputs were both incomplete. Record candidate methods, including approaches based on residuals, and specify the method and evaluation conditions before implementation. Preserve the differences in objectives, the exploratory nature of the reanalysis and the pending daily OU reassessment in accounts of past results and decisions. For periods before collection began, distinguish versions that can be reconstructed from those never saved and no longer available.
