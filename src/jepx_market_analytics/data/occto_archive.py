"""Pin official OCCTO supply, demand and grid data for analysis."""

from __future__ import annotations

import csv
import io
import logging
from dataclasses import dataclass
from datetime import date, timedelta

from jepx_market_analytics.data.contracts import DataError
from jepx_market_analytics.data.occto import SOURCE_PAGE, OcctoBulkClient
from jepx_market_analytics.data.public_archive_config import OcctoArchiveConfig
from jepx_market_analytics.data.raw_snapshot import raw_snapshot_exists, save_raw_snapshot
from jepx_market_analytics.data.unit_generation_download import ROOT as UNIT_GENERATION_ROOT
from jepx_market_analytics.data.unit_generation_download import UnitGenerationClient

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class OcctoArchiveDataset:
    """Store OCCTO selection values, their meanings and maximum days per file."""

    dataset_id: str
    family: str
    data_kind: str
    grain: str
    definition: str
    purpose: str
    max_days: int
    available_from: date | None = None
    snapshot_only: bool = False


AREA_DATASETS = (
    OcctoArchiveDataset(
        "demand_forecast_day_after",
        "area",
        "32",
        "策定日・対象日・エリア",
        "翌々日の最小・最大需要、最大供給力、使用率、予備率の予想",
        "翌日価格予測でオークション前に利用できる需給水準を表す",
        366,
    ),
    OcctoArchiveDataset(
        "demand_forecast_day_ahead",
        "area",
        "05",
        "策定日・対象日・エリア",
        "翌日の最小・最大需要、最大供給力、使用率、予備率の予想",
        "需給見通しと一日前価格・価格感応度を対応付ける",
        366,
    ),
    OcctoArchiveDataset(
        "demand_forecast_intraday",
        "area",
        "06",
        "策定日・対象日・エリア",
        "当日に更新された最小・最大需要、最大供給力、使用率、予備率の予想",
        "一日前から実需給へ近づく見通しの変化を測る",
        366,
    ),
    OcctoArchiveDataset(
        "demand_actual_hour",
        "area",
        "12",
        "対象日・1時間帯・エリア",
        "10エリアの時間需要実績、日電力量、日最大電力",
        "エリア別需要水準と価格・価格感応度の事後関係を表す",
        31,
    ),
    OcctoArchiveDataset(
        "reserve_area_block_day_after",
        "area",
        "31",
        "策定断面・対象30分コマ・エリア・広域ブロック",
        "翌々日のエリア予備率と広域ブロック予備率",
        "一日前オークション前に観測できる供給余力を表す",
        180,
        date(2025, 4, 1),
    ),
    OcctoArchiveDataset(
        "reserve_area_block_day_ahead",
        "area",
        "26",
        "策定断面・対象30分コマ・エリア・広域ブロック",
        "翌日のエリア予備率と広域ブロック予備率",
        "価格スパイクと供給余力の同時点関係を表す",
        180,
        date(2025, 4, 1),
    ),
    OcctoArchiveDataset(
        "reserve_area_block_intraday",
        "area",
        "27",
        "策定断面・対象30分コマ・エリア・広域ブロック",
        "当日に更新されたエリア予備率と広域ブロック予備率",
        "実需給に近いひっ迫状態と時間前価格を対応付ける",
        180,
        snapshot_only=True,
    ),
    OcctoArchiveDataset(
        "local_backbone_capacity_current",
        "area",
        "15",
        "対象時点・エリア・地内基幹送電線",
        "地内基幹送電線の当日運用容量と予想潮流",
        "エリア内部の系統制約と地域価格差を記述する",
        31,
        snapshot_only=True,
    ),
    OcctoArchiveDataset(
        "local_backbone_capacity_actual",
        "area",
        "16",
        "対象日・エリア・地内基幹送電線",
        "地内基幹送電線の実績断面における運用容量、予想潮流、決定要因",
        "事後に確定した内部系統制約と地域価格差を記述する",
        31,
        date(2025, 4, 1),
    ),
    OcctoArchiveDataset(
        "local_backbone_flow_actual",
        "area",
        "17",
        "対象日・エリア・地内基幹送電線・30分コマ",
        "地内基幹送電線の正方向と30分潮流実績",
        "内部系統の実潮流と地域価格差を事後に対応付ける",
        31,
        date(2025, 4, 1),
    ),
    OcctoArchiveDataset(
        "system_work_plan_actual",
        "area",
        "18",
        "設備・作業期間・計画実績区分",
        "基幹系統設備の作業停止計画と実績",
        "既知の容量低下イベントと価格状態を対応付ける",
        366,
    ),
    OcctoArchiveDataset(
        "system_fault",
        "area",
        "19",
        "設備・発生復旧時刻・状態",
        "基幹系統設備の故障情報",
        "突発的な系統制約と価格の裾を記述する",
        366,
    ),
    OcctoArchiveDataset(
        "renewable_curtailment",
        "area",
        "21",
        "対象年月・エリア・30分コマ",
        "再生可能エネルギーの出力抑制実績",
        "余剰局面、低価格、負価格を記述する",
        366,
    ),
    OcctoArchiveDataset(
        "corrective_price_index_day_ahead",
        "area",
        "28",
        "対象日・30分コマ・エリア",
        "補正料金算定インデックスの翌日断面",
        "一日前市場後の需給調整コスト指標を表す",
        180,
        date(2025, 4, 1),
    ),
    OcctoArchiveDataset(
        "corrective_price_index_intraday",
        "area",
        "29",
        "対象日・30分コマ・エリア",
        "補正料金算定インデックスの当日断面",
        "実需給へ近づく調整コスト指標を表す",
        180,
        snapshot_only=True,
    ),
)

