"""Specify index row granularity, types, primary keys and ranges in DuckDB DDL."""

from __future__ import annotations

import duckdb


def initialize_registry(connection: duckdb.DuckDBPyConnection) -> None:
    """Create four normalized tables with repeatable DDL."""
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
    # Enforce parent-child consistency through full replacement to avoid DuckDB DELETE constraints
    # within a transaction.
    connection.execute(query_create_runs)
    connection.execute(query_create_artifacts)
    connection.execute(query_create_parameters)
    connection.execute(query_create_metrics)
