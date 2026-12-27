# Data updates and recovery

[日本語](../ja/guides/operations.md) · [Documentation](../README.md)

Updated 2026-12-27

## Scope

This guide explains how to build a market DuckDB database from pinned public inputs, select it for routine use and identify the state left by a failure. See [Data sources](../sources/data-sources.en.md) for acquisition and publication conditions, [Medallion architecture](../design/medallion-architecture.md) for transformations and quality criteria and [Getting started](getting-started.md) for individual commands.

The market warehouse is updated manually on one host. It includes no continuously running API, scheduler, external monitoring, alerts, uninterrupted switchover or remote backups. Monitoring here means checks performed at the end of each batch.

## Managed states

The update process distinguishes 4 states.

| State | Identification | Purpose |
| --- | --- | --- |
| Raw snapshot | Original file and SHA-256 from the retrieval manifest or source settings | Preserve the provider’s bytes |
| Running or failed build | Unique run directory with no `run.json` | Distinguish incomplete outputs from completed runs |
| Completed run | `run.json` listing SHA-256 hashes for immediate artifacts | Trace inputs, settings, environment and build results |
| Current version | Hash of `market.duckdb` matches `current.json` | Select the validated database for analysis |

Keep Raw snapshots out of Git. Alongside original bytes, record provider, dataset, period, retrieval time, filename, byte count, row count and SHA-256. The build carries these records into `bronze.source_snapshot` and `input_manifest.json`. Recompute hashes from Raw files at build time so editing the manifest alone cannot change the input version.

Each ID combines analysis ID, UTC start time and a random suffix, so reruns preserve previous results. Write `run.json` last, after generating and checking all artifacts. There is no explicit `failed` file. Missing `run.json` means incomplete.

## Routine update

### 1. Check retrieval conditions

Check for changes since the previous run in provider terms, download pages, filenames, periods and formats. Update the source register and configuration before resuming retrieval after a change. Never accept an unexpected hash automatically.

For current fiscal year JEPX files, compare the original bytes through `source_end` and exclude later appends. Pin monthly inputs from OCCTO and other providers by configured period and expected SHA-256.

### 2. Retrieve and check Raw snapshots

Retrieve public market inputs with the following commands.

```sh
uv run --locked jepx-market download-jepx configs/sources/jepx-20261003.toml
uv run --locked jepx-market download-price-sensitivity configs/sources/jepx-price-sensitivity-20261003.toml
uv run --locked jepx-market download-interconnector configs/sources/occto-interconnector-20261003.toml
```

Retrieval checks expected hashes, column counts, times, values, duplicates and coverage. Store infrequent official releases of fundamentals with separate manifests. If retrieval fails, withhold incomplete inputs from the warehouse and investigate the response format, period and provider changes.

### 3. Validate settings and input versions

```sh
make validate-config
```

The settings loader checks date order, ranges, referenced files and SHA-256 hashes. Analysis settings pin the logical DuckDB fingerprint. A rebuild changing only operational metadata such as retrieval time counts as equivalent. A change in relations containing analytical values stops dependent analyses. Inspect the input diff before updating settings to accept a new version.

### 4. Build all data in a fresh run

Use this command for the path limited to JEPX and OCCTO inputs eligible for public analysis.

```sh
uv run --locked jepx-market run-public-market configs/public-market.toml
```

Build a complete DuckDB in a new run directory without appending to the active version. Check Silver-to-Bronze lineage, 48 complete intervals per day, required relations, matching price sensitivity keys, counts across 9 areas and interconnector Reference mappings. Record checks in `warehouse_validation.json`.

For the fundamentals extension, copy the checked market database to another new run directory, add demand, generation, weather and fuel relations, then recheck both market and extension contracts. Publish core and extended databases to separate destinations so their input scopes remain distinguishable.

### 5. Publish a completed run

Once all quality checks pass, finalize environment information, input manifest, configuration copies and artifacts and write their hashes to `run.json`. Before publication, the publisher rechecks these conditions.

- `market.duckdb` matches its SHA-256 in `run.json`.
- The warehouse contract version matches the implementation.
- `warehouse_validation.json` exists and matches its recorded hash.
- The validation field `passed` is `true`.

Failed runs cannot count as complete or replace the current version.

## Locking and switchover

The publisher acquires an exclusive `flock` on `.publish.lock` in the destination to serialize publishers writing there. The lock covers only the publisher. It does not coordinate retrieval, warehouse builds or model training. The OS releases it on process exit, so an empty lock file does not establish that anyone holds the lock.

