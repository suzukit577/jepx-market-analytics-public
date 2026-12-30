"""Run Gaussian Monte Carlo simulation preserving market factor covariance."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from jepx_market_analytics.analytics.factors import FactorChanges
from jepx_market_analytics.risk.exposure import LinearExposure, factor_weights

FloatVector = NDArray[np.float64]


def gaussian_monte_carlo_losses(
    changes: FactorChanges,
    exposure: LinearExposure,
    simulations: int,
    random_seed: int,
) -> FloatVector:
    """Draw factor changes from the fitted multivariate normal and convert them to yen losses."""
    if simulations < 1_000:
        raise ValueError("Tail risk estimation requires at least 1,000 simulations.")
    mean = np.mean(changes.values_yen_per_kwh, axis=0)
    covariance = np.cov(changes.values_yen_per_kwh, rowvar=False, ddof=1)
    generator = np.random.default_rng(random_seed)
    # Fix the seed in configuration so random streams cannot confound method comparisons.
    scenarios = generator.multivariate_normal(
        mean=mean,
        cov=covariance,
        size=simulations,
        check_valid="raise",
    )
    return scenarios @ factor_weights(changes, exposure) * 1_000.0
