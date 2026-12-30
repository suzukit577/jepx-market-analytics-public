"""Test artifact integrity, backward compatibility and exclusion of local details."""

import hashlib
import json
from pathlib import Path, PurePosixPath

from jepx_market_analytics.core.artifacts import write_json
from jepx_market_analytics.experiments.contracts import RunStatus
from jepx_market_analytics.experiments.scanner import scan_artifact_runs
from tests.unit.experiments.helpers import DATABASE_SHA256, GIT_COMMIT, create_complete_run


def test_scanner_normalizes_complete_run_without_absolute_paths(tmp_path: Path) -> None:
    artifact_root = tmp_path / "artifacts"
    run_id = "forecast-v1-20261009T000000Z-1234abcd"
    create_complete_run(artifact_root, run_id)

    indexed = scan_artifact_runs(artifact_root)

    assert len(indexed) == 1
    run = indexed[0].run
    assert run.status is RunStatus.COMPLETE
    assert run.relative_path == run_id
    assert run.run_type == "forecast-v1"
    assert run.input_database_fingerprint == DATABASE_SHA256
    assert run.config_sha256 is not None
    assert run.source_digest is not None and len(run.source_digest) == 64
    assert run.git_commit == GIT_COMMIT
    assert run.git_dirty is False
    assert run.random_seed == 577
    assert run.period_start is not None and run.period_start.isoformat() == "2024-01-01"
    assert run.period_end is not None and run.period_end.isoformat() == "2024-12-31"
    assert {artifact.relative_path for artifact in indexed[0].artifacts} >= {
        "model.bin",
        "config.toml",
    }
    assert all(artifact.hash_verified is True for artifact in indexed[0].artifacts)
    assert not any(parameter.parameter_name == "database" for parameter in indexed[0].parameters)
    assert not any(
        parameter.parameter_name == "snapshot_uri" for parameter in indexed[0].parameters
    )
    assert not any(parameter.parameter_name == "api_token" for parameter in indexed[0].parameters)
    assert any(
        parameter.parameter_name == "models.random_seed" and parameter.value_number == 577.0
        for parameter in indexed[0].parameters
    )
    assert any(metric.metric_name == "score" for metric in indexed[0].metrics)
    assert any(
        metric.metric_name == "mae_yen_per_kwh" and '"model_name":"ridge"' in metric.dimensions_json
        for metric in indexed[0].metrics
    )
    local_prefix = str(PurePosixPath("/", "Users"))
    assert not any(local_prefix in metric.dimensions_json for metric in indexed[0].metrics)
    assert not any("access_token" in metric.dimensions_json for metric in indexed[0].metrics)


def test_source_digest_is_independent_of_json_key_order(tmp_path: Path) -> None:
    artifact_root = tmp_path / "artifacts"
    create_complete_run(
        artifact_root,
        "forecast-v1-20261009T000000Z-11111111",
    )
    create_complete_run(
        artifact_root,
        "forecast-v1-20261009T000100Z-22222222",
        reverse_source_order=True,
    )

    indexed = scan_artifact_runs(artifact_root)

    assert indexed[0].run.source_digest == indexed[1].run.source_digest


def test_scanner_marks_missing_manifest_as_incomplete(tmp_path: Path) -> None:
    artifact_root = tmp_path / "artifacts"
    run_directory = artifact_root / "partial-run"
    run_directory.mkdir(parents=True)
    (run_directory / "config.toml").write_text("random_seed = 3\n", encoding="utf-8")

    indexed = scan_artifact_runs(artifact_root)

    assert indexed[0].run.status is RunStatus.INCOMPLETE
    assert indexed[0].run.status_detail == "run.json is missing"
    assert indexed[0].artifacts[0].sha256 is not None


def test_scanner_marks_modified_artifact_as_corrupt(tmp_path: Path) -> None:
    artifact_root = tmp_path / "artifacts"
    run_directory = create_complete_run(
        artifact_root,
        "forecast-v1-20261009T000000Z-1234abcd",
    )
    (run_directory / "model.bin").write_bytes(b"modified\n")

    indexed = scan_artifact_runs(artifact_root)

    assert indexed[0].run.status is RunStatus.CORRUPT
    assert "model.bin does not match" in (indexed[0].run.status_detail or "")
    model_artifact = next(
        artifact for artifact in indexed[0].artifacts if artifact.relative_path == "model.bin"
    )
    assert model_artifact.hash_verified is False


