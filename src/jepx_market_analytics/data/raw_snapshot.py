"""Preserve raw public data bytes and provenance unchanged."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from collections.abc import Mapping
from datetime import UTC, date, datetime
from pathlib import Path

from jepx_market_analytics.core.artifacts import sha256_file
from jepx_market_analytics.data.contracts import DataError


def snapshot_manifest_path(path: Path) -> Path:
    """Return the retrieval record path for a raw file."""
    return path.with_suffix(path.suffix + ".download.json")


def raw_snapshot_exists(
    path: Path,
    *,
    expected_metadata: Mapping[str, object] | None = None,
) -> bool:
    """Require both raw bytes and a retrieval record with a matching hash."""
    manifest = snapshot_manifest_path(path)
    if not path.is_file() or not manifest.is_file():
        return False
    digest = sha256_file(path)
    metadata = _load_manifest(manifest)
    if metadata.get("sha256") != digest or metadata.get("byte_count") != path.stat().st_size:
        raise DataError(f"Raw snapshot manifest does not match bytes: {path.name}.")
    if expected_metadata is not None and any(
        metadata.get(key) != value for key, value in expected_metadata.items()
    ):
        raise DataError(f"Raw snapshot manifest does not match requested scope: {path.name}.")
    return True


def _load_manifest(path: Path) -> dict[str, object]:
    """Read a retrieval record as a JSON object and reject malformed or non-object data."""
    try:
        value: object = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise DataError(f"Raw snapshot manifest cannot be parsed: {path.name}.") from exc
    if not isinstance(value, dict):
        raise DataError(f"Raw snapshot manifest must be an object: {path.name}.")
    return value


def _verify_manifest(path: Path, digest: str, byte_count: int) -> None:
    """Match the recorded hash and byte count to the data being saved."""
    metadata = _load_manifest(path)
    if metadata.get("sha256") != digest or metadata.get("byte_count") != byte_count:
        raise DataError(f"Raw snapshot manifest conflicts with bytes: {path.name}.")


def write_exclusive_bytes(path: Path, payload: bytes) -> None:
    """
    Hard-link the completed temporary file in the same directory without overwriting existing files.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            prefix=f".{path.name}.",
            dir=path.parent,
            delete=False,
        ) as output:
            temporary_path = Path(output.name)
            output.write(payload)
            output.flush()
            os.fsync(output.fileno())
        # Hard links expose only a completed inode at the final path and never replace an existing
        # target.
        os.link(temporary_path, path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def write_exclusive_json(path: Path, value: object) -> None:
    """Reject nonfinite numbers and create JSON files atomically and exclusively."""

    def json_default(item: object) -> str:
        """Convert only retrieval record dates and times to ISO strings."""
        if isinstance(item, date):
            return item.isoformat()
        raise TypeError(f"Unsupported JSON value: {type(item).__name__}")

    payload = (
        json.dumps(
            value,
            ensure_ascii=False,
            default=json_default,
            allow_nan=False,
            indent=2,
        )
        + "\n"
    ).encode("utf-8")
    write_exclusive_bytes(path, payload)


def save_raw_snapshot(
    path: Path,
    payload: bytes,
    *,
    metadata: Mapping[str, object],
    downloaded_at: datetime | None = None,
) -> None:
    """Create verified raw files exclusively and save retrieval records with SHA-256 digests."""
    if not payload:
        raise DataError("Raw snapshot payload must not be empty.")
    path.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(payload).hexdigest()
    manifest = snapshot_manifest_path(path)
    if path.exists():
        existing_digest = sha256_file(path)
        if existing_digest != digest:
            raise DataError(f"Raw snapshot already exists with different bytes: {path.name}.")
        if manifest.exists():
            _verify_manifest(manifest, digest, len(payload))
    else:
        if manifest.exists():
            _verify_manifest(manifest, digest, len(payload))
        write_exclusive_bytes(path, payload)
    if manifest.exists():
        return
    write_exclusive_json(
        manifest,
        {
            **metadata,
            "filename": path.name,
            "downloaded_at": downloaded_at or datetime.now(UTC),
            "sha256": digest,
            "byte_count": len(payload),
        },
    )
