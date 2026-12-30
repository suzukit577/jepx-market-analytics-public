"""Prepare JMA requests and normalize historical observations to hourly values."""

from __future__ import annotations

import csv
import io
import json
import math
from dataclasses import dataclass
from datetime import date, datetime
from urllib.parse import urlencode
from urllib.request import Request

from jepx_market_analytics.data.contracts import JST, DataError
from jepx_market_analytics.data.http import fetch, public_data_headers

DOWNLOAD_URL = "https://www.data.jma.go.jp/risk/obsdl/show/table"
# Pin official form IDs because element numbers are more stable than labels.
ELEMENTS = (("201", ""), ("301", ""), ("401", ""), ("610", ""))


@dataclass(frozen=True)
class WeatherObservationHour:
    """Represent four weather observations used to explain prices at one station and hour."""

    observed_at: datetime
    station_id: str
    temperature_c: float | None
    wind_speed_mps: float | None
    sunshine_hours: float | None
    solar_radiation_mj_m2: float | None
    temperature_quality: int | None
    wind_speed_quality: int | None
    sunshine_quality: int | None
    solar_radiation_quality: int | None
    downloaded_at: datetime


def _optional_float(value: str, field: str, line: int) -> float | None:
    """Keep missing markers as nulls and parse finite observations."""
    compact = value.strip()
    if compact in {"", "///", "×", "--"}:
        return None
    try:
        result = float(compact)
    except ValueError as exc:
        raise DataError(f"JMA weather line {line}: invalid {field}.") from exc
    if not math.isfinite(result):
        raise DataError(f"JMA weather line {line}: {field} must be finite.")
    return result


def _quality(value: str, field: str, line: int) -> int | None:
    """Preserve JMA quality flags as missing values or integer codes."""
    if not value.strip():
        return None
    try:
        result = int(value)
    except ValueError as exc:
        raise DataError(f"JMA weather line {line}: invalid {field} quality code.") from exc
    if result < 0:
        raise DataError(f"JMA weather line {line}: quality code must be nonnegative.")
    return result


def _downloaded_at(line: str) -> datetime:
    """Interpret the retrieval time on the first row in JST."""
    prefix = "ダウンロードした時刻："
    if not line.startswith(prefix):
        raise DataError("JMA weather CSV has no download timestamp.")
    try:
        return datetime.strptime(line.removeprefix(prefix).strip(), "%Y/%m/%d %H:%M:%S").replace(
            tzinfo=JST
        )
    except ValueError as exc:
        raise DataError("JMA weather CSV has an invalid download timestamp.") from exc


def parse_weather_csv(payload: bytes, station_id: str) -> tuple[WeatherObservationHour, ...]:
    """
    Check the multiline header and select temperature, wind speed, sunshine and solar radiation
    values.
    """
    try:
        rows = list(csv.reader(io.StringIO(payload.decode("cp932", errors="strict"))))
    except (UnicodeError, csv.Error) as exc:
        raise DataError("JMA weather source is not valid CP932 CSV.") from exc
    if len(rows) < 7 or rows[1]:
        raise DataError("JMA weather CSV has an unexpected preamble.")
    downloaded_at = _downloaded_at(rows[0][0])
    names = rows[3]
    required = ("気温(℃)", "風速(m/s)", "日照時間(時間)", "日射量(MJ/㎡)")
    try:
        positions = tuple(names.index(name) for name in required)
    except ValueError as exc:
        raise DataError("JMA weather CSV is missing a required observation.") from exc
    records: list[WeatherObservationHour] = []
    for line, row in enumerate(rows[6:], start=7):
        if not row or not row[0].strip():
            continue
        try:
            observed_at = datetime.strptime(row[0], "%Y/%m/%d %H:%M:%S").replace(tzinfo=JST)
        except ValueError as exc:
            raise DataError(f"JMA weather line {line}: invalid observation time.") from exc
        values = [
            _optional_float(row[position], field, line)
            for position, field in zip(positions, required, strict=True)
        ]
        # Read quality columns relative to the value column because counts vary across JMA
        # variables.
        qualities = (
            _quality(row[positions[0] + 1], required[0], line),
            _quality(row[positions[1] + 1], required[1], line),
            _quality(row[positions[2] + 2], required[2], line),
            _quality(row[positions[3] + 1], required[3], line),
        )
        records.append(
            WeatherObservationHour(
                observed_at,
                station_id,
                values[0],
                values[1],
                values[2],
                values[3],
                *qualities,
                downloaded_at,
            )
        )
    if not records:
        raise DataError("JMA weather CSV contains no observations.")
    return tuple(records)


def download_weather_csv(station_id: str, start: date, end: date) -> bytes:
    """
    Request four variables for one station over at most 367 days using the official form format.
    """
    if start > end or (end - start).days > 366:
        raise ValueError("JMA weather request must be a forward period of at most 367 days.")
    # Supply form defaults explicitly to keep results independent of page state.
    parameters = {
        "stationNumList": json.dumps([station_id]),
        "aggrgPeriod": "9",
        "elementNumList": json.dumps(ELEMENTS),
        "interAnnualType": "1",
        "ymdList": json.dumps(
            [
                str(start.year),
                str(end.year),
                str(start.month),
                str(end.month),
                str(start.day),
                str(end.day),
            ]
        ),
        "option": json.dumps({"list": ["obs"], "nyear": 0}),
        "downloadFlag": "true",
        "rmkFlag": "1",
        "disconnectFlag": "1",
        "youbiFlag": "0",
        "fukenFlag": "0",
        "kijiFlag": "0",
        "csvFlag": "1",
        "jikantaiFlag": "0",
        "jikantaiList": "[]",
        "ymdLiteral": "1",
    }
    request = Request(
        DOWNLOAD_URL,
        data=urlencode(parameters).encode("ascii"),
        headers={
            **public_data_headers("text/csv,application/octet-stream"),
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )
    response = fetch(request, timeout=180, min_interval=1.0)
    payload = response.payload
    disposition = response.headers.get("Content-Disposition") or ""
    # Require an attachment to prevent saving an HTTP 200 error page as raw CSV.
    if "attachment" not in disposition.lower():
        raise DataError("JMA did not return a CSV attachment.")
    return payload
