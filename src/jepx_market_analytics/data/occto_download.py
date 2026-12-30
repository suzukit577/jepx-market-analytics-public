"""Save pinned monthly OCCTO interconnector flows."""

from __future__ import annotations

import time
from datetime import datetime

from jepx_market_analytics.data.contracts import JST, verify_hash
from jepx_market_analytics.data.interconnector import parse_interconnector_csv
from jepx_market_analytics.data.interconnector_config import InterconnectorDataConfig
from jepx_market_analytics.data.interconnector_contracts import SOURCE_COLUMNS
from jepx_market_analytics.data.interconnector_source import (
    InterconnectorSourceRecord,
    iter_interconnector_snapshots,
    month_bounds,
)
from jepx_market_analytics.data.occto import SOURCE_PAGE, OcctoBulkClient
from jepx_market_analytics.data.raw_snapshot import write_exclusive_bytes, write_exclusive_json


def _write_manifest(
    config: InterconnectorDataConfig,
    month: str,
    record: InterconnectorSourceRecord,
    headers: dict[str, str | None],
) -> None:
    """Record retrieval parameters and response identifiers in JSON alongside raw bytes."""
    start, end = month_bounds(month, config)
    target = config.raw_dir / record.filename
    manifest = {
        "provider": "Organization for Cross-regional Coordination of Transmission Operators",
        "dataset": "interconnector_flow_actual",
        "period": month,
        "filename": record.filename,
        "sha256": record.sha256,
        "bytes": record.bytes,
        "rows": record.rows,
        "usable_rows": record.usable_rows,
        "empty_rows": record.empty_rows,
        "incomplete_groups": record.incomplete_groups,
        "missing_grid_rows": record.missing_grid_rows,
        "downloaded_at": record.downloaded_at,
        "source_page": SOURCE_PAGE,
        "method": "POST via the official bulk-download screen",
        "request_start": start.isoformat(),
        "request_end": end.isoformat(),
        "interconnector_codes": config.interconnector_codes,
        "encoding": config.encoding,
        "columns": list(SOURCE_COLUMNS),
        "response_headers": headers,
    }
    write_exclusive_json(target.with_suffix(".download.json"), manifest)


def download_interconnector_flow(
    config: InterconnectorDataConfig,
) -> list[InterconnectorSourceRecord]:
    """Fetch missing months and recheck hashes and formats for every month."""
    config.raw_dir.mkdir(parents=True, exist_ok=True)
    missing = [
        month
        for month in sorted(config.expected_sha256)
        if not (config.raw_dir / config.filename(month)).exists()
    ]
    client: OcctoBulkClient | None = None
    for position, month in enumerate(missing):
        if client is None:
            client = OcctoBulkClient()
            client.open()
        start, end = month_bounds(month, config)
        result = client.download_month(start, end, tuple(config.interconnector_codes))
        filename = config.filename(month)
        digest = verify_hash(result.payload, config.expected_sha256[month], filename)
        table = parse_interconnector_csv(
            result.payload,
            start,
            end,
            config.encoding,
            set(config.interconnector_codes),
        )
        downloaded_at = datetime.now(JST).isoformat()
        record = InterconnectorSourceRecord(
            month,
            filename,
            digest,
            len(result.payload),
            table.source_rows,
            len(table.intervals),
            table.empty_rows,
            table.incomplete_groups,
            table.missing_grid_rows,
            downloaded_at,
        )
        target = config.raw_dir / filename
        # Verify the contract before saving to keep HTML and error responses out of raw data.
        write_exclusive_bytes(target, result.payload)
        _write_manifest(config, month, record, result.response_headers)
        if position + 1 < len(missing):
            time.sleep(config.request_delay_seconds)
    return [record for _, record in iter_interconnector_snapshots(config)]
