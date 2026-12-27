# Data sources and eligibility

[日本語](data-sources.md) · [Documentation](../README.md)

Updated 2026-10-13

This register records the project’s decisions on retrieving data and publishing analytical results. See [Public data and their analytical uses](data-landscape.md) for how market and fundamental data contribute to the studies. The tables and notes below explain each eligibility decision.

The [data inventory](data-intake-inventory.md) defines each series, its timestamps, revisions and acceptance checks. Historical day-ahead forecasts require a recoverable vintage with a verified availability time. Download access alone is insufficient.

These judgments concern recurring collection for a public personal project and free publication of processed analysis. Assess visibility on a website, automated access and permission to publish derived results separately.

## Decision criteria

Check 4 points for each dataset.

1. Can the project obtain it from the official provider without a fee or authentication?
2. Can the API or official download be automated at low frequency without bypassing access restrictions?
3. Can aggregates, figures and findings be published with the required attribution and disclosure of processing?
4. Can retrieval time, publication time, coverage and input file version be documented to explain the calculation later?

Apply the following classifications.

| Decision | Meaning |
| --- | --- |
| Adopted | Conditions checked and data selected for the current public analysis |
| Conditional | Potentially usable once technical requirements such as resolution, versioning or retrieval are settled |
| On hold | Publication or automation terms remain unclear. Do not use until confirmed. |
| Individual review | Conditions vary by provider. Assess each dataset separately. |
| Excluded | Paid access or individual permission conflicts with current project requirements |

Terms can change. Recheck eligibility when introducing acquisition code, adding public artifacts or responding to revised provider terms.

## Common data policy

Generally keep original data out of Git even where redistribution is allowed. Exceptions are small reference tables required by the runtime for reproduction, and only where the official provider permits reuse and the same change documents attribution, terms, retrieval date, original hash, extraction and encoding conversions. Current exceptions are the Cabinet Office holiday snapshot and daytime forward exclusions normalized from JEPX PDFs. Exclude the original JEPX PDFs. Other published materials consist of retrieval and checking code, input hashes, calculation conditions, aggregates, figures and analytical results.

Associate each downloaded file with at least the following metadata.

- Provider and dataset name
- URL or API name identifying the retrieval source
- Retrieval time and coverage
- Request parameters and relevant response headers
- File size and SHA-256
- Publication time, revision number or update time where available
- Applicable terms and date checked

Credit providers on artifacts requiring attribution. If processing must be disclosed, include wording such as “prepared from processed public data” so readers can distinguish the original publication from this project’s calculations.

When earlier releases cannot be retrieved after corrections, save the downloaded bytes in Raw and record the input version in `bronze.source_snapshot` in Bronze. If the historical vintage is unavailable, restrict currently available final values to retrospective analysis without assuming they were known earlier.

## Market calendar

| Data | Cost and authentication | Automation | Publishing derived results | Reproducing the vintage | Decision |
| --- | --- | --- | --- | --- | --- |
| Cabinet Office national holidays and days off | Free, no login | Infrequent official CSV download | Permitted under Public Data License 1.0 | Pin original CSV hash and years | Adopted |
| JEPX daytime forward delivery exclusions | Free, no login | Infrequent annual schedule PDF download | Publish processed dates and categories with attribution | Pin original PDF hashes and fiscal years | Adopted |

