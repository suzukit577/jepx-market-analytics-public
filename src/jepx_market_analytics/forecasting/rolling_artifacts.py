"""Tabulate multi-origin forecasts and summarize rank stability."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import numpy as np

from jepx_market_analytics.forecasting.rolling_contracts import RollingForecastComparison


@dataclass(frozen=True)
class RollingPredictionRow:
    """Pair observations and forecasts for one origin, model, delivery date and slot."""

    origin_index: int
    model_name: str
    delivery_date: date
    slot: int
    actual_yen_per_kwh: float
    point_yen_per_kwh: float
    lower_quantile_yen_per_kwh: float | None
    median_quantile_yen_per_kwh: float | None
    upper_quantile_yen_per_kwh: float | None
    seed_standard_deviation_yen_per_kwh: float | None


@dataclass(frozen=True)
class RollingModelSummary:
    """Summarize model errors and rank variation across origins."""

    model_name: str
    origin_count: int
    mean_mae_yen_per_kwh: float
    standard_deviation_mae_yen_per_kwh: float
    minimum_mae_yen_per_kwh: float
    maximum_mae_yen_per_kwh: float
    mean_rank: float
    minimum_rank: int
    maximum_rank: int
    best_origin_count: int


def rolling_prediction_rows(
    comparison: RollingForecastComparison,
) -> tuple[RollingPredictionRow, ...]:
    """Reshape forecast matrices across origins into long form for reaggregation."""
    rows: list[RollingPredictionRow] = []
    for origin in comparison.origins:
        for forecast in origin.forecasts:
            for day_index, delivery_date in enumerate(origin.evaluation_dates):
                for slot_index in range(48):
                    quantiles = (
                        forecast.quantiles[day_index, slot_index]
                        if forecast.quantiles is not None
                        else None
                    )
                    rows.append(
                        RollingPredictionRow(
                            origin_index=origin.split.origin_index,
                            model_name=forecast.model_name,
                            delivery_date=delivery_date,
                            slot=slot_index + 1,
                            actual_yen_per_kwh=float(origin.actual[day_index, slot_index]),
                            point_yen_per_kwh=float(forecast.point[day_index, slot_index]),
                            lower_quantile_yen_per_kwh=(
                                float(quantiles[0]) if quantiles is not None else None
                            ),
                            median_quantile_yen_per_kwh=(
                                float(quantiles[1]) if quantiles is not None else None
                            ),
                            upper_quantile_yen_per_kwh=(
                                float(quantiles[2]) if quantiles is not None else None
                            ),
                            seed_standard_deviation_yen_per_kwh=(
                                float(forecast.seed_standard_deviation[day_index, slot_index])
                                if forecast.seed_standard_deviation is not None
                                else None
                            ),
                        )
                    )
    return tuple(rows)


def summarize_model_stability(
    comparison: RollingForecastComparison,
) -> tuple[RollingModelSummary, ...]:
    """Summarize MAE and rank by model across origins."""
    if not comparison.origins:
        raise ValueError("Model stability requires at least one rolling origin.")
    if len(set(comparison.model_names)) != len(comparison.model_names):
        raise ValueError("Model stability requires unique model names.")
    expected_models = set(comparison.model_names)
    metrics_by_model: dict[str, list[float]] = {
        model_name: [] for model_name in comparison.model_names
    }
    ranks_by_model: dict[str, list[int]] = {model_name: [] for model_name in comparison.model_names}
    for origin in comparison.origins:
        observed_models = tuple(metric.model_name for metric in origin.metrics)
        if (
            len(set(observed_models)) != len(observed_models)
            or set(observed_models) != expected_models
        ):
            raise ValueError("Every rolling origin must contain every model exactly once.")
        if any(not np.isfinite(metric.mae_yen_per_kwh) for metric in origin.metrics):
            raise ValueError("Rolling-origin MAE values must be finite.")
        ordered = sorted(origin.metrics, key=lambda row: (row.mae_yen_per_kwh, row.model_name))
        rank = 0
        previous_mae: float | None = None
        for position, metric in enumerate(ordered, start=1):
            # Give equal MAEs the same competition rank regardless of model name.
            if previous_mae is None or metric.mae_yen_per_kwh != previous_mae:
                rank = position
            metrics_by_model[metric.model_name].append(metric.mae_yen_per_kwh)
            ranks_by_model[metric.model_name].append(rank)
            previous_mae = metric.mae_yen_per_kwh

    summaries: list[RollingModelSummary] = []
    for model_name in comparison.model_names:
        values = np.asarray(metrics_by_model[model_name], dtype=np.float64)
        ranks = np.asarray(ranks_by_model[model_name], dtype=np.int64)
        summaries.append(
            RollingModelSummary(
                model_name=model_name,
                origin_count=len(values),
                mean_mae_yen_per_kwh=float(np.mean(values)),
                standard_deviation_mae_yen_per_kwh=float(np.std(values)),
                minimum_mae_yen_per_kwh=float(np.min(values)),
                maximum_mae_yen_per_kwh=float(np.max(values)),
                mean_rank=float(np.mean(ranks)),
                minimum_rank=int(np.min(ranks)),
                maximum_rank=int(np.max(ranks)),
                best_origin_count=int(np.count_nonzero(ranks == 1)),
            )
        )
    return tuple(sorted(summaries, key=lambda row: (row.mean_rank, row.model_name)))
