"""Load pinned monthly OCCTO interconnector flow files."""

from __future__ import annotations

import json
from calendar import monthrange
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from jepx_market_analytics.data.contracts import DataError, verify_hash
from jepx_market_analytics.data.interconnector import parse_interconnector_csv
from jepx_market_analytics.data.interconnector_config import InterconnectorDataConfig
from jepx_market_analytics.data.interconnector_contracts import InterconnectorFlowTable


@dataclass(frozen=True)
class InterconnectorSourceRecord:
    """Associate monthly OCCTO bytes with retrieval times and row counts."""

    period: str
    filename: str
    sha256: str
    bytes: int
    rows: int
    usable_rows: int
    empty_rows: int
    incomplete_groups: int
    missing_grid_rows: int
    downloaded_at: str | None


def month_bounds(month: str, config: InterconnectorDataConfig) -> tuple[date, date]:
    """Clip a calendar month to the configured date range."""
    year, month_number = (int(part) for part in month.split("-", maxsplit=1))
    first = date(year, month_number, 1)
    last = date(year, month_number, monthrange(year, month_number)[1])
    return max(first, config.start_date), min(last, config.end_date)


def _downloaded_at(path: Path) -> str | None:
    """Read retrieval times only from the manifest. Never infer missing times."""
    try:
        value: object = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(value, dict):
        return None
    downloaded_at = value.get("downloaded_at")
    return downloaded_at if isinstance(downloaded_at, str) else None


def iter_interconnector_snapshots(
    config: InterconnectorDataConfig,
) -> Iterator[tuple[InterconnectorFlowTable, InterconnectorSourceRecord]]:
    """Check hashes and formats one pinned monthly input at a time."""
    for month, expected_hash in sorted(config.expected_sha256.items()):
        filename = config.filename(month)
        path = config.raw_dir / filename
        try:
            payload = path.read_bytes()
        except OSError as exc:
            raise DataError(f"Cannot read {filename}. Run the download command first.") from exc
        digest = verify_hash(payload, expected_hash, filename)
        start, end = month_bounds(month, config)
        table = parse_interconnector_csv(
            payload, start, end, config.encoding, set(config.interconnector_codes)
        )
        yield (
            table,
            InterconnectorSourceRecord(
                month,
                filename,
                digest,
                len(payload),
                table.source_rows,
                len(table.intervals),
                table.empty_rows,
                table.incomplete_groups,
                table.missing_grid_rows,
                _downloaded_at(path.with_suffix(".download.json")),
            ),
        )
