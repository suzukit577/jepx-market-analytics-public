"""Load the pinned JEPX descriptive analysis specification."""

from __future__ import annotations

import hashlib
from datetime import date
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from jepx_market_analytics.core.config import (
    ConfigError,
    ConfigPath,
    ConfigSection,
    IsoDate,
    OutputConfig,
    PositiveFloat,
    Sha256,
    load_toml_model,
)
from jepx_market_analytics.data.config import (
    AreaEnergySourceConfig,
    HjksSnapshotConfig,
    JepxSourceConfig,
    load_area_energy_source_config,
    load_jepx_source_config,
)
from jepx_market_analytics.data.interconnector_config import (
    InterconnectorSourceConfig,
    load_interconnector_source_config,
)
from jepx_market_analytics.data.sensitivity_config import (
    PriceSensitivitySourceConfig,
    load_price_sensitivity_source_config,
)
from jepx_market_analytics.warehouse.interconnector.mapping_config import (
    InterconnectorMappingConfig,
    load_interconnector_mapping_config,
)

UnitInterval = Annotated[float, Field(ge=0.0, le=1.0)]


class MarketAnalysisSettings(ConfigSection):
    """Specify inclusive delivery dates and the numerical tolerance for price separation."""

    delivery_start: IsoDate
    delivery_end: IsoDate
    basis_tolerance_yen_per_kwh: PositiveFloat
    congestion_threshold: UnitInterval

    @model_validator(mode="after")
    def validate_period(self) -> Self:
        """Require a nonempty inclusive analysis period."""
        if self.delivery_start > self.delivery_end:
            raise ValueError("delivery_start must not follow delivery_end.")
        return self


class WarehouseConfig(ConfigSection):
    """Specify pinned inputs and the market analysis destination."""

    build_id: Literal["warehouse-baseline-v1"]
    jepx_source_config: ConfigPath
    source_config_sha256: Sha256
    price_sensitivity_source_config: ConfigPath
    price_sensitivity_source_config_sha256: Sha256
    area_energy_source_config: ConfigPath | None = None
    area_energy_source_config_sha256: Sha256 | None = None
    interconnector_source_config: ConfigPath
    interconnector_source_config_sha256: Sha256
    interconnector_mapping_config: ConfigPath
    interconnector_mapping_config_sha256: Sha256
    hjks: HjksSnapshotConfig
    analysis: MarketAnalysisSettings
    output: OutputConfig

    @model_validator(mode="after")
    def validate_optional_area_energy(self) -> Self:
        """Require the local configuration path and hash together."""
        configured = self.area_energy_source_config is not None
        hashed = self.area_energy_source_config_sha256 is not None
        if configured != hashed:
            raise ValueError(
                "area_energy_source_config and its SHA-256 must be specified together."
            )
        return self


def load_warehouse_config(path: Path) -> WarehouseConfig:
    """Validate TOML strictly and resolve relative paths from the configuration location."""
    config_path, config = load_toml_model(path, WarehouseConfig, label="market")
    base = config_path.parent
    # Resolve paths relative to the configuration regardless of the launch directory.
    config.jepx_source_config = (base / config.jepx_source_config).resolve()
    config.price_sensitivity_source_config = (
        base / config.price_sensitivity_source_config
    ).resolve()
    if config.area_energy_source_config is not None:
        config.area_energy_source_config = (base / config.area_energy_source_config).resolve()
    config.interconnector_source_config = (base / config.interconnector_source_config).resolve()
    config.interconnector_mapping_config = (base / config.interconnector_mapping_config).resolve()
    config.hjks.raw_file = (base / config.hjks.raw_file).resolve()
    config.output.run_dir = (base / config.output.run_dir).resolve()
    return config


