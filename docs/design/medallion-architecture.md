# Medallion architecture

[日本語](../ja/design/medallion-architecture.md) · [Documentation](../README.md)

Updated 2026-10-16

## Purpose and scope

This document defines storage responsibilities and transformations from official downloads through analytical results. Consult [Data sources](../sources/data-sources.en.md) for terms of use, [Analysis design](analysis-design.md) for individual methods and [Getting started](../guides/getting-started.md) for commands.

At the current volume and update frequency, one computer running Python and DuckDB can reproduce every step. Record input versions, transformations and checks passed. If an update fails, distinguish the stage that stopped from the version still available to readers.

## Overall structure

```mermaid
flowchart LR
  A[Official providers] --> R[Raw storage<br/>Original response bytes]
  R --> B[Bronze<br/>Input version register]
  R --> S[Silver<br/>Validated atomic observations]
  B --> S
  C[Configuration files] --> F[Reference<br/>Directions, mappings and thresholds]
  S --> G[Gold<br/>Reusable aggregates and joins]
  F --> G
  G --> N[Analysis runs<br/>EDA, forecasts, TDA and risk]
  N --> O[Versioned run artifacts<br/>Settings, environment, results and figures]
  S --> Q[Warehouse validation]
  F --> Q
  G --> Q
  Q --> P[Publish validated version<br/>DuckDB for routine use]
```

Raw files reside outside DuckDB. Bronze identifies the bytes used to produce Silver through a register of input versions. This preserves lineage without storing duplicate copies of distributed files inside the database.

Reference holds versioned definitions for transformations. It has its own schema so human-defined boundaries and thresholds remain distinguishable from observations aggregated in Gold. It does not represent an additional quality stage.

## Storage contracts

| Layer or output | Contents | Typical grain | Update | Main checks | Exclusions |
| --- | --- | --- | --- | --- | --- |
| Raw storage | Original provider files and retrieval records | 1 version of a distributed file | Append without overwriting versions | SHA-256, bytes, source and retrieval time | Manual corrections and analysis results |
| Bronze | Register identifying raw inputs | Dataset, period and retrieved version | Rebuild with the warehouse | Snapshot ID, hash, row count and evidence of availability time | Market details and aggregates |
| Silver | Atomic observations with checked types, units, times and keys | Market 30 min, interconnectors 5 min, demand hourly, generation 30 min, weather hourly, fuel monthly | Deterministic rebuild from Raw | Primary keys, ranges, spacing, missing values, duplicates and Bronze lineage | Daily aggregates, model features and interpolated observations |
| Reference | Boundary directions, area mappings and thresholds | Boundary, area on a boundary side, build | Rebuild from versioned settings | Uniqueness, mapping counts, permitted ranges and settings version | Observations and aggregates |
| Gold | Shared aggregates and joins | Day, month, area and half-hour, boundary and half-hour | Rebuild from Silver and Reference | Grain, counts, missing joins, units and direction | Model lags, standardization, fitted weights and figures |
| Versioned run artifacts | Outputs needed to verify an analysis | 1 run | Append under a new run ID | Input and configuration hashes, dependencies, random seed and artifact hashes | Overwritten records retaining only the latest values |
| Published warehouse | Validated DuckDB and selection catalog | Completed warehouse build | Check temporary files, then replace atomically | Database hash, contract version and validation results | Partially built databases |

Silver preserves provider observations with explicit types and units. Leaving 5-minute gaps uninterpolated prevents invented flows from entering Gold congestion decisions.

Gold contains only values reused under common definitions. Standardization, lagged features, moving windows and training or evaluation splits depend on the information available to a particular forecast run. Store them in the analysis artifacts.

## Processing between layers

### Official providers to Raw

1. Retrieve from official endpoints after checking terms and acquisition methods.
2. Save response bytes unchanged.
3. Record filename, source, retrieval time, SHA-256 and period.
4. For completed fiscal years validate the entire file. For the current year validate the fixed range through `source_end`.
5. If a hash differs, stop for a possible revision or format change. Preserve the existing version.

### Raw to Bronze

1. Check the file hash against the source configuration.
2. Store provider, dataset, period, filename, byte count and row count in `bronze.source_snapshot`.
3. If publication time is missing, keep retrieval time and assumed availability distinct from actual publication.
4. Issue a `snapshot_id` referenced by the corresponding Silver rows.

Bronze registration identifies the inputs under test. It certifies no content quality.

### Raw and Bronze to Silver

1. Check encoding, column count, header and numeric formats.
2. Convert provider timestamps to Asia/Tokyo delivery times and derive delivery day and interval number.
3. Preserve original units such as MW, MWh and yen/kWh in column names.
4. Check primary keys, duplicates, missingness, finite values, ranges and 5- or 30-minute spacing.
5. Derive reference prices from the same price sensitivity file to avoid mixing published versions.
6. Attach `source_snapshot_id` to each accepted atomic row.
7. Reproduce the same Silver data from the same inputs and settings.