Copy the run’s DuckDB to a temporary file in the destination directory and recheck SHA-256. Write the relative `source_run`, selection time, contract version and database hash to temporary `current` metadata. Then call `Path.replace` in this order.

1. Replace `market.duckdb` with the temporary database.
2. Replace `current.json` with the temporary metadata.

Each replacement is atomic within the filesystem. The pair does not share a transaction. An interruption between replacements can leave a new database and old `current.json`. Readers compare the database with the hash recorded in `current.json` and stop without opening an inconsistent pair.

## Reader checks

Validate the schema version, warehouse contract version, database name, `source_run` and SHA-256 in `current.json`. Accept only a filename directly in the warehouse directory and reject external paths. After verifying the hash, open DuckDB in read-only mode.

Inspect the local validation warehouse as follows.

```sh
uv run --locked jepx-market data-status configs/warehouse.toml
```

The output shows the run ID, database hash, selection time, `source_run`, Bronze inputs and row counts for key relations. For the public warehouse, `make data-catalog` writes structure, periods, counts and hashes from the validated database to Markdown. The interactive `make db-preview` connection is also read-only.

## Failure states and recovery

| Failure point | State left behind | Recovery |
| --- | --- | --- |
| Retrieval or source validation | Missing Raw input or unexpected hash | Check for corrections, format changes and coverage. Update settings as needed and retrieve again. |
| Warehouse build | Unique run directory without `run.json` | Correct the cause and start a new full run from the same pinned inputs. |
| Quality check | Failed validation records and no `run.json` | Correct relations, grain, lineage or inputs and rerun while retaining the current version. |
| After `run.json` but before database replacement | Completed run and previous current version | Rebuild from the same inputs and let publication finish. |
| After database replacement but before `current.json` | Database hash differs from metadata | Stop reads, perform a full run from the pinned inputs and republish both files. |
| Corruption or manual edits after publication | Catalog hash mismatch | Stop using the damaged version and rebuild from saved Raw files. |
| Analysis | Incomplete analysis in a unique run directory | Check the database hash and settings, then start a fresh run. |

The public CLI cannot select an existing completed run for republication. Normally rebuild in full from pinned Raw files and settings. Manually adjusting `current.json` or DuckDB hashes destroys lineage and is unsuitable for recovery.

Original releases may be unavailable later. Recovery depends on locally retained Raw snapshots and retrieval manifests. No automatic remote backups are created. Use only retrievable inputs with verified publication terms in the public warehouse and keep irretrievable vintages separate.

## End-of-batch checks

In the absence of automated monitoring and notifications, the operator must review the following on each run.

| Stage | Check | Failure indicators |
| --- | --- | --- |
| Retrieval | Provider, period, time, bytes, rows and SHA-256 | Hash, format, period or count outside expectations |
| Build | Exit code, `run.json`, duration and artifact hashes | Nonzero exit, missing completion manifest or hash mismatch |
| Quality | All checks in `warehouse_validation.json` | `passed=false` or missing required check |
| Publication | Schema and contract versions, `source_run` and database hash in `current.json` | Invalid metadata, missing database or hash mismatch |
| Contents | Bronze versions, relation counts, 48 intervals, lineage and reference mappings | Unexpected grain, count or foreign key relationship |
| Analysis | Input database, settings, dependencies, source and artifact hashes | Different pinned input or incomplete run |

Use `duration_seconds` in `run.json` and artifact sizes to assess whether a single host can still handle compute and storage requirements. There is no threshold monitoring or storage alert. On failure, stop using the incomplete version and record the cause, input version and new run ID in the report or change log.

## Prospective forecast evaluation

Current forecasts were reanalyzed after an initial evaluation of the same dates led to changes in candidates and refitting. The supplied `forecast-2026q4.toml` is a historical example. A design starting 2026-10-04 can no longer be fixed prospectively. Its initial deadline was 2026-10-03 at 10:00 JST, and the current calendar version is dated October 12. Supplying a historical timestamp in a test does not prove advance registration. For a new evaluation, proceed in this order.

