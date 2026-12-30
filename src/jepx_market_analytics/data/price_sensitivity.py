"""Convert JEPX price sensitivity CSVs to validated half-hourly records."""

from __future__ import annotations

import csv
import io
import math
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from jepx_market_analytics.data.contracts import JST, DataError, SourceRecord
from jepx_market_analytics.data.jepx_snapshot import verify_jepx_payload
from jepx_market_analytics.data.sensitivity_config import PriceSensitivityDataConfig

SOURCE_COLUMNS = (
    "年月日",
    "時刻コード",
    "システムプライス",
    "売500MW",
    "買500MW",
    "売1000MW",
    "買1000MW",
    "売5000MW",
    "買5000MW",
)


@dataclass(frozen=True)
class PriceSensitivityInterval:
    """Represent the base price and six hypothetical prices for one delivery slot."""

    delivery_start: datetime
    system_price_yen_per_kwh: float
    sell_500_mw_price_yen_per_kwh: float
    buy_500_mw_price_yen_per_kwh: float
    sell_1000_mw_price_yen_per_kwh: float
    buy_1000_mw_price_yen_per_kwh: float
    sell_5000_mw_price_yen_per_kwh: float
    buy_5000_mw_price_yen_per_kwh: float
    available_at_assumed: datetime
    availability_basis: str = "assumed_delivery_day_end"


@dataclass(frozen=True)
class PriceSensitivityTable:
    """Store chronological half-hourly JEPX price sensitivities."""

    intervals: tuple[PriceSensitivityInterval, ...]

    def between(self, start: date, end: date) -> PriceSensitivityTable:
        """Select inclusive delivery dates and reject empty periods."""
        selected = tuple(row for row in self.intervals if start <= row.delivery_start.date() <= end)
        if not selected:
            raise ValueError("Price-sensitivity period contains no intervals.")
        return PriceSensitivityTable(selected)


def _price(value: str, fiscal_year: int, line: int, column: str) -> float:
    """Accept only finite prices within the official range."""
    try:
        number = float(value)
    except ValueError as exc:
        raise DataError(f"FY{fiscal_year}, line {line}: invalid {column}.") from exc
    if not math.isfinite(number) or not 0.01 <= number <= 999.0:
        raise DataError(f"FY{fiscal_year}, line {line}: out-of-range {column}.")
    return number


def parse_price_sensitivity_csv(
    payload: bytes,
    fiscal_year: int,
    encoding: str = "cp932",
    source_end: date | None = None,
) -> PriceSensitivityTable:
    """Check columns, prices, order and fiscal-year coverage of 48 daily slots."""
    try:
        text = payload.decode(encoding, errors="strict")
    except UnicodeError as exc:
        raise DataError(f"FY{fiscal_year}: cannot decode CSV as {encoding}.") from exc
    start = date(fiscal_year, 4, 1)
    end = source_end + timedelta(days=1) if source_end else date(fiscal_year + 1, 4, 1)
    if not start < end <= date(fiscal_year + 1, 4, 1):
        raise DataError("source_end must lie inside the supplied fiscal year.")
    expected_rows = (end - start).days * 48
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    intervals: list[PriceSensitivityInterval] = []
    try:
        if tuple(next(reader, ())) != SOURCE_COLUMNS:
            raise DataError(f"FY{fiscal_year}: CSV must have the audited 9-column schema.")
        for index, row in enumerate(reader):
            line = index + 2
            if len(row) != len(SOURCE_COLUMNS) or index >= expected_rows:
                raise DataError(f"FY{fiscal_year}, line {line}: wrong row shape or extra slot.")
            day = start + timedelta(days=index // 48)
            code = index % 48 + 1
            if row[0] != day.strftime("%Y/%m/%d") or row[1] != str(code):
                raise DataError(
                    f"FY{fiscal_year}, line {line}: missing, duplicate, unordered or invalid slot; "
                    f"expected {day} code {code}."
                )
            values = [
                _price(value, fiscal_year, line, column)
                for column, value in zip(SOURCE_COLUMNS[2:], row[2:], strict=True)
            ]
            midnight = datetime.combine(day, time(), JST)
            # Without publication timestamps, use the upper bound of the stated same-day window.
            intervals.append(
                PriceSensitivityInterval(
                    delivery_start=midnight + timedelta(minutes=(code - 1) * 30),
                    system_price_yen_per_kwh=values[0],
                    sell_500_mw_price_yen_per_kwh=values[1],
                    buy_500_mw_price_yen_per_kwh=values[2],
                    sell_1000_mw_price_yen_per_kwh=values[3],
                    buy_1000_mw_price_yen_per_kwh=values[4],
                    sell_5000_mw_price_yen_per_kwh=values[5],
                    buy_5000_mw_price_yen_per_kwh=values[6],
                    available_at_assumed=midnight + timedelta(days=1),
                )
            )
    except csv.Error as exc:
        raise DataError(f"FY{fiscal_year}: malformed CSV.") from exc
    if len(intervals) != expected_rows:
        raise DataError(f"FY{fiscal_year}: expected {expected_rows} rows, found {len(intervals)}.")
    return PriceSensitivityTable(tuple(intervals))


def load_price_sensitivity(
    config: PriceSensitivityDataConfig,
) -> tuple[PriceSensitivityTable, list[SourceRecord]]:
    """Concatenate fiscal years without changing pinned inputs."""
    intervals: list[PriceSensitivityInterval] = []
    records: list[SourceRecord] = []
    for year in config.fiscal_years:
        filename = config.file_template.format(fiscal_year=year)
        try:
            payload = (config.raw_dir / filename).read_bytes()
        except OSError as exc:
            raise DataError(f"Cannot read {filename}. Run the download command first.") from exc
        snapshot, digest = verify_jepx_payload(payload, config, year, filename)
        end = config.source_end if year == config.fiscal_years[-1] else None
        annual = parse_price_sensitivity_csv(snapshot, year, config.encoding, end)
        intervals.extend(annual.intervals)
        records.append(SourceRecord(year, filename, digest, len(snapshot), len(annual.intervals)))
    return PriceSensitivityTable(tuple(intervals)), records