Do not silently drop or interpolate invalid records. For permitted gaps, record the exclusion reasons and counts in downstream artifacts.


Exclude daily energy and maximum demand summary rows from the demand CSV and accept only days with 24 hours. For generation CSVs, validate schema, values and times in Python, then use DuckDB `UNPIVOT` to convert all 48 columns to long form in bulk. Keep blanks distinct from zero. Separate weather observations from quality fields and retain observation end times. Convert fuel import values from thousands of yen to yen and exclude zero-filled unpublished months in current-year files.

### Configuration to Reference

1. Validate TOML types and ranges with Pydantic.
2. Fix sending and receiving sides and applicable areas for each interconnector or fence.
3. Match the configured number of areas against the corresponding Reference row count.
4. Associate the congestion threshold and price equality tolerance with the build.

Changing Reference can change Gold even with identical Silver inputs. Store configuration hashes in run metadata to distinguish definition changes from data updates.

### Silver and Reference to Gold

The core public warehouse contains 6 Gold views. The fundamentals extension copies that database and adds 4 views. See the [Gold data model](gold-data-model.md) for logical keys, key fields, derivations, entity–relationship diagrams and missing-value rules. The [core catalog](../results/data-catalog-v1.en.md) and [fundamentals catalog](../results/fundamentals-data-catalog-v1.en.md) generated from the actual databases record names, DuckDB types, counts and date ranges.

Gold reshapes wide data to long form, aggregates 5-minute observations to half-hours and half-hours to days or months, and joins market and interconnector data through Reference. Retain incomplete 5-minute coverage and missing fundamentals through counts, status fields and `NULL` values without dropping entire rows or interpolating.

### Gold to analysis artifacts

1. Select only Gold fields available at the time of analysis.
2. Pin features, normalization, training and test periods in the run configuration.
3. Run EDA, forecasts, TDA and risk measurement separately.
4. Save raw snapshot SHA-256 hashes, the logical DuckDB fingerprint, settings, environment, seeds and numerical outputs. Use the DuckDB file SHA-256 to verify distributed copies. Retrieval timestamps alone can change a file hash, making it unsuitable for identifying analytical inputs.
5. Reconcile values selected for publication between machine-readable artifacts and reports.

Compute rolling forecast statistics in the analysis so that each origin’s information boundary can be tested. Gold does not precompute these statistics. Exclude actual congestion determined after delivery from day-ahead forecast features.

## Build checks and publication

Build each warehouse in a new run directory without modifying the existing published database. After creating all relations, automatically check at least the following conditions.

- Required tables, views and schemas exist with the expected types.
- Key Silver records link to Bronze input versions.
- JEPX market and sensitivity data cover identical half-hours.
- The long-format 9-area count is 9 times the number of market detail rows.
- Each delivery day contains 48 intervals.
- A half-hour aggregate contains 1 to 6 five-minute readings.
- Declared sending and receiving counts match Reference mapping rows.
- Exactly 1 set of thresholds exists per build and all thresholds are within bounds.
- Gold boundary references and Silver lineage contain no orphans.
- Demand has 24 hours per day and generation has 48 intervals per unit-day.
- Every Silver demand, generation, weather and fuel row links to a retrieved Bronze version.
- Fundamentals Gold contains intervals where Tokyo market and demand records join.

Save results in `warehouse_validation.json`. A single failure leaves the run incomplete and prevents updates to `run.json` and the routine database. After all checks pass, finalize artifact hashes, copy to temporary files and verify the hashes again. The publisher serializes writes to the same destination under an exclusive lock and replaces `market.duckdb` followed by `current.json` from temporary files. An interruption between replacements produces a catalog hash mismatch. Readers stop without opening the inconsistent version.

An interruption during acquisition or transformation therefore leaves the previous completed version available.

## Warehouse build boundaries

`data/public-warehouse/` rebuilds the core database from JEPX market and price sensitivity data and OCCTO interconnectors only. `data/fundamentals-warehouse/` copies a validated core database into a new run and adds OCCTO demand and unit generation, Japan Meteorological Agency observations and Ministry of Finance trade statistics. This avoids requiring acquisition and processing of large unit-level records for every core analysis. Both workflows use only data cleared for publishing results.

Validate every relation in the extension’s new run before atomically replacing `data/fundamentals-warehouse/market.duckdb` and `current.json` in sequence. The catalog stores the DuckDB file SHA-256 and a logical fingerprint of all base tables excluding retrieval time. Analysis configurations pin the latter to distinguish core and extended inputs. Exclude inputs such as HJKS whose historical versions cannot be retrieved again, as well as inputs that fail publication requirements.

## Operations and change management

Rebuild the entire data set on each normal update. At current volumes a full build is quick. Rebuilding all tables and views from identical inputs makes the effects of corrections and schema changes easier to inspect than incremental updates.

For breaking changes to a schema or interlayer contract, bump the warehouse contract version and update the catalogs, synthetic integration tests and fixed analysis input hashes together. Run metadata must allow tracing retrieved, transformed and excluded counts, validation results and elapsed time.
