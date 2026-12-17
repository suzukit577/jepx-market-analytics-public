"""最新改訂選択と地域別停止要約を検査する"""

from datetime import UTC, date, datetime

from jepx_market_analytics.data.outage import OutageSnapshot, parse_outage_csv
from jepx_market_analytics.warehouse.outage_metrics import (
    latest_outages,
    summarize_outage_areas,
    summarize_outages,
)


def _snapshot(outage_csv: bytes) -> OutageSnapshot:
    """合成バイト列に、最小限の入力識別情報を付ける"""
    return OutageSnapshot(
        "outages.csv",
        "0" * 64,
        len(outage_csv),
        datetime(2024, 1, 1, tzinfo=UTC),
        parse_outage_csv(outage_csv),
    )


def test_selects_latest_revision_without_removing_raw_rows(outage_csv: bytes) -> None:
    snapshot = _snapshot(outage_csv)
    latest = latest_outages(snapshot.events)
    # 最新版の選択は分析用ビューで行い、取得版には改訂前後の両方を残す
    assert len(snapshot.events) == 4
    assert len(latest) == 3
    tokyo = next(event for event in latest if event.area_id == "tokyo")
    assert tokyo.last_updated_at.day == 2


def test_summarizes_event_types_and_areas(outage_csv: bytes) -> None:
    snapshot = _snapshot(outage_csv)
    summary = summarize_outages(snapshot, date(2023, 4, 1), date(2024, 3, 31))
    assert summary.logical_events == 3
    assert summary.revision_rows == 1
    assert summary.events_starting_in_market_period == 3
    areas = {
        row.area: row
        for row in summarize_outage_areas(snapshot, date(2023, 4, 1), date(2024, 3, 31))
    }
    assert areas["tokyo"].planned_events == 1
    assert areas["kyushu"].unplanned_events == 1
    assert areas["shikoku"].mean_event_impact_mw == 50.0
