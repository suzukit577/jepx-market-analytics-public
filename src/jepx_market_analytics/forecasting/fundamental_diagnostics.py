"""Compute loss differences, regime errors and distribution shifts for fundamentals forecasts."""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import date

import numpy as np
from numpy.typing import NDArray

from jepx_market_analytics.core.statistics import paired_moving_block_bootstrap
from jepx_market_analytics.forecasting.fundamental_contracts import (
    FeatureDistributionShift,
    FeatureLossComparison,
    ForecastSliceMetric,
    FundamentalDailyLoss,
    FundamentalOriginEvaluation,
    FundamentalOriginMetric,
    ModelFeatureDiagnostic,
)
from jepx_market_analytics.forecasting.fundamental_recipes import FundamentalFeatureRecipe
from jepx_market_analytics.forecasting.fundamental_study_config import (
    FundamentalStudyInference,
)


def _model_and_recipe(model_name: str) -> tuple[str, str]:
    """Split the forecast name into model method and feature recipe."""
    model, separator, recipe = model_name.partition("__")
    if not separator:
        raise ValueError(f"Fundamental forecast name has no recipe: {model_name}")
    return model, recipe


def summarize_origin_metrics(
    origins: tuple[FundamentalOriginEvaluation, ...],
) -> tuple[FundamentalOriginMetric, ...]:
    """
    Aggregate errors over all slots and above the training spike threshold at each outer origin.
    """
    rows: list[FundamentalOriginMetric] = []
    for origin in origins:
        spike_threshold = float(np.quantile(origin.training_actual, 0.99))
        for tuned in origin.forecasts:
            error = tuned.forecast.point - origin.actual
            spike = origin.actual >= spike_threshold
            model_name, recipe_name = _model_and_recipe(tuned.forecast.model_name)
            rows.append(
                FundamentalOriginMetric(
                    origin_index=origin.split.origin_index,
                    evaluation_start=origin.split.evaluation_start,
                    evaluation_end=origin.split.evaluation_end,
                    model_name=model_name,
                    recipe_name=recipe_name,
                    deployable=tuned.deployable,
                    selected_candidate=tuned.selected_candidate,
                    inner_mae_yen_per_kwh=tuned.inner_mae_yen_per_kwh,
                    mae_yen_per_kwh=float(np.mean(np.abs(error))),
                    rmse_yen_per_kwh=float(np.sqrt(np.mean(np.square(error)))),
                    spike_mae_yen_per_kwh=(
                        float(np.mean(np.abs(error[spike]))) if np.any(spike) else None
                    ),
                )
            )
    return tuple(rows)


def daily_loss_rows(
    origins: tuple[FundamentalOriginEvaluation, ...],
) -> tuple[FundamentalDailyLoss, ...]:
    """Reshape daily MAE and RMSE to long format preserving same-day comparisons."""
    rows: list[FundamentalDailyLoss] = []
    for origin in origins:
        for tuned in origin.forecasts:
            error = tuned.forecast.point - origin.actual
            model_name, recipe_name = _model_and_recipe(tuned.forecast.model_name)
            daily_mae = np.mean(np.abs(error), axis=1)
            daily_rmse = np.sqrt(np.mean(np.square(error), axis=1))
            rows.extend(
                FundamentalDailyLoss(
                    origin_index=origin.split.origin_index,
                    delivery_date=delivery_date,
                    model_name=model_name,
                    recipe_name=recipe_name,
                    deployable=tuned.deployable,
                    daily_mae_yen_per_kwh=float(daily_mae[index]),
                    daily_rmse_yen_per_kwh=float(daily_rmse[index]),
                )
                for index, delivery_date in enumerate(origin.evaluation_dates)
            )
    return tuple(rows)


