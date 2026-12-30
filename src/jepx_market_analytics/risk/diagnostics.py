"""Check whether VaR exceedances concentrate in particular seasons, time bands or split markets."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable

from jepx_market_analytics.core.areas import AREA_IDS
from jepx_market_analytics.data.market import MarketInterval, MarketTable
from jepx_market_analytics.risk.backtest_models import (
    BacktestOutcome,
    ConditionBacktestSummary,
)
from jepx_market_analytics.risk.measures import TailRiskMethod


def season_name(month: int) -> str:
    """Group calendar months into three-month seasons following JMA conventions."""
    if month in (12, 1, 2):
        return "winter"
    if month in (3, 4, 5):
        return "spring"
    if month in (6, 7, 8):
        return "summer"
    return "autumn"


def _time_block(hour: int) -> str:
    """Group 48 slots into four six-hour bands."""
    if hour < 6:
        return "00-06"
    if hour < 12:
        return "06-12"
    if hour < 18:
        return "12-18"
    return "18-24"


def _market_groups(row: MarketInterval, tolerance: float) -> Iterable[tuple[str, str]]:
    """Return prespecified market categories for a realized timestamp."""
    # Classify separation if any area's price differs from the system price, without post hoc
    # selection.
    separated = any(
        abs(row.area_price(area) - row.system_price_yen_per_kwh) > tolerance for area in AREA_IDS
    )
    yield "season", season_name(row.delivery_start.month)
    yield "time_block", _time_block(row.delivery_start.hour)
    yield "area_price_separation", "separated" if separated else "integrated"


def summarize_conditions(
    outcomes: tuple[BacktestOutcome, ...],
    market: MarketTable,
    basis_tolerance_yen_per_kwh: float,
) -> tuple[ConditionBacktestSummary, ...]:
    """Summarize VaR exceedance rates by method, season, time band and area price separation."""
    if basis_tolerance_yen_per_kwh <= 0.0:
        raise ValueError("Basis tolerance must be positive.")
    # Require exact timestamp matches to prevent silent sample loss in joins.
    market_by_time = {row.delivery_start: row for row in market.intervals}
    grouped: dict[tuple[TailRiskMethod, float, str, str], list[bool]] = defaultdict(list)
    for outcome in outcomes:
        row = market_by_time.get(outcome.delivery_start)
        if row is None:
            raise ValueError(f"No market interval for {outcome.delivery_start.isoformat()}.")
        for dimension, group in _market_groups(row, basis_tolerance_yen_per_kwh):
            key = (outcome.method, outcome.confidence_level, dimension, group)
            grouped[key].append(outcome.is_exceedance)
    summaries = []
    # Fix output order for reproducible JSON and stable Git diffs.
    for key in sorted(grouped, key=lambda item: (item[1], item[0], item[2], item[3])):
        method, confidence_level, dimension, group = key
        indicators = grouped[key]
        exceedances = sum(indicators)
        summaries.append(
            ConditionBacktestSummary(
                method=method,
                confidence_level=confidence_level,
                dimension=dimension,
                group=group,
                observations=len(indicators),
                exceedances=exceedances,
                observed_rate=exceedances / len(indicators),
            )
        )
    return tuple(summaries)
