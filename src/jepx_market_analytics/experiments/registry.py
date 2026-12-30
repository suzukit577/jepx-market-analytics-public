"""Expose experiment indexing and comparison."""

from __future__ import annotations

from pathlib import Path

import duckdb

from jepx_market_analytics.experiments.comparison import compare_metrics
from jepx_market_analytics.experiments.contracts import (
    MetricComparison,
    RegistryIndexSummary,
    RunStatus,
)
from jepx_market_analytics.experiments.registry_reader import (
    list_registered_runs,
    load_registered_metrics,
)
from jepx_market_analytics.experiments.registry_schema import initialize_registry
from jepx_market_analytics.experiments.registry_writer import replace_registry
from jepx_market_analytics.experiments.scanner import scan_artifact_runs

__all__ = [
    "compare_registered_runs",
    "index_artifact_runs",
    "list_registered_runs",
    "load_registered_metrics",
]


def index_artifact_runs(
    artifact_root: Path,
    database: Path,
    *,
    verify_hashes: bool = True,
) -> RegistryIndexSummary:
    """Scan artifacts and rebuild the DuckDB search index atomically and idempotently."""
    indexed_runs = scan_artifact_runs(artifact_root, verify_hashes=verify_hashes)
    database.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(database)) as connection:
        initialize_registry(connection)
        replace_registry(connection, indexed_runs)
    statuses = [indexed.run.status for indexed in indexed_runs]
    return RegistryIndexSummary(
        runs=len(indexed_runs),
        artifacts=sum(len(indexed.artifacts) for indexed in indexed_runs),
        parameters=sum(len(indexed.parameters) for indexed in indexed_runs),
        metrics=sum(len(indexed.metrics) for indexed in indexed_runs),
        complete_runs=statuses.count(RunStatus.COMPLETE),
        incomplete_runs=statuses.count(RunStatus.INCOMPLETE),
        corrupt_runs=statuses.count(RunStatus.CORRUPT),
    )


def compare_registered_runs(
    database: Path,
    left_run_id: str,
    right_run_id: str,
) -> tuple[MetricComparison, ...]:
    """Read two indexed runs and return differences for shared metrics only."""
    registered_ids = {run.run_id for run in list_registered_runs(database)}
    missing_ids = sorted({left_run_id, right_run_id} - registered_ids)
    if missing_ids:
        raise ValueError(f"Unknown experiment run IDs: {', '.join(missing_ids)}")
    left_metrics = load_registered_metrics(database, left_run_id)
    right_metrics = load_registered_metrics(database, right_run_id)
    return compare_metrics(left_run_id, left_metrics, right_run_id, right_metrics)
