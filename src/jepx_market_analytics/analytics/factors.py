"""JEPX価格をシステムプライスとエリア価格差の因子へ変換する"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

import numpy as np
from numpy.typing import NDArray

from jepx_market_analytics.core.areas import AREA_IDS
from jepx_market_analytics.data.market import MarketInterval, MarketTable

FloatMatrix = NDArray[np.float64]
FACTOR_IDS = ("system_price", *(f"{area}_basis" for area in AREA_IDS))


@dataclass(frozen=True)
class FactorChanges:
    """同じ時点に観測した市場因子変化の行列を保持する"""

    observed_at: tuple[datetime, ...]
    factor_ids: tuple[str, ...]
    values_yen_per_kwh: FloatMatrix

    def __post_init__(self) -> None:
        """時点、列名、数値行列が同じ形の有限データを表すことを確認する"""
        if self.values_yen_per_kwh.ndim != 2:
            raise ValueError("Factor changes must be a two-dimensional matrix.")
        rows, columns = self.values_yen_per_kwh.shape
        if rows != len(self.observed_at) or columns != len(self.factor_ids):
            raise ValueError("Factor timestamps, names, and matrix shape must agree.")
        if rows < 2 or len(set(self.factor_ids)) != columns:
            raise ValueError("Factor changes require at least two rows and unique factor names.")
        if not np.isfinite(self.values_yen_per_kwh).all():
            raise ValueError("Factor changes must contain only finite values.")


def _levels(row: MarketInterval) -> tuple[float, ...]:
    """全国共通の価格と、そこからのエリア価格差を返す"""
    system = row.system_price_yen_per_kwh
    # 価格差を独立した因子にすると、全国共通の変動と地域固有の変動を別々に評価できる
    bases = tuple(row.area_price(area) - system for area in AREA_IDS)
    return (system, *bases)


def build_factor_changes(table: MarketTable, lag_intervals: int = 48) -> FactorChanges:
    """同じコマの前日差を作り、欠けた比較元を暗黙に隣接行で代用しない"""
    if lag_intervals <= 0:
        raise ValueError("lag_intervals must be positive.")
    lag = timedelta(minutes=30 * lag_intervals)
    levels = {row.delivery_start: _levels(row) for row in table.intervals}
    timestamps: list[datetime] = []
    changes: list[tuple[float, ...]] = []
    for row in table.intervals:
        previous = levels.get(row.delivery_start - lag)
        if previous is None:
            continue
        current = _levels(row)
        timestamps.append(row.delivery_start)
        changes.append(tuple(now - before for now, before in zip(current, previous, strict=True)))
    if len(changes) < 2:
        raise ValueError("Market data do not contain enough matched intervals for factor changes.")
    return FactorChanges(
        observed_at=tuple(timestamps),
        factor_ids=FACTOR_IDS,
        values_yen_per_kwh=np.asarray(changes, dtype=np.float64),
    )
