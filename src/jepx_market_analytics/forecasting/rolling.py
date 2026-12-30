"""Refit the same forecast models at successive chronological origins."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from jepx_market_analytics.forecasting.config import ForecastModels
from jepx_market_analytics.forecasting.contracts import ModelForecast
from jepx_market_analytics.forecasting.evaluation import ForecastMetrics, evaluate_forecast
from jepx_market_analytics.forecasting.features import ForecastDataset
from jepx_market_analytics.forecasting.models import build_naive_forecasts
from jepx_market_analytics.forecasting.rolling_contracts import (
    RollingForecastComparison,
    RollingOriginEvaluation,
    RollingOriginMetrics,
    RollingOriginPlan,
    RollingOriginSplit,
)
from jepx_market_analytics.forecasting.runner import fit_model_comparison
from jepx_market_analytics.forecasting.splits import (
    build_rolling_origin_splits,
    selected_dates,
)


def _origin_metrics(
    split: RollingOriginSplit,
    forecasts: tuple[ModelForecast, ...],
    actual: NDArray[np.float64],
    quantile_levels: tuple[float, ...],
    spike_threshold: float,
) -> tuple[RollingOriginMetrics, ...]:
    """Score all models at an origin against common observations and a shared spike threshold."""
    rows: list[RollingOriginMetrics] = []
    for forecast in forecasts:
        metrics: ForecastMetrics = evaluate_forecast(
            forecast,
            actual,
            quantile_levels,
            spike_threshold,
        )
        # Use flat CSV-ready records to avoid duplicating metrics in the pipeline.
        rows.append(
            RollingOriginMetrics(
                origin_index=split.origin_index,
                training_start=split.training_start,
                training_end=split.training_end,
                validation_start=split.validation_start,
                validation_end=split.validation_end,
                evaluation_start=split.evaluation_start,
                evaluation_end=split.evaluation_end,
                model_name=metrics.model_name,
                uses_topology=metrics.uses_topology,
                mae_yen_per_kwh=metrics.mae_yen_per_kwh,
                rmse_yen_per_kwh=metrics.rmse_yen_per_kwh,
                spike_mae_yen_per_kwh=metrics.spike_mae_yen_per_kwh,
                mean_pinball_loss=metrics.mean_pinball_loss,
                central_interval_coverage=metrics.central_interval_coverage,
                central_interval_mean_width_yen_per_kwh=(
                    metrics.central_interval_mean_width_yen_per_kwh
                ),
                quantile_crossing_rate=metrics.quantile_crossing_rate,
                fit_seconds=metrics.fit_seconds,
            )
        )
    return tuple(rows)


def fit_rolling_origin_comparison(
    dataset: ForecastDataset,
    plan: RollingOriginPlan,
    models: ForecastModels,
    *,
    include_topology_variant: bool = True,
    include_fundamental_variant: bool = True,
) -> RollingForecastComparison:
    """Reevaluate the same models with only the past available at each origin."""
    splits = build_rolling_origin_splits(dataset, plan)
    quantile_levels = tuple(models.quantiles)
    origin_results: list[RollingOriginEvaluation] = []
    expected_model_names: tuple[str, ...] | None = None
    for split in splits:
        training_dates = selected_dates(dataset.dates, split.training_mask)
        validation_dates = selected_dates(dataset.dates, split.validation_mask)
        evaluation_dates = selected_dates(dataset.dates, split.evaluation_mask)
        training_targets = dataset.targets[split.training_mask]
        validation_targets = dataset.targets[split.validation_mask]
        actual = dataset.targets[split.evaluation_mask]
        forecasts = list(
            build_naive_forecasts(
                evaluation_dates,
                dataset.base_features[split.evaluation_mask],
                dataset.base_feature_names,
                (*training_dates, *validation_dates),
                np.concatenate((training_targets, validation_targets), axis=0),
            )
        )
        forecasts.extend(
            fit_model_comparison(
                dataset,
                split.training_mask,
                split.validation_mask,
                split.evaluation_mask,
                models,
                include_topology_variant=include_topology_variant,
                include_fundamental_variant=include_fundamental_variant,
            )
        )
        model_names = tuple(forecast.model_name for forecast in forecasts)
        if len(set(model_names)) != len(model_names):
            raise ValueError("Rolling-origin comparison requires unique model names.")
        if expected_model_names is None:
            expected_model_names = model_names
        elif model_names != expected_model_names:
            raise ValueError("Rolling-origin model names or ordering changed between origins.")

        # Define spikes from each origin's training data without consulting future prices.
        spike_threshold = float(np.quantile(training_targets, 0.99))
        frozen_forecasts = tuple(forecasts)
        origin_results.append(
            RollingOriginEvaluation(
                split=split,
                evaluation_dates=evaluation_dates,
                actual=actual,
                forecasts=frozen_forecasts,
                metrics=_origin_metrics(
                    split,
                    frozen_forecasts,
                    actual,
                    quantile_levels,
                    spike_threshold,
                ),
                spike_threshold_yen_per_kwh=spike_threshold,
            )
        )
    if expected_model_names is None:
        raise AssertionError("Rolling-origin plan unexpectedly produced no origins.")
    return RollingForecastComparison(plan, expected_model_names, tuple(origin_results))
