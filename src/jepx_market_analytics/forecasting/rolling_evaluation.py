"""Compare paired daily forecast losses across origins."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from jepx_market_analytics.core.statistics import paired_moving_block_bootstrap
from jepx_market_analytics.forecasting.contracts import ModelForecast
from jepx_market_analytics.forecasting.rolling_contracts import (
    DailyLoss,
    PairedLossComparison,
    RollingForecastComparison,
    RollingOriginEvaluation,
)


def _forecast_by_name(
    origin: RollingOriginEvaluation,
    model_name: str,
) -> ModelForecast:
    """Look up one uniquely named forecast at an origin."""
    matches = tuple(forecast for forecast in origin.forecasts if forecast.model_name == model_name)
    if len(matches) != 1:
        raise ValueError(f"Model {model_name!r} is missing or duplicated in an origin.")
    return matches[0]


def _daily_loss(
    forecast: ModelForecast,
    actual: NDArray[np.float64],
    loss_name: DailyLoss,
) -> NDArray[np.float64]:
    """Aggregate 48 slot errors by day to preserve the date as the resampling unit."""
    if forecast.point.shape != actual.shape or actual.ndim != 2 or actual.shape[1] != 48:
        raise ValueError("Daily loss requires matching day-by-48 forecast and actual arrays.")
    error = forecast.point - actual
    if loss_name == "absolute_error":
        loss = np.mean(np.abs(error), axis=1)
    elif loss_name == "squared_error":
        loss = np.mean(np.square(error), axis=1)
    else:
        raise ValueError(f"Unsupported daily loss: {loss_name!r}.")
    if not np.isfinite(loss).all():
        raise ValueError("Daily forecast loss must be finite.")
    return np.asarray(loss, dtype=np.float64)


def compare_rolling_forecast_losses(
    comparison: RollingForecastComparison,
    reference_model: str,
    *,
    candidate_models: tuple[str, ...] | None = None,
    loss_name: DailyLoss = "absolute_error",
    confidence_level: float = 0.95,
    block_length_days: int = 7,
    bootstrap_resamples: int = 2_000,
    random_seed: int = 42,
) -> tuple[PairedLossComparison, ...]:
    """Bootstrap paired daily loss differences between models across all origins."""
    if reference_model not in comparison.model_names:
        raise ValueError(f"Unknown rolling-origin reference model: {reference_model!r}.")
    candidates = (
        tuple(name for name in comparison.model_names if name != reference_model)
        if candidate_models is None
        else candidate_models
    )
    if len(set(candidates)) != len(candidates) or reference_model in candidates:
        raise ValueError("Candidate models must be unique and exclude the reference model.")
    if any(name not in comparison.model_names for name in candidates):
        raise ValueError("Rolling-origin candidate model is not present in every origin.")

    if not comparison.origins:
        raise ValueError("Paired loss inference requires at least one rolling origin.")
    all_dates = tuple(day for origin in comparison.origins for day in origin.evaluation_dates)
    if len(set(all_dates)) != len(all_dates):
        raise ValueError(
            "Paired loss inference requires non-overlapping rolling evaluation periods."
        )
    segment_lengths = tuple(len(origin.evaluation_dates) for origin in comparison.origins)
    reference_parts = tuple(
        _daily_loss(_forecast_by_name(origin, reference_model), origin.actual, loss_name)
        for origin in comparison.origins
    )
    reference_losses = np.concatenate(reference_parts)

    results: list[PairedLossComparison] = []
    for candidate_model in candidates:
        candidate_losses = np.concatenate(
            tuple(
                _daily_loss(_forecast_by_name(origin, candidate_model), origin.actual, loss_name)
                for origin in comparison.origins
            )
        )
        interval = paired_moving_block_bootstrap(
            reference_losses,
            candidate_losses,
            confidence_level=confidence_level,
            block_length=block_length_days,
            resamples=bootstrap_resamples,
            random_seed=random_seed,
            segment_lengths=segment_lengths,
        )
        results.append(
            PairedLossComparison(
                reference_model=reference_model,
                candidate_model=candidate_model,
                loss_name=loss_name,
                evaluation_days=len(reference_losses),
                reference_mean_loss=float(np.mean(reference_losses)),
                candidate_mean_loss=float(np.mean(candidate_losses)),
                mean_candidate_minus_reference=interval.mean_difference,
                confidence_lower=interval.lower_bound,
                confidence_upper=interval.upper_bound,
                confidence_level=interval.confidence_level,
                block_length_days=interval.block_length,
                bootstrap_resamples=interval.resamples,
                random_seed=interval.random_seed,
            )
        )
    return tuple(results)
