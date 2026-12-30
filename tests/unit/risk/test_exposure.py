"""Verify units and column alignment for factors and linear exposures."""

from datetime import datetime, timedelta

import numpy as np
import pytest

from jepx_market_analytics.analytics.factors import FactorChanges
from jepx_market_analytics.data.contracts import JST
from jepx_market_analytics.risk.exposure import (
    LinearExposure,
    area_purchase_exposure,
    linear_losses,
)


def _changes() -> FactorChanges:
    """Build a minimal table with two observations of system price and Tokyo basis."""
    start = datetime(2024, 1, 1, tzinfo=JST)
    return FactorChanges(
        observed_at=(start, start + timedelta(minutes=30)),
        factor_ids=("system_price", "tokyo_basis"),
        values_yen_per_kwh=np.asarray(((2.0, 1.0), (-1.0, 0.5))),
    )


def test_area_purchase_reconstructs_area_price_loss() -> None:
    losses = linear_losses(_changes(), area_purchase_exposure("tokyo"))
    np.testing.assert_array_equal(losses, np.asarray((3_000.0, -500.0)))


def test_unknown_factor_is_rejected() -> None:
    exposure = LinearExposure("unknown", ("missing",), (1.0,))
    with pytest.raises(ValueError, match="unknown factors"):
        linear_losses(_changes(), exposure)
