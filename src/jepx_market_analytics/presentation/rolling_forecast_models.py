"""Define the multi-origin forecast comparison figure inputs."""

from __future__ import annotations

from datetime import date
from typing import Literal, Self

from pydantic import Field, model_validator

from jepx_market_analytics.presentation.models import StrictModel

type RollingModelName = Literal[
    "naive_previous_day",
    "naive_previous_week",
    "naive_seasonal_median",
    "ridge",
    "lightgbm",
    "mlp",
]
type LearnedRollingModelName = Literal["ridge", "lightgbm", "mlp"]


class RollingPlan(StrictModel):
    """Specify shared window lengths and training window type."""

    initial_training_days: int = Field(gt=0)
    validation_days: int = Field(gt=0)
    evaluation_days: int = Field(gt=0)
    step_days: int = Field(gt=0)
    origin_count: int = Field(gt=1)
    training_window: Literal["expanding", "sliding"]
    allow_overlapping_evaluation: bool


class RollingFeatureDiagnostics(StrictModel):
    """Check input columns and exclusion reasons determined on training data alone."""

    model_name: LearnedRollingModelName
    input_feature_names: tuple[str, ...] = Field(min_length=1)
    dropped_nonfinite_feature_names: tuple[str, ...]
    dropped_constant_feature_names: tuple[str, ...]
    out_of_training_range_feature_names: tuple[str, ...]

    @model_validator(mode="after")
    def validate_feature_groups(self) -> Self:
        """Reject diagnostics with overlapping retained and excluded columns before display."""
        selected = set(self.input_feature_names)
        dropped_nonfinite = set(self.dropped_nonfinite_feature_names)
        dropped_constant = set(self.dropped_constant_feature_names)
        if len(selected) != len(self.input_feature_names):
            raise ValueError("Selected feature names must be unique.")
        if selected & (dropped_nonfinite | dropped_constant):
            raise ValueError("Selected and dropped feature names must be disjoint.")
        if dropped_nonfinite & dropped_constant:
            raise ValueError("A feature cannot have two drop reasons.")
        return self


class RollingOrigin(StrictModel):
    """Define training, validation and evaluation periods at one origin."""

    origin_index: int = Field(ge=0)
    training_period: tuple[date, date]
    validation_period: tuple[date, date]
    evaluation_period: tuple[date, date]
    spike_threshold_yen_per_kwh: float = Field(ge=0)
    model_feature_diagnostics: tuple[RollingFeatureDiagnostics, ...]


class RollingModelSummary(StrictModel):
    """Represent a model's MAE and rank stability across origins."""

    model_name: RollingModelName
    origin_count: int = Field(gt=0)
    mean_mae_yen_per_kwh: float = Field(ge=0)
    standard_deviation_mae_yen_per_kwh: float = Field(ge=0)
    minimum_mae_yen_per_kwh: float = Field(ge=0)
    maximum_mae_yen_per_kwh: float = Field(ge=0)
    mean_rank: float = Field(ge=1)
    minimum_rank: int = Field(ge=1)
    maximum_rank: int = Field(ge=1)
    best_origin_count: int = Field(ge=0)


class RollingLossComparison(StrictModel):
    """
    Store a confidence interval for daily loss differences from the prior-day same-slot baseline.
    """

    reference_model: Literal["naive_previous_day"]
    candidate_model: RollingModelName
    loss_name: Literal["absolute_error"]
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


class RollingForecastFigureResult(StrictModel):
    """Validate multi-origin forecast results for documentation figures."""

    analysis_id: Literal["price-forecast-rolling-v1"]
    database_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    target_area: Literal["tokyo"]
    plan: RollingPlan
    model_names: tuple[RollingModelName, ...]
    origins: tuple[RollingOrigin, ...]
    model_stability: tuple[RollingModelSummary, ...]
    paired_loss_comparisons: tuple[RollingLossComparison, ...]

    @model_validator(mode="after")
    def validate_complete_comparison(self) -> Self:
        """Require six models, all origins and five nonbaseline comparisons."""
        expected = set(self.model_names)
        if len(expected) != 6 or {row.model_name for row in self.model_stability} != expected:
            raise ValueError("Rolling forecast must contain six unique models.")
        if len(self.origins) != self.plan.origin_count:
            raise ValueError("Rolling forecast origin count does not match its plan.")
        learned = {"ridge", "lightgbm", "mlp"}
        for origin in self.origins:
            diagnostic_models = {row.model_name for row in origin.model_feature_diagnostics}
            if diagnostic_models != learned:
                raise ValueError("Every origin must contain feature diagnostics for three models.")
        candidates = {row.candidate_model for row in self.paired_loss_comparisons}
        if candidates != expected - {"naive_previous_day"}:
            raise ValueError("Rolling forecast must compare every candidate with its baseline.")
        return self