def load_market_source(config: WarehouseConfig) -> JepxSourceConfig:
    """Check JEPX input settings and acquisition coverage of the analysis period."""
    source_path = config.jepx_source_config
    actual_hash = hashlib.sha256(source_path.read_bytes()).hexdigest()
    if actual_hash != config.source_config_sha256:
        raise ConfigError(f"SHA-256 mismatch for source config {source_path.name}.")
    source = load_jepx_source_config(source_path)
    if source.data.source_end is None:
        raise ConfigError("The market source must pin a finite data snapshot.")
    raw_start = date(source.data.fiscal_years[0], 4, 1)
    requested = config.analysis
    if requested.delivery_start < raw_start or requested.delivery_end > source.data.source_end:
        raise ConfigError("Market analysis period must lie inside the source snapshot.")
    return source


def load_market_price_sensitivity_source(
    config: WarehouseConfig,
) -> PriceSensitivitySourceConfig:
    """Check the sensitivity configuration hash and pinned coverage of the analysis period."""
    source_path = config.price_sensitivity_source_config
    actual_hash = hashlib.sha256(source_path.read_bytes()).hexdigest()
    if actual_hash != config.price_sensitivity_source_config_sha256:
        raise ConfigError(f"SHA-256 mismatch for source config {source_path.name}.")
    source = load_price_sensitivity_source_config(source_path)
    if source.data.source_end is None:
        raise ConfigError("The price-sensitivity source must pin a finite data snapshot.")
    raw_start = date(source.data.fiscal_years[0], 4, 1)
    requested = config.analysis
    if requested.delivery_start < raw_start or requested.delivery_end > source.data.source_end:
        raise ConfigError("Price-sensitivity period must contain the market analysis period.")
    return source


def load_market_area_energy_source(config: WarehouseConfig) -> AreaEnergySourceConfig:
    """Validate the hash and period of optional local balance inputs."""
    source_path = config.area_energy_source_config
    expected_hash = config.area_energy_source_config_sha256
    if source_path is None or expected_hash is None:
        raise ConfigError("Area-energy input is not configured for this local build.")
    actual_hash = hashlib.sha256(source_path.read_bytes()).hexdigest()
    if actual_hash != expected_hash:
        raise ConfigError(f"SHA-256 mismatch for source config {source_path.name}.")
    source = load_area_energy_source_config(source_path)
    source_month = date(int(source.year_month[:4]), int(source.year_month[4:]), 1)
    next_year = source_month.year + 1 if source_month.month == 12 else source_month.year
    next_month = 1 if source_month.month == 12 else source_month.month + 1
    month_end = date(next_year, next_month, 1)
    requested = config.analysis
    if month_end <= requested.delivery_start or source_month > requested.delivery_end:
        raise ConfigError("Area-energy source month must overlap the market analysis period.")
    return source


def load_market_interconnector_source(config: WarehouseConfig) -> InterconnectorSourceConfig:
    """Check the interconnector configuration hash and overlap with the analysis period."""
    source_path = config.interconnector_source_config
    actual_hash = hashlib.sha256(source_path.read_bytes()).hexdigest()
    if actual_hash != config.interconnector_source_config_sha256:
        raise ConfigError(f"SHA-256 mismatch for source config {source_path.name}.")
    source = load_interconnector_source_config(source_path)
    requested = config.analysis
    if (
        source.data.end_date < requested.delivery_start
        or source.data.start_date > requested.delivery_end
    ):
        raise ConfigError("Interconnector source period must overlap the market analysis period.")
    return source


def load_market_interconnector_mapping(
    config: WarehouseConfig,
) -> InterconnectorMappingConfig:
    """Check the interconnector direction configuration hash before loading it."""
    mapping_path = config.interconnector_mapping_config
    actual_hash = hashlib.sha256(mapping_path.read_bytes()).hexdigest()
    if actual_hash != config.interconnector_mapping_config_sha256:
        raise ConfigError(f"SHA-256 mismatch for mapping config {mapping_path.name}.")
    return load_interconnector_mapping_config(mapping_path)
