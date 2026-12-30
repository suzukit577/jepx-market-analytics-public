"""Validate downloaded HJKS outage CSVs and normalize them for analysis."""

from __future__ import annotations

import csv
import io
import math
from dataclasses import dataclass
from datetime import date, datetime

from jepx_market_analytics.data.config import HjksSnapshotConfig
from jepx_market_analytics.data.contracts import JST, DataError, verify_hash

OUTAGE_COLUMNS = (
    "エリア",
    "発電事業者",
    "発電所コード",
    "発電所名",
    "発電形式",
    "ユニット名",
    "認可出力",
    "停止区分",
    "種別",
    "低下量",
    "停止日時",
    "復旧見通し",
    "復旧予定日",
    "停止原因",
    "最終更新日時",
)
AREA_NAMES = {
    "北海道": "hokkaido",
    "東北": "tohoku",
    "東京": "tokyo",
    "中部": "chubu",
    "北陸": "hokuriku",
    "関西": "kansai",
    "中国": "chugoku",
    "四国": "shikoku",
    "九州": "kyushu",
    "沖縄": "okinawa",
}
OUTAGE_TYPES = {"計画停止", "計画外停止", "出力低下"}


@dataclass(frozen=True)
class OutageEvent:
    """Represent one HJKS record, including subsequent revisions."""

    source_row_number: int
    area_id: str
    operator: str
    plant_code: str
    plant_name: str
    generation_type: str | None
    unit_name: str
    capacity_mw: float
    outage_type: str
    classification: str | None
    reduction_mw: float | None
    outage_start: datetime
    recovery_outlook: bool
    recovery_scheduled_date: date | None
    reason: str | None
    last_updated_at: datetime

    @property
    def impact_mw(self) -> float:
        """Return full authorized output for shutdowns and the reported reduction otherwise."""
        return self.reduction_mw if self.reduction_mw is not None else self.capacity_mw


@dataclass(frozen=True)
class OutageSnapshot:
    """Identify an HJKS download by hash and retrieval time."""

    filename: str
    sha256: str
    bytes: int
    downloaded_at: datetime
    events: tuple[OutageEvent, ...]


def _timestamp(value: str, line: int, column: str) -> datetime:
    """Parse minute-resolution HJKS timestamps as timezone-aware JST."""
    try:
        return datetime.strptime(value, "%Y/%m/%d %H:%M").replace(tzinfo=JST)
    except ValueError as exc:
        raise DataError(f"HJKS line {line}: invalid {column}.") from exc


def _optional_date(value: str, line: int) -> date | None:
    """Parse an optional restoration date without assuming an end-of-day time."""
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y/%m/%d").date()
    except ValueError as exc:
        raise DataError(f"HJKS line {line}: invalid recovery date.") from exc


def _mw(value: str, line: int, column: str, *, allow_zero: bool) -> float:
    """Convert reported kW to finite MW, allowing zero."""
    try:
        result = float(value) / 1_000.0
    except ValueError as exc:
        raise DataError(f"HJKS line {line}: invalid {column}.") from exc
    if not math.isfinite(result) or result < 0 or (not allow_zero and result == 0):
        rule = "nonnegative" if allow_zero else "positive"
        raise DataError(f"HJKS line {line}: {column} must be finite and {rule}.")
    return result


def parse_outage_csv(payload: bytes) -> tuple[OutageEvent, ...]:
    """Parse the verified CP932 format and retain published revisions."""
    try:
        reader = csv.reader(io.StringIO(payload.decode("cp932", errors="strict")), strict=True)
        if tuple(next(reader, ())) != OUTAGE_COLUMNS:
            raise DataError("HJKS CSV must have the audited 15-column schema.")
        events = []
        for index, source_row in enumerate(reader, start=2):
            # Strip the known extra trailing empty cell on data rows only.
            if len(source_row) != 16 or source_row[-1] != "":
                raise DataError(f"HJKS line {index}: unexpected trailing-column schema.")
            row = source_row[:-1]
            if row[0] not in AREA_NAMES or row[7] not in OUTAGE_TYPES:
                raise DataError(f"HJKS line {index}: unknown area or outage type.")
            reduction = _mw(row[9], index, "reduction", allow_zero=False) if row[9] else None
            if (row[7] == "出力低下") != (reduction is not None):
                raise DataError(f"HJKS line {index}: reduction must match outage type.")
            if row[11] not in {"あり", "なし"}:
                raise DataError(f"HJKS line {index}: invalid recovery outlook.")
            mandatory = (row[1], row[2], row[3], row[5], row[6], row[10], row[14])
            if not all(mandatory):
                raise DataError(f"HJKS line {index}: missing required value.")
            events.append(
                OutageEvent(
                    index,
                    AREA_NAMES[row[0]],
                    row[1],
                    row[2],
                    row[3],
                    row[4] or None,
                    row[5],
                    _mw(row[6], index, "capacity", allow_zero=True),
                    row[7],
                    row[8] or None,
                    reduction,
                    _timestamp(row[10], index, "outage start"),
                    row[11] == "あり",
                    _optional_date(row[12], index),
                    row[13] or None,
                    _timestamp(row[14], index, "last update"),
                )
            )
    except (UnicodeError, csv.Error) as exc:
        raise DataError("HJKS CSV is not valid CP932 CSV.") from exc
    if not events:
        raise DataError("HJKS CSV contains no outage events.")
    return tuple(events)


def load_outage_snapshot(config: HjksSnapshotConfig) -> OutageSnapshot:
    """Load the configured snapshot even if newer values are available."""
    try:
        payload = config.raw_file.read_bytes()
    except OSError as exc:
        raise DataError(
            f"Cannot read {config.raw_file.name}; acquire the pinned HJKS CSV."
        ) from exc
    digest = verify_hash(payload, config.expected_sha256, config.raw_file.name)
    return OutageSnapshot(
        config.raw_file.name,
        digest,
        len(payload),
        config.downloaded_at,
        parse_outage_csv(payload),
    )