1. Copy the example under a new name. Fix training, validation and test periods, the input database fingerprint, candidate models, features, column selection and missing-data rules. Start testing the day after validation ends and reserve at least 90 days.
2. Run `freeze-forecast-spec` to record the settings SHA-256, market inputs through the freeze, Git commit, 5 MLP seeds and evaluation start date in a lock.
3. Freeze the design before the [first bidding deadline](../design/evaluation-design.md#rolling-origin-price-forecast-comparison) and record 48 intervals every day from the start of evaluation. Do not inspect metrics until the whole period is available.
4. Score the fixed period once. Save daily MAE differences, quantile measures and results by origin at the existing level of detail.
5. After inspecting results, any change to candidates or features needs a new unseen period for confirmation. The original period cannot be reused for that purpose.

Do not create a lock with uncommitted changes, an existing lock at the same path or a freeze time at or after 10:00 JST on the day before first delivery. Keep the lock outside Git to preserve the referenced commit and back it up in a restricted location.

Set shell variable `START` to the first evaluation date in `YYYY-MM-DD` format and `SPEC` to the path of the prepared configuration. After a successful freeze, tag the displayed commit to identify the evaluation period.

```sh
uv run --locked jepx-market freeze-forecast-spec \
  "${SPEC:?}" \
  "${SPEC%.toml}.lock.json" \
  --evaluation-start "${START:?}"
```

Withhold scoring if the configured last day is missing even when 90 days or more are present. Once all test dates have been added to the same DuckDB, check out the frozen commit and run the following once. First verify settings, seeds, training input digest and evaluation start. Stop if an existing completed run records the same lock. This detects repeat scoring only with the same lock and retained files in the same location. It cannot detect another environment or a recreated lock. Local clocks and records alone cannot prove freeze time or the number of evaluations. Save both database fingerprints in the manifest because adding dates changes the fingerprint.

```sh
uv run --locked jepx-market score-forward-forecast \
  "${SPEC:?}" \
  "${SPEC%.toml}.lock.json"
```

Record candidate set changes in the [candidate trial ledger](../results/forecast-candidate-ledger-v1.csv), retaining only aggregate measures and the first recorded references. Trials made after inspecting the test period remain exploratory.

## Current operational limits

- Warehouse updates have no scheduler, retry queue, notification system or service-level objective.
- The publisher relies on POSIX `flock`. Current support is limited to a single filesystem on macOS or Linux.
- The database and `current.json` are replaced atomically per file without a shared transaction.
- Incomplete runs are never deleted automatically. For completed runs, the `jepx-market prune-runs` dry run lists deletion candidates while protecting published references and each study’s latest run.
- Raw snapshots, DuckDB and run artifacts are outside Git. Backup depends on the user’s retention arrangements.
- Rerunning analyses and updating public documents after data changes are manual tasks.

At this scale the design prioritizes traceability and stopping on failure. Consider scheduling, object storage, external monitoring or a transactional catalog if measured update frequency, concurrency, recovery time or storage exceeds single-host capacity.

First inspect the default dry run when cleaning artifacts. The latest run per analysis and any run referenced by `README.md` or `docs/` are protected. Add `--apply` only after reviewing the output.

```sh
uv run --locked jepx-market prune-runs
uv run --locked jepx-market prune-runs --apply
```

## Recording the 2027 Tokyo forecasts

The [registration](../results/forecast-risk-2027q1-registration.json) was created on 27 December 2026. To check it, use a separate checkout of commit `a01e0287fd4cfa65b624bc9d547a69edb1d6dc3f` and copy the registration byte for byte to `data/q1/registration.json`. The commit that adds the registration changes the tip of `main`. Run the daily command on the pinned revision and keep the original registration. The recorder rejects backdating.

Build the pinned public market DuckDB in a clean Git checkout. Run `make forecast-risk` for the [retrospective study](../results/forecast-risk-v1.md). For a new prospective registration run the first command once before 10:00 JST on 31 December 2026. Run the second command on that same commit thereafter. The check rejects changes to the configuration, dependency lock, commit or historical database.

```sh
uv run --locked jepx-market freeze-forecast-risk configs/forecast-risk-v1.toml data/q1/registration.json
uv run --locked jepx-market daily-forecast-risk configs/forecast-risk-v1.toml data/q1/registration.json data/q1/days
```

Run the daily command before 10:00 JST each morning from 31 December 2026 through 30 March 2027. It requests the FY2026 annual CSV from [JEPX](https://www.jepx.jp/electricpower/market-data/spot/) without credentials, validates all 48 slots through the day before delivery and saves the bytes, timestamp, point forecasts and hashes of inputs and paths. For manual acquisition use `record-forecast-risk` with the same three arguments plus `--csv FILE`. On 1 April the daily command retrieves the full fiscal year. It scores once if all 90 timestamps, inputs and replayed predictions match. For manual scoring use `score-forecast-risk` with those three arguments followed by the full CSV path. Times depend on the local clock and have no external attestation.

Retry failures with the same inputs before the deadline. Never overwrite a saved day or backfill a missed deadline. Investigate revised Tokyo prices separately. Keep raw data, predictions and daily records out of Git.
