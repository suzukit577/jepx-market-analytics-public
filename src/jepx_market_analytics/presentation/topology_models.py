"""Define the pinned inputs for published TDA figures."""

from __future__ import annotations

from datetime import date
from typing import Literal, Self

from pydantic import Field, model_validator

from jepx_market_analytics.presentation.models import StrictModel


class RegressionMetrics(StrictModel):
    """Represent regression errors for daily maximum prices."""

    mae_yen_per_kwh: float = Field(ge=0)
    rmse_yen_per_kwh: float = Field(ge=0)


class ClassificationMetrics(StrictModel):
    """Store discrimination and probability errors for spike classification."""

    roc_auc: float = Field(ge=0, le=1)
    average_precision: float = Field(ge=0, le=1)
    brier_score: float = Field(ge=0, le=1)


class RegressionAblation(StrictModel):
    """Map regression results to base, conventional, PH and combined feature sets."""

    base: RegressionMetrics
    base_plus_curve_statistics: RegressionMetrics
    base_plus_daily_curve_ph: RegressionMetrics
    base_plus_curve_statistics_and_ph: RegressionMetrics


class ClassificationAblation(StrictModel):
    """Map classification results to base, conventional, PH and combined feature sets."""

    base: ClassificationMetrics
    base_plus_curve_statistics: ClassificationMetrics
    base_plus_daily_curve_ph: ClassificationMetrics
    base_plus_curve_statistics_and_ph: ClassificationMetrics


class ForecastAblation(StrictModel):
    """Compare the effect of TDA features on regression and classification."""

    daily_max_regression: RegressionAblation
    spike_classification: ClassificationAblation


class ForecastLossComparison(StrictModel):
    """
    Store block bootstrap results for daily loss differences from adding PH to conventional
    statistics.
    """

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
    """Describe daily curve PH preprocessing and feature construction."""

    normalization: str
    distance: str
    feature_names: tuple[str, ...]
    query_count: int = Field(gt=0)


class RegimeEventDiagnostic(StrictModel):
    """Store a fixed event day's H1 statistic and preceding mean."""

    event_date: date
    h1_max_persistence: float = Field(ge=0)
    previous_7d_mean_h1_max_persistence: float | None = Field(default=None, ge=0)


class RegimePoint(StrictModel):
    """Represent a delay embedding window with a high H1 statistic."""

    window_end: date
    point_count: int = Field(gt=0)
    h1_component_count: int = Field(ge=0)
    h1_total_persistence: float = Field(ge=0)
    h1_max_persistence: float = Field(ge=0)
    h1_persistence_entropy: float = Field(ge=0)


class RegimeSummary(StrictModel):
    """Summarize regime indicators from delay embeddings."""

    normalization: str
    indicator_days: int = Field(gt=0)
    event_diagnostics: tuple[RegimeEventDiagnostic, ...]
    largest_h1_dates: tuple[RegimePoint, ...]


class MarketStructurePoint(StrictModel):
    """Identify the month with the largest final merge distance in area correlation PH."""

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
    """Store the period and representative month for area correlation PH."""

    preprocessing: str
    month_count: int = Field(gt=0)
    complete_valid_month_count: int = Field(ge=0)
    maximum_last_merge: MarketStructurePoint | None


class TopologyFigureResult(StrictModel):
    """Validate published TDA snapshots for documentation figures."""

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
        """Check delivery date order and the number of complete days."""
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
