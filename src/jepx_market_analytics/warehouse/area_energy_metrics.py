"""東京エリア需給の月次取得版について記述統計と公表時刻を調べる"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from jepx_market_analytics.data.area_energy import AreaEnergySnapshot
from jepx_market_analytics.data.contracts import JST


@dataclass(frozen=True)
class AreaEnergySummary:
    """月次需給の被覆、実績規模、予測利用可能性を表す"""

    area_id: str
    delivery_start: datetime
    delivery_end: datetime
    intervals: int
    actual_intervals: int
    forecast_intervals: int
    bg_plan_intervals: int
    verified_available_intervals: int
    dayahead_origin_eligible_intervals: int
    actual_demand_mwh: float
    actual_peak_demand_mw: float
    actual_wind_solar_share: float | None


def summarize_area_energy(snapshot: AreaEnergySnapshot) -> AreaEnergySummary:
    """実績を集計し、確認済みの公表時刻だけで前日9時時点の利用可否を判定する"""
    rows = snapshot.intervals
    actual = tuple(row for row in rows if row.series == "actual")
    verified = tuple(row for row in rows if row.available_at is not None)
    eligible = 0
    for row in verified:
        # 判定時点は受渡日前日9時とし、提供元の更新時刻から公表時刻を推測して補わない
        origin = row.delivery_start.astimezone(JST).replace(
            hour=9, minute=0, second=0, microsecond=0
        )
        origin -= timedelta(days=1)
        if row.available_at is not None and row.available_at <= origin:
            eligible += 1
    generation = sum(row.generation_mwh for row in actual)
    renewable = sum(row.wind_solar_mwh for row in actual)
    return AreaEnergySummary(
        snapshot.area_id,
        rows[0].delivery_start,
        rows[-1].delivery_end,
        len(rows),
        len(actual),
        sum(row.series == "forecast" for row in rows),
        sum(row.series == "bg_plan" for row in rows),
        len(verified),
        eligible,
        sum(row.demand_mwh for row in actual),
        max(row.demand_mwh * 2.0 for row in actual),
        renewable / generation if generation else None,
    )
