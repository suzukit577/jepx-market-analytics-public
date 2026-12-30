"""Verify preservation of every field from a validated JEPX spot market CSV."""

import pytest

from jepx_market_analytics.core.areas import AREA_IDS
from jepx_market_analytics.data.market import parse_market_csv


def test_parses_prices_and_converts_volume_units(annual_csv: bytes) -> None:
    table = parse_market_csv(annual_csv, 2023)
    first = table.intervals[0]
    assert len(table.intervals) == 366 * 48
    assert first.delivery_start.isoformat() == "2023-04-01T00:00:00+09:00"
    assert first.system_price_yen_per_kwh == 9.5
    # Convert 1 kWh to 0.001 MWh without changing price columns.
    assert first.sell_bid_mwh == 0.001
    assert first.block_buy_matched_mwh == 0.001
    assert [first.area_price(area) for area in AREA_IDS] == [1.0] * 9


def test_rejects_unknown_area(annual_csv: bytes) -> None:
    first = parse_market_csv(annual_csv, 2023).intervals[0]
    with pytest.raises(ValueError, match="Unknown delivery area"):
        first.area_price("system")
