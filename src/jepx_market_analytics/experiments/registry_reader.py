"""Query runs and metrics without modifying the experiment index."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime
from pathlib import Path

import duckdb

from jepx_market_analytics.experiments.contracts import (
    ExperimentRun,
    MetricRecord,
    RunStatus,
)


def _rows_to_runs(rows: Sequence[tuple[object, ...]]) -> tuple[ExperimentRun, ...]:
    """Convert DuckDB rows to public records and isolate column order dependencies here."""
    return tuple(
        ExperimentRun(
            run_id=str(row[0]),
            run_type=str(row[1]),
            relative_path=str(row[2]),
            status=RunStatus(str(row[3])),
            status_detail=str(row[4]) if row[4] is not None else None,
            started_at=_timestamp(row[5]),
            completed_at=_timestamp(row[6]),
            duration_seconds=_optional_float(row[7]),
            input_database_fingerprint=str(row[8]) if row[8] is not None else None,
            config_sha256=str(row[9]) if row[9] is not None else None,
            source_digest=str(row[10]) if row[10] is not None else None,
            git_commit=str(row[11]) if row[11] is not None else None,
            git_dirty=bool(row[12]) if row[12] is not None else None,
            random_seed=_optional_integer(row[13]),
            period_start=row[14] if isinstance(row[14], date) else None,
            period_end=row[15] if isinstance(row[15], date) else None,
            manifest_sha256=str(row[16]) if row[16] is not None else None,
        )
        for row in rows
    )


def _timestamp(value: object) -> datetime | None:
    """
    Return absolute times as strings formatted by DuckDB to avoid extra time zone dependencies.
    """
    return datetime.fromisoformat(value) if isinstance(value, str) else None


def _optional_float(value: object) -> float | None:
    """Convert only DuckDB numeric values to float."""
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _optional_integer(value: object) -> int | None:
    """Convert only DuckDB BIGINT values to Python integers."""
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def list_registered_runs(
    database: Path,
    *,
    status: RunStatus | None = None,
    run_type: str | None = None,
) -> tuple[ExperimentRun, ...]:
    """Filter optionally by status and type and return runs by completion time, newest first."""
    query_select_runs = """
        SELECT
            run_id
            , run_type
            , relative_path
            , status
            , status_detail
            , CAST(started_at AS VARCHAR) AS started_at
            , CAST(completed_at AS VARCHAR) AS completed_at
            , duration_seconds
            , input_database_fingerprint
            , config_sha256
            , source_digest
            , git_commit
            , git_dirty
            , random_seed
            , period_start
            , period_end
            , manifest_sha256
        FROM
            experiment_run
        WHERE
            (CAST(? AS VARCHAR) IS NULL OR status = ?)
            AND (CAST(? AS VARCHAR) IS NULL OR run_type = ?)
        ORDER BY
            completed_at DESC NULLS LAST
            , run_id ASC
        ;
    """
    status_value = status.value if status is not None else None
    parameters = (status_value, status_value, run_type, run_type)
    with duckdb.connect(str(database), read_only=True) as connection:
        rows = connection.execute(query_select_runs, parameters).fetchall()
    return _rows_to_runs(rows)


def load_registered_metrics(database: Path, run_id: str) -> tuple[MetricRecord, ...]:
    """Return one run's metrics ordered by stable comparison keys."""
    query_select_metrics = """
        SELECT
            run_id
            , source_artifact
            , observation_index
            , metric_name
            , dimensions_json
            , metric_value
        FROM
            experiment_metric
        WHERE
            run_id = ?
        ORDER BY
            source_artifact ASC
            , metric_name ASC
            , dimensions_json ASC
            , observation_index ASC
        ;
    """
    with duckdb.connect(str(database), read_only=True) as connection:
        rows = connection.execute(query_select_metrics, (run_id,)).fetchall()
    return tuple(
        MetricRecord(
            run_id=str(row[0]),
            source_artifact=str(row[1]),
            observation_index=int(row[2]),
            metric_name=str(row[3]),
            dimensions_json=str(row[4]),
            metric_value=float(row[5]),
        )
        for row in rows
    )
