"""Verify scoring for point forecasts, quantiles and crossing rates."""

import numpy as np

from jepx_market_analytics.forecasting.contracts import ModelForecast
from jepx_market_analytics.forecasting.evaluation import evaluate_forecast


def test_quantile_crossing_is_reported_separately_from_interval_coverage() -> None:
    """Record reversed quantiles and prevent negative interval widths."""
    actual = np.ones((1, 48), dtype=np.float64)
    point = np.ones((1, 48), dtype=np.float64)
    quantiles = np.empty((1, 48, 3), dtype=np.float64)
    quantiles[:, :, 0] = 2.0
    quantiles[:, :, 1] = 1.0
    quantiles[:, :, 2] = 0.0
    forecast = ModelForecast("crossing", point, quantiles, 0.0, False)
    metrics = evaluate_forecast(forecast, actual, (0.1, 0.5, 0.9), 10.0)
    assert metrics.spike_mae_yen_per_kwh is None
    assert metrics.quantile_crossing_rate == 1.0
    assert metrics.central_interval_coverage == 1.0
    assert metrics.central_interval_mean_width_yen_per_kwh == 2.0
