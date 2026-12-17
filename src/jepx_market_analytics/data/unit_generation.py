"""OCCTOユニット別発電実績CSVを30分値へ正規化する"""

from __future__ import annotations

import csv
import io
import math
from dataclasses import dataclass
from datetime import datetime, timedelta

from jepx_market_analytics.data.contracts import JST, DataError

METADATA_COLUMNS = (
    "発電所コード",
    "エリア",
    "発電所名",
    "ユニット名",
    "発電方式・燃種",
    "対象日",
)
INTERVAL_COLUMNS = tuple(
    f"{hour:02d}:{minute:02d}[kWh]" for hour in range(25) for minute in (0, 30)
)[1:-1]
TAIL_COLUMNS = ("日量[kWh]", "更新日時")


@dataclass(frozen=True)
class UnitGenerationInterval:
    """1つの発電ユニットと30分コマに対応する発電電力量を表す"""

    delivery_start: datetime
    delivery_end: datetime
    slot: int
    plant_code: str
    area_name: str
    plant_name: str
    unit_name: str
    fuel_type: str
    generation_mwh: float | None
    source_updated_at: datetime


def _optional_mwh(value: str, line: int) -> float | None:
    """未公表の空欄をゼロと混同せず、kWhだけをMWhへ変換する"""
    if not value.strip():
        return None
    try:
        result = float(value.replace(",", "")) / 1_000.0
    except ValueError as exc:
        raise DataError(f"OCCTO generation line {line}: invalid interval energy.") from exc
    if not math.isfinite(result) or result < 0.0:
        raise DataError(f"OCCTO generation line {line}: generation must be nonnegative.")
    return result


def parse_unit_generation_csv(payload: bytes) -> tuple[UnitGenerationInterval, ...]:
    """UTF-8 BOM付きCSVの列契約を検査し、ユニット行を48コマへ展開する"""
    try:
        reader = csv.DictReader(io.StringIO(payload.decode("utf-8-sig", errors="strict")))
        # 列位置で意味が決まる配布形式なので、未知の列変更を推測して読み替えない
        expected = (*METADATA_COLUMNS, *INTERVAL_COLUMNS, *TAIL_COLUMNS)
        if reader.fieldnames is None or tuple(reader.fieldnames) != expected:
            raise DataError("OCCTO unit-generation CSV has an unexpected schema.")
        records: list[UnitGenerationInterval] = []
        for line, row in enumerate(reader, start=2):
            try:
                delivery_date = datetime.strptime(row["対象日"], "%Y/%m/%d").date()
                updated_at = datetime.strptime(row["更新日時"], "%Y/%m/%d %H:%M:%S").replace(
                    tzinfo=JST
                )
            except ValueError as exc:
                raise DataError(f"OCCTO generation line {line}: invalid timestamp.") from exc
            if not row["発電所コード"].strip() or not row["エリア"].strip():
                raise DataError(f"OCCTO generation line {line}: unit identity is empty.")
            day_start = datetime.combine(delivery_date, datetime.min.time(), JST)
            # 日量ではなく48コマへ展開し、市場価格と同じ粒度で結合できるようにする
            for slot, column in enumerate(INTERVAL_COLUMNS, start=1):
                start = day_start + timedelta(minutes=30 * (slot - 1))
                records.append(
                    UnitGenerationInterval(
                        start,
                        start + timedelta(minutes=30),
                        slot,
                        row["発電所コード"].strip(),
                        row["エリア"].strip(),
                        row["発電所名"].strip(),
                        row["ユニット名"].strip(),
                        row["発電方式・燃種"].strip(),
                        _optional_mwh(row[column], line),
                        updated_at,
                    )
                )
    except (UnicodeError, csv.Error) as exc:
        raise DataError("OCCTO unit-generation source is not valid UTF-8 CSV.") from exc
    if not records:
        raise DataError("OCCTO unit-generation CSV is empty.")
    return tuple(records)
