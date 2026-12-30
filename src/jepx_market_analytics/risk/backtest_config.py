"""Validate chronological VaR backtest settings and input coverage."""

from __future__ import annotations

import hashlib
from datetime import date, timedelta
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator

from jepx_market_analytics.core.config import (
    ConfigError,
    ConfigPath,
    ConfigSection,
    IsoDate,
    OutputConfig,
    PositiveFloat,
    PositiveInt,
    Sha256,
    load_toml_model,
    verify_database_fingerprint,
)
from jepx_market_analytics.data.config import JepxSourceConfig, load_jepx_source_config
from jepx_market_analytics.risk.config import ExposureSettings, RiskMethods


class BacktestWindow(ConfigSection):
    """Define factor construction, fixed estimation and evaluation windows."""

    delivery_start: IsoDate
    delivery_end: IsoDate
    lag_intervals: PositiveInt
    estimation_window_days: PositiveInt
    evaluation_start: IsoDate
    evaluation_end: IsoDate

    @model_validator(mode="after")
    def validate_periods(self) -> Self:
        """Require periods allowing full estimation windows without future information."""
        if self.delivery_start >= self.delivery_end:
            raise ValueError("delivery_start must precede delivery_end.")
        if self.lag_intervals % 48:
            raise ValueError("lag_intervals must be a multiple of the 48 daily intervals.")
        if self.evaluation_start > self.evaluation_end:
            raise ValueError("evaluation_start must not follow evaluation_end.")
        # Allow for observations lost to differencing when checking each estimation window.
        first_change = self.delivery_start + timedelta(days=self.lag_intervals // 48)
        first_training = self.evaluation_start - timedelta(days=self.estimation_window_days)
        if first_training < first_change or self.evaluation_end > self.delivery_end:
            raise ValueError("Evaluation period must have a complete prior estimation window.")
        return self


class ConditionalHistoricalSettings(ConfigSection):
    """Represent known season and time categories for conditional historical simulation."""

    time_block_hours: Literal[6]


class FilteredHistoricalSettings(ConfigSection):
    """Specify variance updates for EWMA filtered historical simulation."""

    half_life_days: PositiveFloat
    initialization_days: PositiveInt


class BacktestMarketStateInput(ConfigSection):
    """Identify the public DuckDB for retrospective market state diagnostics."""

    database: ConfigPath
    database_fingerprint: Sha256
    interconnector_codes: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_codes(self) -> Self:
        """Require explicit, unique two-digit boundary codes."""
        if len(set(self.interconnector_codes)) != len(self.interconnector_codes):
            raise ValueError("interconnector_codes must be unique.")
        if any(len(code) != 2 or not code.isdigit() for code in self.interconnector_codes):
            raise ValueError("interconnector_codes must contain two-digit codes.")
        return self


class RiskBacktestConfig(ConfigSection):
    """Combine pinned JEPX inputs with rolling evaluation settings."""

    analysis_id: Literal["risk-backtest-v1"]
    jepx_source_config: ConfigPath
    source_config_sha256: Sha256
    basis_tolerance_yen_per_kwh: PositiveFloat
    window: BacktestWindow
    exposure: ExposureSettings
    methods: RiskMethods
    conditional_historical: ConditionalHistoricalSettings
    filtered_historical: FilteredHistoricalSettings
    output: OutputConfig
    market_state: BacktestMarketStateInput | None = None

    @model_validator(mode="after")
    def validate_filtered_historical(self) -> Self:
        """Keep variance initialization within the fixed estimation window."""
        if self.filtered_historical.initialization_days >= self.window.estimation_window_days:
            raise ValueError(
                "filtered_historical.initialization_days must be shorter "
                "than the estimation window."
            )
        return self


def load_risk_backtest_config(
    path: Path,
    *,
    verify_database: bool = True,
) -> RiskBacktestConfig:
    """Validate TOML strictly and optionally check the market state database version."""
    config_path, config = load_toml_model(path, RiskBacktestConfig, label="risk backtest")
    base = config_path.parent
    # Resolve relative paths from the configuration so it can move with the database.
    config.jepx_source_config = (base / config.jepx_source_config).resolve()
    config.output.run_dir = (base / config.output.run_dir).resolve()
    if config.market_state is not None:
        config.market_state.database = (base / config.market_state.database).resolve()
        if verify_database:
            verify_database_fingerprint(
                config.market_state.database,
                config.market_state.database_fingerprint,
                label="Market-state",
            )
    return config


def load_risk_backtest_source(config: RiskBacktestConfig) -> JepxSourceConfig:
    """Check the JEPX configuration hash and required backtest coverage."""
    source_path = config.jepx_source_config
    if hashlib.sha256(source_path.read_bytes()).hexdigest() != config.source_config_sha256:
        raise ConfigError(f"SHA-256 mismatch for source config {source_path.name}.")
    source = load_jepx_source_config(source_path)
    if source.data.source_end is None:
        raise ConfigError("Risk backtest requires a finite JEPX source snapshot.")
    raw_start = date(source.data.fiscal_years[0], 4, 1)
    window = config.window
    if window.delivery_start < raw_start or window.delivery_end > source.data.source_end:
        raise ConfigError("Risk backtest window must lie inside the JEPX source snapshot.")
    return source
