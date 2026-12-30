"""Verify price decomposition into a common factor and area basis."""

from datetime import timedelta

import numpy as np

from jepx_market_analytics.analytics.factors import FACTOR_IDS, build_factor_changes
from jepx_market_analytics.data.market import MarketTable, parse_market_csv


def test_system_and_basis_reconstruct_area_change(annual_csv: bytes) -> None:
    table = parse_market_csv(annual_csv, 2023)
    changes = build_factor_changes(table, lag_intervals=48)
    tokyo = changes.factor_ids.index("tokyo_basis")
    system = changes.factor_ids.index("system_price")
    # Constant synthetic area prices mean system price and spread changes sum to zero.
    np.testing.assert_allclose(
        changes.values_yen_per_kwh[:, system] + changes.values_yen_per_kwh[:, tokyo], 0.0
    )
    assert changes.factor_ids == FACTOR_IDS
    assert len(changes.observed_at) == (366 - 1) * 48


def test_missing_comparison_interval_is_not_bridged(annual_csv: bytes) -> None:
    table = parse_market_csv(annual_csv, 2023)
    removed = table.intervals[10].delivery_start
    incomplete = MarketTable(tuple(row for row in table.intervals if row.delivery_start != removed))
    changes = build_factor_changes(incomplete, lag_intervals=48)
    assert removed + timedelta(days=1) not in changes.observed_at
