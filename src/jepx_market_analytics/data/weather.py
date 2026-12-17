"""気象庁の過去観測CSVを時間値へ正規化し、取得要求を組み立てる"""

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
# 画面の要素番号は名称より安定しているため、取得要求では公式フォームの識別子を固定する
ELEMENTS = (("201", ""), ("301", ""), ("401", ""), ("610", ""))


@dataclass(frozen=True)
class WeatherObservationHour:
    """1地点・一時刻の価格説明に使う4つの気象観測を表す"""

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
    """欠測記号を欠損として残し、観測値を有限な実数へ変換する"""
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
    """気象庁の品質情報を欠損または整数codeとして保持する"""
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
    """先頭行に記録された取得時刻をJSTとして解釈する"""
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
    """複数行headerを検査し、気温・風速・日照・日射の値列だけを抽出する"""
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
        # 気象庁CSVは観測要素ごとに品質列数が異なるため、値列からの相対位置を固定する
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
    """公式画面と同じ要求形式で1地点・最大367日分の4要素を取得する"""
    if start > end or (end - start).days > 366:
        raise ValueError("JMA weather request must be a forward period of at most 367 days.")
    # フォームの既定値も明示し、提供画面の状態に取得結果を依存させない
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
    # HTTP 200のエラー画面をRaw CSVとして保存しないよう、添付応答だけを受理する
    if "attachment" not in disposition.lower():
        raise DataError("JMA did not return a CSV attachment.")
    return payload
