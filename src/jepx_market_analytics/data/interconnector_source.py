"""OCCTO連系線潮流実績の月次ファイルを固定版として読み込む"""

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
    """OCCTOの月次入力バイト列を取得時刻と行数へ対応付ける"""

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
    """設定全体の両端で切った1つの暦月範囲を返す"""
    year, month_number = (int(part) for part in month.split("-", maxsplit=1))
    first = date(year, month_number, 1)
    last = date(year, month_number, monthrange(year, month_number)[1])
    return max(first, config.start_date), min(last, config.end_date)


def _downloaded_at(path: Path) -> str | None:
    """取得manifestが持つ時刻だけを読み、欠落時は推定しない"""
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
    """固定した月次入力を一度に一ファイルだけ読み、ハッシュと形式を検査する"""
    for month, expected_hash in sorted(config.expected_sha256.items()):
        filename = config.filename(month)
        path = config.raw_dir / filename
        try:
            payload = path.read_bytes()
        except OSError as exc:
            raise DataError(
                f"{filename}を読めません。先に取得コマンドを実行してください。"
            ) from exc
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
