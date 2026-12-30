"""Detect tampering and unsafe references by comparing the manifest with run files."""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path, PurePosixPath

from jepx_market_analytics.core.artifacts import sha256_file
from jepx_market_analytics.experiments.contracts import ArtifactRecord
from jepx_market_analytics.experiments.documents import Document, is_absolute_local_path

SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")


def _safe_relative_artifact_name(value: str) -> bool:
    """Restrict manifest names to immediate children of the run directory."""
    relative = PurePosixPath(value)
    return (
        bool(value)
        and not relative.is_absolute()
        and not is_absolute_local_path(value)
        and len(relative.parts) == 1
        and relative.name not in {".", "..", "run.json"}
    )


def declared_hashes(manifest: Document, defects: list[str]) -> dict[str, str]:
    """Accept artifact hashes only for safe filenames directly under the run."""
    raw_hashes = manifest.get("artifact_sha256")
    if not isinstance(raw_hashes, Mapping):
        defects.append("run.json has no artifact_sha256 object")
        return {}
    declared: dict[str, str] = {}
    for raw_name, raw_digest in raw_hashes.items():
        if not isinstance(raw_name, str) or not _safe_relative_artifact_name(raw_name):
            defects.append("run.json contains an unsafe artifact name")
        elif not isinstance(raw_digest, str) or SHA256_PATTERN.fullmatch(raw_digest) is None:
            defects.append(f"run.json has an invalid SHA-256 for {raw_name}")
        else:
            declared[raw_name] = raw_digest
    return declared


def parse_timestamp(value: object, field: str, defects: list[str]) -> datetime | None:
    """Require absolute instants to avoid dependence on the local time zone."""
    if value is None:
        return None
    if not isinstance(value, str):
        defects.append(f"run.json has a non-string {field}")
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        defects.append(f"run.json has an invalid {field}")
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        defects.append(f"run.json has a timezone-naive {field}")
        return None
    return parsed


def duration_seconds(manifest: Document, defects: list[str]) -> float | None:
    """Return only finite nonnegative durations."""
    value = manifest.get("duration_seconds")
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        defects.append("run.json has a non-numeric duration_seconds")
        return None
    duration = float(value)
    if not math.isfinite(duration) or duration < 0.0:
        defects.append("run.json has an invalid duration_seconds")
        return None
    return duration


def artifact_records(
    run_id: str,
    run_directory: Path,
    expected_hashes: Mapping[str, str],
    *,
    manifest_exists: bool,
    verify_hashes: bool,
    defects: list[str],
) -> tuple[ArtifactRecord, ...]:
    """Inventory unknown formats without opening them and report manifest discrepancies."""
    actual_files: dict[str, Path] = {}
    for item in sorted(run_directory.iterdir(), key=lambda path: path.name):
        if item.name == "run.json":
            continue
        if is_absolute_local_path(item.name):
            defects.append("run directory contains a path-like artifact name")
        elif item.is_symlink():
            defects.append(f"{item.name} is a symbolic link")
        elif item.is_file():
            actual_files[item.name] = item
        elif item.is_dir():
            defects.append(f"{item.name} is a nested directory")

    records: list[ArtifactRecord] = []
    for name, path in actual_files.items():
        declared_sha256 = expected_hashes.get(name)
        if declared_sha256 is None:
            observed_sha256 = sha256_file(path)
            hash_verified: bool | None = None
        elif verify_hashes:
            observed_sha256 = sha256_file(path)
            hash_verified = observed_sha256 == declared_sha256
        else:
            # Keep unverified declarations distinct from verified values.
            observed_sha256 = None
            hash_verified = None
        if hash_verified is False:
            defects.append(f"{name} does not match its declared SHA-256")
        elif declared_sha256 is None and manifest_exists:
            defects.append(f"run.json does not list {name}")
        records.append(
            ArtifactRecord(
                run_id,
                name,
                path.suffix.lower().removeprefix(".") or "none",
                path.stat().st_size,
                observed_sha256,
                declared_sha256,
                hash_verified,
            )
        )
    for name in sorted(expected_hashes.keys() - actual_files.keys()):
        defects.append(f"run.json lists missing artifact {name}")
    return tuple(records)