def test_scanner_does_not_claim_hash_verification_when_disabled(tmp_path: Path) -> None:
    artifact_root = tmp_path / "artifacts"
    create_complete_run(
        artifact_root,
        "forecast-v1-20261009T000000Z-1234abcd",
    )

    indexed = scan_artifact_runs(artifact_root, verify_hashes=False)

    assert indexed[0].run.status is RunStatus.INCOMPLETE
    assert indexed[0].run.status_detail == "artifact hashes were not verified"
    assert all(artifact.sha256 is None for artifact in indexed[0].artifacts)
    assert all(artifact.hash_verified is None for artifact in indexed[0].artifacts)


def test_scanner_uses_only_valid_sha256_metadata(tmp_path: Path) -> None:
    """
    Ignore malformed run.json hashes and recover SHA-256 from other records or computed values.
    """
    artifact_root = tmp_path / "artifacts"
    run_directory = create_complete_run(
        artifact_root,
        "forecast-v1-20261009T000000Z-1234abcd",
    )
    manifest_path = run_directory / "run.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest.update(
        {
            "input_database_fingerprint": "invalid",
            "config_sha256": "invalid",
            "source_digest": "invalid",
        }
    )
    write_json(manifest_path, manifest)

    run = scan_artifact_runs(artifact_root)[0].run

    assert run.input_database_fingerprint == DATABASE_SHA256
    assert run.config_sha256 == manifest["artifact_sha256"]["config.toml"]
    assert run.source_digest is not None and len(run.source_digest) == 64


def test_scanner_rejects_manifest_path_traversal_without_reading_target(tmp_path: Path) -> None:
    artifact_root = tmp_path / "artifacts"
    run_directory = artifact_root / "unsafe-run"
    run_directory.mkdir(parents=True)
    outside = artifact_root / "outside.txt"
    outside.write_text("private\n", encoding="utf-8")
    write_json(
        run_directory / "run.json",
        {
            "run_id": "unsafe-run",
            "completed_at": "2026-10-09T00:00:00+00:00",
            "artifact_sha256": {
                "../outside.txt": "0" * 64,
                "C:\\private\\secret.txt": "1" * 64,
            },
        },
    )

    indexed = scan_artifact_runs(artifact_root)

    assert indexed[0].run.status is RunStatus.CORRUPT
    assert not indexed[0].artifacts
    assert "C:\\private" not in (indexed[0].run.status_detail or "")
    assert outside.read_text(encoding="utf-8") == "private\n"


def test_scanner_marks_invalid_known_summary_as_corrupt(tmp_path: Path) -> None:
    artifact_root = tmp_path / "artifacts"
    run_directory = create_complete_run(
        artifact_root,
        "forecast-v1-20261009T000000Z-1234abcd",
    )
    (run_directory / "forecast_summary.json").write_text("not json\n", encoding="utf-8")
    manifest = run_directory / "run.json"
    stored = json.loads(manifest.read_text(encoding="utf-8"))
    stored["artifact_sha256"]["forecast_summary.json"] = hashlib.sha256(b"not json\n").hexdigest()
    write_json(manifest, stored)

    indexed = scan_artifact_runs(artifact_root)

    assert indexed[0].run.status is RunStatus.CORRUPT
    assert "forecast_summary.json could not be parsed" in (indexed[0].run.status_detail or "")


def test_scanner_marks_malformed_metrics_csv_as_corrupt(tmp_path: Path) -> None:
    """Index incomplete columns for repair without an unhandled exception."""
    artifact_root = tmp_path / "artifacts"
    run_directory = create_complete_run(
        artifact_root,
        "forecast-v1-20261009T000000Z-1234abcd",
    )
    malformed = b"model_name,score\nridge\n"
    (run_directory / "forecast_metrics.csv").write_bytes(malformed)
    manifest_path = run_directory / "run.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["artifact_sha256"]["forecast_metrics.csv"] = hashlib.sha256(malformed).hexdigest()
    write_json(manifest_path, manifest)

    indexed = scan_artifact_runs(artifact_root)

    assert indexed[0].run.status is RunStatus.CORRUPT
    assert "forecast_metrics.csv could not be parsed" in (indexed[0].run.status_detail or "")
