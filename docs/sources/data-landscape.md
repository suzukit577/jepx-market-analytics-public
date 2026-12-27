# Public data and their analytical uses

[日本語](../ja/sources/data-landscape.md) · [Documentation](../README.md)

Updated 2026-10-13

This document maps the public data selected for JEPX analysis to price formation, day-ahead forecasts, market risk and forward structure. Consult the [data inventory](data-intake-inventory.md) for retrieved files, fields and historical limits, and [Data sources and eligibility](data-sources.en.md) for terms of use.

## Selection criteria

Use data accessible from official providers without payment, authentication or circumvention of access controls, where findings can be published with attribution and disclosure of processing. Save original bytes and SHA-256 hashes and keep original files out of Git.

Check 4 conditions independently. Can the data be retrieved? Can past values be searched? Can the original vintage be reconstructed? Was it available at the forecast origin? Final-only observations and plans can support retrospective analysis but cannot be inserted into historical day-ahead forecasts. If a current-day page returns only the latest state, accumulate timestamped snapshots prospectively.

## Data by research question

| Data | Price formation | Day-ahead forecast | Market risk | Forward structure |
| --- | --- | --- | --- | --- |
| JEPX day-ahead prices and volumes | Auction outcomes | Targets and historical lags | Price factors and losses | Spot reference |
| Bid curves and price sensitivity | Curve shape and hypothetical responses | Excluded without verifiable historical vintages | Thin markets and spike conditions | Outside scope |
| Intraday market | Price adjustment after the spot auction | Excluded from D−1 inputs | Liquidity near delivery | Outside scope |
| Forwards, indirect transmission rights and baseload | Outside scope | Outside scope | Demand for hedging area spreads | Contract period, liquidity and convergence |
| OCCTO demand, supply capability and reserve margin | Supply tightness | Snapshots with verified release times | Conditional losses | Outside scope |
| HJKS outages, OCCTO flows, grid capacity, maintenance and failures | Market separation and reduced capacity | Archived schedules preceding the deadline | Area spreads and tail conditions | Context for transmission rights |
| Generation and curtailment | Supply mix and surplus | Lagged observations only | Low and negative price states | Outside scope |
| Weather observations and forecasts | External drivers of demand and renewable generation | Published forecasts and lagged observations | Seasonal and tight-supply conditions | Outside scope |
| Fuel imports and market calendar | Monthly context and calendar conditions | Only calendar facts known in advance | Seasonal conditions | Delivery day definitions |

## JEPX markets

Annual [JEPX](https://www.jepx.jp/) CSVs were retrieved from the first published year for day-ahead trading, daily indices, price sensitivity, intraday trading, forwards, indirect transmission rights, baseload, FIT/FIP series and non-fossil value. Daily CSVs of bid curves and market splitting areas begin on 2022-06-01.

The day-ahead market provides half-hour system and 9 area prices, bid volumes and cleared quantities. Price sensitivity is the hypothetical system price after adding a prescribed MW quantity to actual bids as a sell order at 0.01 yen/kWh or a buy order at 999 yen/kWh and clearing again. It represents neither a real execution nor a continuous derivative.

Bid curves report cumulative sell and buy MW at each price and the split area sequence number. Preserve monotonicity, multiple rows at the same price and the correspondence between system and split curves. Avoid interpolating an order book of individual bids.

The intraday CSV gives opening, high, low, closing and average prices, cleared volume and trade count by delivery interval. Without timestamps for individual trades it cannot support second- or minute-level microstructure analysis.

Forward records contain contract, delivery start and end, trade prices, counts and volumes. Distinguish the no-trade marker `-` from a zero price or volume. Indirect transmission rights are separate contracts with a direction and period. Their prices differ conceptually from spot spreads. Baseload and non-fossil value also have distinct trading frequencies and contract definitions. Avoid direct joins to half-hour spot prices.

## OCCTO supply, demand and grid data

Use [OCCTO grid information services](https://www.occto.or.jp/institution/keitoujouhou/) for demand outlooks and observations, reserve margins, internal trunk networks, maintenance outages, failures, renewable curtailment and adjustment charge indices across 10 areas. Also retrieve 2-day-ahead, day-ahead and same-day capacity plans and trading suspensions for 13 interconnectors and fences, and generation by unit for 10 areas and 9 fuel types.

Supply and demand outlooks have preparation and target dates. Without the time of preparation, availability by the JEPX day-ahead deadline remains uncertain. Retain all searchable 2-day-ahead and day-ahead reserve margins. Same-day reserve margins, internal same-day transmission capacity, same-day adjustment indices and one-hour-ahead trading suspensions ignore past date requests and return only current values. Save them solely as retrieval-time snapshots.

Interconnector capacity plans are prospective, while actual 5-minute flows are retrospective. Even when both contain operating capacity or scheduled flows, preserve separate relations because timing and revision states differ. Retrieve actual flows for all 13 boundaries starting at the official search limit of 2025-04-01. For half-hour price comparisons aggregate groups of 6 observations without filling gaps.

For internal trunk lines, store separately the same-day operating capacity at retrieval, historical operating capacity and forecast flow by target date, and measured half-hour flows. Use them to describe days with tight internal constraints retrospectively. A facility’s flow alone cannot establish the cause of an area price.

Reported unit generation generally covers eligible facilities of at least 100 MW and omits other generation. Aggregate by fuel and area to describe supply mix. Do not evaluate named plants’ profitability. Preserve blanks separately from zero output during outages.

## Weather, fuel and calendars

Retrieve hourly temperature, average wind speed, sunshine duration, global solar radiation and quality information from the [Japan Meteorological Agency](https://www.jma.go.jp/jma/kishou/info/coment.html) for Sapporo, Sendai, Tokyo, Nagoya, Kanazawa, Osaka, Hiroshima, Takamatsu, Fukuoka and Naha. Each station represents a location. It does not measure population-weighted weather across an entire electricity area.

Save prefectural weather forecast JSON for representative zones in 10 areas with the same issue time. Earlier short-range vintages cannot be reconstructed, so use the archive only for prospective evaluation. Never copy a current forecast to earlier dates or substitute reforecasts for forecasts as issued.

Divide national import value by quantity for coal, crude oil and LNG in Ministry of Finance trade statistics to obtain monthly CIF unit value proxies. They differ from fuel spot prices, energy-adjusted prices and plant-specific costs. Monthly publication delays preclude direct day-ahead use.

The forecast calendar combines Cabinet Office holidays and delivery exclusions for daytime forwards from JEPX annual schedules. Keep JEPX-specific other exclusions separate from holidays. A forward exclusion implies no spot market closure.

## Data excluded under current terms

Terms for publishing derived imbalance charge results are uncertain. Automated bulk collection from the balancing market requires prior consent. Continuous JPX/JSCC electricity futures history is paid. Respect official restrictions on automated retrieval of LNG stocks for power generation. Exclude these data under the current public, free and reproducible acquisition conditions.

Electricity statistics, FIT/FIP deployment, capacity markets and electricity trading reports can supply long-term institutional and capacity context. The 4 research objectives do not require them directly. Omit statistics without a defined link to prices, volumes, constraints or information timing from the standard Raw archive.

## Interpretation limits

Broader coverage does not turn correlations into causal effects, unit exposure into a real firm’s profit and loss, JEPX forwards into financial futures or observed outcomes into prior information. New Raw files leave existing results unchanged. Establish Silver contracts, timing and chronological evaluation in a separate change before using the new data.
