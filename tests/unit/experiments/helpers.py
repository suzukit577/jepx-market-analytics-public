"""Build a small completed run for experiment index tests."""

from __future__ import annotations

from pathlib import Path, PurePosixPath

from jepx_market_analytics.core.artifacts import artifact_hashes, write_json

DATABASE_SHA256 = "a" * 64
GIT_COMMIT = "b" * 40
SOURCE_HASHES = {
    "jepx_market_analytics/a.py": "c" * 64,
    "jepx_market_analytics/b.py": "d" * 64,
}
SENSITIVE_VALUE = "must-not-be-indexed"


def create_complete_run(
    artifact_root: Path,
    run_id: str,
    *,
    score: float = 1.0,
    reverse_source_order: bool = False,
) -> Path:
    """
    Create a completed run with settings, environment, JSON summary, CSV metrics and an unknown
    format.
    """
    run_directory = artifact_root / run_id
    run_directory.mkdir(parents=True)
    database_path = PurePosixPath("/", "Users", "example", "private", "market.duckdb")
    result_path = PurePosixPath("/", "Users", "example", "private", "result.csv")
    temporary_path = PurePosixPath("/", "tmp", "private", "result.csv")
    file_uri = "file:" + "//host/private/snapshot"
    (run_directory / "config.toml").write_text(
        f'''analysis_id = "forecast-v1"
database = "{database_path}"
database_fingerprint = "{DATABASE_SHA256}"
snapshot_uri = "{file_uri}"
api_token = "<redacted>"

[window]
delivery_start = "2024-01-01"
evaluation_end = "2024-12-31"

[models]
random_seed = 577
enabled = ["ridge", "lightgbm"]
''',
        encoding="utf-8",
    )
    source_items = (
        reversed(tuple(SOURCE_HASHES.items())) if reverse_source_order else SOURCE_HASHES.items()
    )
    write_json(
        run_directory / "environment.json",
        {
            "python": "3.13.6",
            "packages": {"duckdb": "1.5.6"},
            "package_source_sha256": dict(source_items),
            "git_commit": GIT_COMMIT,
            "git_dirty": False,
        },
    )
    write_json(
        run_directory / "forecast_summary.json",
        {
            "score": score,
            "nested": {"observations": 48},
            "database_fingerprint": DATABASE_SHA256,
        },
    )
    (run_directory / "forecast_metrics.csv").write_text(
        "model_name,uses_topology,local_path,access_token,mae_yen_per_kwh,fit_seconds\n"
        f"ridge,False,{result_path},{SENSITIVE_VALUE},{score},0.1\n"
        f"lightgbm,True,{temporary_path},{SENSITIVE_VALUE},0.8,1.5\n",
        encoding="utf-8",
    )
    (run_directory / "model.bin").write_bytes(b"unknown format\n")
    write_json(
        run_directory / "run.json",
        {
            "run_id": run_id,
            "analysis_id": "forecast-v1",
            "started_at": "2026-10-09T00:00:00+00:00",
            "completed_at": "2026-10-09T00:00:02+00:00",
            "duration_seconds": 2.0,
            "artifact_sha256": artifact_hashes(run_directory),
        },
    )
    return run_directory
