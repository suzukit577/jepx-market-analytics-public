"""Check run creation, completion and artifact hashes."""

import json
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from jepx_market_analytics.core.artifacts import (
    begin_artifact_run,
    code_reference,
    sha256_file,
)


def test_artifact_run_writes_manifest_last(tmp_path: Path) -> None:
    started = datetime(2026, 10, 9, 0, 0, tzinfo=UTC)
    run = begin_artifact_run(tmp_path, "analysis", started_at=started)
    payload = run.output / "result.txt"
    payload.write_text("result\n", encoding="utf-8")

    run.complete(
        {"analysis_id": "analysis"},
        completed_at=started + timedelta(seconds=2),
    )

    manifest = json.loads((run.output / "run.json").read_text(encoding="utf-8"))
    assert manifest["run_id"] == run.run_id
    assert manifest["analysis_id"] == "analysis"
    assert manifest["duration_seconds"] == 2.0
    assert manifest["artifact_sha256"] == {"result.txt": sha256_file(payload)}


def test_artifact_run_rejects_reserved_metadata(tmp_path: Path) -> None:
    run = begin_artifact_run(tmp_path, "analysis")

    with pytest.raises(ValueError, match="reserved"):
        run.complete({"run_id": "replacement"})


def test_code_reference_records_clean_commit(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Return commit and clean status only on successful fixed Git queries."""
    calls: list[tuple[str, ...]] = []

    def fake_run(
        command: tuple[str, ...],
        *,
        check: bool,
        capture_output: bool,
        text: bool,
    ) -> subprocess.CompletedProcess[str]:
        calls.append(command)
        assert check is False and capture_output is True and text is True
        output = "a" * 40 + "\n" if "rev-parse" in command else ""
        return subprocess.CompletedProcess(command, 0, output, "")

    monkeypatch.setattr(subprocess, "run", fake_run)

    assert code_reference(tmp_path) == {"git_commit": "a" * 40, "git_dirty": False}
    assert calls == [
        ("git", "-C", str(tmp_path), "rev-parse", "HEAD"),
        ("git", "-C", str(tmp_path), "status", "--porcelain", "--untracked-files=normal"),
    ]


def test_code_reference_records_dirty_and_missing_git(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Distinguish a modified working tree from unavailable Git."""
    responses = iter(
        (
            subprocess.CompletedProcess((), 0, "b" * 40 + "\n", ""),
            subprocess.CompletedProcess((), 0, " M tracked.py\n", ""),
        )
    )
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: next(responses))
    assert code_reference(tmp_path) == {"git_commit": "b" * 40, "git_dirty": True}

    def missing(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        raise FileNotFoundError

    monkeypatch.setattr(subprocess, "run", missing)
    assert code_reference(tmp_path) == {"git_commit": None, "git_dirty": None}


def test_capture_provenance_copies_configs_lock_and_environment(tmp_path: Path) -> None:
    """Store shared settings and dependency lock and return manifest hashes."""
    config = tmp_path / "analysis.toml"
    extra = tmp_path / "source.toml"
    config.write_text('analysis_id = "test"\n', encoding="utf-8")
    extra.write_text('source_id = "test"\n', encoding="utf-8")
    run = begin_artifact_run(tmp_path / "artifacts", "analysis")

    metadata = run.capture_provenance(config, {"source-config.toml": extra})

    assert (run.output / "config.toml").read_bytes() == config.read_bytes()
    assert (run.output / "source-config.toml").read_bytes() == extra.read_bytes()
    assert (run.output / "uv.lock").is_file()
    assert (run.output / "environment.json").is_file()
    assert metadata == {
        "config_sha256": sha256_file(config),
        "source_config_sha256": sha256_file(extra),
        "uv_lock_sha256": sha256_file(run.output / "uv.lock"),
    }