def compare_feature_losses(
    daily_losses: tuple[FundamentalDailyLoss, ...],
    inference: FundamentalStudyInference,
) -> tuple[FeatureLossComparison, ...]:
    """
    Compare each feature set with the market baseline per model using paired bootstrap samples.
    """
    grouped: dict[tuple[str, str], list[FundamentalDailyLoss]] = defaultdict(list)
    for row in daily_losses:
        grouped[(row.model_name, row.recipe_name)].append(row)
    models = sorted({row.model_name for row in daily_losses})
    results: list[FeatureLossComparison] = []
    for model_name in models:
        recipes = sorted({row.recipe_name for row in daily_losses if row.model_name == model_name})
        reference = grouped[(model_name, "market")]
        reference_keys = [(row.origin_index, row.delivery_date) for row in reference]
        segment_lengths = tuple(
            sum(row.origin_index == origin for row in reference)
            for origin in sorted({row.origin_index for row in reference})
        )
        reference_values = np.asarray(
            [row.daily_mae_yen_per_kwh for row in reference],
            dtype=np.float64,
        )
        for recipe_name in recipes:
            if recipe_name == "market":
                continue
            candidate = grouped[(model_name, recipe_name)]
            if [(row.origin_index, row.delivery_date) for row in candidate] != reference_keys:
                raise ValueError("Fundamental feature comparison has unaligned evaluation dates.")
            candidate_values = np.asarray(
                [row.daily_mae_yen_per_kwh for row in candidate],
                dtype=np.float64,
            )
            interval = paired_moving_block_bootstrap(
                reference_values,
                candidate_values,
                confidence_level=inference.confidence_level,
                block_length=inference.block_length_days,
                resamples=inference.bootstrap_resamples,
                random_seed=inference.random_seed,
                segment_lengths=segment_lengths,
            )
            if interval.upper_bound < 0.0:
                inference_result = "improvement_supported"
            elif interval.lower_bound > 0.0:
                inference_result = "degradation_supported"
            else:
                inference_result = "inconclusive"
            results.append(
                FeatureLossComparison(
                    model_name=model_name,
                    reference_recipe="market",
                    candidate_recipe=recipe_name,
                    candidate_deployable=candidate[0].deployable,
                    evaluation_days=len(candidate),
                    reference_mean_mae_yen_per_kwh=float(np.mean(reference_values)),
                    candidate_mean_mae_yen_per_kwh=float(np.mean(candidate_values)),
                    mean_candidate_minus_reference=interval.mean_difference,
                    relative_mae_change_percent=(
                        100.0 * interval.mean_difference / float(np.mean(reference_values))
                    ),
                    confidence_lower=interval.lower_bound,
                    confidence_upper=interval.upper_bound,
                    inference_result=inference_result,
                    confidence_level=interval.confidence_level,
                    block_length_days=interval.block_length,
                    bootstrap_resamples=interval.resamples,
                    random_seed=interval.random_seed,
                )
            )
    return tuple(results)


def _season(current: date) -> str:
    """Group months into four seasons for interpreting electricity demand."""
    if current.month in (12, 1, 2):
        return "winter"
    if current.month in (3, 4, 5):
        return "spring"
    if current.month in (6, 7, 8):
        return "summer"
    return "autumn"


def _slice_row(
    origin_index: int,
    model_name: str,
    recipe_name: str,
    dimension: str,
    value: str,
    error: NDArray[np.float64],
) -> ForecastSliceMetric:
    """Compute finite error metrics for one regime mask."""
    return ForecastSliceMetric(
        origin_index=origin_index,
        model_name=model_name,
        recipe_name=recipe_name,
        slice_dimension=dimension,
        slice_value=value,
        observation_count=int(error.size),
        mae_yen_per_kwh=float(np.mean(np.abs(error))),
        rmse_yen_per_kwh=float(np.sqrt(np.mean(np.square(error)))),
    )


def slice_metric_rows(
    origins: tuple[FundamentalOriginEvaluation, ...],
) -> tuple[ForecastSliceMetric, ...]:
    """Break down outer errors by time band, season, day type and price regime."""
    rows: list[ForecastSliceMetric] = []
    slot_groups = {
        "overnight": slice(0, 12),
        "morning": slice(12, 24),
        "daytime": slice(24, 36),
        "evening": slice(36, 48),
    }
    for origin in origins:
        training_daily_max = np.max(origin.training_actual, axis=1)
        price_thresholds = np.quantile(training_daily_max, (0.5, 0.9, 0.99))
        evaluation_daily_max = np.max(origin.actual, axis=1)
        regimes = np.select(
            (
                evaluation_daily_max <= price_thresholds[0],
                evaluation_daily_max <= price_thresholds[1],
                evaluation_daily_max <= price_thresholds[2],
            ),
            ("low", "normal", "high"),
            default="spike",
        )
        seasons = np.asarray([_season(day) for day in origin.evaluation_dates])
        day_types = np.asarray(
            ["weekend" if day.weekday() >= 5 else "weekday" for day in origin.evaluation_dates]
        )
        for tuned in origin.forecasts:
            model_name, recipe_name = _model_and_recipe(tuned.forecast.model_name)
            error = tuned.forecast.point - origin.actual
            for value, slot_slice in slot_groups.items():
                rows.append(
                    _slice_row(
                        origin.split.origin_index,
                        model_name,
                        recipe_name,
                        "slot_group",
                        value,
                        error[:, slot_slice],
                    )
                )
            for dimension, labels in (
                ("season", seasons),
                ("day_type", day_types),
                ("price_regime", regimes),
            ):
                for value in sorted(set(labels)):
                    selected = labels == value
                    rows.append(
                        _slice_row(
                            origin.split.origin_index,
                            model_name,
                            recipe_name,
                            dimension,
                            str(value),
                            error[selected],
                        )
                    )
    return tuple(rows)


