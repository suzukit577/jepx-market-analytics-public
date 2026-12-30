"""Check dates, targets and destinations for public fundamentals."""

from __future__ import annotations

from pathlib import Path
from typing import Literal, Self

from pydantic import model_validator

from jepx_market_analytics.core.config import (
    ConfigPath,
    ConfigSection,
    IsoDate,
    OutputConfig,
    PositiveFloat,
    Sha256,
    load_toml_model,
    verify_database_fingerprint,
)


class FundamentalsWindow(ConfigSection):
    """Specify the inclusive interval for fetching public data and joining it to prices."""

    delivery_start: IsoDate
    delivery_end: IsoDate

    @model_validator(mode="after")
    def validate_order(self) -> Self:
        """Require the end date to follow the start date."""
        if self.delivery_start >= self.delivery_end:
            raise ValueError("Fundamentals dates must be strictly increasing.")
        return self


class DemandSource(ConfigSection):
    """Specify OCCTO hourly demand areas and raw storage."""

    area_codes: list[Literal["01", "02", "03", "04", "05", "06", "07", "08", "09", "10"]]
    raw_dir: ConfigPath


class GenerationSource(ConfigSection):
    """Specify areas, fuels and raw storage for OCCTO unit generation."""

    area_codes: list[Literal["01", "02", "03", "04", "05", "06", "07", "08", "09", "10"]]
    fuel_codes: list[Literal["01", "02", "03", "04", "05", "06", "07", "08", "09"]]
    raw_dir: ConfigPath
    request_delay_seconds: PositiveFloat


class WeatherSource(ConfigSection):
    """Specify JMA stations and raw storage."""

    station_id: Literal["s47662"]
    area_id: Literal["tokyo"]
    raw_dir: ConfigPath


class FuelImportSource(ConfigSection):
    """Specify Ministry of Finance commodity import years and raw storage."""

    years: list[int]
    raw_dir: ConfigPath

    @model_validator(mode="after")
    def validate_years(self) -> Self:
        """Require strictly increasing years."""
        if self.years != sorted(set(self.years)) or not self.years:
            raise ValueError("Fuel import years must be nonempty, unique, and sorted.")
        return self


class FundamentalsOutput(OutputConfig):
    """Specify destinations for versioned runs and the extended DuckDB used for daily queries."""

    warehouse_dir: ConfigPath


class FundamentalsConfig(ConfigSection):
    """Configure the addition of four fundamentals datasets to the public market database."""

    analysis_id: Literal["market-fundamentals-v1"]
    base_database: ConfigPath
    base_database_fingerprint: Sha256
    window: FundamentalsWindow
    demand: DemandSource
    generation: GenerationSource
    weather: WeatherSource
    fuel_import: FuelImportSource
    output: FundamentalsOutput


def load_fundamentals_config(path: Path, *, verify_database: bool = True) -> FundamentalsConfig:
    """Validate TOML strictly and resolve every relative path from its location."""
    config_path, config = load_toml_model(path, FundamentalsConfig, label="fundamentals")
    # Resolve raw, baseline database and artifact paths consistently across working directories.
    base = config_path.parent
    for field in ("base_database",):
        setattr(config, field, (base / getattr(config, field)).resolve())
    for source_config in (config.demand, config.generation, config.weather, config.fuel_import):
        source_config.raw_dir = (base / source_config.raw_dir).resolve()
    config.output.run_dir = (base / config.output.run_dir).resolve()
    config.output.warehouse_dir = (base / config.output.warehouse_dir).resolve()
    if verify_database:
        verify_database_fingerprint(
            config.base_database,
            config.base_database_fingerprint,
            label="Base market",
        )
    return config
