"""Check market EDA aggregation units and half-hour display requirements."""

from datetime import date

import numpy as np
import pytest

from jepx_market_analytics.analytics.eda import _observed_day_rows, _seasonal_row


def test_seasonal_row_counts_all_half_hour_intervals() -> None:
    """Count observations in each group at half-hour resolution."""
    values = np.arange(96, dtype=np.float64).reshape(2, 48)

    row = _seasonal_row("month", "01", values, spike_threshold=90.0)

    assert row.observation_count == 96
    assert row.spike_rate == 6 / 96


def test_observed_day_rows_preserve_all_half_hour_values() -> None:
    """Preserve one day's observations in slot order without aggregation."""
    target = np.arange(1, 49, dtype=np.float64)
    system = target + 0.5

    rows = _observed_day_rows(date(2026, 10, 3), target, system)

    assert [row.slot for row in rows] == list(range(1, 49))
    assert rows[0].target_price_yen_per_kwh == 1.0
    assert rows[-1].system_price_yen_per_kwh == 48.5


def test_observed_day_rows_reject_incomplete_day() -> None:
    """Reject incomplete days for public daily curves."""
    with pytest.raises(ValueError, match="exactly 48 intervals"):
        _observed_day_rows(
            date(2026, 10, 3),
            np.ones(47, dtype=np.float64),
            np.ones(47, dtype=np.float64),
        )
