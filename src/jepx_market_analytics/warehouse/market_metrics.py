"""Compute descriptive statistics for JEPX prices, volumes and area separation."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date

import numpy as np

from jepx_market_analytics.core.areas import AREA_IDS
from jepx_market_analytics.data.market import MarketInterval, MarketTable


@dataclass(frozen=True)
class MarketSummary:
    """Summarize system prices, liquidity and separation over the full period."""

    delivery_start_date: date
    delivery_end_date: date
    intervals: int
    mean_system_price_yen_per_kwh: float
    min_system_price_yen_per_kwh: float
    max_system_price_yen_per_kwh: float
    mean_sell_bid_mwh: float
    mean_buy_bid_mwh: float
    mean_matched_mwh: float
    matched_to_sell_bid_ratio: float
    matched_to_buy_bid_ratio: float
    block_sell_bid_share: float
    block_buy_bid_share: float
    negative_system_price_rate: float
    zero_system_price_rate: float
    any_area_split_rate: float


@dataclass(frozen=True)
class AreaSummary:
    """Represent one area's price level and spread against the system price."""

    area: str
    intervals: int
    mean_area_price_yen_per_kwh: float
    mean_basis_yen_per_kwh: float
    mean_absolute_basis_yen_per_kwh: float
    p95_absolute_basis_yen_per_kwh: float
    min_basis_yen_per_kwh: float
    max_basis_yen_per_kwh: float
    split_intervals: int
    split_rate: float
    negative_price_rate: float
    zero_price_rate: float


@dataclass(frozen=True)
class MonthlySummary:
    """Represent monthly system prices, quantities and area spreads."""

    month: date
    intervals: int
    mean_system_price_yen_per_kwh: float
    mean_matched_mwh: float
    any_area_split_rate: float
    mean_max_absolute_basis_yen_per_kwh: float


def _rate(flags: np.ndarray) -> float:
    """Calculate an equally weighted slot proportion for a nonempty boolean array."""
    return float(np.mean(flags))


def _arrays(
    intervals: tuple[MarketInterval, ...],
) -> tuple[np.ndarray, np.ndarray]:
    """Return system prices and an area price matrix indexed by slot and area."""
    system = np.asarray([row.system_price_yen_per_kwh for row in intervals], dtype=float)
    areas = np.asarray(
        [[row.area_price(area) for area in AREA_IDS] for row in intervals], dtype=float
    )
    return system, areas


def summarize_market(table: MarketTable, tolerance: float) -> MarketSummary:
    """Summarize observed separation over the fixed period without assigning causes."""
    rows = table.intervals
    system, areas = _arrays(rows)
    sell = np.asarray([row.sell_bid_mwh for row in rows])
    buy = np.asarray([row.buy_bid_mwh for row in rows])
    matched = np.asarray([row.matched_mwh for row in rows])
    block_sell = np.asarray([row.block_sell_bid_mwh for row in rows])
    block_buy = np.asarray([row.block_buy_bid_mwh for row in rows])
    if float(np.sum(sell)) <= 0 or float(np.sum(buy)) <= 0:
        raise ValueError("Aggregate bid volumes must be positive.")
    # Price spreads alone cannot establish congestion as the cause. That requires
    # interconnector and grid operation evidence absent from this dataset.
    any_split = np.any(np.abs(areas - system[:, None]) > tolerance, axis=1)
    return MarketSummary(
        rows[0].delivery_start.date(),
        rows[-1].delivery_start.date(),
        len(rows),
        float(np.mean(system)),
        float(np.min(system)),
        float(np.max(system)),
        float(np.mean(sell)),
        float(np.mean(buy)),
        float(np.mean(matched)),
        float(np.sum(matched) / np.sum(sell)),
        float(np.sum(matched) / np.sum(buy)),
        float(np.sum(block_sell) / np.sum(sell)),
        float(np.sum(block_buy) / np.sum(buy)),
        _rate(system < 0),
        _rate(np.isclose(system, 0.0, atol=tolerance, rtol=0.0)),
        _rate(any_split),
    )


def summarize_areas(table: MarketTable, tolerance: float) -> tuple[AreaSummary, ...]:
    """Summarize spreads over the system price by delivery area."""
    rows = table.intervals
    system, areas = _arrays(rows)
    summaries = []
    for index, area in enumerate(AREA_IDS):
        price = areas[:, index]
        basis = price - system
        absolute = np.abs(basis)
        split = absolute > tolerance
        summaries.append(
            AreaSummary(
                area,
                len(rows),
                float(np.mean(price)),
                float(np.mean(basis)),
                float(np.mean(absolute)),
                float(np.quantile(absolute, 0.95)),
                float(np.min(basis)),
                float(np.max(basis)),
                int(np.sum(split)),
                _rate(split),
                _rate(price < 0),
                _rate(np.isclose(price, 0.0, atol=tolerance, rtol=0.0)),
            )
        )
    return tuple(summaries)


def summarize_months(table: MarketTable, tolerance: float) -> tuple[MonthlySummary, ...]:
    """Aggregate by calendar month with equal slot weights."""
    groups: dict[date, list[MarketInterval]] = defaultdict(list)
    for row in table.intervals:
        groups[row.delivery_start.date().replace(day=1)].append(row)
    summaries = []
    for month, grouped in sorted(groups.items()):
        rows = tuple(grouped)
        system, areas = _arrays(rows)
        absolute_basis = np.abs(areas - system[:, None])
        summaries.append(
            MonthlySummary(
                month,
                len(rows),
                float(np.mean(system)),
                float(np.mean([row.matched_mwh for row in rows])),
                _rate(np.any(absolute_basis > tolerance, axis=1)),
                float(np.mean(np.max(absolute_basis, axis=1))),
            )
        )
    return tuple(summaries)
