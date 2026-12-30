"""Decompose JEPX prices into system price and area spread factors."""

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
    """Store a matrix of simultaneous changes in market factors."""

    observed_at: tuple[datetime, ...]
    factor_ids: tuple[str, ...]
    values_yen_per_kwh: FloatMatrix

    def __post_init__(self) -> None:
        """Check that timestamps, column names and finite values have compatible dimensions."""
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
    """Return the system price and each area's spread over it."""
    system = row.system_price_yen_per_kwh
    # Separate spread factors let us assess national and regional movements independently.
    bases = tuple(row.area_price(area) - system for area in AREA_IDS)
    return (system, *bases)


def build_factor_changes(table: MarketTable, lag_intervals: int = 48) -> FactorChanges:
    """
    Compare the same slot on consecutive days. Never substitute an adjacent row for a missing
    reference.
    """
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
