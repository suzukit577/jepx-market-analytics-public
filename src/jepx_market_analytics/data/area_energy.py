"""Validate the monthly Tokyo supply and demand ZIP and normalize half-hourly values."""

from __future__ import annotations

import csv
import io
import json
import math
import re
from calendar import monthrange
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal
from zipfile import BadZipFile, ZipFile

from jepx_market_analytics.data.config import AreaEnergySourceConfig
from jepx_market_analytics.data.contracts import JST, DataError, verify_hash

type AreaEnergySeries = Literal["actual", "forecast", "bg_plan"]
SERIES_BY_TOKEN: dict[str, AreaEnergySeries] = {
    "JISEKI": "actual",
    "YOSOKU": "forecast",
    "BGKEI": "bg_plan",
}
FILE_PATTERN = re.compile(r"^AREA_(JISEKI|YOSOKU|BGKEI)_([0-9]{8})\.csv$")
METADATA_COLUMNS = ("ファイル更新日", "ファイル更新時間", "対象年月日")
INTERVAL_COLUMNS = (
    "日付",
    "時間コマ",
    "時間帯＿自",
    "時間帯＿至",
    "エリア総需要量",
    "エリア総発電量",
    "エリア風力・太陽光発電量",
)


@dataclass(frozen=True)
class AreaEnergyInterval:
    """Represent half-hourly energy in one Tokyo area release."""

    source_file: str
    series: AreaEnergySeries
    delivery_start: datetime
    delivery_end: datetime
    slot: int
    demand_mwh: float
    generation_mwh: float
    wind_solar_mwh: float
    source_updated_at: datetime
    available_at: datetime | None = None
    availability_basis: str = "unavailable_in_historical_archive"


@dataclass(frozen=True)
class AreaEnergySnapshot:
    """Pair the monthly ZIP hash and retrieval time with every converted row."""

    filename: str
    sha256: str
    bytes: int
    downloaded_at: datetime
    provider: str
    dataset: str
    area_id: str
    year_month: str
    intervals: tuple[AreaEnergyInterval, ...]


def _column_name(value: str) -> str:
    """Normalize minor spacing differences while preserving detectable column name changes."""
    # Allow changing parentheses around units but detect changes to field names.
    without_units = re.sub(r"(?:\([^)]*\)|\[[^]]*\])", "", value)
    return without_units.replace("_", "＿")


def _timestamp(day: str, clock: str, filename: str) -> datetime:
    """Convert source timestamps at second precision to timezone-aware JST."""
    try:
        return datetime.strptime(f"{day} {clock}", "%Y%m%d %H:%M:%S").replace(tzinfo=JST)
    except ValueError as exc:
        raise DataError(f"{filename}: invalid source update timestamp.") from exc


def _energy_mwh(value: str, filename: str, line: int) -> float:
    """Convert half-hour kWh to finite nonnegative MWh."""
    try:
        result = float(value) / 1_000.0
    except ValueError as exc:
        raise DataError(f"{filename} line {line}: invalid energy value.") from exc
    if not math.isfinite(result) or result < 0:
        raise DataError(f"{filename} line {line}: energy must be finite and nonnegative.")
    return result


def _clock_minutes(value: str, *, interval_end: bool) -> int:
    """
    Parse times with different separators into minutes and allow end-of-day notation only for
    endpoints.
    """
    compact = value.replace(":", "")
    if not compact.isdigit() or len(compact) not in {3, 4}:
        return -1
    hour, minute = int(compact[:-2]), int(compact[-2:])
    # Allow 24:00 only as an endpoint to avoid an ambiguous delivery date.
    if hour == 24 and minute == 0 and interval_end:
        return 24 * 60
    if hour not in range(24) or minute not in {0, 30}:
        return -1
    return hour * 60 + minute


