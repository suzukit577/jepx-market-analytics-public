"""Generate day-ahead forecast comparisons from the pinned public DuckDB."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from jepx_market_analytics.analytics.market_frame import load_daily_market_data
from jepx_market_analytics.core.artifacts import (
    begin_artifact_run,
    write_json,
    write_rows,
)
from jepx_market_analytics.core.calendar import calendar_provenance
from jepx_market_analytics.forecasting.config import load_forecast_config
from jepx_market_analytics.forecasting.contracts import ModelForecast
from jepx_market_analytics.forecasting.evaluation import ForecastMetrics, evaluate_forecast
from jepx_market_analytics.forecasting.features import build_forecast_dataset
from jepx_market_analytics.forecasting.fundamentals import load_daily_fundamentals
from jepx_market_analytics.forecasting.models import build_naive_forecasts
from jepx_market_analytics.forecasting.preprocessing import (
    FundamentalAvailability,
    restrict_fundamentals_to_training_information,
)
from jepx_market_analytics.forecasting.runner import fit_model_comparison
from jepx_market_analytics.forecasting.splits import selected_dates, split_forecast_dataset

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ForecastPredictionRow:
    """Pair observed and forecast values for one model, delivery date and slot."""

    model_name: str
    delivery_date: date
    slot: int
    actual_yen_per_kwh: float
    point_yen_per_kwh: float
    lower_quantile_yen_per_kwh: float | None
    median_quantile_yen_per_kwh: float | None
    upper_quantile_yen_per_kwh: float | None
    seed_standard_deviation_yen_per_kwh: float | None


def _prediction_rows(
    forecasts: list[ModelForecast],
    dates: tuple[date, ...],
    actual: NDArray[np.float64],
) -> list[ForecastPredictionRow]:
    """Reshape evaluation forecasts to long format for reaggregating comparisons."""
    rows: list[ForecastPredictionRow] = []
    for forecast in forecasts:
        for day_index, delivery_date in enumerate(dates):
            for slot_index in range(48):
                quantiles = (
                    forecast.quantiles[day_index, slot_index]
                    if forecast.quantiles is not None
                    else None
                )
                rows.append(
                    ForecastPredictionRow(
                        model_name=forecast.model_name,
                        delivery_date=delivery_date,
                        slot=slot_index + 1,
                        actual_yen_per_kwh=float(actual[day_index, slot_index]),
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
    return rows


def run_forecast_comparison(
    config_path: Path,
    *,
    verify_database: bool = True,
    completion_metadata: Mapping[str, object] | None = None,
) -> Path:
    """Train all models on one chronological split and save forecasts, scores and provenance."""
    started_at = datetime.now(UTC)
    config = load_forecast_config(config_path, verify_database=verify_database)
    # Prospective scoring uses the training database extended with the evaluation period.
    input_fingerprint = config.database_fingerprint
    if not verify_database:
        scoring_fingerprint = (completion_metadata or {}).get("scoring_database_fingerprint")
        if not isinstance(scoring_fingerprint, str) or not scoring_fingerprint:
            raise ValueError("Forward scoring requires the scoring database fingerprint.")
        input_fingerprint = scoring_fingerprint
    market = load_daily_market_data(
        config.database,
        config.features.target_area,
        config.window.delivery_start,
        config.window.evaluation_end,
    )
    fundamentals = (
        load_daily_fundamentals(
            config.database,
            config.features.target_area,
            config.window.delivery_start,
            config.window.evaluation_end,
        )
        if config.features.include_fundamentals
        else None
    )
    dataset = build_forecast_dataset(market, config.features, fundamentals)
    training_mask, validation_mask, evaluation_mask = split_forecast_dataset(
        dataset,
        config.window.training_end,
        config.window.validation_end,
        config.window.evaluation_end,
    )
    fundamental_availability = FundamentalAvailability((), (), (), 0, 0, 0)
    if config.features.include_fundamentals:
        (
            dataset,
            training_mask,
            validation_mask,
            evaluation_mask,
            fundamental_availability,
        ) = restrict_fundamentals_to_training_information(
            dataset,
            training_mask,
            validation_mask,
            evaluation_mask,
        )
    training_dates = selected_dates(dataset.dates, training_mask)
    validation_dates = selected_dates(dataset.dates, validation_mask)
    evaluation_dates = selected_dates(dataset.dates, evaluation_mask)
    training_targets = dataset.targets[training_mask]
    development_mask = training_mask | validation_mask
    development_dates = selected_dates(dataset.dates, development_mask)
    development_targets = dataset.targets[development_mask]
    evaluation_targets = dataset.targets[evaluation_mask]
    quantile_levels = tuple(config.models.quantiles)

    forecasts = list(
        build_naive_forecasts(
            evaluation_dates,
            dataset.base_features[evaluation_mask],
            dataset.base_feature_names,
            development_dates,
            development_targets,
        )
    )
    forecasts.extend(
        fit_model_comparison(
            dataset,
            training_mask,
            validation_mask,
            evaluation_mask,
            config.models,
        )
    )

    # Fix the spike threshold at the training 99th percentile without using evaluation data.
    spike_threshold = float(np.quantile(training_targets, 0.99))
    metrics: list[ForecastMetrics] = [
        evaluate_forecast(forecast, evaluation_targets, quantile_levels, spike_threshold)
        for forecast in forecasts
    ]
    metrics.sort(key=lambda value: value.mae_yen_per_kwh)

    run = begin_artifact_run(
        config.output.run_dir,
        config.analysis_id,
        started_at=started_at,
    )
    run_id = run.run_id
    output = run.output
    provenance = run.capture_provenance(config_path)
    write_rows(output / "forecast_metrics.csv", metrics)
    write_rows(
        output / "forecast_predictions.csv",
        _prediction_rows(forecasts, evaluation_dates, evaluation_targets),
    )
    write_json(
        output / "forecast_summary.json",
        {
            "analysis_id": config.analysis_id,
            "database_fingerprint": input_fingerprint,
            "target_area": config.features.target_area,
            "calendar": calendar_provenance(),
            "training_period": [training_dates[0], training_dates[-1]],
            "validation_period": [validation_dates[0], validation_dates[-1]],
            "evaluation_period": [evaluation_dates[0], evaluation_dates[-1]],
            "training_days": len(training_dates),
            "validation_days": len(validation_dates),
            "evaluation_days": len(evaluation_dates),
            "base_feature_names": dataset.base_feature_names,
            "topology_feature_names": dataset.topology_feature_names,
            "fundamental_feature_names": dataset.fundamental_feature_names,
            "fundamental_availability": asdict(fundamental_availability),
            "model_feature_diagnostics": [
                {
                    "model_name": forecast.model_name,
                    "input_feature_names": forecast.input_feature_names,
                    "dropped_nonfinite_feature_names": (forecast.dropped_nonfinite_feature_names),
                    "dropped_constant_feature_names": forecast.dropped_constant_feature_names,
                    "out_of_training_range_feature_names": (
                        forecast.out_of_training_range_feature_names
                    ),
                }
                for forecast in forecasts
                if forecast.input_feature_names
            ],
            "quantile_levels": quantile_levels,
            "spike_threshold_yen_per_kwh": spike_threshold,
            "metrics": [asdict(metric) for metric in metrics],
        },
    )
    run.complete(
        {
            "analysis_id": config.analysis_id,
            **calendar_provenance(),
            **provenance,
            **dict(completion_metadata or {}),
        }
    )
    logger.info("Saved day-ahead forecast comparison: run_id=%s", run_id)
    return output
