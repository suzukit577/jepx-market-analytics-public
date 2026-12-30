"""Choose representative run metadata across artifact generations."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping, Sequence
from datetime import date, datetime

from jepx_market_analytics.experiments.documents import (
    Document,
    flatten_document,
    is_absolute_local_path,
)
from jepx_market_analytics.experiments.integrity import SHA256_PATTERN

RUN_ID_PATTERN = re.compile(r"^(?P<run_type>.+)-\d{8}T\d{6}Z-[0-9a-f]{8}$")
GIT_COMMIT_PATTERN = re.compile(r"^[0-9a-fA-F]{7,64}$")


def _metadata_value(documents: Sequence[Document], names: Sequence[str]) -> object | None:
    """Check documents in order and return the first value matching a candidate name."""
    for document in documents:
        flattened = flatten_document(document)
        for name in names:
            for path, value in flattened.items():
                if path == name or path.endswith(f".{name}"):
                    return value
    return None


def metadata_text(documents: Sequence[Document], names: Sequence[str]) -> str | None:
    """Return string metadata excluding absolute machine paths."""
    value = _metadata_value(documents, names)
    if not isinstance(value, str) or is_absolute_local_path(value):
        return None
    return value


def metadata_sha256(documents: Sequence[Document], names: Sequence[str]) -> str | None:
    """Search documents then candidate names for the first valid SHA-256 digest."""
    for document in documents:
        flattened = flatten_document(document)
        for name in names:
            for path, value in flattened.items():
                if (
                    (path == name or path.endswith(f".{name}"))
                    and isinstance(value, str)
                    and SHA256_PATTERN.fullmatch(value) is not None
                ):
                    return value
    return None


def metadata_boolean(documents: Sequence[Document], names: Sequence[str]) -> bool | None:
    """Return only booleans already present in metadata without coercing strings."""
    value = _metadata_value(documents, names)
    return value if isinstance(value, bool) else None


def metadata_integer(documents: Sequence[Document], names: Sequence[str]) -> int | None:
    """Return only integer values that preserve seed semantics."""
    value = _metadata_value(documents, names)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    integer = int(value)
    return integer if float(integer) == float(value) else None


def metadata_date(documents: Sequence[Document], names: Sequence[str]) -> date | None:
    """Normalize evaluation or delivery dates to DATE and leave unknown formats unresolved."""
    value = _metadata_value(documents, names)
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def source_digest(environment: Document | None) -> str | None:
    """Combine Python source hashes into an order-independent code digest."""
    if environment is None:
        return None
    source_hashes = environment.get("package_source_sha256")
    if not isinstance(source_hashes, Mapping):
        return None
    normalized = sorted(
        (name, source_sha256)
        for name, source_sha256 in source_hashes.items()
        if isinstance(name, str)
        and isinstance(source_sha256, str)
        and not is_absolute_local_path(name)
        and SHA256_PATTERN.fullmatch(source_sha256) is not None
    )
    if not normalized:
        return None
    digest = hashlib.sha256()
    for name, source_sha256 in normalized:
        # Delimit filenames and hashes to distinguish concatenations with different boundaries.
        digest.update(name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(source_sha256.encode("ascii"))
        digest.update(b"\0")
    return digest.hexdigest()


def valid_git_commit(value: str | None) -> str | None:
    """Validate recorded commit IDs without invoking Git."""
    return value if value is not None and GIT_COMMIT_PATTERN.fullmatch(value) else None


def run_type(run_id: str, manifest: Document | None) -> str:
    """Prefer explicit analysis or build IDs. Infer IDs from names only for legacy manifests."""
    if manifest is not None:
        for field in ("analysis_id", "build_id", "experiment_id"):
            value = manifest.get(field)
            if isinstance(value, str) and value.strip() and not is_absolute_local_path(value):
                return value
    matched = RUN_ID_PATTERN.fullmatch(run_id)
    return matched.group("run_type") if matched is not None else run_id


def status_detail(defects: Sequence[str]) -> str | None:
    """Deduplicate findings into short reasons free of machine paths."""
    unique = tuple(dict.fromkeys(defects))
    return "; ".join(unique[:20]) if unique else None
