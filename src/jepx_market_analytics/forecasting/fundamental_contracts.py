"""ファンダメンタルズ増分価値分析の予測と出力行を定義する"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import numpy as np
from numpy.typing import NDArray

from jepx_market_analytics.forecasting.contracts import ModelForecast
from jepx_market_analytics.forecasting.rolling_contracts import RollingOriginSplit


@dataclass(frozen=True)
class SelectionTrial:
    """1つの外側起点、特徴条件、モデル候補の内側評価を保持する"""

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
    """選択条件と最終予測を1つの外側評価結果として保持する"""

    forecast: ModelForecast
    recipe_name: str
    deployable: bool
    selected_candidate: str
    selected_parameters_json: str
    inner_mae_yen_per_kwh: float
    trials: tuple[SelectionTrial, ...]


@dataclass(frozen=True)
class FundamentalOriginEvaluation:
    """1つの外側起点に属する実績と全特徴・モデル条件の予測を保持する"""

    split: RollingOriginSplit
    evaluation_dates: tuple[date, ...]
    actual: NDArray[np.float64]
    training_actual: NDArray[np.float64]
    forecasts: tuple[TunedForecast, ...]


@dataclass(frozen=True)
class FundamentalOriginMetric:
    """外側起点、特徴条件、モデルに対応する集計誤差を保持する"""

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
    """同じ受渡日の対標本比較に使う日次予測損失を保持する"""

    origin_index: int
    delivery_date: date
    model_name: str
    recipe_name: str
    deployable: bool
    daily_mae_yen_per_kwh: float
    daily_rmse_yen_per_kwh: float


@dataclass(frozen=True)
class FeatureLossComparison:
    """市場基準に対する特徴条件の日次MAE差と信頼区間を保持する"""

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
    """時間帯、季節、曜日区分、価格局面別の誤差を保持する"""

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
    """学習から評価への特徴分布移動を列単位で保持する"""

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
    """外側起点でモデルへ入った列と除外・外挿診断を保持する"""

    origin_index: int
    model_name: str
    recipe_name: str
    input_feature_count: int
    input_feature_names_json: str
    dropped_nonfinite_feature_names_json: str
    dropped_constant_feature_names_json: str
    out_of_training_range_feature_names_json: str
