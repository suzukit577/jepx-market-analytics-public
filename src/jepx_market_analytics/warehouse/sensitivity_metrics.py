"""Summarize consistency and response shapes for JEPX prices and sensitivities."""

from __future__ import annotations

from dataclasses import dataclass
from statistics import fmean

from jepx_market_analytics.data.market import MarketTable
from jepx_market_analytics.data.price_sensitivity import PriceSensitivityTable


@dataclass(frozen=True)
class PriceSensitivitySummary:
    """Store full-period quality and response metrics against the current market CSV."""

    intervals: int
    system_price_difference_intervals: int
    system_price_difference_rate: float
    mean_abs_system_price_difference_yen_per_kwh: float
    max_abs_system_price_difference_yen_per_kwh: float
    mean_sell_500_change_yen_per_kwh: float
    mean_buy_500_change_yen_per_kwh: float
    mean_sell_1000_change_yen_per_kwh: float
    mean_buy_1000_change_yen_per_kwh: float
    mean_sell_5000_change_yen_per_kwh: float
    mean_buy_5000_change_yen_per_kwh: float
    non_monotonic_sell_intervals: int
    non_monotonic_buy_intervals: int


def summarize_price_sensitivity(
    market: MarketTable,
    sensitivity: PriceSensitivityTable,
    tolerance: float,
) -> PriceSensitivitySummary:
    """Compare identical delivery slots and summarize differences without adjusting them."""
    market_times = tuple(row.delivery_start for row in market.intervals)
    sensitivity_times = tuple(row.delivery_start for row in sensitivity.intervals)
    if market_times != sensitivity_times:
        raise ValueError("Market and price-sensitivity intervals must share the same time grid.")
    differences = [
        sensitivity_row.system_price_yen_per_kwh - market_row.system_price_yen_per_kwh
        for market_row, sensitivity_row in zip(market.intervals, sensitivity.intervals, strict=True)
    ]
    changed = sum(abs(value) > tolerance for value in differences)
    sell_changes = (
        [
            row.sell_500_mw_price_yen_per_kwh - row.system_price_yen_per_kwh
            for row in sensitivity.intervals
        ],
        [
            row.sell_1000_mw_price_yen_per_kwh - row.system_price_yen_per_kwh
            for row in sensitivity.intervals
        ],
        [
            row.sell_5000_mw_price_yen_per_kwh - row.system_price_yen_per_kwh
            for row in sensitivity.intervals
        ],
    )
    buy_changes = (
        [
            row.buy_500_mw_price_yen_per_kwh - row.system_price_yen_per_kwh
            for row in sensitivity.intervals
        ],
        [
            row.buy_1000_mw_price_yen_per_kwh - row.system_price_yen_per_kwh
            for row in sensitivity.intervals
        ],
        [
            row.buy_5000_mw_price_yen_per_kwh - row.system_price_yen_per_kwh
            for row in sensitivity.intervals
        ],
    )
    # Count nonmonotone rows without adjusting them because published values alone cannot establish
    # a cause.
    non_monotonic_sell = sum(
        not (
            row.system_price_yen_per_kwh
            >= row.sell_500_mw_price_yen_per_kwh
            >= row.sell_1000_mw_price_yen_per_kwh
            >= row.sell_5000_mw_price_yen_per_kwh
        )
        for row in sensitivity.intervals
    )
    non_monotonic_buy = sum(
        not (
            row.system_price_yen_per_kwh
            <= row.buy_500_mw_price_yen_per_kwh
            <= row.buy_1000_mw_price_yen_per_kwh
            <= row.buy_5000_mw_price_yen_per_kwh
        )
        for row in sensitivity.intervals
    )
    count = len(sensitivity.intervals)
    return PriceSensitivitySummary(
        intervals=count,
        system_price_difference_intervals=changed,
        system_price_difference_rate=changed / count,
        mean_abs_system_price_difference_yen_per_kwh=fmean(abs(value) for value in differences),
        max_abs_system_price_difference_yen_per_kwh=max(abs(value) for value in differences),
        mean_sell_500_change_yen_per_kwh=fmean(sell_changes[0]),
        mean_buy_500_change_yen_per_kwh=fmean(buy_changes[0]),
        mean_sell_1000_change_yen_per_kwh=fmean(sell_changes[1]),
        mean_buy_1000_change_yen_per_kwh=fmean(buy_changes[1]),
        mean_sell_5000_change_yen_per_kwh=fmean(sell_changes[2]),
        mean_buy_5000_change_yen_per_kwh=fmean(buy_changes[2]),
        non_monotonic_sell_intervals=non_monotonic_sell,
        non_monotonic_buy_intervals=non_monotonic_buy,
    )
