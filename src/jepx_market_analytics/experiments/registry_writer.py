"""走査済みrunをDuckDBの列順へ変換し、1つのtransactionで全置換する"""

from __future__ import annotations

from collections.abc import Sequence

import duckdb

from jepx_market_analytics.experiments.contracts import IndexedRun


def _run_rows(indexed_runs: Sequence[IndexedRun]) -> list[tuple[object, ...]]:
    """run契約をexperiment_runの列順へ変換する"""
    return [
        (
            item.run.run_id,
            item.run.run_type,
            item.run.relative_path,
            item.run.status.value,
            item.run.status_detail,
            item.run.started_at,
            item.run.completed_at,
            item.run.duration_seconds,
            item.run.input_database_fingerprint,
            item.run.config_sha256,
            item.run.source_digest,
            item.run.git_commit,
            item.run.git_dirty,
            item.run.random_seed,
            item.run.period_start,
            item.run.period_end,
            item.run.manifest_sha256,
        )
        for item in indexed_runs
    ]


def _artifact_rows(indexed_runs: Sequence[IndexedRun]) -> list[tuple[object, ...]]:
    """成果物契約をexperiment_artifactの列順へ変換する"""
    return [
        (
            artifact.run_id,
            artifact.relative_path,
            artifact.format_name,
            artifact.size_bytes,
            artifact.sha256,
            artifact.declared_sha256,
            artifact.hash_verified,
        )
        for item in indexed_runs
        for artifact in item.artifacts
    ]


def _parameter_rows(indexed_runs: Sequence[IndexedRun]) -> list[tuple[object, ...]]:
    """パラメーター契約をexperiment_parameterの列順へ変換する"""
    return [
        (
            parameter.run_id,
            parameter.source_artifact,
            parameter.parameter_name,
            parameter.value_type,
            parameter.value_text,
            parameter.value_number,
            parameter.value_boolean,
        )
        for item in indexed_runs
        for parameter in item.parameters
    ]


def _metric_rows(indexed_runs: Sequence[IndexedRun]) -> list[tuple[object, ...]]:
    """指標契約をexperiment_metricの列順へ変換する"""
    return [
        (
            metric.run_id,
            metric.source_artifact,
            metric.observation_index,
            metric.metric_name,
            metric.dimensions_json,
            metric.metric_value,
        )
        for item in indexed_runs
        for metric in item.metrics
    ]


def replace_registry(
    connection: duckdb.DuckDBPyConnection,
    indexed_runs: Sequence[IndexedRun],
) -> None:
    """全テーブルを原子的に置換し、失敗時は直前の台帳を残す"""
    query_begin = "BEGIN;"
    query_delete_metrics = "DELETE FROM experiment_metric;"
    query_delete_parameters = "DELETE FROM experiment_parameter;"
    query_delete_artifacts = "DELETE FROM experiment_artifact;"
    query_delete_runs = "DELETE FROM experiment_run;"
    query_insert_runs = """
        INSERT INTO
            experiment_run (
                run_id
                , run_type
                , relative_path
                , status
                , status_detail
                , started_at
                , completed_at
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
            )
        VALUES
            (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ;
    """
    query_insert_artifacts = """
        INSERT INTO
            experiment_artifact (
                run_id
                , relative_path
                , format_name
                , size_bytes
                , sha256
                , declared_sha256
                , hash_verified
            )
        VALUES
            (?, ?, ?, ?, ?, ?, ?)
        ;
    """
    query_insert_parameters = """
        INSERT INTO
            experiment_parameter (
                run_id
                , source_artifact
                , parameter_name
                , value_type
                , value_text
                , value_number
                , value_boolean
            )
        VALUES
            (?, ?, ?, ?, ?, ?, ?)
        ;
    """
    query_insert_metrics = """
        INSERT INTO
            experiment_metric (
                run_id
                , source_artifact
                , observation_index
                , metric_name
                , dimensions_json
                , metric_value
            )
        VALUES
            (?, ?, ?, ?, ?, ?)
        ;
    """
    query_commit = "COMMIT;"
    query_rollback = "ROLLBACK;"
    connection.execute(query_begin)
    try:
        connection.execute(query_delete_metrics)
        connection.execute(query_delete_parameters)
        connection.execute(query_delete_artifacts)
        connection.execute(query_delete_runs)
        rows_by_query = (
            (query_insert_runs, _run_rows(indexed_runs)),
            (query_insert_artifacts, _artifact_rows(indexed_runs)),
            (query_insert_parameters, _parameter_rows(indexed_runs)),
            (query_insert_metrics, _metric_rows(indexed_runs)),
        )
        for query_sql, rows in rows_by_query:
            if rows:
                connection.executemany(query_sql, rows)
        connection.execute(query_commit)
    except Exception:
        connection.execute(query_rollback)
        raise
