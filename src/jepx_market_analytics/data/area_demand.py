"""OCCTOエリア需要CSVを時刻付きの時間値へ正規化する"""

from __future__ import annotations

import csv
import io
import math
import re
from dataclasses import dataclass
from datetime import datetime, timedelta

from jepx_market_analytics.data.contracts import JST, DataError

AREA_COLUMNS = {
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
    "１０エリア計": "area_total",
}
_TIME_RANGE = re.compile(r"^(\d{1,2}):00[^0-9]+(\d{1,2}):00$")


@dataclass(frozen=True)
class AreaDemandHour:
    """1つのエリアと1時間に対応する総需要電力量を表す"""

    delivery_start: datetime
    delivery_end: datetime
    area_id: str
    demand_mwh: float


def _hour_range(day: str, value: str, line: int) -> tuple[datetime, datetime]:
    """提供元の日付と時間帯を、日末をまたげるJST閉開区間へ変換する"""
    try:
        delivery_date = datetime.strptime(day, "%Y/%m/%d").date()
    except ValueError as exc:
        raise DataError(f"OCCTO demand line {line}: invalid delivery date.") from exc
    match = _TIME_RANGE.fullmatch(value.strip())
    if match is None:
        raise DataError(f"OCCTO demand line {line}: invalid time range.")
    start_hour, end_hour = map(int, match.groups())
    if start_hour not in range(24) or end_hour != start_hour + 1:
        raise DataError(f"OCCTO demand line {line}: time range is not one hour.")
    start = datetime.combine(delivery_date, datetime.min.time(), JST) + timedelta(hours=start_hour)
    return start, start + timedelta(hours=1)


def parse_area_demand_csv(payload: bytes) -> tuple[AreaDemandHour, ...]:
    """CP932の公式CSVを検査し、11系列の時間需要へ展開する"""
    try:
        reader = csv.DictReader(io.StringIO(payload.decode("cp932", errors="strict")))
        if reader.fieldnames is None:
            raise DataError("OCCTO demand CSV has no header.")
        fieldnames = tuple(
            name.strip().replace("10エリア計", "１０エリア計") for name in reader.fieldnames
        )
        expected = ("年月日", "時間帯", *AREA_COLUMNS)
        if fieldnames != expected:
            raise DataError("OCCTO demand CSV has an unexpected schema.")
        records: list[AreaDemandHour] = []
        for line, raw in enumerate(reader, start=2):
            row = {
                key.strip().replace("10エリア計", "１０エリア計"): value
                for key, value in raw.items()
            }
            # 日次集計行は時間値とは単位が異なるため、別系列として混ぜずに除く
            if row["時間帯"] in {"日電力量(MWh)", "日最大電力(MW)"}:
                continue
            start, end = _hour_range(row["年月日"], row["時間帯"], line)
            for source_name, area_id in AREA_COLUMNS.items():
                # 画面で未選択のエリアは空欄で返るため、欠測値ではなく非対象として除く
                if not row[source_name].strip():
                    continue
                try:
                    demand = float(row[source_name].replace(",", ""))
                except (AttributeError, ValueError) as exc:
                    raise DataError(f"OCCTO demand line {line}: invalid demand value.") from exc
                if not math.isfinite(demand) or demand < 0.0:
                    raise DataError(f"OCCTO demand line {line}: demand must be nonnegative.")
                records.append(AreaDemandHour(start, end, area_id, demand))
    except (UnicodeError, csv.Error) as exc:
        raise DataError("OCCTO demand source is not valid CP932 CSV.") from exc
    counts = {area_id: 0 for area_id in AREA_COLUMNS.values()}
    for record in records:
        counts[record.area_id] += 1
    if not records or any(count % 24 for count in counts.values() if count):
        raise DataError("OCCTO demand CSV must contain complete 24-hour days.")
    return tuple(records)
