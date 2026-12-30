"""Validate multi-origin settings for incremental value analysis."""

from __future__ import annotations

from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator

from jepx_market_analytics.core.config import (
    ConfigPath,
    ConfigSection,
    OutputConfig,
    PositiveFloat,
    PositiveInt,
    Probability,
    Sha256,
    load_toml_model,
    verify_database_fingerprint,
)
from jepx_market_analytics.forecasting.config import ForecastFeatures, ForecastModels
from jepx_market_analytics.forecasting.rolling_config import RollingForecastWindow

FeatureRecipeName = Literal[
    "market",
    "weekly_proxy",
    "demand",
    "weather",
    "generation",
    "all_raw",
    "all_derived",
    "oracle_all",
]
StudyModelName = Literal["ridge", "lightgbm", "mlp"]
SelectionMethod = Literal["manual", "optuna"]


class LightgbmCandidate(ConfigSection):
    """Represent one LightGBM complexity and regularization candidate."""

    name: str = Field(min_length=1)
    n_estimators: PositiveInt
    learning_rate: PositiveFloat
    num_leaves: PositiveInt
    min_child_samples: PositiveInt
    feature_fraction: Probability
    reg_lambda: PositiveFloat


class MlpCandidate(ConfigSection):
    """Represent one MLP width, learning rate and weight decay candidate."""

    name: str = Field(min_length=1)
    hidden_size: PositiveInt
    learning_rate: PositiveFloat
    weight_decay: PositiveFloat


class LightgbmSearchSpace(ConfigSection):
    """Pin the LightGBM Optuna search space in public settings."""

    n_estimators_min: PositiveInt
    n_estimators_max: PositiveInt
    n_estimators_step: PositiveInt
    learning_rate_min: PositiveFloat
    learning_rate_max: PositiveFloat
    num_leaves_min: PositiveInt
    num_leaves_max: PositiveInt
    min_child_samples_min: PositiveInt
    min_child_samples_max: PositiveInt
    min_child_samples_step: PositiveInt
    feature_fraction_min: Probability
    feature_fraction_max: Probability
    reg_lambda_min: PositiveFloat
    reg_lambda_max: PositiveFloat

    @model_validator(mode="after")
    def validate_bounds(self) -> Self:
        """Check search bounds before tuning to prevent an empty search."""
        pairs = (
            (self.n_estimators_min, self.n_estimators_max, "n_estimators"),
            (self.learning_rate_min, self.learning_rate_max, "learning_rate"),
            (self.num_leaves_min, self.num_leaves_max, "num_leaves"),
            (self.min_child_samples_min, self.min_child_samples_max, "min_child_samples"),
            (self.feature_fraction_min, self.feature_fraction_max, "feature_fraction"),
            (self.reg_lambda_min, self.reg_lambda_max, "reg_lambda"),
        )
        for lower, upper, label in pairs:
            if lower >= upper:
                raise ValueError(f"{label} search lower bound must be below its upper bound.")
        if (self.n_estimators_max - self.n_estimators_min) % self.n_estimators_step:
            raise ValueError("n_estimators bounds must align with their step.")
        if (self.min_child_samples_max - self.min_child_samples_min) % (
            self.min_child_samples_step
        ):
            raise ValueError("min_child_samples bounds must align with their step.")
        return self


class MlpSearchSpace(ConfigSection):
    """Pin the MLP search space and limit architecture choices to width."""

    hidden_sizes: list[PositiveInt] = Field(min_length=2)
    learning_rate_min: PositiveFloat
    learning_rate_max: PositiveFloat
    weight_decay_min: PositiveFloat
    weight_decay_max: PositiveFloat

    @model_validator(mode="after")
    def validate_bounds(self) -> Self:
        """Make width ordering and continuous bounds reproducible."""
        if self.hidden_sizes != sorted(set(self.hidden_sizes)):
            raise ValueError("hidden_sizes must be unique and sorted.")
        if self.learning_rate_min >= self.learning_rate_max:
            raise ValueError("MLP learning-rate lower bound must be below its upper bound.")
        if self.weight_decay_min >= self.weight_decay_max:
            raise ValueError("MLP weight-decay lower bound must be below its upper bound.")
        return self


