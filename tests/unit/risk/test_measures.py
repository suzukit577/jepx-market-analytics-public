"""Test rank-based and Gaussian calculations of VaR and expected shortfall."""

import math

import numpy as np
import pytest

from jepx_market_analytics.risk.measures import (
    empirical_tail_risk,
    ewma_filtered_scenarios,
    gaussian_tail_risk,
)


def test_empirical_var_uses_nearest_rank_and_upper_tail() -> None:
    estimate = empirical_tail_risk([1.0, 2.0, 3.0, 4.0, 100.0], 0.8)
    assert estimate.var_yen == 4.0
    assert estimate.expected_shortfall_yen == 100.0
    assert estimate.observations == 5


def test_ewma_filtered_scenarios_raise_scale_after_recent_volatility() -> None:
    """Apply the same recent volatility scale to past standardized residuals."""
    calm = np.tile(np.asarray([-1.0, 1.0]), 50)
    stressed = calm.copy()
    stressed[-10:] *= 10.0
    calm_scenarios = ewma_filtered_scenarios(calm, 20.0, 20)
    stressed_scenarios = ewma_filtered_scenarios(stressed, 20.0, 20)
    assert np.std(stressed_scenarios, ddof=1) > np.std(calm_scenarios, ddof=1)


def test_gaussian_risk_uses_sample_volatility() -> None:
    estimate = gaussian_tail_risk([-1.0, 1.0], 0.95)
    assert estimate.mean_loss_yen == 0.0
    assert estimate.volatility_yen == pytest.approx(math.sqrt(2.0))
    assert estimate.var_yen > 0.0
    assert estimate.expected_shortfall_yen > estimate.var_yen


@pytest.mark.parametrize("level", [0.5, 1.0, float("nan")])
def test_invalid_confidence_level_is_rejected(level: float) -> None:
    with pytest.raises(ValueError, match="confidence_level"):
        empirical_tail_risk([1.0, 2.0], level)
