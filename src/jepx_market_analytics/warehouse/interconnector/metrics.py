"""OCCTO連系線潮流の取得範囲と欠測を月次入力台帳から集計する"""

from __future__ import annotations

from dataclasses import dataclass

from jepx_market_analytics.data.interconnector_source import InterconnectorSourceRecord


@dataclass(frozen=True)
class InterconnectorSourceSummary:
    """月次CSVの総行数、利用可能行、欠測グリッドを表す"""

    first_period: str
    last_period: str
    snapshots: int
    source_rows: int
    usable_rows: int
    empty_rows: int
    incomplete_groups: int
    missing_grid_rows: int


def summarize_interconnector_sources(
    records: list[InterconnectorSourceRecord],
) -> InterconnectorSourceSummary:
    """並び替え済みの入力台帳を、公開結果に使う品質指標へ集約する"""
    if not records:
        raise ValueError("Interconnector source records must not be empty.")
    periods = [record.period for record in records]
    return InterconnectorSourceSummary(
        first_period=min(periods),
        last_period=max(periods),
        snapshots=len(records),
        source_rows=sum(record.rows for record in records),
        usable_rows=sum(record.usable_rows for record in records),
        empty_rows=sum(record.empty_rows for record in records),
        incomplete_groups=sum(record.incomplete_groups for record in records),
        missing_grid_rows=sum(record.missing_grid_rows for record in records),
    )
