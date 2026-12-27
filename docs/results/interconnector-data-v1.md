# Acquiring and checking OCCTO interconnector flows

[日本語](../ja/results/interconnector-data-v1.md) · [Documentation](../README.md)

Updated 2026-10-13

## How to read this analysis

| Item | Definition |
| --- | --- |
| Purpose | Specify how to align observed OCCTO interconnector flows with 30-minute JEPX slots. |
| Question | Can the pipeline handle coverage, missing five-minute observations, direction and capacity fields, and the March 2026 reclassification without interpolation or spurious joins? |
| Measures | Raw rows, missing observations, counts in each half-hour aggregate, facility codes and validity periods, and input provenance. |
| Scope of the conclusion | The resulting dataset preserves missing observations and changes in facility definitions. Exact reconstruction of past inputs may be impossible without the original files. |

## Subject

The official OCCTO bulk download service supplied flow observations for 13 sections from April 1, 2025 through October 3, 2026. Splitting by calendar month produced 19 files within the 150,000-row export limit. Git excludes the original CSVs. The records retain month, retrieval time, file size and SHA-256.

Derived from data published by the Organization for Cross-regional Coordination of Transmission Operators, Japan (OCCTO).

## Download results

| Item | Results |
| --- | ---: |
| Monthly snapshots | 19 |
| Raw CSV rows | 1,863,957 |
| Five-minute rows stored in Silver | 1,687,716 |
| Half-hour rows by facility in Gold | 281,286 |
| Rows with all numeric fields blank | 176,241 |
| Incomplete facility-day groups | 36 |
| Five-minute rows absent from the CSV | 6,603 |
| Stored rows missing observed flow | 1,487 |
| Stored rows missing forward or reverse operating capacity | 324 each |

The 16-column CP932 CSV timestamps each five-minute interval at its end. Ingestion converts these to start times and assigns six readings to each JEPX delivery slot. Missing rows, rows with every numeric field blank and missing individual values remain unfilled. Half-hour aggregates retain observation and non-null counts. Utilization is undefined when operating capacity is zero or missing.

## March 2026 reclassification

In March 2026 the old three sections between Chubu, Kansai and Hokuriku gave way to a classification using the Hokuriku, Chubu and Kansai fences. The monthly CSV contains blank rows for retired sections and new sections starting mid-month. Retain the OCCTO names and codes and keep the series distinct.

`configs/interconnector-boundaries.toml` defines the mapping to JEPX areas. The [boundary summary](interconnector-boundary-summary-v1.csv) records March 12, 2026 as the last day for the three old sections and March 13 as the first day for the new Chubu and Kansai fences. The series remain separate across blank rows. For boundaries with multiple areas on one side, including the Hokuriku fence, spreads are defined only when prices agree within each side.

## Reproducibility and limitations

`configs/sources/occto-interconnector-20261003.toml` identifies the input versions. The downloader accesses the official site without authentication at low frequency, leaving at least one second between requests. Specifications, URLs and published values may change without notice. Earlier values may become unavailable after revisions. Reproducing a particular version exactly requires source files with matching hashes.

This report audits download formats and missing data. See [interconnector congestion and area spreads](interconnector-market-state-v1.md) for the half-hour comparison of spreads, price sensitivity and scheduled utilization.
