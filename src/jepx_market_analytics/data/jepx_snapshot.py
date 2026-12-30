"""Extract the pinned analysis snapshot from a JEPX CSV updated during the fiscal year."""

from __future__ import annotations

from datetime import date
from typing import Protocol

from jepx_market_analytics.data.contracts import verify_hash


class AnnualJepxConfig(Protocol):
    """Specify the settings required to pin an append-only fiscal-year CSV."""

    fiscal_years: list[int]
    source_end: date | None
    expected_sha256: dict[str, str]


def _partial_source_end(config: AnnualJepxConfig, fiscal_year: int) -> date | None:
    """Return the pinned final delivery date only for an incomplete final year."""
    fiscal_year_end = date(fiscal_year + 1, 3, 31)
    if (
        fiscal_year != config.fiscal_years[-1]
        or config.source_end is None
        or config.source_end == fiscal_year_end
    ):
        return None
    return config.source_end


def select_fiscal_snapshot(payload: bytes, fiscal_year: int, source_end: date) -> bytes:
    """Keep the original header and bytes for 48 slots per day through the cutoff."""
    start = date(fiscal_year, 4, 1)
    expected_rows = (source_end - start).days * 48 + 48
    lines = payload.splitlines(keepends=True)
    # Compare the original audited bytes because reserialization can obscure formatting changes.
    return b"".join(lines[: expected_rows + 1])


def verify_jepx_payload(
    payload: bytes,
    config: AnnualJepxConfig,
    fiscal_year: int,
    filename: str,
) -> tuple[bytes, str]:
    """Select the pinned analysis snapshot and check its SHA-256 digest."""
    source_end = _partial_source_end(config, fiscal_year)
    snapshot = (
        select_fiscal_snapshot(payload, fiscal_year, source_end)
        if source_end is not None
        else payload
    )
    digest = verify_hash(snapshot, config.expected_sha256[str(fiscal_year)], filename)
    return snapshot, digest
