# Data inventory by research objective

[日本語](../ja/sources/data-intake-inventory.md) · [Documentation](../README.md)

Updated 2026-10-13

This inventory defines the inputs required for price formation, day-ahead forecasting, market risk and forward structure. It records the official vintages retrieved and their permitted uses. The order implies no retrieval priority or candidate ranking. See [Data sources and eligibility](data-sources.en.md) for usage decisions and [Analysis design](../design/analysis-design.md) for methods.

## Acquisition scope

The `public-data-archive-20261012` archive covers required data available through free, unauthenticated official channels under terms allowing publication of processed results. Keep original bytes outside Git. Pair each file with a record of retrieval time, dates, columns, row count, SHA-256, response headers and value definitions.

| Objective | Required observations | Official data | Status | Limits |
| --- | --- | --- | --- | --- |
| Price formation | Cleared prices and volumes, bid curves, splitting, grid capacity, demand and supply mix | JEPX day-ahead, sensitivity, bid curves and HJKS, OCCTO supply, demand and grid | Raw pinned | Use information known only after clearing for retrospective analysis |
| Day-ahead forecasting | Prior market history, calendar, demand and supply capability outlooks, grid plans and weather forecasts | JEPX lags, official market calendar, OCCTO 2-day-ahead and day-ahead snapshots, weather agency forecasts | Raw pinned | Exclude final vintages with unrecoverable release times from historical D−1 inputs |
| Market risk | 9 area prices, curve depth, interconnector constraints, tightness, failures and curtailment | JEPX day-ahead, sensitivity, bid curves and HJKS, OCCTO reserve margins, work, failures and curtailment | Raw pinned | Relations to realized constraints describe conditional distributions without identifying causal effects |
| Forward structure | Contract, trading date, delivery period, price, quantity, direction of rights and infrequent auctions | JEPX forwards, indirect transmission rights, baseload and non-fossil value | Raw pinned | Distinguish no trade from a zero price and JEPX forwards from paid data on electricity futures |

Retain existing monthly fuel imports as context. Electricity statistics, FIT/FIP capacity installations, capacity markets and electricity trading reports supply long-term context for institutions and assets but do not directly define the prices, quantities, constraints or forecast times in these 4 studies. Possible relevance alone does not justify adding them.

## Retrieval and integrity audit

On 2026-10-13 the audit reread all 3,560 Raw files and 3,560 matching retrieval records in the standard public archive. All file sizes and SHA-256 hashes matched. The files totaled 3,455,209,667 bytes. Counts refer to full-width data rows in provider CSVs, except for forecast JSON, where they count series.

| Group | Raw files | Data rows or series | Audit scope |
| --- | ---: | ---: | --- |
| 9 JEPX annual series | 115 | 857,812 rows | First published fiscal year through fiscal 2026 |
| Daily JEPX bid curves | 1,596 | 65,960,196 rows | Daily files from 2022-06-01 through 2026-10-13 |
| Daily JEPX splitting areas | 1,596 | 216,624 rows | Same delivery dates as bid curves |
| OCCTO supply, demand, grid and generation | 203 | 7,530,556 rows | Historical series distinguished from retrieval-time snapshots |
| Hourly weather agency observations | 40 | 309,600 rows | Annual files for 10 representative stations |
| Prefectural weather forecasts | 10 | 50 series | Same issue for 10 representative zones |

OCCTO failure CSVs contained 108 detail lines with unquoted line breaks, counted separately from full-width rows. For 5 day-ahead and same-day adjustment charge index files, the official search returned headers only. Preserve these as valid zero-row results. Empty responses and communication failures do not qualify as zero rows.

Hashes also matched for all 68 fundamentals Raw files and 2 HJKS outage snapshots previously stored outside the standard archive. The latest HJKS snapshot contains 58,921 rows. Git holds the acquisition and checking code, configuration, definitions and counts only. Keep the original data outside Git.

The 3,560 hash comparisons constituted a local audit against saved manifests. The per-file hashes are absent from published artifacts, so this audit cannot establish that others can retrieve every identical vintage later. The implementation rejects mismatched requested scopes. Until a publishable checksum inventory is pinned, the archive as a whole cannot serve as a portable reproduction package.

## Time semantics

Distinguish these timestamps for each file or observation. Populate `available_at` only when supported by a provider specification or archived vintage.

| Field | Meaning |
| --- | --- |
| `delivery_start` / `observation_time` | Delivery or observation time represented by the value |
| `published_at` | Provider publication time |
| `source_updated_at` | Update time recorded by the provider |
| `downloaded_at` | Time this project obtained the original bytes |
| `available_at` | Verified time at which the information could enter the relevant forecast information set |

Let $t$ be the day-ahead origin and $T$ the target delivery interval. Use a predictor in a historical test only when the original vintage is archived and `available_at <= t` is verified. A current final release, same-day snapshot or observed outcome cannot be assumed known at that origin.

