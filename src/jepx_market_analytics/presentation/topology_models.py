"""公開文書用TDA図が受け入れる固定結果の契約を定義する"""

from __future__ import annotations

from datetime import date
from typing import Literal, Self

from pydantic import Field, model_validator

from jepx_market_analytics.presentation.models import StrictModel


class RegressionMetrics(StrictModel):
    """日次最大価格回帰の誤差指標を表す"""

    mae_yen_per_kwh: float = Field(ge=0)
    rmse_yen_per_kwh: float = Field(ge=0)


class ClassificationMetrics(StrictModel):
    """スパイク分類の識別指標と確率誤差を表す"""

    roc_auc: float = Field(ge=0, le=1)
    average_precision: float = Field(ge=0, le=1)
    brier_score: float = Field(ge=0, le=1)


class RegressionAblation(StrictModel):
    """基本、通常統計、PH、および両特徴追加時の回帰結果を対応付ける"""

    base: RegressionMetrics
    base_plus_curve_statistics: RegressionMetrics
    base_plus_daily_curve_ph: RegressionMetrics
    base_plus_curve_statistics_and_ph: RegressionMetrics


class ClassificationAblation(StrictModel):
    """基本、通常統計、PH、および両特徴追加時の分類結果を対応付ける"""

    base: ClassificationMetrics
    base_plus_curve_statistics: ClassificationMetrics
    base_plus_daily_curve_ph: ClassificationMetrics
    base_plus_curve_statistics_and_ph: ClassificationMetrics


class ForecastAblation(StrictModel):
    """回帰と分類のTDA特徴量の追加効果比較を保持する"""

    daily_max_regression: RegressionAblation
    spike_classification: ClassificationAblation


class ForecastLossComparison(StrictModel):
    """通常統計へPHを加えた日次損失差のblock bootstrap結果を表す"""

    task: Literal["daily_max_regression", "spike_classification"]
    loss_name: Literal["absolute_error", "brier_score"]
    reference_feature_set: Literal["base_plus_curve_statistics"]
    candidate_feature_set: Literal["base_plus_curve_statistics_and_ph"]
    evaluation_days: int = Field(gt=0)
    reference_mean_loss: float = Field(ge=0)
    candidate_mean_loss: float = Field(ge=0)
    mean_candidate_minus_reference: float
    confidence_lower: float
    confidence_upper: float
    confidence_level: float = Field(gt=0.5, lt=1)
    block_length_days: int = Field(gt=0)
    bootstrap_resamples: int = Field(gt=0)
    random_seed: int = Field(ge=0)


class DailyCurveSummary(StrictModel):
    """日次曲線PHの前処理と特徴量構成を表す"""

    normalization: str
    distance: str
    feature_names: tuple[str, ...]
    query_count: int = Field(gt=0)


class RegimeEventDiagnostic(StrictModel):
    """固定イベント日の1次PH指標と直前平均を表す"""

    event_date: date
    h1_max_persistence: float = Field(ge=0)
    previous_7d_mean_h1_max_persistence: float | None = Field(default=None, ge=0)


class RegimePoint(StrictModel):
    """1次PH指標が大きい遅延埋め込み窓を表す"""

    window_end: date
    point_count: int = Field(gt=0)
    h1_component_count: int = Field(ge=0)
    h1_total_persistence: float = Field(ge=0)
    h1_max_persistence: float = Field(ge=0)
    h1_persistence_entropy: float = Field(ge=0)


class RegimeSummary(StrictModel):
    """遅延埋め込みによるレジーム指標の要約を表す"""

    normalization: str
    indicator_days: int = Field(gt=0)
    event_diagnostics: tuple[RegimeEventDiagnostic, ...]
    largest_h1_dates: tuple[RegimePoint, ...]


class MarketStructurePoint(StrictModel):
    """月次エリア相関PHで最終結合距離が最大の月を表す"""

    period_start: date
    observation_count: int = Field(gt=0)
    complete_period: bool
    valid: bool
    constant_areas: str
    mean_pairwise_correlation: float = Field(ge=-1, le=1)
    last_merge_distance: float = Field(ge=0)
    most_isolated_area: str
    most_isolated_nearest_distance: float = Field(ge=0)


class MarketStructureSummary(StrictModel):
    """月次エリア相関PHの対象期間と代表月を表す"""

    preprocessing: str
    month_count: int = Field(gt=0)
    complete_valid_month_count: int = Field(ge=0)
    maximum_last_merge: MarketStructurePoint | None


class TopologyFigureResult(StrictModel):
    """公開したTDA固定結果を公開文書用図の入力として検査する"""

    analysis_id: Literal["market-topology-v1"]
    database_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    target_area: str
    delivery_period: tuple[date, date]
    complete_day_count: int = Field(gt=0)
    skipped_dates: tuple[date, ...]
    daily_curve: DailyCurveSummary
    forecast_ablation: ForecastAblation
    forecast_incremental_ph_test: tuple[ForecastLossComparison, ...]
    regime: RegimeSummary
    market_structure: MarketStructureSummary

    @model_validator(mode="after")
    def validate_delivery_period(self) -> Self:
        """受渡期間の順序と完全日数の整合を確認する"""
        if self.delivery_period[0] > self.delivery_period[1]:
            raise ValueError("Topology delivery period is reversed.")
        if self.complete_day_count + len(self.skipped_dates) <= 0:
            raise ValueError("Topology result must cover at least one day.")
        if {row.task for row in self.forecast_incremental_ph_test} != {
            "daily_max_regression",
            "spike_classification",
        }:
            raise ValueError("Topology inference must cover regression and classification.")
        return self