def distribution_shift_rows(
    recipe: FundamentalFeatureRecipe,
    origin_index: int,
    training_mask: NDArray[np.bool_],
    evaluation_mask: NDArray[np.bool_],
) -> tuple[FeatureDistributionShift, ...]:
    """Describe feature availability and training-to-evaluation shifts among finite observations."""
    training = recipe.features[training_mask].reshape(-1, recipe.features.shape[2])
    evaluation = recipe.features[evaluation_mask].reshape(-1, recipe.features.shape[2])
    rows: list[FeatureDistributionShift] = []
    for index, feature_name in enumerate(recipe.feature_names):
        training_values = training[:, index]
        evaluation_values = evaluation[:, index]
        training_finite = np.isfinite(training_values)
        evaluation_finite = np.isfinite(evaluation_values)
        finite_training = training_values[training_finite]
        finite_evaluation = evaluation_values[evaluation_finite]
        usable = bool(
            training_finite.all()
            and evaluation_finite.all()
            and finite_training.size
            and np.std(finite_training) > 1e-8
        )
        if finite_training.size and finite_evaluation.size:
            training_quantiles = np.quantile(finite_training, (0.05, 0.5, 0.95))
            evaluation_quantiles = np.quantile(finite_evaluation, (0.05, 0.5, 0.95))
            scale = float(np.std(finite_training))
            standardized_difference = (
                float(np.mean(finite_evaluation) - np.mean(finite_training)) / scale
                if scale > 1e-8
                else None
            )
            outside_rate = float(
                np.mean(
                    (finite_evaluation < np.min(finite_training))
                    | (finite_evaluation > np.max(finite_training))
                )
            )
        else:
            training_quantiles = np.full(3, np.nan)
            evaluation_quantiles = np.full(3, np.nan)
            standardized_difference = None
            outside_rate = None
        rows.append(
            FeatureDistributionShift(
                origin_index=origin_index,
                recipe_name=recipe.name,
                feature_name=feature_name,
                training_observation_count=int(finite_training.size),
                evaluation_observation_count=int(finite_evaluation.size),
                training_missing_rate=float(1.0 - np.mean(training_finite)),
                evaluation_missing_rate=float(1.0 - np.mean(evaluation_finite)),
                usable_for_model=usable,
                training_mean=(float(np.mean(finite_training)) if finite_training.size else None),
                evaluation_mean=(
                    float(np.mean(finite_evaluation)) if finite_evaluation.size else None
                ),
                standardized_mean_difference=standardized_difference,
                training_p05=(float(training_quantiles[0]) if finite_training.size else None),
                training_p50=(float(training_quantiles[1]) if finite_training.size else None),
                training_p95=(float(training_quantiles[2]) if finite_training.size else None),
                evaluation_p05=(float(evaluation_quantiles[0]) if finite_evaluation.size else None),
                evaluation_p50=(float(evaluation_quantiles[1]) if finite_evaluation.size else None),
                evaluation_p95=(float(evaluation_quantiles[2]) if finite_evaluation.size else None),
                evaluation_outside_training_range_rate=outside_rate,
            )
        )
    return tuple(rows)


def model_feature_diagnostic_rows(
    origins: tuple[FundamentalOriginEvaluation, ...],
) -> tuple[ModelFeatureDiagnostic, ...]:
    """
    Prepare selected, excluded and extrapolated feature names for storage by model and outer origin.
    """
    rows: list[ModelFeatureDiagnostic] = []
    for origin in origins:
        for tuned in origin.forecasts:
            forecast = tuned.forecast
            model_name, recipe_name = _model_and_recipe(forecast.model_name)
            rows.append(
                ModelFeatureDiagnostic(
                    origin_index=origin.split.origin_index,
                    model_name=model_name,
                    recipe_name=recipe_name,
                    input_feature_count=len(forecast.input_feature_names),
                    input_feature_names_json=json.dumps(forecast.input_feature_names),
                    dropped_nonfinite_feature_names_json=json.dumps(
                        forecast.dropped_nonfinite_feature_names
                    ),
                    dropped_constant_feature_names_json=json.dumps(
                        forecast.dropped_constant_feature_names
                    ),
                    out_of_training_range_feature_names_json=json.dumps(
                        forecast.out_of_training_range_feature_names
                    ),
                )
            )
    return tuple(rows)
