"""Define columns, names and validated OCCTO flow records."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timedelta

from jepx_market_analytics.data.contracts import JST

SOURCE_COLUMNS = (
    "連系線",
    "対象日付",
    "対象時刻",
    "運用容量(順方向)",
    "運用容量(逆方向)",
    "広域調整枠(順方向)",
    "広域調整枠(逆方向)",
    "マージン(順方向)",
    "マージン(逆方向)",
    "空容量(順方向)",
    "空容量(逆方向)",
    "計画潮流(順方向)",
    "計画潮流(逆方向)",
    "潮流実績",
    "運用容量拡大分(順方向)",
    "運用容量拡大分(逆方向)",
)

SOURCE_NAME_TO_CODE = {
    "北海道・本州間電力連系設備": "01",
    "相馬双葉幹線": "02",
    "周波数変換設備": "03",
    "三重東近江線": "04",
    "南福光連系所・南福光変電所の連系設備": "05",
    "越前嶺南線": "06",
    "西播東岡山線・山崎智頭線": "07",
    "阿南紀北直流幹線": "08",
    "本四連系線": "09",
    "関門連系線": "10",
    "北陸フェンス": "11",
    "中部フェンス": "14",
    "関西フェンス": "15",
}


@dataclass(frozen=True)
class InterconnectorFlowInterval:
    """Represent five-minute capacity and flow for one interconnector."""

    interconnector_code: str
    interconnector_name: str
    interval_start: datetime
    interval_index: int
    forward_operating_capacity_mw: float | None
    reverse_operating_capacity_mw: float | None
    forward_wide_area_adjustment_mw: float | None
    reverse_wide_area_adjustment_mw: float | None
    forward_margin_mw: float | None
    reverse_margin_mw: float | None
    forward_available_capacity_mw: float | None
    reverse_available_capacity_mw: float | None
    forward_planned_flow_mw: float | None
    reverse_planned_flow_mw: float | None
    actual_flow_mw: float | None
    forward_capacity_expansion_mw: float | None
    reverse_capacity_expansion_mw: float | None

    @property
    def market_interval_start(self) -> datetime:
        """Map six five-minute readings to one JEPX half-hour delivery slot."""
        offset = ((self.interval_index - 1) // 6) * 30
        return datetime.combine(self.interval_start.date(), time(), JST) + timedelta(minutes=offset)


@dataclass(frozen=True)
class InterconnectorFlowTable:
    """Store validated five-minute observations from one file."""

    intervals: tuple[InterconnectorFlowInterval, ...]
    source_rows: int
    empty_rows: int
    incomplete_groups: int
    missing_grid_rows: int
