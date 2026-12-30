"""Load VaR and expected shortfall settings for public market factors."""

from __future__ import annotations

import hashlib
from datetime import date
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator

from jepx_market_analytics.analytics.factors import FACTOR_IDS
from jepx_market_analytics.core.config import (
    ConfigError,
    ConfigPath,
    ConfigSection,
    IsoDate,
    OutputConfig,
    PositiveInt,
    Probability,
    Sha256,
    load_toml_model,
)
from jepx_market_analytics.data.config import JepxSourceConfig, load_jepx_source_config


class RiskWindow(ConfigSection):
    """Define the inclusive estimation period and differencing interval for factor changes."""

    delivery_start: IsoDate
    delivery_end: IsoDate
    lag_intervals: PositiveInt

    @model_validator(mode="after")
    def validate_period(self) -> Self:
        """Reject empty estimation periods and differences between mismatched intraday slots."""
        if self.delivery_start >= self.delivery_end:
            raise ValueError("delivery_start must precede delivery_end.")
        # Difference matching delivery slots to exclude intraday seasonality from price changes.
        if self.lag_intervals % 48:
            raise ValueError("lag_intervals must be a multiple of the 48 daily intervals.")
        return self


class ExposureSettings(ConfigSection):
    """Pair market factor names with linear exposure coefficients in MWh."""

    name: str = Field(min_length=1)
    factor_ids: list[str] = Field(min_length=1)
    weights_mwh: list[float] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_shape(self) -> Self:
        """Require one volume coefficient per factor and reject duplicate columns."""
        if len(self.factor_ids) != len(self.weights_mwh):
            raise ValueError("factor_ids and weights_mwh must have equal length.")
        if len(set(self.factor_ids)) != len(self.factor_ids):
            raise ValueError("factor_ids must be unique.")
        unknown = set(self.factor_ids) - set(FACTOR_IDS)
        if unknown:
            raise ValueError(f"factor_ids contain unsupported factors: {sorted(unknown)}")
        if not any(weight != 0.0 for weight in self.weights_mwh):
            raise ValueError("weights_mwh must contain a non-zero exposure.")
        return self


class RiskMethods(ConfigSection):
    """Set confidence levels and reproducibility parameters for Monte Carlo simulation."""

    confidence_levels: list[Probability] = Field(min_length=1)
    monte_carlo_simulations: PositiveInt
    random_seed: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_methods(self) -> Self:
        """Order distinct confidence levels and enforce the minimum tail sample size."""
        if self.confidence_levels != sorted(set(self.confidence_levels)):
            raise ValueError("confidence_levels must be sorted and unique.")
        if any(level <= 0.5 for level in self.confidence_levels):
            raise ValueError("confidence_levels must be greater than 0.5.")
        # Require enough paths to retain multiple tail observations even at 99%.
        if self.monte_carlo_simulations < 1_000:
            raise ValueError("monte_carlo_simulations must be at least 1,000.")
        return self


class RiskConfig(ConfigSection):
    """Combine pinned inputs, exposure, methods and artifact destinations."""

    analysis_id: Literal["risk-baseline-v1"]
    jepx_source_config: ConfigPath
    source_config_sha256: Sha256
    window: RiskWindow
    exposure: ExposureSettings
    methods: RiskMethods
    output: OutputConfig


def load_risk_config(path: Path) -> RiskConfig:
    """Validate TOML strictly and resolve paths relative to the configuration file."""
    config_path, config = load_toml_model(path, RiskConfig, label="risk")
    base = config_path.parent
    config.jepx_source_config = (base / config.jepx_source_config).resolve()
    config.output.run_dir = (base / config.output.run_dir).resolve()
    return config


def load_risk_source(config: RiskConfig) -> JepxSourceConfig:
    """Check the input configuration hash and coverage of the analysis period."""
    source_path = config.jepx_source_config
    # Pin acquisition settings as part of the input version alongside the referenced CSVs.
    if hashlib.sha256(source_path.read_bytes()).hexdigest() != config.source_config_sha256:
        raise ConfigError(f"SHA-256 mismatch for source config {source_path.name}.")
    source = load_jepx_source_config(source_path)
    if source.data.source_end is None:
        raise ConfigError("Risk analysis requires a finite JEPX source snapshot.")
    raw_start = date(source.data.fiscal_years[0], 4, 1)
    if (
        config.window.delivery_start < raw_start
        or config.window.delivery_end > source.data.source_end
    ):
        raise ConfigError("Risk analysis window must lie inside the JEPX source snapshot.")
    return source
