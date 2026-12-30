"""Validate input periods, features and models for day-ahead forecasts."""

from __future__ import annotations

from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator

from jepx_market_analytics.core.config import (
    ConfigPath,
    ConfigSection,
    IsoDate,
    OutputConfig,
    PositiveFloat,
    PositiveInt,
    Probability,
    Sha256,
    load_toml_model,
    verify_database_fingerprint,
)


class ForecastWindow(ConfigSection):
    """Define feature start and training, validation and evaluation boundaries."""

    delivery_start: IsoDate
    training_end: IsoDate
    validation_end: IsoDate
    evaluation_end: IsoDate

    @model_validator(mode="after")
    def validate_order(self) -> Self:
        """Require four ordered dates to prevent future periods leaking into earlier ones."""
        if not (
            self.delivery_start < self.training_end < self.validation_end < self.evaluation_end
        ):
            raise ValueError("Forecast window dates must be strictly increasing.")
        return self


class ForecastFeatures(ConfigSection):
    """Specify lookback lengths for lagged and topological features at forecast time."""

    target_area: Literal[
        "hokkaido",
        "tohoku",
        "tokyo",
        "chubu",
        "hokuriku",
        "kansai",
        "chugoku",
        "shikoku",
        "kyushu",
    ]
    lag_days: list[PositiveInt] = Field(min_length=1)
    rolling_window_days: list[PositiveInt] = Field(min_length=1)
    topology_lookback_days: PositiveInt
    include_fundamentals: bool = False
    demand_weather_lag_days: list[PositiveInt] = Field(default_factory=lambda: [2, 7, 14])
    generation_lag_days: list[PositiveInt] = Field(default_factory=lambda: [3, 7, 14])

    @model_validator(mode="after")
    def validate_windows(self) -> Self:
        """Require prior-day and prior-week baseline lags and unique history lengths."""
        if self.lag_days != sorted(set(self.lag_days)):
            raise ValueError("lag_days must be unique and sorted.")
        if self.rolling_window_days != sorted(set(self.rolling_window_days)):
            raise ValueError("rolling_window_days must be unique and sorted.")
        if 1 not in self.lag_days or 7 not in self.lag_days:
            raise ValueError("lag_days must contain 1 and 7 for the naive baselines.")
        if self.topology_lookback_days < 7:
            raise ValueError("topology_lookback_days must be at least 7.")
        if self.demand_weather_lag_days != sorted(set(self.demand_weather_lag_days)):
            raise ValueError("demand_weather_lag_days must be unique and sorted.")
        if self.generation_lag_days != sorted(set(self.generation_lag_days)):
            raise ValueError("generation_lag_days must be unique and sorted.")
        if self.include_fundamentals:
            # Enforce minimum publication lags to exclude same-day observations unavailable at
            # forecast time.
            if min(self.demand_weather_lag_days) < 2 or min(self.generation_lag_days) < 3:
                raise ValueError("Fundamentals lags violate the day-ahead information boundary.")
        return self


class ForecastModels(ConfigSection):
    """Configure a common comparison of tree and neural models."""

    random_seed: PositiveInt
    random_seeds: list[PositiveInt] = Field(min_length=3)
    tree_iterations: PositiveInt
    neural_epochs: PositiveInt
    early_stopping_patience: PositiveInt
    batch_size: PositiveInt
    learning_rate: PositiveFloat
    hidden_size: PositiveInt
    quantiles: list[Probability] = Field(min_length=3, max_length=3)
    refit_on_validation: bool

    @model_validator(mode="after")
    def validate_quantiles(self) -> Self:
        """Require three increasing quantile levels with the median in the middle."""
        if self.random_seeds != sorted(set(self.random_seeds)):
            raise ValueError("random_seeds must be unique and sorted.")
        if self.quantiles != sorted(set(self.quantiles)):
            raise ValueError("quantiles must be unique and sorted.")
        if self.quantiles[1] != 0.5:
            raise ValueError("quantiles must place the median 0.5 in the center.")
        return self


class ForecastConfig(ConfigSection):
    """Pair the pinned public DuckDB with all day-ahead forecast settings."""

    analysis_id: Literal[
        "price-forecast-v1",
        "price-forecast-v2",
        "price-forecast-fundamentals-v1",
        "price-forecast-fundamentals-v2",
        "price-forecast-forward-v1",
    ]
    database: ConfigPath
    database_fingerprint: Sha256
    window: ForecastWindow
    features: ForecastFeatures
    models: ForecastModels
    output: OutputConfig


def load_forecast_config(path: Path, *, verify_database: bool = True) -> ForecastConfig:
    """Validate TOML strictly and check the public DuckDB version if requested."""
    config_path, config = load_toml_model(path, ForecastConfig, label="forecast")

    base = config_path.parent
    # Resolve paths relative to the configuration file so settings remain portable.
    config.database = (base / config.database).resolve()
    config.output.run_dir = (base / config.output.run_dir).resolve()
    if verify_database:
        verify_database_fingerprint(config.database, config.database_fingerprint, label="Forecast")
    return config
