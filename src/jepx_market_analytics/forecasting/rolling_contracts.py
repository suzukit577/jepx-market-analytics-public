"""複数ローリング起点の分割、評価、損失比較に共通する型付き契約を定義する"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal

import numpy as np
from numpy.typing import NDArray

from jepx_market_analytics.forecasting.contracts import ModelForecast

TrainingWindowMode = Literal["expanding", "sliding"]
DailyLoss = Literal["absolute_error", "squared_error"]


@dataclass(frozen=True)
class RollingOriginPlan:
    """複数起点で共有する日数、学習窓方式、評価期間の重複方針を定義する"""

    initial_training_days: int
    validation_days: int
    evaluation_days: int
    step_days: int
    origin_count: int
    training_window: TrainingWindowMode = "expanding"
    allow_overlapping_evaluation: bool = False

    def __post_init__(self) -> None:
        """曖昧な窓指定を実行前に拒否し、各日数の意味を固定する"""
        sizes = (
            self.initial_training_days,
            self.validation_days,
            self.evaluation_days,
            self.step_days,
            self.origin_count,
        )
        if any(value <= 0 for value in sizes):
            raise ValueError("Rolling-origin window sizes and origin count must be positive.")
        if self.training_window not in ("expanding", "sliding"):
            raise ValueError("Training window must be either expanding or sliding.")
        if self.step_days < self.evaluation_days and not self.allow_overlapping_evaluation:
            raise ValueError(
                "Rolling-origin evaluation periods overlap; enable overlap explicitly or increase "
                "step_days."
            )


@dataclass(frozen=True)
class RollingOriginSplit:
    """1つの起点に属する学習・検証・評価maskと日付境界を保持する"""

    origin_index: int
    training_window: TrainingWindowMode
    training_start: date
    training_end: date
    validation_start: date
    validation_end: date
    evaluation_start: date
    evaluation_end: date
    training_mask: NDArray[np.bool_]
    validation_mask: NDArray[np.bool_]
    evaluation_mask: NDArray[np.bool_]


@dataclass(frozen=True)
class RollingOriginMetrics:
    """起点番号と時間境界に対応する1モデルの評価指標を保持する"""

    origin_index: int
    training_start: date
    training_end: date
    validation_start: date
    validation_end: date
    evaluation_start: date
    evaluation_end: date
    model_name: str
    uses_topology: bool
    mae_yen_per_kwh: float
    rmse_yen_per_kwh: float
    spike_mae_yen_per_kwh: float | None
    mean_pinball_loss: float | None
    central_interval_coverage: float | None
    central_interval_mean_width_yen_per_kwh: float | None
    quantile_crossing_rate: float | None
    fit_seconds: float


@dataclass(frozen=True)
class RollingOriginEvaluation:
    """1つの起点で得た評価実績、全モデル予測、モデル別指標を保持する"""

    split: RollingOriginSplit
    evaluation_dates: tuple[date, ...]
    actual: NDArray[np.float64]
    forecasts: tuple[ModelForecast, ...]
    metrics: tuple[RollingOriginMetrics, ...]
    spike_threshold_yen_per_kwh: float


@dataclass(frozen=True)
class RollingForecastComparison:
    """同じ分割計画とモデル集合による全起点の予測評価を保持する"""

    plan: RollingOriginPlan
    model_names: tuple[str, ...]
    origins: tuple[RollingOriginEvaluation, ...]


@dataclass(frozen=True)
class PairedLossComparison:
    """候補モデルと基準モデルの日次損失差および信頼区間を保持する"""

    reference_model: str
    candidate_model: str
    loss_name: DailyLoss
    evaluation_days: int
    reference_mean_loss: float
    candidate_mean_loss: float
    mean_candidate_minus_reference: float
    confidence_lower: float
    confidence_upper: float
    confidence_level: float
    block_length_days: int
    bootstrap_resamples: int
    random_seed: int
