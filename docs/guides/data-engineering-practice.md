# Testing data pipeline reruns and recovery

[日本語](../ja/guides/data-engineering-practice.md) · [Documentation](../README.md)

Updated 2026-11-22

## Purpose and scope

This exercise checks how the existing workflow builds DuckDB from pinned inputs and selects a validated version. Work through data contracts, reruns, failures and recovery in order. Describe the expected behavior first, then test it with synthetic inputs.

See [Medallion architecture](../design/medallion-architecture.md) for interlayer contracts, the [Gold data model](../design/gold-data-model.md) for row grain and the [operations guide](operations.md) for updates and recovery. Scheduled collection and incremental updates are outside this exercise.

## 1. Explain input versions and timing

Select a series from the [data inventory](../sources/data-intake-inventory.md) and identify provider, grain, keys, units, delivery, publication and retrieval times, missing values and terms. When publication time is unknown, identify it as unknown and keep retrieval and assumed availability times distinct.

`tests/unit/data/test_ingestion.py` covers duplicates, gaps, malformed records, hash mismatches, appends during the current fiscal year and corrections inside a pinned period. Trace how test input changes trigger the expected stops. Leave real-data hashes intact.

## 2. Define equivalent reruns

With input vintage, settings and transformations fixed, compare the logical content the analysis receives. Run IDs, retrieval times and selection times are operational records and may differ. A corrected input constitutes a new version.

`tests/unit/core/test_database_fingerprint.py` checks that changes in retrieval time alone are ignored while analytical value changes are detected. `tests/unit/warehouse/test_publisher.py` verifies that republishing the same completed run preserves database contents and input versions. The latter test alone cannot establish end-to-end reproducibility from retrieval through transformation.

## 3. Check write failures and reader behavior

[warehouse/publisher.py](../../src/jepx_market_analytics/warehouse/publisher.py) checks completion and quality records, then replaces the database followed by the catalog. Writer exclusion and reader-side hash validation serve separate purposes.

| Condition | Expected result with synthetic input |
| --- | --- |
| Run fails quality checks | Leave the existing database and catalog unchanged and the previous version readable |
| Exception before database replacement | Retain both old files and allow reads of the previous version |
| Exception after database replacement but before catalog replacement | Detect the mismatch between new database and old catalog and stop reads |
| Republish the same completed run | Restore consistency between the database and catalog and allow reads of the new version |

`test_publisher.py` uses a small DuckDB in temporary storage. Its synthetic quality fixture exercises the publisher boundary. It does not verify all market data quality requirements. Existing integration tests cover construction of the market data contract separately.

Python cleanup still runs under exception injection. These tests do not cover forced termination, power loss, total disk corruption, multiple hosts or every possible concurrent reader interleaving. The implementation does not replace both files in one atomic transaction.

## 4. Run the tests and record evidence

Run the following from the repository root. Tests use synthetic inputs and temporary storage without requiring external data downloads, credentials or paid services.

```sh
uv run --locked pytest -q \
  tests/unit/data/test_ingestion.py \
  tests/unit/core/test_database_fingerprint.py \
  tests/unit/warehouse/test_publisher.py \
  tests/integration/test_market_pipeline.py \
  tests/integration/test_public_market_pipeline.py
```

Record the commit or diff, commands, outcomes, verified contracts and untested areas in the work record. Distinguish test execution from an individual’s ability to explain the specification.

For an operational incident, follow [Failure states and recovery](operations.md#failure-states-and-recovery). Tests pass a completed run directly to the publisher, but the public CLI cannot select an existing run for republication. Normally rebuild in full from pinned Raw files and configuration. Editing only the catalog does not restore consistency.

## 5. Apply the checks to the next change

When changing a provider, schema, transformation or publication destination, identify at least 1 affected contract and update evidence for normal execution, relevant failures and reruns. Trace responsibility to the existing acquisition, quality, build, publication or reader modules.

These tests alone cannot verify freshness under continuous collection, missed downloads, retries, real-world recovery or costs.

Use 3 questions to check understanding. Leave unanswered questions unverified.

1. How do you distinguish a correction at the same URL from a rerun of the same input version?
2. What evidence causes readers to stop when catalog replacement fails after database replacement?
3. How does inconsistency detection differ from guarantees of uninterrupted service or remote recovery?

## Design reference

[Airflow Best Practices](https://airflow.apache.org/docs/apache-airflow/stable/best-practices.html) describes fixing the scope of work and avoiding incomplete or duplicate outputs on retries. This project checks those properties through its existing full rebuild and version selection procedures. It does not require Airflow.
