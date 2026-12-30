"""Check retrieval periods and destinations for public data archives by purpose."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Self

from pydantic import Field, model_validator

from jepx_market_analytics.core.config import (
    ConfigPath,
    ConfigSection,
    IsoDate,
    PositiveFloat,
    load_toml_model,
)

EXPECTED_OCCTO_AREA_CODES = [f"{value:02d}" for value in range(1, 11)]
EXPECTED_OCCTO_INTERCONNECTOR_CODES = [
    "01",
    "02",
    "03",
    "04",
    "05",
    "06",
    "07",
    "08",
    "09",
    "10",
    "11",
    "14",
    "15",
]


class JepxArchiveConfig(ConfigSection):
    """Specify coverage for JEPX fiscal-year series and daily bid curves."""

    snapshot_date: IsoDate
    annual_end_fiscal_year: int = Field(ge=2021, le=9998)
    daily_start: IsoDate
    daily_end: IsoDate
    raw_dir: ConfigPath
    request_delay_seconds: PositiveFloat

    @model_validator(mode="after")
    def validate_window(self) -> Self:
        """Require an inclusive interval starting on or after first publication of bid curves."""
        if self.daily_start < date(2022, 6, 1):
            raise ValueError("JEPX bid curves are available from 2022-06-01.")
        if self.daily_start > self.daily_end:
            raise ValueError("JEPX daily archive dates must be ordered.")
        if self.daily_end > self.snapshot_date:
            raise ValueError("JEPX daily archive cannot extend beyond its snapshot date.")
        if self.request_delay_seconds < 1.0:
            raise ValueError("JEPX requests require at least one second delay.")
        return self


class OcctoArchiveConfig(ConfigSection):
    """Specify coverage for OCCTO advance information and grid constraints."""

    start_date: IsoDate
    end_date: IsoDate
    raw_dir: ConfigPath
    area_codes: list[str]
    interconnector_codes: list[str]

    @model_validator(mode="after")
    def validate_window(self) -> Self:
        """Require nonempty selections and ordered inclusive bounds."""
        if self.start_date > self.end_date:
            raise ValueError("OCCTO archive dates must be ordered.")
        if self.area_codes != EXPECTED_OCCTO_AREA_CODES:
            raise ValueError("OCCTO archive must include all 10 sorted area codes.")
        if self.interconnector_codes != EXPECTED_OCCTO_INTERCONNECTOR_CODES:
            raise ValueError("OCCTO archive must include all 13 sorted interconnector codes.")
        return self


class JmaForecastArchiveConfig(ConfigSection):
    """Specify storage for JMA forecast snapshots with issue times."""

    raw_dir: ConfigPath
    request_delay_seconds: PositiveFloat

    @model_validator(mode="after")
    def validate_delay(self) -> Self:
        """Require a delay between requests to the provider."""
        if self.request_delay_seconds < 1.0:
            raise ValueError("JMA forecast requests require at least one second delay.")
        return self


class JmaObservationArchiveConfig(ConfigSection):
    """Specify observation periods and storage for representative stations in ten areas."""

    start_date: IsoDate
    end_date: IsoDate
    raw_dir: ConfigPath

    @model_validator(mode="after")
    def validate_window(self) -> Self:
        """Require ordered inclusive bounds."""
        if self.start_date > self.end_date:
            raise ValueError("JMA observation dates must be ordered.")
        return self


class PublicArchiveConfig(ConfigSection):
    """Collect acquisition settings for four analytical purposes."""

    archive_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]+$")
    jepx: JepxArchiveConfig
    occto: OcctoArchiveConfig
    jma_observation: JmaObservationArchiveConfig
    jma_forecast: JmaForecastArchiveConfig


def load_public_archive_config(path: Path) -> PublicArchiveConfig:
    """Validate TOML strictly and resolve destinations relative to the configuration file."""
    config_path, config = load_toml_model(path, PublicArchiveConfig, label="public archive")
    base = config_path.parent
    config.jepx.raw_dir = (base / config.jepx.raw_dir).resolve()
    config.occto.raw_dir = (base / config.occto.raw_dir).resolve()
    config.jma_observation.raw_dir = (base / config.jma_observation.raw_dir).resolve()
    config.jma_forecast.raw_dir = (base / config.jma_forecast.raw_dir).resolve()
    return config
