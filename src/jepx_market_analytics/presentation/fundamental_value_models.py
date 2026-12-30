"""Validate inputs for the incremental predictive value figure."""

from __future__ import annotations

from datetime import date
from typing import Literal, Self

from pydantic import Field, model_validator

from jepx_market_analytics.presentation.models import StrictModel

type FundamentalModelName = Literal["ridge", "lightgbm", "mlp"]
type FundamentalRecipeName = Literal[
    "market",
    "weekly_proxy",
    "demand",
    "weather",
    "generation",
    "all_raw",
    "all_derived",
    "oracle_all",
]
type InferenceResult = Literal[
    "improvement_supported",
    "degradation_supported",
    "inconclusive",
]


class MarketCalendarRecord(StrictModel):
    """Identify the market calendar version used in analysis."""

    market_calendar_version: str = Field(min_length=1)
    holiday_snapshot_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    jepx_calendar_snapshot_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class FundamentalRecipeRecord(StrictModel):
    """Specify feature groups and whether they can be used in operation."""

    name: FundamentalRecipeName
    deployable: bool
    groups: tuple[str, ...] = Field(min_length=1)
    feature_count: int = Field(gt=0)


class FundamentalOriginRecord(StrictModel):
    """Store training, validation and evaluation periods at an outer origin."""

    origin_index: int = Field(ge=0)
    training_period: tuple[date, date]
    validation_period: tuple[date, date]
    evaluation_period: tuple[date, date]
    evaluation_dates: tuple[date, ...] = Field(min_length=1)


class FundamentalAggregateMetric(StrictModel):
    """Summarize outer origins by model and feature recipe."""

    model_name: FundamentalModelName
    recipe_name: FundamentalRecipeName
    deployable: bool
    origin_count: int = Field(gt=0)
    mean_mae_yen_per_kwh: float = Field(ge=0)
    mean_rmse_yen_per_kwh: float = Field(ge=0)
    selected_candidates: tuple[str, ...] = Field(min_length=1)


class FundamentalPairedComparison(StrictModel):
    """Estimate daily MAE differences and intervals against the market history baseline."""

    model_name: FundamentalModelName
    reference_recipe: Literal["market"]
    candidate_recipe: FundamentalRecipeName
    candidate_deployable: bool
    evaluation_days: int = Field(gt=0)
    reference_mean_mae_yen_per_kwh: float = Field(ge=0)
    candidate_mean_mae_yen_per_kwh: float = Field(ge=0)
    mean_candidate_minus_reference: float
    relative_mae_change_percent: float
    confidence_lower: float
    confidence_upper: float
    inference_result: InferenceResult
    confidence_level: float = Field(gt=0.5, lt=1)
    block_length_days: int = Field(gt=0)
    bootstrap_resamples: int = Field(gt=0)
    random_seed: int = Field(ge=0)


class FundamentalValueFigureResult(StrictModel):
    """Validate pinned comparisons of seven feature conditions and three models."""

    analysis_id: Literal["fundamental-predictive-value-v1"]
    database_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    target_area: Literal["tokyo"]
    calendar: MarketCalendarRecord
    exploratory_reanalysis: bool
    recipes: tuple[FundamentalRecipeRecord, ...]
    origins: tuple[FundamentalOriginRecord, ...]
    aggregate_metrics: tuple[FundamentalAggregateMetric, ...]
    paired_feature_comparisons: tuple[FundamentalPairedComparison, ...]

    @model_validator(mode="after")
    def validate_complete_comparison(self) -> Self:
        """Require three models and seven nonbaseline recipes without duplicates."""
        models = {"ridge", "lightgbm", "mlp"}
        candidates = {
            "weekly_proxy",
            "demand",
            "weather",
            "generation",
            "all_raw",
            "all_derived",
            "oracle_all",
        }
        comparison_keys = {
            (row.model_name, row.candidate_recipe) for row in self.paired_feature_comparisons
        }
        if comparison_keys != {(model, recipe) for model in models for recipe in candidates}:
            raise ValueError("Fundamental study must contain three models and seven recipes.")
        if len(self.origins) != 4 or any(len(row.evaluation_dates) != 90 for row in self.origins):
            raise ValueError("Fundamental study must contain four 90-day outer evaluations.")
        return self
