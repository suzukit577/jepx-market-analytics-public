"""Backtest five day-ahead curve generators on fixed rolling windows."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta

import numpy as np
from numpy.typing import ArrayLike, NDArray

from jepx_market_analytics.risk.exposure import (
    cumulative_purchase_cost_yen,
    cumulative_purchase_losses_yen,
)
from jepx_market_analytics.risk.measures import empirical_tail_risk
from jepx_market_analytics.risk.path_backtest_models import (
    PathBacktestSettings,
    PathOriginBacktest,
    PathTailBacktestEstimate,
    RollingPathBacktest,
)
from jepx_market_analytics.risk.path_processes import (
    PATH_PROCESS_NAMES,
    ProcessName,
    calibrate_process,
    simulate_price_paths,
)
from jepx_market_analytics.risk.path_scoring import (
    energy_score,
    mean_offdiagonal_correlation,
    mean_pointwise_crps,
    variogram_score,
)

FloatMatrix = NDArray[np.float64]


def _validated_history(
    dates: Sequence[date],
    prices: ArrayLike,
    settings: PathBacktestSettings,
) -> tuple[tuple[date, ...], FloatMatrix]:
    """Validate consecutive dates with 48 prices each and form a daily matrix."""
    ordered_dates = tuple(dates)
    values = np.asarray(prices, dtype=np.float64)
    if values.ndim != 2 or values.shape[1] != 48 or values.shape[0] != len(ordered_dates):
        raise ValueError("Price history must contain exactly 48 intervals for every date.")
    if len(ordered_dates) <= settings.calibration_window_days:
        raise ValueError("Price history must contain a calibration window and an evaluation day.")
    if not np.isfinite(values).all():
        raise ValueError("Price history must contain only finite values.")
    if np.any(values < settings.price_floor_yen_per_kwh) or np.any(
        values > settings.price_cap_yen_per_kwh
    ):
        raise ValueError("Observed prices must lie inside the configured price bounds.")
    for previous, current in zip(ordered_dates[:-1], ordered_dates[1:], strict=True):
        # Require consecutive calendar dates so W days cannot become W scattered observations.
        if current - previous != timedelta(days=1):
            raise ValueError("Price history dates must be strictly consecutive.")
    return ordered_dates, values


def _evaluation_indices(
    dates: tuple[date, ...],
    settings: PathBacktestSettings,
    evaluation_start: date | None,
    evaluation_end: date | None,
) -> range:
    """Map inclusive evaluation dates to row indices with sufficient prior history."""
    start = (
        dates[settings.calibration_window_days] if evaluation_start is None else evaluation_start
    )
    end = dates[-1] if evaluation_end is None else evaluation_end
    if start > end:
        raise ValueError("evaluation_start must not be after evaluation_end.")
    positions = {delivery_date: index for index, delivery_date in enumerate(dates)}
    try:
        start_index = positions[start]
        end_index = positions[end]
    except KeyError as exc:
        raise ValueError("Evaluation dates must exist in the supplied price history.") from exc
    if start_index < settings.calibration_window_days:
        raise ValueError("Evaluation start does not have a complete calibration window.")
    return range(start_index, end_index + 1)


def _simulation_seed(base_seed: int, delivery_date: date, model: ProcessName) -> int:
    """Seed by delivery day and model independently of the selected range."""
    model_index = PATH_PROCESS_NAMES.index(model)
    return base_seed + delivery_date.toordinal() * len(PATH_PROCESS_NAMES) + model_index


def _tail_estimate(
    simulated_paths: FloatMatrix,
    simulated_losses: NDArray[np.float64],
    realized_path: NDArray[np.float64],
    realized_loss_yen: float,
    confidence_level: float,
) -> PathTailBacktestEstimate:
    """Compute cumulative tail losses and central prediction interval coverage for 48 slots."""
    estimate = empirical_tail_risk(simulated_losses, confidence_level)
    tail_probability = (1.0 - confidence_level) / 2.0
    lower = np.quantile(simulated_paths, tail_probability, axis=0)
    upper = np.quantile(simulated_paths, 1.0 - tail_probability, axis=0)
    # Score cumulative loss VaR separately from pointwise price intervals even at equal levels.
    covered = (lower <= realized_path) & (realized_path <= upper)
    return PathTailBacktestEstimate(
        confidence_level=confidence_level,
        mean_loss_yen=estimate.mean_loss_yen,
        volatility_yen=estimate.volatility_yen,
        var_yen=estimate.var_yen,
        expected_shortfall_yen=estimate.expected_shortfall_yen,
        is_var_exceedance=realized_loss_yen > estimate.var_yen,
        pointwise_interval_lower_yen_per_kwh=tuple(float(value) for value in lower),
        pointwise_interval_upper_yen_per_kwh=tuple(float(value) for value in upper),
        pointwise_interval_coverage_rate=float(np.mean(covered)),
    )


def backtest_price_paths(
    dates: Sequence[date],
    prices: ArrayLike,
    settings: PathBacktestSettings,
    *,
    evaluation_start: date | None = None,
    evaluation_end: date | None = None,
) -> RollingPathBacktest:
    """
    Calibrate five methods on preceding windows and evaluate next-day curves and cumulative losses.
    """
    ordered_dates, values = _validated_history(dates, prices, settings)
    indices = _evaluation_indices(ordered_dates, settings, evaluation_start, evaluation_end)
    origins: list[PathOriginBacktest] = []
    for evaluation_index in indices:
        delivery_date = ordered_dates[evaluation_index]
        window_start = evaluation_index - settings.calibration_window_days
        # Exclude the evaluation date and later prices by ending the calibration slice at that date.
        calibration_prices = values[window_start:evaluation_index]
        reference_path = calibration_prices[-1]
        realized_path = values[evaluation_index]
        reference_cost = cumulative_purchase_cost_yen(reference_path, settings.mwh_per_interval)
        realized_cost = cumulative_purchase_cost_yen(realized_path, settings.mwh_per_interval)
        realized_loss = realized_cost - reference_cost
        # Fix the high-price threshold using only daily maxima in the preceding window.
        spike_threshold = float(np.quantile(np.max(calibration_prices, axis=1), 0.95))
        for model in settings.processes:
            calibration = calibrate_process(
                calibration_prices,
                model,
                ewma_half_life_days=settings.ewma_half_life_days,
                ewma_initialization_days=settings.ewma_initialization_days,
                factor_count=settings.factor_count,
            )
            random_seed = _simulation_seed(settings.random_seed, delivery_date, model)
            simulated_paths = simulate_price_paths(
                calibration_prices,
                calibration,
                settings.simulations,
                random_seed,
                price_floor=settings.price_floor_yen_per_kwh,
                price_cap=settings.price_cap_yen_per_kwh,
            )
            simulated_losses = cumulative_purchase_losses_yen(
                simulated_paths,
                reference_path,
                settings.mwh_per_interval,
            )
            estimates = tuple(
                _tail_estimate(
                    simulated_paths,
                    simulated_losses,
                    realized_path,
                    realized_loss,
                    confidence_level,
                )
                for confidence_level in settings.confidence_levels
            )
            mean_correlation, valid_pairs = mean_offdiagonal_correlation(simulated_paths)
            origins.append(
                PathOriginBacktest(
                    delivery_date=delivery_date,
                    model=model,
                    calibration_start=ordered_dates[window_start],
                    calibration_end=ordered_dates[evaluation_index - 1],
                    calibration_days=settings.calibration_window_days,
                    simulations=settings.simulations,
                    random_seed=random_seed,
                    reference_cost_yen=reference_cost,
                    realized_cost_yen=realized_cost,
                    realized_loss_yen=realized_loss,
                    mean_pointwise_crps_yen_per_kwh=mean_pointwise_crps(
                        simulated_paths, realized_path
                    ),
                    energy_score_yen_per_kwh=energy_score(simulated_paths, realized_path),
                    variogram_score_yen_per_kwh=variogram_score(simulated_paths, realized_path),
                    mean_offdiagonal_correlation=mean_correlation,
                    valid_correlation_pairs=valid_pairs,
                    spike_threshold_yen_per_kwh=spike_threshold,
                    forecast_spike_probability=float(
                        np.mean(np.max(simulated_paths, axis=1) > spike_threshold)
                    ),
                    is_realized_spike=bool(np.max(realized_path) > spike_threshold),
                    calibration=calibration,
                    estimates=estimates,
                )
            )
    return RollingPathBacktest(tuple(origins))
