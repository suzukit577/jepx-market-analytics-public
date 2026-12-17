"""公表された発電停止の最新改訂を選び、停止の構成を要約する"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

import numpy as np

from jepx_market_analytics.data.outage import OutageEvent, OutageSnapshot

AREA_ORDER = (
    "hokkaido",
    "tohoku",
    "tokyo",
    "chubu",
    "hokuriku",
    "kansai",
    "chugoku",
    "shikoku",
    "kyushu",
    "okinawa",
)


@dataclass(frozen=True)
class OutageSummary:
    """取得版の行数、改訂数、停止種別、対象期間を表す"""

    downloaded_at: datetime
    records: int
    logical_events: int
    revision_rows: int
    planned_events: int
    unplanned_events: int
    reduction_events: int
    earliest_outage_start: datetime
    latest_outage_start: datetime
    earliest_last_update: datetime
    latest_last_update: datetime
    events_starting_in_market_period: int


@dataclass(frozen=True)
class OutageAreaSummary:
    """受渡エリア別の最新停止件数と公表された影響量を表す"""

    area: str
    events: int
    planned_events: int
    unplanned_events: int
    reduction_events: int
    mean_event_impact_mw: float
    p95_event_impact_mw: float
    events_starting_in_market_period: int


def latest_outages(events: tuple[OutageEvent, ...]) -> tuple[OutageEvent, ...]:
    """文書化した近似的な停止識別子ごとに最新行を選ぶ"""
    selected: dict[tuple[str, str, str, datetime], OutageEvent] = {}
    for event in events:
        key = (event.area_id, event.plant_code, event.unit_name, event.outage_start)
        existing = selected.get(key)
        # HJKSは停止IDを公開しないため、更新時刻と元データの行順で改訂の前後を決める
        if existing is None or (event.last_updated_at, event.source_row_number) > (
            existing.last_updated_at,
            existing.source_row_number,
        ):
            selected[key] = event
    return tuple(
        sorted(
            selected.values(),
            key=lambda event: (event.outage_start, event.area_id, event.source_row_number),
        )
    )


def _in_period(event: OutageEvent, start: date, end: date) -> bool:
    """停止開始日が市場分析期間内に入るかを検査する"""
    return start <= event.outage_start.date() <= end


def summarize_outages(
    snapshot: OutageSnapshot, market_start: date, market_end: date
) -> OutageSummary:
    """元データの改訂数を残したまま、最新の停止情報を要約する"""
    latest = latest_outages(snapshot.events)
    types = [event.outage_type for event in latest]
    return OutageSummary(
        snapshot.downloaded_at,
        len(snapshot.events),
        len(latest),
        len(snapshot.events) - len(latest),
        types.count("計画停止"),
        types.count("計画外停止"),
        types.count("出力低下"),
        min(event.outage_start for event in latest),
        max(event.outage_start for event in latest),
        min(event.last_updated_at for event in snapshot.events),
        max(event.last_updated_at for event in snapshot.events),
        sum(_in_period(event, market_start, market_end) for event in latest),
    )


def summarize_outage_areas(
    snapshot: OutageSnapshot, market_start: date, market_end: date
) -> tuple[OutageAreaSummary, ...]:
    """HJKSの受渡エリア別に最新の停止情報を要約する"""
    latest = latest_outages(snapshot.events)
    summaries = []
    for area in AREA_ORDER:
        events = tuple(event for event in latest if event.area_id == area)
        # 欠落エリアへ誤解を招く0 MW統計を補わず、欠落のまま保持する
        if not events:
            continue
        impacts = np.asarray([event.impact_mw for event in events], dtype=float)
        types = [event.outage_type for event in events]
        summaries.append(
            OutageAreaSummary(
                area,
                len(events),
                types.count("計画停止"),
                types.count("計画外停止"),
                types.count("出力低下"),
                float(np.mean(impacts)),
                float(np.quantile(impacts, 0.95)),
                sum(_in_period(event, market_start, market_end) for event in events),
            )
        )
    return tuple(summaries)
