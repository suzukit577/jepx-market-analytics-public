# Experiment artifacts and registry

[日本語](../ja/design/experiment-management.md) · [Documentation](../README.md)

Updated 2026-10-09

## Run directories and registry

Each analysis or warehouse build stores input versions, configuration, environment and results in `artifacts/<run-id>/`. Use the files in this directory to reproduce the run. The experiment registry is a derived index for searching and comparing runs. Updating it leaves run files untouched.

Bronze, Silver, Reference and Gold describe transformations of market data. The registry sits outside these layers and connects information about the settings and outputs of runs that consume them. See [Medallion architecture](medallion-architecture.md) for layer contracts and [Data updates and recovery](../guides/operations.md) for batch procedures.

## Immutable run artifacts

A run ID combines the study or build ID, UTC start time and a random suffix. Reruns receive new IDs and leave completed results intact. Each pipeline writes settings, environment, summary and tabular outputs before creating `run.json` last.

`run.json` records the ID, completion time and SHA-256 of each artifact directly in the run directory. Runs using the shared life cycle also record start time and duration. Index missing legacy start times as `NULL` without guessing. When `environment.json` contains hashes for individual Python files, concatenate names and hashes in a fixed order to form one `source_digest`. Use Git commit and dirty state only when already present in metadata. Do not invoke Git to fill gaps during indexing.

When building the registry, recompute hashes from disk for all artifacts declared in the manifest. Distinguish the following states.

| State | Criteria |
| --- | --- |
| `complete` | `run.json` exists and completion time, file list, SHA-256 hashes and known structured artifacts are consistent |
| `incomplete` | Run directory exists but `run.json` or the completion timestamp is missing |
| `corrupt` | Unreadable manifest, mismatched ID, missing or extra artifacts, hash mismatch, unparseable known format or unsafe reference |

Allow only relative names directly inside the run directory. Do not follow parent references, absolute paths, symlinks or subdirectories. For unknown formats record only the relative name, type, byte count and hash. Parse TOML, environment JSON, summary JSON and metrics CSV for search. Exclude absolute machine paths and values under credential-like names from parameters and metric dimensions.

## DuckDB tables

The local registry has 4 tables.

| Table | Row grain and key | Main fields |
| --- | --- | --- |
| `experiment_run` | 1 run, `run_id` | Type, state, start and completion times, input database, configuration, source and manifest hashes, seed, dates, existing Git metadata |
| `experiment_artifact` | 1 file per run, `run_id, relative_path` | Format, byte count, observed and declared SHA-256, verification status |
| `experiment_parameter` | 1 setting per run and source | Dotted setting name with separate text, numeric and Boolean values |
| `experiment_metric` | 1 measure per run, source and observation row | Metric name, JSON dimensions and finite numeric value |

Turn numeric leaves of summary JSON into hierarchical metric names. For `*metrics.csv`, preserve identifiers such as model, area and origin in `dimensions_json` and convert numeric columns into metrics. Storing parameters separately from outcomes supports both finding runs with matching settings and comparing identically defined measures.

Clear and repopulate all tables in one transaction. A failure preserves the preceding registry. Reindexing the same artifacts creates no duplicates. DuckDB limits complete replacement of child and parent tables with foreign keys in one transaction. Omit foreign keys from the DDL and enforce referential integrity at the write boundary by building all 4 tables together from scanned runs.

## Commands

Verify hashes for all runs and rebuild the registry.

```sh
make experiment-index
```

The registry resides at `artifacts/experiment-registry.duckdb`. List all runs as follows.

```sh
make experiment-list
```

Use the CLI directly to filter by state or run type.

```sh
uv run --locked jepx-market list-experiments \
  artifacts/experiment-registry.duckdb \
  --status corrupt

uv run --locked jepx-market list-experiments \
  artifacts/experiment-registry.duckdb \
  --run-type price-forecast-v1
```

Specify 2 run IDs to compare metrics common to both.

```sh
uv run --locked jepx-market compare-experiments \
  artifacts/experiment-registry.duckdb \
  <left-run-id> \
  <right-run-id>
```

Each command writes JSON to standard output. Recover a lost registry by rebuilding it from the run artifacts without relying on the registry database itself.

## Metric comparisons

For run $r$ let $\mathcal K_r$ denote the set of metric keys. A key $k\in\mathcal K_r$ consists of the originating artifact name, metric name and normalized JSON dimensions. Compare the left run $L$ and right run $R$ only on the intersection of their keys.

```math
\mathcal K_{L,R}
=
\mathcal K_L\cap\mathcal K_R.
```

Denote the value for $k\in\mathcal K_{L,R}$ by $m_k^{(L)},m_k^{(R)}\in\mathbb R$ and define the reported difference and relative difference as follows.

```math
\Delta_k
=
m_k^{(R)}-m_k^{(L)},
\qquad
\rho_k
=
\frac{\Delta_k}{\lvert m_k^{(L)}\rvert}.
```

At baseline $m_k^{(L)}=0$ the relative difference is undefined, so return `null`. Stop if a key occurs twice in one run, since insufficient dimensions could produce a false match. Omit metrics found in only one run.

This operation matches values. It makes no judgment about whether lower is better, whether databases, features, dates and samples match, or whether differences exceed statistical uncertainty. Follow [Evaluation design and decision rules](evaluation-design.md) for primary comparisons, confidence intervals and interpretation. The registry does not infer equivalence after renaming files or metrics.

## Why the registry stays outside Git

`artifacts/` can contain complete predictions, model-specific outputs, DuckDB databases and results derived from local validation inputs. The local registry indexes the existence and hashes of those files, including artifacts ineligible for publication. Committing a binary database would prevent meaningful diff review, grow history with every run and risk combining local results from different environments in one registry.

Keep `artifacts/` and `experiment-registry.duckdb` out of Git. Publish only registry build code, tests, design and selected aggregates under fixed conditions. A `complete` run still needs separate checks on input usage rights and the information available at the analysis date.