INTERCONNECTOR_DATASETS = (
    OcctoArchiveDataset(
        "interconnector_flow_actual",
        "interconnector",
        "11",
        "対象5分値・連系線・方向",
        "連系線の実績潮流と運用容量",
        "実際のエリア間送電と価格分離を事後に対応付ける",
        31,
        date(2025, 4, 1),
    ),
    OcctoArchiveDataset(
        "interconnector_capacity_day_after",
        "interconnector",
        "05",
        "対象30分コマ・連系線・方向",
        "翌々日の連系線運用容量、マージン、空容量、計画潮流",
        "オークション前に利用できるエリア間制約を表す",
        120,
    ),
    OcctoArchiveDataset(
        "interconnector_capacity_day_ahead",
        "interconnector",
        "06",
        "対象30分コマ・連系線・方向",
        "翌日の連系線運用容量、マージン、空容量、計画潮流",
        "一日前価格分離と計画系統制約を対応付ける",
        120,
    ),
    OcctoArchiveDataset(
        "interconnector_capacity_intraday",
        "interconnector",
        "07",
        "対象30分コマ・連系線・方向",
        "当日に更新された連系線運用容量、空容量、計画潮流",
        "時間前市場時点のエリア間制約を表す",
        120,
    ),
    OcctoArchiveDataset(
        "intraday_trading_stop",
        "interconnector",
        "12",
        "連系線・受付停止期間",
        "1時間前取引の受付停止情報",
        "時間前市場の取引可能性と流動性を区別する",
        366,
        snapshot_only=True,
    ),
)


def _periods(start: date, end: date, max_days: int) -> list[tuple[date, date]]:
    """Split an inclusive interval into fixed day counts within the export limit."""
    periods = []
    current = start
    while current <= end:
        period_end = min(end, current + timedelta(days=max_days - 1))
        periods.append((current, period_end))
        current = period_end + timedelta(days=1)
    return periods


def _calendar_months(start: date, end: date) -> list[tuple[date, date]]:
    """Split an inclusive interval at calendar month boundaries."""
    periods = []
    current = start
    while current <= end:
        next_month = (
            date(current.year + 1, 1, 1)
            if current.month == 12
            else date(current.year, current.month + 1, 1)
        )
        period_end = min(end, next_month - timedelta(days=1))
        periods.append((current, period_end))
        current = period_end + timedelta(days=1)
    return periods


def _validate_occto_csv(
    payload: bytes, *, allow_continuations: bool = False
) -> tuple[tuple[str, ...], int, int]:
    """Check OCCTO encoding and headers and count full and continuation rows."""
    if not payload or payload.lstrip().lower().startswith((b"<html", b"<!doctype")):
        raise DataError("OCCTO CSV response is empty or HTML.")
    try:
        text = payload.decode("cp932", errors="strict")
        reader = csv.reader(io.StringIO(text))
        header = tuple(next(reader))
        rows = [row for row in reader if any(cell.strip() for cell in row)]
    except (UnicodeError, csv.Error, StopIteration) as exc:
        raise DataError("OCCTO CSV response cannot be parsed.") from exc
    if len(header) < 2:
        raise DataError("OCCTO CSV response has an incomplete schema.")
    record_count = sum(len(row) == len(header) for row in rows)
    continuation_count = len(rows) - record_count
    # Fault details contain unquoted newlines. Preserve short rows in raw data and audit counts.
    if rows and record_count == 0:
        raise DataError("OCCTO CSV response has no complete-width records.")
    if continuation_count and not allow_continuations:
        raise DataError("OCCTO CSV response has inconsistent row widths.")
    return header, record_count, continuation_count


