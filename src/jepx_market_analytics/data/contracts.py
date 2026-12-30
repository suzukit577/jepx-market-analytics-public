"""Define provider-independent timestamps, input identifiers and validation errors."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from zoneinfo import ZoneInfo

JST = ZoneInfo("Asia/Tokyo")


class DataError(ValueError):
    """Report an external input that violates the pinned data contract."""


@dataclass(frozen=True)
class SourceRecord:
    """Identify the input bytes used in analysis and record their row count."""

    fiscal_year: int
    filename: str
    sha256: str
    bytes: int
    rows: int


def verify_hash(payload: bytes, expected: str, filename: str) -> str:
    """Return the input hash only if it matches the configured SHA-256 digest."""
    # Check raw bytes before decoding or normalization can hide version differences.
    actual = hashlib.sha256(payload).hexdigest()
    if actual != expected:
        raise DataError(f"{filename}: SHA-256 differs from the pinned configuration ({actual}).")
    return actual
