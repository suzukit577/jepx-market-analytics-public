"""Validate comparison settings for stochastic day-ahead price curve models."""

from __future__ import annotations

from datetime import timedelta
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
from jepx_market_analytics.risk.path_processes import PATH_PROCESS_NAMES, ProcessName


class PathRiskWindow(ConfigSection):
    """Specify the inclusive calibration interval and the day before simulation."""

    delivery_start: IsoDate
    calibration_end: IsoDate

    @model_validator(mode="after")
    def validate_order(self) -> Self:
        """Require calibration to end after its start to allow sufficient history."""
        if self.delivery_start >= self.calibration_end:
            raise ValueError("Path-risk dates must be strictly increasing.")
        return self


class PathExposure(ConfigSection):
    """Define a constant purchase quantity using public prices alone."""

    name: Literal["next_day_flat_purchase"]
    mwh_per_interval: PositiveFloat


class PathBacktestWindow(ConfigSection):
    """Specify recalibration window length, evaluation period and simulation count."""

    calibration_window_days: PositiveInt
    evaluation_start: IsoDate
    evaluation_end: IsoDate
    simulations: PositiveInt

    @model_validator(mode="after")
    def validate_evaluation(self) -> Self:
        """Require enough samples for multiple evaluation days and tail estimation."""
        if self.evaluation_start >= self.evaluation_end:
            raise ValueError("Path backtest evaluation dates must be increasing.")
        if self.calibration_window_days < 30:
            raise ValueError("Path backtest calibration window must be at least 30 days.")
        if self.simulations < 1_000:
            raise ValueError("Path backtest requires at least 1000 paths per origin.")
        return self


class PathMethods(ConfigSection):
    """List processes, tail levels, price bounds and randomness settings."""

    processes: list[ProcessName] = Field(min_length=5, max_length=5)
    confidence_levels: list[Probability] = Field(min_length=1)
    simulations: PositiveInt
    random_seed: PositiveInt
    ewma_half_life_days: PositiveFloat
    ewma_initialization_days: PositiveInt
    factor_count: PositiveInt
    price_floor_yen_per_kwh: PositiveFloat
    price_cap_yen_per_kwh: PositiveFloat

    @model_validator(mode="after")
    def validate_methods(self) -> Self:
        """Reject duplicate processes, invalid sample sizes and inconsistent price bounds."""
        expected = set(PATH_PROCESS_NAMES)
        if set(self.processes) != expected:
            raise ValueError("Path-risk processes must contain the five supported models once.")
        if self.confidence_levels != sorted(set(self.confidence_levels)):
            raise ValueError("confidence_levels must be unique and sorted.")
        # Require multiple tail paths for VaR and ES even at 99% confidence.
        if self.simulations < 1_000:
            raise ValueError("Path-risk simulation requires at least 1000 paths.")
        if self.price_floor_yen_per_kwh >= self.price_cap_yen_per_kwh:
            raise ValueError("price floor must be below price cap.")
        return self


class PathRiskConfig(ConfigSection):
    """Combine the pinned public DuckDB with scenario comparison settings."""

    analysis_id: Literal["path-risk-v3"]
    database: ConfigPath
    database_fingerprint: Sha256
    target_area: Literal["tokyo"]
    window: PathRiskWindow
    backtest: PathBacktestWindow
    exposure: PathExposure
    methods: PathMethods
    output: OutputConfig

    @model_validator(mode="after")
    def validate_backtest_window(self) -> Self:
        """Check that the input period covers pre-evaluation calibration history."""
        first_calibration_date = self.backtest.evaluation_start - timedelta(
            days=self.backtest.calibration_window_days
        )
        if first_calibration_date < self.window.delivery_start:
            raise ValueError("Path backtest calibration history starts before delivery_start.")
        if self.backtest.evaluation_end > self.window.calibration_end:
            raise ValueError("Path backtest evaluation ends after the available price history.")
        if self.methods.ewma_initialization_days >= self.backtest.calibration_window_days - 1:
            raise ValueError("EWMA initialization must fit inside every calibration window.")
        if self.methods.factor_count > min(48, self.backtest.calibration_window_days - 2):
            raise ValueError("Factor count exceeds the rank of the shortest calibration window.")
        return self


def load_path_risk_config(path: Path, *, verify_database: bool = True) -> PathRiskConfig:
    """Validate TOML strictly and resolve relative paths and the public DuckDB version."""
    config_path, config = load_toml_model(path, PathRiskConfig, label="path-risk")
    base = config_path.parent
    # Match content hashes after resolving paths to avoid accepting another database with the same
    # name.
    config.database = (base / config.database).resolve()
    config.output.run_dir = (base / config.output.run_dir).resolve()
    if verify_database:
        verify_database_fingerprint(config.database, config.database_fingerprint, label="Path-risk")
    return config