def acquire_occto_archive(config: OcctoArchiveConfig) -> int:
    """
    Save advance supply and demand information and grid constraints for all target areas and
    interconnectors.
    """
    client = OcctoBulkClient()
    client.open()
    completed = 0
    for dataset in (*AREA_DATASETS, *INTERCONNECTOR_DATASETS):
        effective_start = max(config.start_date, dataset.available_from or config.start_date)
        if effective_start > config.end_date:
            continue
        periods = (
            [(config.end_date, config.end_date)]
            if dataset.snapshot_only
            else _periods(effective_start, config.end_date, dataset.max_days)
        )
        for index, (period_start, period_end) in enumerate(periods, start=1):
            suffix = (
                f"snapshot_{config.end_date:%Y%m%d}"
                if dataset.snapshot_only
                else f"{period_start:%Y%m%d}_{period_end:%Y%m%d}"
            )
            filename = f"{dataset.dataset_id}_{suffix}.csv"
            target = config.raw_dir / dataset.family / dataset.dataset_id / filename
            if raw_snapshot_exists(target):
                completed += 1
                continue
            if dataset.family == "area":
                result = client.download_area_data(
                    dataset.data_kind,
                    period_start,
                    period_end,
                    tuple(config.area_codes),
                )
                selections = config.area_codes
            else:
                result = client.download_interconnector_data(
                    dataset.data_kind,
                    period_start,
                    period_end,
                    tuple(config.interconnector_codes),
                )
                selections = config.interconnector_codes
            header, row_count, continuation_row_count = _validate_occto_csv(
                result.payload,
                allow_continuations=dataset.dataset_id == "system_fault",
            )
            save_raw_snapshot(
                target,
                result.payload,
                metadata={
                    "provider": "OCCTO",
                    "dataset": dataset.dataset_id,
                    "source_url": SOURCE_PAGE,
                    "method": "POST via the official bulk-download screen",
                    "data_kind": dataset.data_kind,
                    "period_start": period_start,
                    "period_end": period_end,
                    "selections": selections,
                    "encoding": "cp932",
                    "grain": dataset.grain,
                    "definition": dataset.definition,
                    "purpose": dataset.purpose,
                    "availability_scope": (
                        "acquisition-time snapshot"
                        if dataset.snapshot_only
                        else "historical query range"
                    ),
                    "columns": header,
                    "row_count": row_count,
                    "continuation_row_count": continuation_row_count,
                    "response_headers": result.response_headers,
                },
            )
            completed += 1
            logger.info(
                "OCCTO CSV download: dataset=%s, completed=%d/%d, rows=%d",
                dataset.dataset_id,
                index,
                len(periods),
                row_count,
            )
    generation_start = max(config.start_date, date(2024, 4, 1))
    if generation_start <= config.end_date:
        generation_client = UnitGenerationClient(1.0)
        generation_client.open()
        months = _calendar_months(generation_start, config.end_date)
        for index, (period_start, period_end) in enumerate(months, start=1):
            filename = f"unit_generation_{period_start:%Y%m%d}_{period_end:%Y%m%d}.csv"
            target = config.raw_dir / "generation" / "unit_generation_interval" / filename
            if raw_snapshot_exists(target):
                completed += 1
                continue
            generation_result = generation_client.download(
                period_start,
                period_end,
                tuple(config.area_codes),
                tuple(f"{value:02d}" for value in range(1, 10)),
            )
            header, row_count = _validate_utf8_csv(generation_result.payload)
            save_raw_snapshot(
                target,
                generation_result.payload,
                metadata={
                    "provider": "OCCTO",
                    "dataset": "unit_generation_interval",
                    "source_url": UNIT_GENERATION_ROOT,
                    "method": "POST via the official generation disclosure screen",
                    "period_start": period_start,
                    "period_end": period_end,
                    "area_codes": config.area_codes,
                    "fuel_codes": [f"{value:02d}" for value in range(1, 10)],
                    "encoding": "utf-8-sig",
                    "grain": "ユニット・対象日・30分コマ",
                    "definition": "原則100 MW以上の発電ユニットの発電方式と発電実績",
                    "purpose": "エリア別燃種構成と価格の事後関係を表す",
                    "columns": header,
                    "row_count": row_count,
                    "matched_units": generation_result.matched_units,
                    "response_headers": generation_result.response_headers,
                },
            )
            completed += 1
            logger.info(
                "OCCTO generation download: completed=%d/%d, rows=%d",
                index,
                len(months),
                row_count,
            )
    return completed


def _validate_utf8_csv(payload: bytes) -> tuple[tuple[str, ...], int]:
    """Check the UTF-8 CSV header and consistent row widths."""
    try:
        reader = csv.reader(io.StringIO(payload.decode("utf-8-sig", errors="strict")))
        header = tuple(next(reader))
        rows = [row for row in reader if any(cell.strip() for cell in row)]
    except (UnicodeError, csv.Error, StopIteration) as exc:
        raise DataError("UTF-8 CSV response cannot be parsed.") from exc
    if len(header) < 10 or any(len(row) != len(header) for row in rows):
        raise DataError("UTF-8 CSV response has an inconsistent schema.")
    return header, len(rows)
