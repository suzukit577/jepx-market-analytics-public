"""Test timestamp alignment and quality metrics for price sensitivities."""

from dataclasses import replace

import pytest

from jepx_market_analytics.data.market import parse_market_csv
from jepx_market_analytics.data.price_sensitivity import (
    PriceSensitivityTable,
    parse_price_sensitivity_csv,
)
from jepx_market_analytics.warehouse.sensitivity_metrics import (
    summarize_price_sensitivity,
)


def test_summarizes_aligned_virtual_prices(
    annual_csv: bytes,
    price_sensitivity_csv: bytes,
) -> None:
    market = parse_market_csv(annual_csv, 2023)
    sensitivity = parse_price_sensitivity_csv(price_sensitivity_csv, 2023)

    summary = summarize_price_sensitivity(market, sensitivity, 0.000001)

    assert summary.intervals == 366 * 48
    assert summary.system_price_difference_intervals == 0
    assert summary.mean_sell_1000_change_yen_per_kwh == pytest.approx(-0.2)
    assert summary.mean_buy_1000_change_yen_per_kwh == pytest.approx(0.2)
    assert summary.non_monotonic_sell_intervals == 0
    assert summary.non_monotonic_buy_intervals == 0


def test_preserves_source_price_difference_and_non_monotonicity(
    annual_csv: bytes,
    price_sensitivity_csv: bytes,
) -> None:
    market = parse_market_csv(annual_csv, 2023)
    parsed = parse_price_sensitivity_csv(price_sensitivity_csv, 2023)
    first = parsed.intervals[0]
    changed = replace(
        first,
        system_price_yen_per_kwh=first.system_price_yen_per_kwh + 1.0,
        sell_500_mw_price_yen_per_kwh=first.system_price_yen_per_kwh + 2.0,
    )
    sensitivity = PriceSensitivityTable((changed, *parsed.intervals[1:]))

    summary = summarize_price_sensitivity(market, sensitivity, 0.000001)

    assert summary.system_price_difference_intervals == 1
    assert summary.max_abs_system_price_difference_yen_per_kwh == pytest.approx(1.0)
    assert summary.non_monotonic_sell_intervals == 1


def test_rejects_different_time_grid(
    annual_csv: bytes,
    price_sensitivity_csv: bytes,
) -> None:
    market = parse_market_csv(annual_csv, 2023)
    sensitivity = parse_price_sensitivity_csv(price_sensitivity_csv, 2023)

    with pytest.raises(ValueError, match="same time grid"):
        summarize_price_sensitivity(
            market,
            PriceSensitivityTable(sensitivity.intervals[1:]),
            0.000001,
        )