## JEPX market data

The archive pins 115 official annual CSVs from the first available fiscal year through fiscal 2026. It stores daily bid curves and splitting areas from their first official release date, 2022-06-01, through 2026-10-13. Treat an incomplete fiscal-year file as a retrieval-time vintage and archive later appends separately. The annual manifest also stores the configured `snapshot_date` to prevent reuse of identically named files from different vintages.

| Dataset ID | Fiscal years or dates | Grain | Values | Use |
| --- | --- | --- | --- | --- |
| `spot_summary` | FY2005–2026 | Delivery day and half-hour | System and 9 area prices, bids, cleared and block volumes | Reference market for all 4 objectives |
| `spot_index` | FY2005–2026 | Delivery day | 24-hour and daytime indices, daily cleared energy | Daily levels and long history |
| `virtualprice` | FY2021–2026 | Delivery day and half-hour | Hypothetical clearing prices with specified extra sell or buy volumes | Market depth and price response |
| `spot_bid_curves` | 2022-06-01 to 2026-10-13 | Delivery date, interval, price point and split | Cumulative offered and bid MW by price | Curve shape around the clearing point |
| `spot_splitting_areas` | 2022-06-01 to 2026-10-13 | Delivery day, interval and split group | Split sequence and groups of areas | Map curves to splits |
| `intraday` | FY2016–2026 | Delivery day and half-hour | Open, high, low, close, mean, cleared volume and count | Price adjustment after day-ahead trading and liquidity |
| `forward` | FY2009–2026 | Contract and delivery period | High, low and mean trade prices, counts and cleared volume | Term structure and liquidity |
| `transmission_rights` | FY2019–2026 | Contract, applicable period and direction | Sell bid cap, cleared price and volume | Demand for spread hedges |
| `baseload` | FY2020–2026 | Contract and auction | Reference area, cleared price and volume | Medium- and long-term procurement prices |
| `fit_fip` | FY2016–2026 | Delivery day and half-hour | Nationwide and 9-area avoided costs and FIP reference prices | Comparison with policy prices |
| `nf_summary` | FY2017–2026 | Fiscal year, auction and contract | Non-fossil value price, volume and membership counts | Environmental value market |
| `hjks_outage_snapshot` | Retrieved 2026-10-13 | Generating unit, outage period and update time | Scheduled and unscheduled outages and revision history | Retrospective price formation and risk after retrieval |

Price sensitivity cannot measure the impact of an actual order. Public cumulative bid curves do not support reconstruction of individual members’ orders or private order attributes. Intraday CSVs report OHLC and other values by delivery interval without individual trade times, precluding trade-time microstructure analysis. HJKS vintages cannot be retrieved again for past dates. Never backfill a saved snapshot into earlier forecasts.

## OCCTO supply, demand and grid data

Coverage spans 10 areas from Hokkaido to Okinawa and 13 interconnectors and fences selectable on the official site. Separate series supporting historical date ranges from same-day pages returning only the current state. Leave out-of-range periods unavailable without creating empty data.

| Series | Grain | Values | Historical treatment |
| --- | --- | --- | --- |
| 2-day-ahead, day-ahead and same-day demand outlooks | Preparation date, target date and area | Minimum and maximum demand, maximum supply capability, utilization and reserve margin | Official searches from 2023-04-01. Retain preparation dates but exclude vintages with unknown times from historical D−1 inputs. |
| Actual demand | Target day, hour and area | Hourly energy, daily energy and peak power | Retrospective EDA and lagged features |
| 2-day-ahead and day-ahead local and regional reserve margins | Target half-hour, area and block | Demand, supply capability, reserves and reserve margin | Official search from 2025-04-01 |
| Same-day local and regional reserve margins | Retrieval time and target half-hour | Updated demand, supply capability and reserve margin | Retrieval snapshots only because past date inputs are ignored |
| Same-day internal trunk line capacity | Retrieval time, facility and target time | Operating capacity and expected flow | Retrieval snapshot only, excluded from earlier forecasts |
| Historical capacity snapshots of internal trunk lines | Day, area and facility | Operating capacity, expected flow and determining factors | Retrospective constraints from the official lower bound of 2025-04-01 |
| Actual internal trunk line flow | Day, area, facility and half-hour | Positive direction and measured half-hour flow | Retrospective observations from the official lower bound of 2025-04-01 |
| Planned and actual maintenance outages | Facility, work period and category | Scheduled and realized maintenance of trunk facilities | Keep scheduled and actual values in separate columns |
| Failures | Facility, occurrence and recovery times | Trunk equipment failures and status | Exclude causes published after retrieval from advance information |
| Renewable curtailment | Day, area and time band | Duration, reasons and curtailed volume | Retrospective analysis of surplus and low prices |
| Day-ahead adjustment charge index | Day, half-hour and area | Index used for day-ahead adjustment charges | Official search from 2025-04-01 |
| Same-day adjustment charge index | Retrieval time, half-hour and area | Same index at the current-day snapshot | Retrieval-time snapshot |
| Actual interconnector flows | 5-minute observation, link and direction | Actual flow and operating capacity | From 2025-04-01 in chunks up to 31 days. Aggregate for half-hour prices without interpolation. |
| 2-day-ahead, day-ahead and same-day interconnector capacity | Target half-hour, link and direction | Operating capacity, margin, available headroom and scheduled flow | Dated historical vintage stored separately from measured flow |
| Suspension of one-hour-ahead trading | Retrieval time, link and suspension period | Suspension and reopening of intraday order acceptance | Retrieval-time snapshot |
| Generation by unit | Unit, day and half-hour | Technology and generation, generally for units of at least 100 MW | From 2024-04-01, 10 areas and 9 fuels. Retrospective analysis only. |

