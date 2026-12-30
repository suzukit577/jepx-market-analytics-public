"""Test multivariate Gaussian covariance and seeded reproducibility."""

from datetime import datetime, timedelta

import numpy as np

from jepx_market_analytics.analytics.factors import FactorChanges
from jepx_market_analytics.data.contracts import JST
from jepx_market_analytics.risk.exposure import LinearExposure
from jepx_market_analytics.risk.simulation import gaussian_monte_carlo_losses


def test_gaussian_simulation_is_reproducible() -> None:
    start = datetime(2024, 1, 1, tzinfo=JST)
    values = np.asarray(((1.0, 0.5), (-1.0, -0.5), (2.0, 1.0), (-2.0, -1.0)))
    changes = FactorChanges(
        observed_at=tuple(start + timedelta(minutes=30 * index) for index in range(4)),
        factor_ids=("system_price", "tokyo_basis"),
        values_yen_per_kwh=values,
    )
    exposure = LinearExposure("tokyo", changes.factor_ids, (1.0, 1.0))
    first = gaussian_monte_carlo_losses(changes, exposure, 1_000, 42)
    second = gaussian_monte_carlo_losses(changes, exposure, 1_000, 42)
    np.testing.assert_array_equal(first, second)