def _parse_csv(payload: bytes, filename: str, series: AreaEnergySeries) -> list[AreaEnergyInterval]:
    """Check metadata, columns and all 48 slots in one daily CSV."""
    try:
        rows = list(csv.reader(io.StringIO(payload.decode("cp932", errors="strict")), strict=True))
    except (UnicodeError, csv.Error) as exc:
        raise DataError(f"{filename}: not valid CP932 CSV.") from exc
    # Require two metadata rows, one header and 48 slots. Never fill missing rows downstream.
    if len(rows) != 51 or tuple(map(_column_name, rows[0])) != METADATA_COLUMNS:
        raise DataError(f"{filename}: unexpected metadata or row count.")
    if len(rows[1]) != 3 or tuple(map(_column_name, rows[2])) != INTERVAL_COLUMNS:
        raise DataError(f"{filename}: unexpected area-energy schema.")
    try:
        target_day = datetime.strptime(rows[1][2], "%Y%m%d").date()
    except ValueError as exc:
        raise DataError(f"{filename}: invalid target date.") from exc
    if not filename.endswith(f"_{target_day:%Y%m%d}.csv"):
        raise DataError(f"{filename}: target date differs from filename.")
    updated_at = _timestamp(rows[1][0], rows[1][1], filename)
    intervals = []
    for slot, row in enumerate(rows[3:], start=1):
        if len(row) != 7 or row[0] != f"{target_day:%Y%m%d}" or row[1] != str(slot):
            raise DataError(f"{filename} line {slot + 3}: invalid interval key.")
        start_minute = 30 * (slot - 1)
        end_minute = 30 * slot
        if _clock_minutes(row[2], interval_end=False) != start_minute or _clock_minutes(
            row[3], interval_end=True
        ) not in {end_minute, 0 if slot == 48 else -1}:
            raise DataError(f"{filename} line {slot + 3}: invalid interval clock.")
        start = datetime.combine(target_day, datetime.min.time(), JST) + timedelta(
            minutes=start_minute
        )
        intervals.append(
            AreaEnergyInterval(
                filename,
                series,
                start,
                start + timedelta(minutes=30),
                slot,
                _energy_mwh(row[4], filename, slot + 3),
                _energy_mwh(row[5], filename, slot + 3),
                _energy_mwh(row[6], filename, slot + 3),
                updated_at,
            )
        )
    return intervals


def parse_area_energy_archive(payload: bytes, year_month: str) -> tuple[AreaEnergyInterval, ...]:
    """Normalize only safe ZIPs containing all three series for every day of the month."""
    year, month = int(year_month[:4]), int(year_month[4:])
    expected = {
        f"AREA_{token}_{year_month}{day:02d}.csv"
        for token in SERIES_BY_TOKEN
        for day in range(1, monthrange(year, month)[1] + 1)
    }
    try:
        with ZipFile(io.BytesIO(payload)) as archive:
            names = archive.namelist()
            # An exact match rejects missing series, nested paths and unexpected files.
            if len(names) != len(set(names)) or set(names) != expected:
                raise DataError("Area-energy ZIP must contain exactly three daily series.")
            intervals = []
            for name in sorted(names):
                match = FILE_PATTERN.fullmatch(name)
                if match is None:
                    raise DataError(f"Area-energy ZIP contains an invalid member {name!r}.")
                intervals.extend(_parse_csv(archive.read(name), name, SERIES_BY_TOKEN[match[1]]))
    except BadZipFile as exc:
        raise DataError("Area-energy source is not a valid ZIP archive.") from exc
    return tuple(sorted(intervals, key=lambda row: (row.delivery_start, row.series)))


def load_area_energy_snapshot(config: AreaEnergySourceConfig) -> AreaEnergySnapshot:
    """Verify the pinned ZIP against its retrieval record and return one monthly snapshot."""
    try:
        payload = config.raw_file.read_bytes()
        manifest = json.loads(config.raw_file.with_suffix(".download.json").read_text("utf-8"))
        downloaded_at = datetime.fromisoformat(str(manifest["downloaded_at"]))
    except (OSError, KeyError, ValueError, json.JSONDecodeError) as exc:
        raise DataError(f"Cannot load acquisition record for {config.raw_file.name}.") from exc
    if downloaded_at.utcoffset() is None:
        raise DataError("Area-energy acquisition time must include a UTC offset.")
    digest = verify_hash(payload, config.expected_sha256, config.raw_file.name)
    # Reject mismatched raw data and retrieval records.
    if manifest.get("filename") != config.raw_file.name or manifest.get("sha256") != digest:
        raise DataError("Area-energy download manifest differs from the pinned archive.")
    intervals = parse_area_energy_archive(payload, config.year_month)
    return AreaEnergySnapshot(
        config.raw_file.name,
        digest,
        len(payload),
        downloaded_at,
        config.provider,
        config.dataset,
        config.area_id,
        config.year_month,
        intervals,
    )
