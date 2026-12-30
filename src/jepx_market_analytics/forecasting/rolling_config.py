"""Validate inputs, splits and inference settings for multi-origin day-ahead forecasts."""

from __future__ import annotations

from pathlib import Path
from typing import Literal, Self

from pydantic import model_validator

from jepx_market_analytics.core.config import (
    ConfigPath,
    ConfigSection,
    IsoDate,
    OutputConfig,
    PositiveInt,
    Probability,
    Sha256,
    load_toml_model,
    verify_database_fingerprint,
)
from jepx_market_analytics.forecasting.config import ForecastFeatures, ForecastModels
from jepx_market_analytics.forecasting.rolling_contracts import DailyLoss, TrainingWindowMode


class RollingForecastWindow(ConfigSection):
    """Specify available dates and day counts for rolling origins."""

    delivery_start: IsoDate
    delivery_end: IsoDate
    initial_training_days: PositiveInt
    validation_days: PositiveInt
    evaluation_days: PositiveInt
    step_days: PositiveInt
    origin_count: PositiveInt
    training_window: TrainingWindowMode

    @model_validator(mode="after")
    def validate_window(self) -> Self:
        """Check date order and disjoint evaluation periods at configuration load time."""
        if self.delivery_start >= self.delivery_end:
            raise ValueError("delivery_start must precede delivery_end.")
        if self.step_days < self.evaluation_days:
            raise ValueError("Rolling evaluation periods must not overlap.")
        if self.origin_count < 2:
            raise ValueError("Rolling forecast requires at least two origins.")
        return self


class RollingForecastStudy(ConfigSection):
    """Specify feature sets for repeated training."""

    include_topology_variant: bool
    include_fundamental_variant: bool


class RollingForecastInference(ConfigSection):
    """Specify the reference model and block bootstrap settings for daily loss differences."""

    reference_model: Literal["naive_previous_day"]
    loss_name: DailyLoss
    confidence_level: Probability
    block_length_days: PositiveInt
    bootstrap_resamples: PositiveInt
    random_seed: PositiveInt

    @model_validator(mode="after")
    def validate_inference(self) -> Self:
        """Require two-sided intervals and sufficient resampling."""
        if self.confidence_level <= 0.5:
            raise ValueError("confidence_level must exceed 0.5.")
        if self.bootstrap_resamples < 1_000:
            raise ValueError("bootstrap_resamples must be at least 1000.")
        return self


class RollingForecastConfig(ConfigSection):
    """Configure multi-origin forecast validation on public market prices."""

    analysis_id: Literal["price-forecast-rolling-v1", "price-forecast-rolling-v2"]
    database: ConfigPath
    database_fingerprint: Sha256
    window: RollingForecastWindow
    features: ForecastFeatures
    models: ForecastModels
    study: RollingForecastStudy
    inference: RollingForecastInference
    output: OutputConfig

    @model_validator(mode="after")
    def validate_study_scope(self) -> Self:
        """Exclude unavailable exogenous features from the main public price comparison."""
        if self.features.include_fundamentals or self.study.include_fundamental_variant:
            raise ValueError("Rolling public-market study cannot require fundamentals.")
        if self.inference.block_length_days > self.window.evaluation_days:
            # Check block lengths before expensive refitting because blocks must fit within each
            # fold.
            raise ValueError("Bootstrap block length must not exceed evaluation_days.")
        return self


def load_rolling_forecast_config(
    path: Path,
    *,
    verify_database: bool = True,
) -> RollingForecastConfig:
    """Parse TOML strictly and check relative paths and optionally the DuckDB version."""
    config_path, config = load_toml_model(path, RollingForecastConfig, label="rolling-forecast")
    base = config_path.parent
    config.database = (base / config.database).resolve()
    config.output.run_dir = (base / config.output.run_dir).resolve()
    if verify_database:
        verify_database_fingerprint(
            config.database, config.database_fingerprint, label="Rolling-forecast"
        )
    return config
