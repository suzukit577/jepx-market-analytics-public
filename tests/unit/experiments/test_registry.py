"""Check atomic DuckDB index replacement, search and comparison."""

from pathlib import Path

import duckdb
import pytest

from jepx_market_analytics.experiments.contracts import RunStatus
from jepx_market_analytics.experiments.registry import (
    compare_registered_runs,
    index_artifact_runs,
    list_registered_runs,
)
from tests.unit.experiments.helpers import create_complete_run


def test_registry_reindex_is_idempotent_and_searchable(tmp_path: Path) -> None:
    artifact_root = tmp_path / "artifacts"
    database = tmp_path / "registry.duckdb"
    complete_run_id = "forecast-v1-20261009T000000Z-11111111"
    create_complete_run(artifact_root, complete_run_id)
    incomplete_directory = artifact_root / "unfinished-run"
    incomplete_directory.mkdir()
    (incomplete_directory / "partial.bin").write_bytes(b"partial")

    first = index_artifact_runs(artifact_root, database)
    second = index_artifact_runs(artifact_root, database)

    assert first == second
    assert first.runs == 2
    assert first.complete_runs == 1
    assert first.incomplete_runs == 1
    runs = list_registered_runs(database)
    assert {run.run_id for run in runs} == {complete_run_id, "unfinished-run"}
    completed = list_registered_runs(database, status=RunStatus.COMPLETE)
    assert [run.run_id for run in completed] == [complete_run_id]
    assert list_registered_runs(database, run_type="forecast-v1")[0].run_id == complete_run_id

    query_count_runs = "SELECT count(*) FROM experiment_run;"
    query_absolute_parameters = """
        SELECT
            count(*)
        FROM
            experiment_parameter
        WHERE
            value_text LIKE '/%'
            OR value_text LIKE 'file:///%'
        ;
    """
    with duckdb.connect(str(database), read_only=True) as connection:
        assert connection.execute(query_count_runs).fetchone() == (2,)
        assert connection.execute(query_absolute_parameters).fetchone() == (0,)


def test_registry_compares_matching_metrics_between_runs(tmp_path: Path) -> None:
    artifact_root = tmp_path / "artifacts"
    database = tmp_path / "registry.duckdb"
    left_run_id = "forecast-v1-20261009T000000Z-11111111"
    right_run_id = "forecast-v1-20261009T000100Z-22222222"
    create_complete_run(artifact_root, left_run_id, score=2.0)
    create_complete_run(artifact_root, right_run_id, score=1.5)
    index_artifact_runs(artifact_root, database)

    comparisons = compare_registered_runs(database, left_run_id, right_run_id)

    score = next(
        comparison
        for comparison in comparisons
        if comparison.source_artifact == "forecast_summary.json"
        and comparison.metric_name == "score"
    )
    assert score.difference == -0.5
    mae = next(
        comparison
        for comparison in comparisons
        if comparison.source_artifact == "forecast_metrics.csv"
        and comparison.metric_name == "mae_yen_per_kwh"
        and '"model_name":"ridge"' in comparison.dimensions_json
    )
    assert mae.difference == -0.5


def test_registry_rejects_unknown_run_ids_before_comparison(tmp_path: Path) -> None:
    """Distinguish unknown IDs from runs with no shared metrics."""
    artifact_root = tmp_path / "artifacts"
    database = tmp_path / "registry.duckdb"
    run_id = "forecast-v1-20261009T000000Z-11111111"
    create_complete_run(artifact_root, run_id)
    index_artifact_runs(artifact_root, database)

    with pytest.raises(ValueError, match="missing-run"):
        compare_registered_runs(database, run_id, "missing-run")
