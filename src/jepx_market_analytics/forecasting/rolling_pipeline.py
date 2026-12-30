"""Compare multi-origin day-ahead forecasts using the pinned public DuckDB."""

from __future__ import annotations

import logging
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from jepx_market_analytics.analytics.market_frame import load_daily_market_data
from jepx_market_analytics.core.artifacts import (
    begin_artifact_run,
    write_json,
    write_rows,
)
from jepx_market_analytics.core.calendar import calendar_provenance
from jepx_market_analytics.forecasting.features import build_forecast_dataset
from jepx_market_analytics.forecasting.rolling import fit_rolling_origin_comparison
from jepx_market_analytics.forecasting.rolling_artifacts import (
    rolling_prediction_rows,
    summarize_model_stability,
)
from jepx_market_analytics.forecasting.rolling_config import load_rolling_forecast_config
from jepx_market_analytics.forecasting.rolling_contracts import RollingOriginPlan
from jepx_market_analytics.forecasting.rolling_evaluation import (
    compare_rolling_forecast_losses,
)

logger = logging.getLogger(__name__)


def run_rolling_forecast_comparison(config_path: Path) -> Path:
    """Refit key models across disjoint evaluation periods and save daily loss differences."""
    started_at = datetime.now(UTC)
    config = load_rolling_forecast_config(config_path)
    market = load_daily_market_data(
        config.database,
        config.features.target_area,
        config.window.delivery_start,
        config.window.delivery_end,
    )
    dataset = build_forecast_dataset(
        market,
        config.features,
        include_topology=config.study.include_topology_variant,
    )
    plan = RollingOriginPlan(
        initial_training_days=config.window.initial_training_days,
        validation_days=config.window.validation_days,
        evaluation_days=config.window.evaluation_days,
        step_days=config.window.step_days,
        origin_count=config.window.origin_count,
        training_window=config.window.training_window,
    )
    comparison = fit_rolling_origin_comparison(
        dataset,
        plan,
        config.models,
        include_topology_variant=config.study.include_topology_variant,
        include_fundamental_variant=config.study.include_fundamental_variant,
    )
    loss_comparisons = compare_rolling_forecast_losses(
        comparison,
        config.inference.reference_model,
        loss_name=config.inference.loss_name,
        confidence_level=config.inference.confidence_level,
        block_length_days=config.inference.block_length_days,
        bootstrap_resamples=config.inference.bootstrap_resamples,
        random_seed=config.inference.random_seed,
    )
    metrics = tuple(metric for origin in comparison.origins for metric in origin.metrics)
    model_summaries = summarize_model_stability(comparison)

    run = begin_artifact_run(config.output.run_dir, config.analysis_id, started_at=started_at)
    output = run.output
    provenance = run.capture_provenance(config_path)
    write_rows(output / "rolling_origin_metrics.csv", metrics)
    write_rows(output / "rolling_predictions.csv", rolling_prediction_rows(comparison))
    write_rows(output / "paired_loss_comparisons.csv", loss_comparisons)
    write_json(
        output / "input_manifest.json",
        {
            "config_sha256": provenance["config_sha256"],
            "database_fingerprint": config.database_fingerprint,
            **calendar_provenance(),
        },
    )
    write_json(
        output / "rolling_forecast_summary.json",
        {
            "analysis_id": config.analysis_id,
            "database_fingerprint": config.database_fingerprint,
            "target_area": config.features.target_area,
            "calendar": calendar_provenance(),
            "plan": asdict(plan),
            "model_names": comparison.model_names,
            "origins": [
                {
                    "origin_index": origin.split.origin_index,
                    "training_period": [origin.split.training_start, origin.split.training_end],
                    "validation_period": [
                        origin.split.validation_start,
                        origin.split.validation_end,
                    ],
                    "evaluation_period": [
                        origin.split.evaluation_start,
                        origin.split.evaluation_end,
                    ],
                    "spike_threshold_yen_per_kwh": origin.spike_threshold_yen_per_kwh,
                    "model_feature_diagnostics": [
                        {
                            "model_name": forecast.model_name,
                            "input_feature_names": forecast.input_feature_names,
                            "dropped_nonfinite_feature_names": (
                                forecast.dropped_nonfinite_feature_names
                            ),
                            "dropped_constant_feature_names": (
                                forecast.dropped_constant_feature_names
                            ),
                            "out_of_training_range_feature_names": (
                                forecast.out_of_training_range_feature_names
                            ),
                        }
                        for forecast in origin.forecasts
                        if forecast.input_feature_names
                    ],
                }
                for origin in comparison.origins
            ],
            "model_stability": [asdict(row) for row in model_summaries],
            "paired_loss_comparisons": [asdict(row) for row in loss_comparisons],
        },
    )
    run.complete({"analysis_id": config.analysis_id, **calendar_provenance(), **provenance})
    logger.info("Saved multi-origin comparison: run_id=%s", run.run_id)
    return output
