"""Validate half-hourly JEPX prices while preserving the official CSV."""

from __future__ import annotations

import csv
import io
import math
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from jepx_market_analytics.data.config import JepxDataConfig
from jepx_market_analytics.data.contracts import JST, DataError, SourceRecord
from jepx_market_analytics.data.jepx_snapshot import verify_jepx_payload

SOURCE_COLUMNS = (
    "受渡日",
    "時刻コード",
    "売り入札量(kWh)",
    "買い入札量(kWh)",
    "約定総量(kWh)",
    "システムプライス(円/kWh)",
    *(
        f"エリアプライス{area}(円/kWh)"
        for area in ("北海道", "東北", "東京", "中部", "北陸", "関西", "中国", "四国", "九州")
    ),
    "売りブロック入札総量(kWh)",
    "売りブロック約定総量(kWh)",
    "買いブロック入札総量(kWh)",
    "買いブロック約定総量(kWh)",
)


@dataclass(frozen=True)
class PriceSlot:
    """Represent a system price with delivery and information availability times."""

    delivery_start: datetime
    price_yen_per_kwh: float
    available_at_assumed: datetime
    available_at: datetime | None = None
    series_id: str = "system"
    availability_basis: str = "assumed_delivery_day_start"

    def __post_init__(self) -> None:
        """Reject naive timestamps, off-grid deliveries and invalid prices."""
        timestamps = (self.delivery_start, self.available_at_assumed, self.available_at)
        if any(value is not None and value.utcoffset() is None for value in timestamps):
            raise DataError("Price timestamps must be timezone-aware.")
        local = self.delivery_start.astimezone(JST)
        if local.minute not in (0, 30) or local.second or local.microsecond:
            raise DataError("Delivery timestamps must lie on the 30-minute JST grid.")
        if self.series_id != "system" or not math.isfinite(self.price_yen_per_kwh):
            raise DataError("Prices must be finite and belong to the system series.")

    @property
    def effective_available_at(self) -> datetime:
        """Prefer an observed publication time to the recorded assumption."""
        # Taking the earlier time would conceal an observed publication delay.
        return self.available_at if self.available_at is not None else self.available_at_assumed


@dataclass(frozen=True)
class PriceTable:
    """Map each JST delivery day to 48 slots from 00:00 through 23:30."""

    days: dict[date, tuple[PriceSlot, ...]]

    def __post_init__(self) -> None:
        """Require exactly 48 correctly ordered JST slots for every retained day."""
        for day, slots in self.days.items():
            start = datetime.combine(day, time(), JST)
            expected = tuple(start + timedelta(minutes=30 * slot) for slot in range(48))
            if tuple(slot.delivery_start for slot in slots) != expected:
                raise DataError(f"{day}: expected 48 unique, ordered delivery slots.")


def parse_annual_csv(
    payload: bytes, fiscal_year: int, encoding: str = "cp932", source_end: date | None = None
) -> PriceTable:
    """
    Reject changed columns, nonfinite values and departures from half-hourly fiscal-year coverage.
    """
    try:
        text = payload.decode(encoding, errors="strict")
    except UnicodeError as exc:
        raise DataError(f"FY{fiscal_year}: cannot decode CSV as {encoding}.") from exc
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    days: dict[date, list[PriceSlot]] = {}
    # JEPX filenames use fiscal years from April 1 through March 31.
    start = date(fiscal_year, 4, 1)
    # Require an explicit cutoff for incomplete fiscal years.
    end = source_end + timedelta(days=1) if source_end is not None else date(fiscal_year + 1, 4, 1)
    if not start < end <= date(fiscal_year + 1, 4, 1):
        raise DataError("source_end must lie inside the supplied fiscal year.")
    expected_rows = (end - start).days * 48
    row_count = 0
    try:
        if tuple(next(reader, ())) != SOURCE_COLUMNS:
            raise DataError(f"FY{fiscal_year}: CSV must have the audited 19-column schema.")
        for index, row in enumerate(reader):
            line = index + 2
            if len(row) != len(SOURCE_COLUMNS):
                raise DataError(f"FY{fiscal_year}, line {line}: wrong column count.")
            if index >= expected_rows:
                raise DataError(f"FY{fiscal_year}: extra rows or duplicate slots.")
            # Sorting or deduplicating can hide gaps and change same-slot differences.
            # Compare the original order directly with the 48 expected slots.
            day = start + timedelta(days=index // 48)
            code = index % 48 + 1
            if row[0] != day.strftime("%Y/%m/%d") or row[1] != str(code):
                raise DataError(
                    f"FY{fiscal_year}, line {line}: missing, duplicate, unordered or invalid slot; "
                    f"expected {day} code {code}."
                )
            # Check unused columns too so provider format changes remain visible.
            for column, value in zip(SOURCE_COLUMNS[2:], row[2:], strict=True):
                try:
                    number = float(value)
                except ValueError as exc:
                    raise DataError(f"FY{fiscal_year}, line {line}: invalid {column}.") from exc
                if not math.isfinite(number):
                    raise DataError(f"FY{fiscal_year}, line {line}: non-finite {column}.")
            # The CSV lacks publication history. Record midnight separately as a modeling assumption
            # and leave the observed publication time in `available_at` unset.
            midnight = datetime.combine(day, time(), JST)
            days.setdefault(day, []).append(
                PriceSlot(
                    delivery_start=midnight + timedelta(minutes=(code - 1) * 30),
                    price_yen_per_kwh=float(row[5]),
                    available_at_assumed=midnight,
                )
            )
            row_count += 1
    except csv.Error as exc:
        raise DataError(f"FY{fiscal_year}: malformed CSV.") from exc
    if row_count != expected_rows:
        raise DataError(f"FY{fiscal_year}: expected {expected_rows} rows, found {row_count}.")
    return PriceTable({day: tuple(slots) for day, slots in days.items()})


def load_prices(config: JepxDataConfig) -> tuple[PriceTable, list[SourceRecord]]:
    """Load pinned inputs without modifying the original bytes."""
    days: dict[date, tuple[PriceSlot, ...]] = {}
    records: list[SourceRecord] = []
    for year in config.fiscal_years:
        filename = config.file_template.format(fiscal_year=year)
        try:
            payload = (config.raw_dir / filename).read_bytes()
        except OSError as exc:
            raise DataError(f"Cannot read {filename}; run the download command first.") from exc
        # Reproduce the cutoff after appends and reject corrections at or before it.
        snapshot, digest = verify_jepx_payload(payload, config, year, filename)
        end = config.source_end if year == config.fiscal_years[-1] else None
        annual = parse_annual_csv(snapshot, year, config.encoding, end)
        days.update(annual.days)
        records.append(SourceRecord(year, filename, digest, len(snapshot), len(annual.days) * 48))
    return PriceTable(days), records
