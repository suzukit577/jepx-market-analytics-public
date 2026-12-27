# ADR 0002 – An outside observer’s perspective and criteria for public data

[日本語](../ja/adr/0002-observer-viewpoint-and-data-eligibility.md) · [Documentation](../README.md)

Date 2026-10-04

Status accepted

## Context

Public market data alone cannot establish an operator’s demand, generation, costs, contracts, operating constraints or hedges. Estimates of VaR or earnings based on assumptions about these inputs would mix public observations with a hypothetical operator profile.

Free access to a website does not necessarily permit publication of derived results. An independent project needs to establish both ongoing access and permission to publish its findings.

## Decision

Study publicly observable prices, volumes, area spreads, outages, supply and demand, grid conditions and weather from outside market participants’ businesses. Exclude estimates of individual profit, loss and hedge effectiveness.

A 1 MWh purchase converts price changes into yen for comparing methods. The benchmark gives no estimate of a particular operator’s VaR or earnings.

Include data only if an official channel provides free access without authentication, the input version can be recorded and the terms permit publishing derived results subject to requirements such as attribution. If public use requires permission, exclude the data from published results even when a downloader exists.

## Terminology

An exposure-independent market factor analysis by itself says nothing about forwards or future outcomes.

- Forward analysis requires a price history with contracts, trading dates, delivery periods, time to maturity and liquidity.
- Forecasts may use only information published by the forecast origin.
- Earnings at Risk requires quantities, revenue, costs, contracts and hedges in addition to prices.

## Consequences

- State the perspective and meaning of 1 MWh in the README and reports.
- Document terms of access and public use for each source.
- Exclude Tokyo supply and demand from public results until permission or an alternative source is confirmed.
- Explain VaR and expected shortfall separately from the model used to construct the loss distribution.
- Design forward and operator earnings models as separate studies if the required observations become available.
