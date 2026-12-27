# ADR 0001 – Focus on public market data

[日本語](../ja/adr/0001-analysis-scope-and-real-data-boundary.md) · [Documentation](../README.md)

Date 2026-10-04

Status accepted

## Context

An independent project lacks continuous access to individual operators’ demand, generation, contracts and hedges. JEPX prices, bids, cleared volumes and area prices, along with public supply, demand, outage, interconnector and weather data, can be analyzed with explicit sources and terms of access.

Profit and loss estimates based on assumed private positions would depend heavily on those assumptions. Readers might mistake the results for an actual operator’s risk.

## Decision

Focus on public market data, including the system price, area spreads, bids, cleared volumes, generation outages, supply and demand. Compare calculations using price changes per MWh without estimating any participant’s profit or loss.

Start with historical simulation, variance–covariance and Gaussian Monte Carlo on the same loss series. Select more complex methods once chronological backtests reveal specific weaknesses.

## Alternatives considered

Assumed demand or generation could illustrate operator-level profit and loss. Such a calculation would go beyond published observations and shift the focus to justifying assumptions.

Some overseas markets publish detailed generation unit and bid data. The study starts with knowledge of the Japanese electricity market and public JEPX data. Other markets may provide comparisons later.

## Consequences

- Identify 1 MWh explicitly as the unit for comparing methods.
- Keep market factor calculations and position inputs in separate modules.
- Publish the observation period, input versions and calculation limits alongside the estimates.
- Limit initial runtime dependencies to DuckDB, NumPy and Pydantic.
