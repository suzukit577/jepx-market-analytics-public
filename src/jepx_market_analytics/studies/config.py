"""Validate forecast and risk settings and areas for the nine-area comparison."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator

from jepx_market_analytics.core.areas import AREA_IDS
from jepx_market_analytics.core.config import (
    ConfigError,
    ConfigPath,
    ConfigSection,
    OutputConfig,
    Sha256,
    load_toml_model,
)
from jepx_market_analytics.forecasting.config import ForecastConfig, load_forecast_config
from jepx_market_analytics.risk.backtest_config import (
    RiskBacktestConfig,
    load_risk_backtest_config,
    load_risk_backtest_source,
)

AreaId = Literal[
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


class AreaComparisonConfig(ConfigSection):
    """Group reference configurations with the nine target areas."""

    analysis_id: Literal["area-comparison-v1", "area-comparison-v2"]
    forecast_config: ConfigPath
    forecast_config_sha256: Sha256
    risk_backtest_config: ConfigPath
    risk_backtest_config_sha256: Sha256
    areas: list[AreaId] = Field(min_length=9, max_length=9)
    output: OutputConfig

    @model_validator(mode="after")
    def validate_areas(self) -> Self:
        """Reject missing or reordered areas in the national comparison."""
        # Fix area order to align columns across tables, figures and artifacts.
        if tuple(self.areas) != AREA_IDS:
            raise ValueError("areas must contain all JEPX areas in canonical order.")
        return self


def _verify_reference(path: Path, expected_sha256: str) -> None:
    """Guard against changes to referenced settings after the comparison."""
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected_sha256:
        raise ConfigError(f"SHA-256 mismatch for referenced config {path.name}.")


def load_area_comparison_config(path: Path) -> AreaComparisonConfig:
    """Parse TOML strictly and resolve references and output paths from the configuration file."""
    config_path, config = load_toml_model(path, AreaComparisonConfig, label="area comparison")

    # Resolve referenced settings relative to the configuration file independently of the working
    # directory.
    base = config_path.parent
    config.forecast_config = (base / config.forecast_config).resolve()
    config.risk_backtest_config = (base / config.risk_backtest_config).resolve()
    config.output.run_dir = (base / config.output.run_dir).resolve()
    _verify_reference(config.forecast_config, config.forecast_config_sha256)
    _verify_reference(config.risk_backtest_config, config.risk_backtest_config_sha256)
    return config


def load_area_comparison_inputs(
    config: AreaComparisonConfig,
    *,
    verify_database: bool,
) -> tuple[ForecastConfig, RiskBacktestConfig]:
    """Load referenced forecast and risk settings and validate information sets and inputs."""
    forecast = load_forecast_config(config.forecast_config, verify_database=verify_database)
    risk = load_risk_backtest_config(
        config.risk_backtest_config,
        verify_database=verify_database,
    )
    load_risk_backtest_source(risk)
    # Compare areas using market prices alone to keep coverage consistent.
    if forecast.features.include_fundamentals:
        raise ConfigError("Area comparison requires the market-only forecast configuration.")
    return forecast, risk