class OptunaSearch(ConfigSection):
    """Define Optuna trial counts and search spaces for inner chronological evaluation."""

    sampler_seed: PositiveInt
    startup_trials: PositiveInt
    lightgbm_trials: PositiveInt
    mlp_trials: PositiveInt
    lightgbm: LightgbmSearchSpace
    mlp: MlpSearchSpace

    @model_validator(mode="after")
    def validate_trial_budget(self) -> Self:
        """Reserve trials beyond the initial exploration stage."""
        if self.startup_trials >= min(self.lightgbm_trials, self.mlp_trials):
            raise ValueError("startup_trials must be below each Optuna trial budget.")
        return self


class FundamentalStudySelection(ConfigSection):
    """Specify chronological model selection within the outer training period."""

    inner_origin_count: PositiveInt
    inner_validation_days: PositiveInt
    inner_evaluation_days: PositiveInt
    inner_step_days: PositiveInt
    method: SelectionMethod = "manual"
    ridge_alphas: list[PositiveFloat] = Field(min_length=2)
    lightgbm_candidates: list[LightgbmCandidate] = Field(min_length=2)
    mlp_candidates: list[MlpCandidate] = Field(min_length=2)
    optuna: OptunaSearch | None = None

    @model_validator(mode="after")
    def validate_candidates(self) -> Self:
        """Require unique candidate names and values for reproducible search order."""
        if self.inner_origin_count < 2:
            raise ValueError("Fundamental study requires at least two inner origins.")
        if self.inner_step_days < self.inner_evaluation_days:
            raise ValueError("Inner evaluation periods must not overlap.")
        if self.ridge_alphas != sorted(set(self.ridge_alphas)):
            raise ValueError("ridge_alphas must be unique and sorted.")
        if self.method == "optuna" and self.optuna is None:
            raise ValueError("Optuna selection requires an optuna section.")
        for candidates, label in (
            (self.lightgbm_candidates, "lightgbm"),
            (self.mlp_candidates, "mlp"),
        ):
            names = [candidate.name for candidate in candidates]
            if len(names) != len(set(names)):
                raise ValueError(f"{label} candidate names must be unique.")
        if self.optuna is not None:
            if self.optuna.lightgbm_trials < len(self.lightgbm_candidates):
                raise ValueError("LightGBM trial budget must include every manual candidate.")
            if self.optuna.mlp_trials < len(self.mlp_candidates):
                raise ValueError("MLP trial budget must include every manual candidate.")
            lightgbm = self.optuna.lightgbm
            for candidate in self.lightgbm_candidates:
                values = (
                    (candidate.n_estimators, lightgbm.n_estimators_min, lightgbm.n_estimators_max),
                    (
                        candidate.learning_rate,
                        lightgbm.learning_rate_min,
                        lightgbm.learning_rate_max,
                    ),
                    (candidate.num_leaves, lightgbm.num_leaves_min, lightgbm.num_leaves_max),
                    (
                        candidate.min_child_samples,
                        lightgbm.min_child_samples_min,
                        lightgbm.min_child_samples_max,
                    ),
                    (
                        candidate.feature_fraction,
                        lightgbm.feature_fraction_min,
                        lightgbm.feature_fraction_max,
                    ),
                    (candidate.reg_lambda, lightgbm.reg_lambda_min, lightgbm.reg_lambda_max),
                )
                if any(not lower <= value <= upper for value, lower, upper in values):
                    raise ValueError("Every manual LightGBM candidate must fit the Optuna space.")
            mlp = self.optuna.mlp
            for mlp_candidate in self.mlp_candidates:
                if mlp_candidate.hidden_size not in mlp.hidden_sizes or not (
                    mlp.learning_rate_min <= mlp_candidate.learning_rate <= mlp.learning_rate_max
                    and mlp.weight_decay_min <= mlp_candidate.weight_decay <= mlp.weight_decay_max
                ):
                    raise ValueError("Every manual MLP candidate must fit the Optuna space.")
        return self