The official [Cabinet Office national holiday](https://www8.cao.go.jp/chosei/shukujitsu/gaiyou.html) CSV was retrieved on 2026-10-12. Only holidays and days off in 2023–2027 were converted to UTF-8 and pinned. The Cabinet Office website applies [Public Data License 1.0](https://www.cao.go.jp/notice/rule.html) unless otherwise indicated. Record the source CP932 CSV’s SHA-256, extraction criteria and pinned hash in the package’s source note and implementation.

The forward calendar in the annual schedules under Electricity Trading → Trading Overview on [JEPX](https://www.jepx.jp/) distinguishes weekends, holidays and substitute holidays, and other daytime delivery exclusions. Pin the fiscal 2022–2026 PDF hashes and normalize non-weekend exclusions for 2023–2027. Derive weekends from calendar dates and store JEPX-specific other dates separately from Cabinet Office holidays. These exclusions concern daytime forward delivery. They do not imply spot closures. See [Market calendar](../design/market-calendar.md) for field definitions and update steps.

## Market data

Publication here refers to aggregates and analysis derived by this project. It says nothing about redistribution of original files. Automation assumes infrequent use of official channels.

| Data | Cost and authentication | Automation | Publishing derived results | Reproducing the vintage | Decision |
| --- | --- | --- | --- | --- | --- |
| JEPX day-ahead market | Free, no login | Official annual CSV | Permitted with attribution | Archive retrieval vintages because the current fiscal year grows | Adopted |
| JEPX price sensitivity | Free, no login | Official annual CSV | Same JEPX conditions | Pin retrieval vintage and analysis cutoff with SHA-256 | Adopted |
| JEPX bid curves | Free, no login | Infrequent official daily CSV downloads | Same JEPX conditions | Original bytes and hashes by day from 2022-06-01 | Adopted |
| JEPX intraday market | Free, no login | Official annual CSV | Same JEPX conditions | Pin by year from FY2016 | Adopted |
| JEPX forwards, indirect transmission rights and related contracts | Free, no login | Official annual CSV | Same JEPX conditions | Pin from first published year, preserving contract definitions and no-trade markers | Adopted |
| JEPX HJKS | Free, no login | Public download form | Permitted with attribution | Same historical snapshot cannot be retrieved again | Adopted |
| Imbalance charges | Free, no login | Official web API and monthly CSV | Terms omit conditions for publishing processed results | API supports target month and revision | On hold |
| Balancing market | Free, no login | Prior consent required for automated bulk retrieval | Noncommercial use permitted with attribution and processing disclosure | Version each published file | On hold |
| Electricity futures | Current-day materials free, continuous history paid | No reproducible free historical channel | Check contract terms | Depends on paid history | Excluded |

### JEPX

[JEPX](https://www.jepx.jp/) requires attribution for use of its published content and limits links to its home page. Public documents therefore avoid navigation links to individual market pages.

On 2026-10-10 the project rechecked these terms and official display and download units before adding a figure of unaggregated half-hour prices. A fixed rule selects the last complete day in the study. Display only its 48 Tokyo and system prices. Retain those 48 intervals in the fixed result JSON to regenerate the chart. Exclude complete annual CSVs, other dates’ interval data and DuckDB. Credit the use and processing of JEPX data in the figure and report. This limited release illustrates the original resolution without distributing a substitute for the underlying database.

Specific endpoints in retrieval code and `source_url` in DuckDB identify technical sources for validating acquisition and provenance. They serve a different purpose from Markdown navigation links. Revise identifier storage if the provider advises a different treatment.

The current VaR and expected shortfall calculations use day-ahead prices. Price sensitivity is retrieved and validated at the same half-hour resolution. Bronze registers versions, Silver holds atomic values and Gold computes price responses. The audit for 2023-04-01 through 2026-10-03 found intervals where the sensitivity CSV reference price differed from the current market CSV. Retain both. See the [price sensitivity acquisition and quality audit](../results/price-sensitivity-v1.md) for results and limits.

After checking official download formats and first release periods, the project pinned bid curves, splitting areas, intraday prices, forwards, indirect transmission rights, baseload, FIT/FIP and non-fossil value in `public-data-archive-20261012`. Inclusion in Raw does not imply use in existing results. Keep annual CSVs out of the existing warehouse until Silver contracts specify contracts traded, timing and missingness.

HJKS uses public CSVs from the [power generation information disclosure system](https://hjks.jepx.or.jp/hjks/). Its footer points to JEPX terms, so identify JEPX as the source. Later additions and corrections prevent retrieval of the same outage vintage. Use only archived snapshots for retrospective analysis.

On 2026-10-04 the HJKS endpoint could not establish TLS with Python’s default cipher suites. The downloader pins TLS 1.2 and `ECDHE-RSA-AES128-SHA` for compatibility while retaining certificate and hostname verification. This exception applies only to HJKS. Remove it once the provider supports standard suites.

### Imbalance charges and balancing market

The [imbalance charge information site](https://www.imbalanceprices-cs.jp/) provides monthly half-hourly CSVs and an official web API. API access to unit charges, calculation inputs, target month and revision supports reproduction. However, the terms cover ownership and possible restrictions without specifying permission to publish processed findings. Withhold these inputs from public analysis pending provider confirmation.

The [electricity balancing exchange](https://www.eprx.or.jp/) permits noncommercial use with source and processing disclosures but requires advance approval for automated bulk retrieval. A recurring pipeline may qualify, so leave integration on hold until consent is obtained. Do not selectively mix manually collected values into the analysis.

### Electricity futures

[Japan Exchange Group electricity futures data](https://www.jpx.co.jp/markets/derivatives/reference/electricity/) include same-day materials. Continuous settlement prices and historical data depend on paid services. Tests of volatility by maturity and forward curves need continuous histories. Free reports are insufficient. Consider a contract when the study requires paid data.

## Fundamentals

| Data | Cost and authentication | Automation | Publishing derived results | Reproducing the vintage | Decision |
| --- | --- | --- | --- | --- | --- |
| OCCTO actual interconnector flows and operating capacity | Free, no login | Monthly official bulk download | Attribution and processing disclosure | Store monthly bytes and retrieval time | Adopted |
| OCCTO actual area demand | Free, no login | Monthly official bulk download | Attribution and processing disclosure | Store monthly bytes, retrieval time and SHA-256 | Adopted |
| OCCTO unit generation | Free, no login | Infrequent monthly use of official search and CSV export | Attribution and processing disclosure | Keep original CSV, retrieval time and update time for each row | Adopted |
| OCCTO supply and demand outlooks and regional reserve margins | Free, no login | Period or current snapshot via official bulk page | Attribution and processing disclosure | Separate historical searches from retrieval-time snapshots | Adopted |
| OCCTO internal trunk lines, maintenance, failures, curtailment and capacity plans | Free, no login | Infrequent official bulk download | Attribution and processing disclosure | Separate date ranges from current snapshots | Adopted |
| Japan Meteorological Agency observations | Free, no login | Annual downloads for 10 representative stations | Permitted under the Public Data License | Save original CSVs, retrieval time and quality fields | Adopted |
| Prefectural weather forecasts | Free, no login | Infrequent official JSON downloads for 10 representative zones | Permitted under the Public Data License | Archive issues prospectively with publication times | Adopted |
| Agency for Natural Resources and Energy statistics | Free, no login | Check each distribution file | Generally permitted under the Public Data License | Track release delays and revisions | Conditional |
| Agency for Natural Resources and Energy LNG stocks for power generation | Free, no login | Official interface rejects automated requests, so no automation | Check the Public Data License and individual materials | Insufficient continuity of manual vintages | On hold |
| Ministry of Finance trade statistics | Free, no login | Infrequent official annual CSV downloads from e-Stat | Permitted under the Public Data License | Save annual bytes and retrieval time. Latest year grows. | Adopted |
| Bank of Japan exchange rates | Free, no login | Official time series available | Unclear how the ban on unauthorized changes applies to analysis | Track revisions | On hold |
| General transmission and distribution operator data | Usually free, no login | Varies by operator | Conditions vary | May overwrite earlier releases | Individual review |
| Tokyo area supply and demand | Free, no login | Monthly ZIPs available from TEPCO Power Grid | Prior consent required beyond private use | Retrieved vintage can be retained | Excluded |

### OCCTO

[OCCTO grid information services](https://www.occto.or.jp/institution/keitoujouhou/) allow reuse of public information with attribution and disclosure of editing or processing. Actual interconnector flows and operating capacity were selected for the first extension because the publication terms were clear and the resolution close to JEPX half-hours.

On 2026-10-05 the project confirmed an unauthenticated procedure through the official bulk download page. The page offers actual flows from 2025-04-01. Existing analytical inputs end on 2026-10-03. The standard archive extends through 2026-10-12 in chunks of at most 31 days. A 31-day request covering 13 links stays within the 150,000-row export limit. Leave at least 1 second between requests.

The CP932 CSV has 16 columns, covering 5-minute interval end, operating capacity in both directions, regional adjustment allocations, margins, available headroom, scheduled and actual flows and extensions to operating capacity. In March 2026 the Chubu, Kansai and Hokuriku classification changed. The same monthly file shows the end of updates for 3 former links and the introduction of 3 new fences. Retain names and codes in the implementation and version register. Leave blank or missing 5-minute rows uninterpolated.

[OCCTO interconnector usage definitions](https://www.occto.or.jp/assets/houkokusho/2025/2025_nenjihoukokusho/nenjihoukokusho_2025_260206.pdf) describe scheduled flow as the sum of registered flows and headroom as operating capacity less margin and scheduled flow. Reconstruct available capacity after margins from scheduled flow and headroom in the direction of flow. Dividing actual flow by operating capacity would use a different denominator. Apply the [March 2026 system change](https://www.occto.or.jp/news/010962.html) and [central region direction definitions](https://www.occto.or.jp/assets/iinkai/chouseiryoku/2023/files/chousei_88_02.pdf) to map 3 former links and 3 new fences to areas under separate codes.

CSV formats, URLs and published values may change without notice. Original observations are unavailable after correction. Save monthly originals, retrieval time, requested dates, response headers, size and SHA-256. State on public artifacts that they were prepared by processing data published by the Organization for Cross-regional Coordination of Transmission Operators, Japan (OCCTO). Do not redistribute the original CSV. Keep public system URLs as retrieval identifiers in code and direct readers to the official information page above.

The project audited area demand and unit generation retrieval on 2026-10-08. The existing study uses 2024-04-01 through 2026-10-03. The standard archive includes demand from 2023-04-01 and unit generation from its first official release on 2024-04-01, both through 2026-10-12. Exclude daily energy and peak summary rows from the demand CSV. Accept only complete 24-hour Tokyo days in the existing analysis. Check the generation page disclaimer before retrieval and leave at least 1 second between searches. Aggregate by Tokyo, fuel and half-hour without publishing facility names. Preserve blanks as missing values instead of assuming zero output during an outage.

Store official interface URLs as technical identifiers in acquisition code and Bronze. Direct public readers to OCCTO’s grid information overview to avoid encouraging mass access to download pages. Credit the published demand and generation results as prepared from processed OCCTO data.

Keep supply and demand outlooks and regional reserve margins separate from actual demand. The outlook CSV contains preparation date, target date, area, forecast minimum and maximum total demand, maximum supply capability, utilization and reserve margin. Retain the searchable history of 2-day-ahead and day-ahead reserve margins. Same-day margins, same-day internal trunk capacity, same-day adjustment charge indices and one-hour-ahead trading suspensions return only current values even when queried with past dates. Store these solely as retrieval snapshots.

Historical searches may return final releases instead of each update vintage. Omit rows without preparation times and same-day states preceding archive collection from historical features assumed available before the JEPX auction deadline. Store preparation date, target date, area, retrieval time and hash separately. Keep plans and observations in separate relations.

### Weather and government statistics

[Japan Meteorological Agency](https://www.jma.go.jp/jma/kishou/info/coment.html) material is available under Public Data License 1.0 unless another rights statement applies. Cite the agency website and the relevant page URL in published artifacts and disclose processing. Track quality flags, station moves, gaps and later revisions for retrospective explanations. Historical forecast inputs require separate copies of the forecasts issued at the time.

Electricity statistics and FIT/FIP deployment data from the Agency for Natural Resources and Energy and Ministry of Finance trade statistics generally fall under the Public Data License. The project checked e-Stat terms and `robots.txt` on 2026-10-10 because e-Stat distributes the annual trade CSVs. Following the attribution example, credit the processed Trade Statistics of the Ministry of Finance and identify the Statistics Portal of Japan, e-Stat (https://www.e-stat.go.jp/), as the retrieval route. The relevant annual CSV search and download routes were not blocked by `robots.txt`. This does not confer permission. Maintain both terms checks and low-frequency access. Check each file for third-party rights and specific conditions on every retrieval.

Retrieve annual hourly temperature, wind speed, sunshine duration and solar radiation for Sapporo, Sendai, Tokyo, Nagoya, Kanazawa, Osaka, Hiroshima, Takamatsu, Fukuoka and Naha. Keep measurements and quality fields separate and save the original CSV. One station does not capture the weather across an entire electricity area. Same-day observations are retrospective and must stay out of historical day-ahead predictions.

Save official forecast JSON for representative prefectural forecast zones in the same 10 areas with issue times. Collection begins with the 17:00 release on 2026-10-12. Leave earlier periods unfilled by current forecasts or reforecasts.

Use national import quantities and values for commodity codes 30101 (coal), 30301 (crude oil) and 3050103 (LNG). Convert thousands of yen to yen and divide value by quantity for a monthly CIF unit price proxy. Current-year files use zero placeholders for unpublished months. Exclude months where both quantity and value are zero. This proxy represents neither a spot or energy-adjusted fuel price nor a delivered plant price or marginal cost.

The Agency for Natural Resources and Energy’s LNG stock page rejected automatic requests from the project environment despite allowing human viewing. Respect that restriction. Keep it out of the pipeline until retrieval frequency, distribution format and version management can be specified consistently.

The Bank of Japan permits attributed reproduction while prohibiting unauthorized alteration. It remains unclear whether publishing derived measures based on joined and converted exchange rates meets that condition. Keep them on hold until confirmed.

### General transmission and distribution operators

Publication conditions differ across operators. Similar formats do not justify extending one operator’s decision to another. Prefer centrally aggregated OCCTO data. Only where operator-specific data are indispensable, assess usage terms, automation, linking and publication of processed results for each provider.

The Tokyo area operator publishes supply and demand data, but its general terms require prior written consent for uses beyond private use. Links also require prior notice, so omit navigation links from public documents. Exclude acquisition URLs, commands and provider-specific settings from the public tree. Withhold results pending an eligible alternative source or permission. Retain only a generic local reader for ZIPs whose rights have been checked.

## Analytical scope under these decisions

The initial market structure study uses JEPX day-ahead prices and price sensitivity together with OCCTO actual flows and operating capacity. Together these meet 5 requirements.

- Official inputs are free and available without authentication.
- Attribution and processing disclosures allow publication of calculations.
- Prices, sensitivity and grid constraints can be aligned at half-hour resolution.
- Retaining the original retrieved files distinguishes them from later corrections.
- Prices, bids and inter-area constraints offer different perspectives on price movements.

Acquisition, checks and DuckDB integration are implemented for demand, generation by unit, weather observations and fuel imports. Use them for retrospective EDA. For predictions, manage release times and lags separately. Exclude monthly fuel statistics from day-ahead forecasts because the historical publication vintages cannot be reconstructed.

Imbalance charges and balancing market data remain subject to unresolved publication or automation conditions despite their analytical value. Electricity futures lack a reproducible free history.

This selection supports a study of prices, market depth, grid constraints, supply, demand, weather, distributions and forecasts using real data within the applicable terms.

## When to review eligibility

Update this register before changing retrieval or analysis when any of the following occurs.

- A provider changes terms, URL, API or CSV specifications.
- Automated retrieval becomes more frequent or expands to a longer period.
- A new public figure or table approaches the original data resolution.
- Use changes from a personal project to a commercial purpose.
- An analysis requires paid data or individual permission.
- A file or series contains third-party rights.

## Official materials consulted

- [JEPX](https://www.jepx.jp/) covers market information, disclaimers, copyright and linking conditions.
- [OCCTO grid information services](https://www.occto.or.jp/institution/keitoujouhou/) introduces the public systems.
- [OCCTO terms for published information](https://www.occto.or.jp/keitoujouhou/files/0.keitou_webkohyo_menseki.pdf) covers attribution, processing disclosures, specification changes and disclaimers.
- [Changes accompanying operation of the central-region AC loop](https://www.occto.or.jp/assets/institution/keitoujouhou/202602keitou_jyouhou_nakachiiki.pdf) describes the March 2026 reclassification.
- [Imbalance charge information site](https://www.imbalanceprices-cs.jp/) provides CSV, web API and terms.
- [Electricity balancing exchange](https://www.eprx.or.jp/) specifies terms and prior consent for automated collection.
- [Japan Exchange Group electricity futures data](https://www.jpx.co.jp/markets/derivatives/reference/electricity/) covers daily reports and historical data.
- [About the Japan Meteorological Agency website](https://www.jma.go.jp/jma/kishou/info/coment.html) covers the Public Data License, attribution and processing notices.
- [Weather observations download](https://www.data.jma.go.jp/risk/obsdl/) is the official CSV interface.
- [e-Stat terms](https://www.e-stat.go.jp/terms-of-use) covers attribution, edits and third-party rights.
- [e-Stat robots.txt](https://www.e-stat.go.jp/robots.txt) documents the routes checked for automated access.
- [Agency for Natural Resources and Energy website terms](https://www.enecho.meti.go.jp/about/linksto_thissite/) covers the Public Data License and third-party rights.
- [Ministry of Economy, Trade and Industry website terms](https://www.meti.go.jp/main/rules.html) covers the Public Data License and third-party rights.
- [Japan Customs website terms](https://www.customs.go.jp/kyotsu/rules.htm) covers the Public Data License.
- [Trade statistics downloads](https://www.customs.go.jp/toukei/info/tsdl.htm) provides official CSVs and commodity codes.
- [Bank of Japan copyright and disclaimers](https://www.boj.or.jp/about/copyright.htm) covers reproduction, attribution and modification.
