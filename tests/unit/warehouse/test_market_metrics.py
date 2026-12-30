"""Check market statistics on small verifiable samples."""

from dataclasses import replace
from datetime import date, datetime, time, timedelta

import pytest

from jepx_market_analytics.data.contracts import JST
from jepx_market_analytics.data.market import MarketInterval, MarketTable
from jepx_market_analytics.warehouse.market_metrics import (
    summarize_areas,
    summarize_market,
    summarize_months,
)


def _interval(offset: int, system: float, area: float) -> MarketInterval:
    """Create one row with identical area prices for the separation rate check."""
    delivery = datetime.combine(date(2024, 1, 1), time(), JST) + timedelta(minutes=30 * offset)
    return MarketInterval(
        delivery,
        10.0,
        20.0,
        5.0,
        system,
        area,
        area,
        area,
        area,
        area,
        area,
        area,
        area,
        area,
        2.0,
        1.0,
        4.0,
        2.0,
        delivery,
    )


def test_summarizes_price_volume_and_separation() -> None:
    # Separate prices in one of two slots to check both numerator and proportion.
    table = MarketTable((_interval(0, 10.0, 10.0), _interval(1, 0.0, -2.0)))
    summary = summarize_market(table, 1e-6)
    assert summary.mean_system_price_yen_per_kwh == 5.0
    assert summary.matched_to_sell_bid_ratio == 0.5
    assert summary.block_sell_bid_share == 0.2
    assert summary.zero_system_price_rate == 0.5
    assert summary.any_area_split_rate == 0.5


def test_summarizes_each_area_and_month() -> None:
    table = MarketTable((_interval(0, 10.0, 10.0), _interval(1, 0.0, -2.0)))
    area = summarize_areas(table, 1e-6)[0]
    assert area.mean_basis_yen_per_kwh == -1.0
    assert area.p95_absolute_basis_yen_per_kwh == pytest.approx(1.9)
    monthly = summarize_months(table, 1e-6)[0]
    assert monthly.month == date(2024, 1, 1)
    assert monthly.mean_max_absolute_basis_yen_per_kwh == 1.0


def test_rejects_zero_aggregate_bid_volume() -> None:
    row = _interval(0, 10.0, 10.0)
    empty = replace(row, sell_bid_mwh=0.0, buy_bid_mwh=0.0)
    with pytest.raises(ValueError, match="bid volumes"):
        summarize_market(MarketTable((empty,)), 1e-6)
