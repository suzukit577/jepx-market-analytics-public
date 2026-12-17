"""実験台帳の行粒度、型、主キー、値域をDuckDB DDLで固定する"""

from __future__ import annotations

import duckdb


def initialize_registry(connection: duckdb.DuckDBPyConnection) -> None:
    """再実行可能なDDLで4つの正規化テーブルを用意する"""
    query_create_runs = """
        CREATE TABLE IF NOT EXISTS experiment_run (
            run_id VARCHAR PRIMARY KEY
            , run_type VARCHAR NOT NULL
            , relative_path VARCHAR NOT NULL
            , status VARCHAR NOT NULL
            , status_detail VARCHAR
            , started_at TIMESTAMPTZ
            , completed_at TIMESTAMPTZ
            , duration_seconds DOUBLE
            , input_database_fingerprint VARCHAR
            , config_sha256 VARCHAR
            , source_digest VARCHAR
            , git_commit VARCHAR
            , git_dirty BOOLEAN
            , random_seed BIGINT
            , period_start DATE
            , period_end DATE
            , manifest_sha256 VARCHAR
            , CHECK (status IN ('complete', 'incomplete', 'corrupt'))
            , CHECK (duration_seconds IS NULL OR duration_seconds >= 0.0)
            , CHECK (period_end IS NULL OR period_start IS NULL OR period_end >= period_start)
        )
        ;
    """
    query_create_artifacts = """
        CREATE TABLE IF NOT EXISTS experiment_artifact (
            run_id VARCHAR NOT NULL
            , relative_path VARCHAR NOT NULL
            , format_name VARCHAR NOT NULL
            , size_bytes BIGINT NOT NULL
            , sha256 VARCHAR
            , declared_sha256 VARCHAR
            , hash_verified BOOLEAN
            , PRIMARY KEY (run_id, relative_path)
            , CHECK (size_bytes >= 0)
        )
        ;
    """
    query_create_parameters = """
        CREATE TABLE IF NOT EXISTS experiment_parameter (
            run_id VARCHAR NOT NULL
            , source_artifact VARCHAR NOT NULL
            , parameter_name VARCHAR NOT NULL
            , value_type VARCHAR NOT NULL
            , value_text VARCHAR
            , value_number DOUBLE
            , value_boolean BOOLEAN
            , PRIMARY KEY (run_id, source_artifact, parameter_name)
        )
        ;
    """
    query_create_metrics = """
        CREATE TABLE IF NOT EXISTS experiment_metric (
            run_id VARCHAR NOT NULL
            , source_artifact VARCHAR NOT NULL
            , observation_index INTEGER NOT NULL
            , metric_name VARCHAR NOT NULL
            , dimensions_json VARCHAR NOT NULL
            , metric_value DOUBLE NOT NULL
            , PRIMARY KEY (run_id, source_artifact, observation_index, metric_name)
            , CHECK (observation_index >= 0)
            , CHECK (isfinite(metric_value))
        )
        ;
    """
    # DuckDBの同一transaction内DELETE制約を避け、親子整合性は全置換APIで保証する
    connection.execute(query_create_runs)
    connection.execute(query_create_artifacts)
    connection.execute(query_create_parameters)
    connection.execute(query_create_metrics)
