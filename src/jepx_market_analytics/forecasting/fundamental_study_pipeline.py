"""Generate incremental value artifacts from the pinned DuckDB."""

from __future__ import annotations

import logging
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import numpy as np

from jepx_market_analytics.analytics.market_frame import load_daily_market_data
from jepx_market_analytics.core.artifacts import begin_artifact_run, write_json, write_rows
from jepx_market_analytics.core.calendar import calendar_provenance
from jepx_market_analytics.forecasting.features import build_forecast_dataset
from jepx_market_analytics.forecasting.fundamental_contracts import (
    FundamentalOriginMetric,
)
from jepx_market_analytics.forecasting.fundamental_diagnostics import (
    compare_feature_losses,
    daily_loss_rows,
    distribution_shift_rows,
    model_feature_diagnostic_rows,
    slice_metric_rows,
    summarize_origin_metrics,
)
from jepx_market_analytics.forecasting.fundamental_recipes import build_fundamental_recipes
from jepx_market_analytics.forecasting.fundamental_study import (
    FundamentalStudyResult,
    fit_fundamental_study,
)
from jepx_market_analytics.forecasting.fundamental_study_config import (
    load_fundamental_study_config,
)
from jepx_market_analytics.forecasting.fundamentals import load_daily_fundamentals

logger = logging.getLogger(__name__)


def _write_prediction_arrays(output: Path, result: FundamentalStudyResult) -> None:
    """Save outer observations and all point forecasts as compressed arrays for reaggregation."""
    arrays: dict[str, np.ndarray] = {}
    for origin in result.origins:
        prefix = f"origin_{origin.split.origin_index}"
        arrays[f"{prefix}__actual"] = origin.actual
        for tuned in origin.forecasts:
            forecast = tuned.forecast
            arrays[f"{prefix}__{forecast.model_name}__point"] = forecast.point
            if forecast.seed_standard_deviation is not None:
                arrays[f"{prefix}__{forecast.model_name}__seed_std"] = (
                    forecast.seed_standard_deviation
                )
    # Publish aggregate tables only. Keep detailed half-hourly forecasts in untracked runs for
    # diagnosis.
    cast(Any, np.savez_compressed)(output / "prediction_arrays.npz", **arrays)


def _aggregate_metrics(
    origin_metrics: tuple[FundamentalOriginMetric, ...],
) -> list[dict[str, object]]:
    """Average equal-length outer windows by model and feature set."""
    grouped: dict[tuple[str, str], list[FundamentalOriginMetric]] = {}
    for metric in origin_metrics:
        model_name = metric.model_name
        recipe_name = metric.recipe_name
        grouped.setdefault((model_name, recipe_name), []).append(metric)
    rows: list[dict[str, object]] = []
    for (model_name, recipe_name), metrics in sorted(grouped.items()):
        rows.append(
            {
                "model_name": model_name,
                "recipe_name": recipe_name,
                "deployable": metrics[0].deployable,
                "origin_count": len(metrics),
                "mean_mae_yen_per_kwh": float(
                    np.mean([metric.mae_yen_per_kwh for metric in metrics])
                ),
                "mean_rmse_yen_per_kwh": float(
                    np.mean([metric.rmse_yen_per_kwh for metric in metrics])
                ),
                "selected_candidates": [metric.selected_candidate for metric in metrics],
            }
        )
    return rows


def run_fundamental_predictive_value_study(config_path: Path) -> Path:
    """Save exogenous comparisons by feature group, representation, model settings and period."""
    started_at = datetime.now(UTC)
    config = load_fundamental_study_config(config_path)
    market = load_daily_market_data(
        config.database,
        config.features.target_area,
        config.window.delivery_start,
        config.window.delivery_end,
    )
    fundamentals = load_daily_fundamentals(
        config.database,
        config.features.target_area,
        config.window.delivery_start,
        config.window.delivery_end,
    )
    dataset = build_forecast_dataset(market, config.features, fundamentals, include_topology=False)
    recipes = build_fundamental_recipes(dataset, fundamentals, config.study.recipes)
    result = fit_fundamental_study(dataset, recipes, config)
    origin_metrics = summarize_origin_metrics(result.origins)
    daily_losses = daily_loss_rows(result.origins)
    comparisons = compare_feature_losses(daily_losses, config.inference)
    slice_metrics = slice_metric_rows(result.origins)
    distribution_shifts = tuple(
        row
        for origin in result.origins
        for recipe in result.recipes
        for row in distribution_shift_rows(
            recipe,
            origin.split.origin_index,
            origin.split.training_mask,
            origin.split.evaluation_mask,
        )
    )
    feature_diagnostics = model_feature_diagnostic_rows(result.origins)
    trials = tuple(
        trial for origin in result.origins for tuned in origin.forecasts for trial in tuned.trials
    )

    run = begin_artifact_run(config.output.run_dir, config.analysis_id, started_at=started_at)
    output = run.output
    provenance = run.capture_provenance(config_path)
    write_rows(output / "selection_trials.csv", trials)
    write_rows(output / "origin_metrics.csv", origin_metrics)
    write_rows(output / "daily_losses.csv", daily_losses)
    write_rows(output / "paired_feature_comparisons.csv", comparisons)
    write_rows(output / "slice_metrics.csv", slice_metrics)
    write_rows(output / "distribution_shift.csv", distribution_shifts)
    write_rows(output / "model_feature_diagnostics.csv", feature_diagnostics)
    _write_prediction_arrays(output, result)
    write_json(
        output / "fundamental_study_summary.json",
        {
            "analysis_id": config.analysis_id,
            "database_fingerprint": config.database_fingerprint,
            "target_area": config.features.target_area,
            "calendar": calendar_provenance(),
            "exploratory_reanalysis": True,
            "selection": {
                "method": config.selection.method,
                "ridge_candidate_count": len(config.selection.ridge_alphas),
                "lightgbm_trial_count": (
                    config.selection.optuna.lightgbm_trials
                    if config.selection.optuna is not None
                    else len(config.selection.lightgbm_candidates)
                ),
                "mlp_trial_count": (
                    config.selection.optuna.mlp_trials
                    if config.selection.optuna is not None
                    else len(config.selection.mlp_candidates)
                ),
            },
            "recipes": [
                {
                    "name": recipe.name,
                    "deployable": recipe.deployable,
                    "groups": recipe.groups,
                    "feature_count": len(recipe.feature_names),
                }
                for recipe in result.recipes
            ],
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
                    "evaluation_dates": list(origin.evaluation_dates),
                }
                for origin in result.origins
            ],
            "aggregate_metrics": _aggregate_metrics(origin_metrics),
            "paired_feature_comparisons": [asdict(row) for row in comparisons],
        },
    )
    run.complete({"analysis_id": config.analysis_id, **calendar_provenance(), **provenance})
    logger.info("Saved incremental value analysis: run_id=%s", run.run_id)
    return output
