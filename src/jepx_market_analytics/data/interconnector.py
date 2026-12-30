"""Validate and normalize five-minute OCCTO interconnector flows."""

from __future__ import annotations

import csv
import io
import math
from datetime import date, datetime, time, timedelta

from jepx_market_analytics.data.contracts import JST, DataError
from jepx_market_analytics.data.interconnector_contracts import (
    SOURCE_COLUMNS,
    SOURCE_NAME_TO_CODE,
    InterconnectorFlowInterval,
    InterconnectorFlowTable,
)


def _number(value: str, line: int, column: str) -> float:
    """Accept only finite MW values within a broad range for equipment ratings."""
    try:
        number = float(value)
    except ValueError as exc:
        raise DataError(f"OCCTO line {line}: invalid {column}.") from exc
    if not math.isfinite(number) or not -100_000.0 <= number <= 100_000.0:
        raise DataError(f"OCCTO line {line}: out-of-range {column}.")
    return number


def _optional_number(value: str, line: int, column: str) -> float | None:
    """Preserve blank fields as missing and validate reported numbers normally."""
    return None if value == "" else _number(value, line, column)


def _interval(day_text: str, time_text: str, line: int) -> tuple[datetime, int]:
    """Convert end times from 00:05 through 24:00 to five-minute interval starts."""
    try:
        day = datetime.strptime(day_text, "%Y/%m/%d").date()
        hour_text, minute_text = time_text.split(":", maxsplit=1)
        hour, minute = int(hour_text), int(minute_text)
    except (ValueError, TypeError) as exc:
        raise DataError(f"OCCTO line {line}: invalid date or time.") from exc
    end_minute = hour * 60 + minute
    if len(time_text) != 5 or not 5 <= end_minute <= 1440 or end_minute % 5:
        raise DataError(f"OCCTO line {line}: time must be a 5-minute end label.")
    if hour > 24 or (hour == 24 and minute != 0) or minute >= 60:
        raise DataError(f"OCCTO line {line}: invalid end time {time_text}.")
    start = datetime.combine(day, time(), JST) + timedelta(minutes=end_minute - 5)
    return start, end_minute // 5


def parse_interconnector_csv(
    payload: bytes,
    start: date,
    end: date,
    encoding: str = "cp932",
    expected_codes: set[str] | None = None,
) -> InterconnectorFlowTable:
    """
    Check columns, names, period, duplicates, 288 daily points, numeric values and capacity signs.
    """
    try:
        text = payload.decode(encoding, errors="strict")
    except UnicodeError as exc:
        raise DataError(f"OCCTO CSV cannot be decoded as {encoding}.") from exc
    if start > end:
        raise DataError("OCCTO source period is empty.")
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    if tuple(next(reader, ())) != SOURCE_COLUMNS:
        raise DataError("OCCTO CSV must have the audited 16-column schema.")
    intervals: list[InterconnectorFlowInterval] = []
    group_slots: dict[tuple[str, date], set[int]] = {}
    seen: set[tuple[str, datetime]] = set()
    covered_dates: set[date] = set()
    source_rows = 0
    empty_rows = 0
    try:
        for index, row in enumerate(reader, start=2):
            if len(row) != len(SOURCE_COLUMNS):
                raise DataError(f"OCCTO line {index}: expected 16 columns.")
            name = row[0]
            code = SOURCE_NAME_TO_CODE.get(name)
            if code is None or (expected_codes is not None and code not in expected_codes):
                raise DataError(f"OCCTO line {index}: unexpected interconnector {name!r}.")
            interval_start, slot = _interval(row[1], row[2], index)
            day = interval_start.date()
            if not start <= day <= end:
                raise DataError(f"OCCTO line {index}: date lies outside the requested period.")
            key = (name, interval_start)
            if key in seen:
                raise DataError(f"OCCTO line {index}: duplicate interconnector interval.")
            seen.add(key)
            covered_dates.add(day)
            group_slots.setdefault((name, day), set()).add(slot)
            source_rows += 1
            if all(value == "" for value in row[3:]):
                # Exclude blank rows such as those around rule changes from Silver observations.
                empty_rows += 1
                continue
            before_actual = [
                _optional_number(value, index, column)
                for column, value in zip(SOURCE_COLUMNS[3:13], row[3:13], strict=True)
            ]
            actual = _optional_number(row[13], index, SOURCE_COLUMNS[13])
            expansions = [
                _optional_number(value, index, column)
                for column, value in zip(SOURCE_COLUMNS[14:], row[14:], strict=True)
            ]
            if (
                before_actual[0] is not None
                and before_actual[0] < 0.0
                or before_actual[1] is not None
                and before_actual[1] > 0.0
            ):
                raise DataError(f"OCCTO line {index}: operating-capacity direction is invalid.")
            intervals.append(
                InterconnectorFlowInterval(
                    interconnector_code=code,
                    interconnector_name=name,
                    interval_start=interval_start,
                    interval_index=slot,
                    forward_operating_capacity_mw=before_actual[0],
                    reverse_operating_capacity_mw=before_actual[1],
                    forward_wide_area_adjustment_mw=before_actual[2],
                    reverse_wide_area_adjustment_mw=before_actual[3],
                    forward_margin_mw=before_actual[4],
                    reverse_margin_mw=before_actual[5],
                    forward_available_capacity_mw=before_actual[6],
                    reverse_available_capacity_mw=before_actual[7],
                    forward_planned_flow_mw=before_actual[8],
                    reverse_planned_flow_mw=before_actual[9],
                    actual_flow_mw=actual,
                    forward_capacity_expansion_mw=expansions[0],
                    reverse_capacity_expansion_mw=expansions[1],
                )
            )
    except csv.Error as exc:
        raise DataError("OCCTO CSV is malformed.") from exc
    expected_dates = {start + timedelta(days=offset) for offset in range((end - start).days + 1)}
    if covered_dates != expected_dates:
        raise DataError("OCCTO CSV does not cover every requested date.")
    if not group_slots:
        raise DataError("OCCTO CSV contains no interconnector groups.")
    # The provider occasionally omits five-minute rows even outside rule transitions.
    # Keep gaps visible in quality counts to avoid mistaking imputed values for observations.
    # Published facility codes can change with market rules. Build each monthly
    # five-minute grid only for facilities appearing at least once in that file.
    expected_names = {name for name, _ in group_slots}
    incomplete_groups = 0
    missing_grid_rows = 0
    for day in expected_dates:
        for name in expected_names:
            slots = group_slots.get((name, day), set())
            missing = 288 - len(slots)
            incomplete_groups += int(missing > 0)
            missing_grid_rows += missing
    intervals.sort(key=lambda row: (row.interval_start, row.interconnector_code))
    return InterconnectorFlowTable(
        tuple(intervals), source_rows, empty_rows, incomplete_groups, missing_grid_rows
    )