class FundamentalStudyScope(ConfigSection):
    """Specify feature sets and models for comparison."""

    recipes: list[FeatureRecipeName] = Field(min_length=2)
    models: list[StudyModelName] = Field(min_length=2)
    mlp_recipes: list[FeatureRecipeName] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_scope(self) -> Self:
        """
        Require the market baseline and prevent duplicate settings from inflating trial counts.
        """
        if self.recipes[0] != "market" or len(self.recipes) != len(set(self.recipes)):
            raise ValueError("recipes must be unique and start with market.")
        if len(self.models) != len(set(self.models)):
            raise ValueError("study models must be unique.")
        if len(self.mlp_recipes) != len(set(self.mlp_recipes)) or not set(
            self.mlp_recipes
        ).issubset(self.recipes):
            raise ValueError("mlp_recipes must be a unique subset of recipes.")
        if "mlp" in self.models and not self.mlp_recipes:
            raise ValueError("MLP study requires at least one mlp_recipes entry.")
        return self


class FundamentalStudyInference(ConfigSection):
    """Configure moving block bootstrap for daily loss differences."""

    confidence_level: Probability
    block_length_days: PositiveInt
    bootstrap_resamples: PositiveInt
    random_seed: PositiveInt

    @model_validator(mode="after")
    def validate_inference(self) -> Self:
        """Require two-sided intervals and enough resamples for stable estimation."""
        if self.confidence_level <= 0.5:
            raise ValueError("confidence_level must exceed 0.5.")
        if self.bootstrap_resamples < 1_000:
            raise ValueError("bootstrap_resamples must be at least 1000.")
        return self


class FundamentalStudyConfig(ConfigSection):
    """Combine inputs, splits and search settings for fundamentals analysis."""

    analysis_id: str = Field(pattern=r"^fundamental-predictive-value(?:-optuna)?-v1$")
    database: ConfigPath
    database_fingerprint: Sha256
    window: RollingForecastWindow
    features: ForecastFeatures
    models: ForecastModels
    study: FundamentalStudyScope
    selection: FundamentalStudySelection
    inference: FundamentalStudyInference
    output: OutputConfig

    @model_validator(mode="after")
    def validate_study(self) -> Self:
        """Require consistent multi-origin settings with exogenous series."""
        if not self.features.include_fundamentals:
            raise ValueError("Fundamental study requires include_fundamentals=true.")
        if self.inference.block_length_days > self.window.evaluation_days:
            raise ValueError("Bootstrap block length must fit inside an outer evaluation period.")
        required_inner_days = (
            (self.selection.inner_origin_count - 1) * self.selection.inner_step_days
            + self.selection.inner_validation_days
            + self.selection.inner_evaluation_days
            + 30
        )
        if required_inner_days >= self.window.initial_training_days:
            raise ValueError("Initial outer training period is too short for inner selection.")
        return self


def load_fundamental_study_config(
    path: Path,
    *,
    verify_database: bool = True,
) -> FundamentalStudyConfig:
    """Parse TOML strictly and validate relative paths and the optional DuckDB version."""
    config_path, config = load_toml_model(
        path,
        FundamentalStudyConfig,
        label="fundamental-study",
    )
    base = config_path.parent
    config.database = (base / config.database).resolve()
    config.output.run_dir = (base / config.output.run_dir).resolve()
    if verify_database:
        verify_database_fingerprint(
            config.database,
            config.database_fingerprint,
            label="Fundamental-study",
        )
    return config
