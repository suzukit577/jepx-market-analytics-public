"""Define forecasts and output records for incremental value analysis."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import numpy as np
from numpy.typing import NDArray

from jepx_market_analytics.forecasting.contracts import ModelForecast
from jepx_market_analytics.forecasting.rolling_contracts import RollingOriginSplit


@dataclass(frozen=True)
class SelectionTrial:
    """Store inner scores for one outer origin, feature set and model candidate."""

    origin_index: int
    recipe_name: str
    model_name: str
    candidate_name: str
    parameters_json: str
    mean_inner_mae_yen_per_kwh: float
    fold_mae_json: str
    selected: bool


@dataclass(frozen=True)
class TunedForecast:
    """Pair selected settings with final forecasts for one outer evaluation."""

    forecast: ModelForecast
    recipe_name: str
    deployable: bool
    selected_candidate: str
    selected_parameters_json: str
    inner_mae_yen_per_kwh: float
    trials: tuple[SelectionTrial, ...]


@dataclass(frozen=True)
class FundamentalOriginEvaluation:
    """
    Store observations and predictions for all model and feature combinations at one outer origin.
    """

    split: RollingOriginSplit
    evaluation_dates: tuple[date, ...]
    actual: NDArray[np.float64]
    training_actual: NDArray[np.float64]
    forecasts: tuple[TunedForecast, ...]


@dataclass(frozen=True)
class FundamentalOriginMetric:
    """Store aggregate errors by outer origin, feature set and model."""

    origin_index: int
    evaluation_start: date
    evaluation_end: date
    model_name: str
    recipe_name: str
    deployable: bool
    selected_candidate: str
    inner_mae_yen_per_kwh: float
    mae_yen_per_kwh: float
    rmse_yen_per_kwh: float
    spike_mae_yen_per_kwh: float | None


@dataclass(frozen=True)
class FundamentalDailyLoss:
    """Store daily forecast losses paired by delivery date."""

    origin_index: int
    delivery_date: date
    model_name: str
    recipe_name: str
    deployable: bool
    daily_mae_yen_per_kwh: float
    daily_rmse_yen_per_kwh: float


@dataclass(frozen=True)
class FeatureLossComparison:
    """Store daily MAE differences and confidence intervals against the market baseline."""

    model_name: str
    reference_recipe: str
    candidate_recipe: str
    candidate_deployable: bool
    evaluation_days: int
    reference_mean_mae_yen_per_kwh: float
    candidate_mean_mae_yen_per_kwh: float
    mean_candidate_minus_reference: float
    relative_mae_change_percent: float
    confidence_lower: float
    confidence_upper: float
    inference_result: str
    confidence_level: float
    block_length_days: int
    bootstrap_resamples: int
    random_seed: int


@dataclass(frozen=True)
class ForecastSliceMetric:
    """Store errors by time band, season, day type and price regime."""

    origin_index: int
    model_name: str
    recipe_name: str
    slice_dimension: str
    slice_value: str
    observation_count: int
    mae_yen_per_kwh: float
    rmse_yen_per_kwh: float


@dataclass(frozen=True)
class FeatureDistributionShift:
    """Measure training-to-evaluation distribution shifts by feature."""

    origin_index: int
    recipe_name: str
    feature_name: str
    training_observation_count: int
    evaluation_observation_count: int
    training_missing_rate: float
    evaluation_missing_rate: float
    usable_for_model: bool
    training_mean: float | None
    evaluation_mean: float | None
    standardized_mean_difference: float | None
    training_p05: float | None
    training_p50: float | None
    training_p95: float | None
    evaluation_p05: float | None
    evaluation_p50: float | None
    evaluation_p95: float | None
    evaluation_outside_training_range_rate: float | None


@dataclass(frozen=True)
class ModelFeatureDiagnostic:
    """Track selected columns, exclusions and extrapolation at an outer origin."""

    origin_index: int
    model_name: str
    recipe_name: str
    input_feature_count: int
    input_feature_names_json: str
    dropped_nonfinite_feature_names_json: str
    dropped_constant_feature_names_json: str
    out_of_training_range_feature_names_json: str