Some same-day pages accept historical date arguments but return the present state. Retrieval checks dates inside the CSV and never duplicates these snapshots into period-specific files. A plan available only in final form cannot reproduce each revision available at the time.

## Weather, fuel and calendar

| Data | Coverage | Definition | Limits |
| --- | --- | --- | --- |
| Hourly weather agency observations | Representative stations in 10 areas, 2023-04-01 to 2026-10-11 | Temperature, mean wind speed, sunshine, global solar radiation and quality | Retrospective EDA or sufficient forecast lag |
| Prefectural weather forecasts | Representative zones in 10 areas, starting with the 17:00 release on 2026-10-12 | Weather, precipitation probability, wind, waves, maximum and minimum temperature | Prospective evaluation only after release |
| Ministry of Finance trade statistics | 2024–2026 | National monthly quantities, values and CIF unit value proxies for coal, crude oil and LNG | Neither generation fuel costs nor D−1 inputs |
| Market calendar | 2023–2027 | Cabinet Office holidays and JEPX daytime forward delivery exclusions | A forward exclusion implies no spot market closure |

One weather station cannot represent an entire electricity area. Treat the observations as site comparisons. They do not measure population-weighted temperature for area demand or forecast renewable output. No free official route reconstructs historical short-range forecasts for the same period, so leave past dates unfilled by current forecast JSON.

## Excluded data

These are deliberate exclusions under the current public, free and reproducible acquisition criteria.

| Data | Reason |
| --- | --- |
| Imbalance charge publication site | The terms do not establish permission to publish derived results. |
| Electricity balancing market | Automated bulk retrieval requires advance consent. |
| JPX/JSCC power futures history | Continuous settlement and historical data require payment. |
| General transmission and distribution operators’ supply and demand CSVs | Provider-specific terms differ and prevent uniform inclusion in the public workflow. |
| LNG stocks for generation | Respect the official interface’s automation restrictions. |
| Historical short-range weather forecasts | No verified official free archive at matching resolution with issue times. |
| OCCTO long-term, annual, monthly and weekly outlooks for demand, reserve margins, interconnector headroom and internal trunk capacity | The 4 studies use near-term snapshots, observations and JEPX forward prices, quantities and delivery periods directly. Low-frequency outlooks cannot substitute for price series. |
| OCCTO annual and monthly actual demand and fiscal-year curtailment | Reproduce the same aggregates from archived daily demand and monthly curtailment. |
| OCCTO frequency and current electricity outlook displays | Pre-collection vintages cannot be recovered or used as historical demand or day-ahead forecast inputs. |
| OCCTO charges for schedule or notification changes | These charges do not enter the 4 objectives as spot prices, unit-exposure losses or JEPX forward prices. |

Do not substitute proxies for excluded series. A lack of rights or history is distinct from a zero, a missing observation or an estimate.

## Quality contract

Reject empty and HTML responses at Raw intake. Check encoding, headers, row width and counts. For series whose columns vary by fiscal year or market rules, save the actual column names for each year in the manifest. Enforce exact column names for daily bid curves. Before reuse verify SHA-256, byte count and requested scope, including dataset, period, location and vintage, against the manifest. Publish completed temporary files exclusively from the same directory so partial writes cannot remain under final names. Only OCCTO failure details may contain unquoted line breaks. Preserve those bytes and count full-width records and continuation lines separately. Reject other width mismatches. Distinguish zero, blank, no trade, unpublished, inapplicable and canceled before any imputation. Space requests to each provider at least 1 second apart. Bound retries and limit them to transient communication failures and 5xx responses.

Build forecasts and schedules as separate relations including `published_at` or `downloaded_at` without adding columns to observed Silver data. This work covers Raw acquisition and contracts only. New inputs leave existing analytical results unchanged.

Configure acquisition in `configs/sources/public-data-archive-20261012.toml`. Provider implementations are `jepx_market_analytics.data.jepx_archive`, `jepx_market_analytics.data.occto_archive` and `jepx_market_analytics.data.jma_archive`. Use `jepx_market_analytics.data.public_archive` for batch execution.
