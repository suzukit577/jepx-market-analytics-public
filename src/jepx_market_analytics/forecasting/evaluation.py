"""Evaluate day-ahead point and quantile forecasts on common metrics."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from jepx_market_analytics.forecasting.contracts import ModelForecast


@dataclass(frozen=True)
class ForecastMetrics:
    """Store accuracy and calibration for one model across the evaluation period."""

    model_name: str
    uses_topology: bool
    mae_yen_per_kwh: float
    rmse_yen_per_kwh: float
    spike_mae_yen_per_kwh: float | None
    mean_pinball_loss: float | None
    central_interval_coverage: float | None
    central_interval_mean_width_yen_per_kwh: float | None
    quantile_crossing_rate: float | None
    fit_seconds: float


def _pinball(
    actual: NDArray[np.float64],
    predicted: NDArray[np.float64],
    level: float,
) -> float:
    """Return mean pinball loss for one quantile."""
    error = actual - predicted
    return float(np.mean(np.maximum(level * error, (level - 1.0) * error)))


def evaluate_forecast(
    forecast: ModelForecast,
    actual: NDArray[np.float64],
    quantile_levels: tuple[float, ...],
    spike_threshold_yen_per_kwh: float,
) -> ForecastMetrics:
    """Score point accuracy, spikes and quantile calibration on the same sample."""
    if forecast.point.shape != actual.shape:
        raise ValueError("Forecast and actual arrays must have the same shape.")
    error = forecast.point - actual
    spike_mask = actual >= spike_threshold_yen_per_kwh
    spike_mae = float(np.mean(np.abs(error[spike_mask]))) if np.any(spike_mask) else None
    pinball: float | None = None
    coverage: float | None = None
    width: float | None = None
    crossing: float | None = None
    if forecast.quantiles is not None:
        if forecast.quantiles.shape != (*actual.shape, len(quantile_levels)):
            raise ValueError("Quantile forecast has an invalid shape.")
        losses = [
            _pinball(actual, forecast.quantiles[:, :, index], level)
            for index, level in enumerate(quantile_levels)
        ]
        pinball = float(np.mean(losses))
        crossing = float(np.mean(np.any(np.diff(forecast.quantiles, axis=2) < 0.0, axis=2)))
        # Correct reversed bounds only for interval scoring. Report crossings separately for each
        # model.
        ordered = np.sort(forecast.quantiles, axis=2)
        lower = ordered[:, :, 0]
        upper = ordered[:, :, -1]
        coverage = float(np.mean((actual >= lower) & (actual <= upper)))
        width = float(np.mean(upper - lower))
    return ForecastMetrics(
        model_name=forecast.model_name,
        uses_topology=forecast.uses_topology,
        mae_yen_per_kwh=float(np.mean(np.abs(error))),
        rmse_yen_per_kwh=float(np.sqrt(np.mean(np.square(error)))),
        spike_mae_yen_per_kwh=spike_mae,
        mean_pinball_loss=pinball,
        central_interval_coverage=coverage,
        central_interval_mean_width_yen_per_kwh=width,
        quantile_crossing_rate=crossing,
        fit_seconds=forecast.fit_seconds,
    )
