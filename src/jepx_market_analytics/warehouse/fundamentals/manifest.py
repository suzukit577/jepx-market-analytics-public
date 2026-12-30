"""Validate raw fundamentals and register provenance in Bronze."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path

import duckdb


def _manifest(path: Path) -> dict[str, object]:
    """Check raw file hashes against retrieval records and reject modified inputs."""
    manifest_path = path.with_suffix(path.suffix + ".download.json")
    try:
        value: object = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read acquisition manifest for {path.name}.") from exc
    if not isinstance(value, dict):
        raise ValueError(f"Acquisition manifest for {path.name} must be an object.")
    # Recompute the raw hash to detect version claims based on an altered manifest.
    payload = path.read_bytes()
    if value.get("sha256") != hashlib.sha256(payload).hexdigest():
        raise ValueError(f"Raw file {path.name} differs from its acquisition manifest.")
    return value


def _required_text(manifest: dict[str, object], name: str, path: Path) -> str:
    """Read a required nonempty string from a retrieval record."""
    value = manifest.get(name)
    if not isinstance(value, str) or not value:
        raise ValueError(f"Acquisition manifest for {path.name} has invalid {name}.")
    return value


def _required_int(manifest: dict[str, object], name: str, path: Path) -> int:
    """Read a required nonnegative integer from a retrieval record."""
    value = manifest.get(name)
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ValueError(f"Acquisition manifest for {path.name} has invalid {name}.")
    return value


def _downloaded_at(manifest: dict[str, object], path: Path) -> datetime:
    """Return the retrieval timestamp with an explicit UTC offset."""
    try:
        value = datetime.fromisoformat(_required_text(manifest, "downloaded_at", path))
    except ValueError as exc:
        raise ValueError(f"Acquisition manifest for {path.name} has invalid time.") from exc
    if value.utcoffset() is None:
        raise ValueError(f"Acquisition time for {path.name} has no UTC offset.")
    return value


def _snapshot_id(manifest: dict[str, object], path: Path) -> str:
    """Derive an input version ID from provider, dataset and hash to minimize collisions."""
    provider = _required_text(manifest, "provider", path).lower()
    dataset = _required_text(manifest, "dataset", path).lower()
    digest = _required_text(manifest, "sha256", path)
    # Combine a readable prefix and content hash so renaming files preserves version IDs.
    return f"{provider}-{dataset}-{digest[:16]}"


def _insert_snapshot(
    connection: duckdb.DuckDBPyConnection,
    path: Path,
    manifest: dict[str, object],
    row_count: int,
) -> str:
    """Register a single fundamentals input version in the existing Bronze schema."""
    snapshot_id = _snapshot_id(manifest, path)
    period_start = _required_text(manifest, "period_start", path)
    query = """
        INSERT INTO bronze.source_snapshot (
            snapshot_id
            , provider
            , dataset
            , period_label
            , fiscal_year
            , filename
            , sha256
            , byte_count
            , row_count
            , source_url
            , release_timestamp_status
            , downloaded_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ;
    """
    connection.execute(
        query,
        (
            snapshot_id,
            _required_text(manifest, "provider", path),
            _required_text(manifest, "dataset", path),
            f"{period_start}/{_required_text(manifest, 'period_end', path)}",
            int(period_start[:4]),
            path.name,
            _required_text(manifest, "sha256", path),
            _required_int(manifest, "byte_count", path),
            row_count,
            _required_text(manifest, "source_url", path),
            # Never substitute retrieval time for an unknown provider publication time.
            "download_time_only",
            _downloaded_at(manifest, path),
        ),
    )
    return snapshot_id
