"""Load public warehouse settings reproducible from JEPX and OCCTO alone."""

from __future__ import annotations

import hashlib
from datetime import date
from pathlib import Path
from typing import Literal

from jepx_market_analytics.core.config import (
    ConfigError,
    ConfigPath,
    ConfigSection,
    Sha256,
    load_toml_model,
)
from jepx_market_analytics.data.config import JepxSourceConfig, load_jepx_source_config
from jepx_market_analytics.data.interconnector_config import (
    InterconnectorSourceConfig,
    load_interconnector_source_config,
)
from jepx_market_analytics.data.sensitivity_config import (
    PriceSensitivitySourceConfig,
    load_price_sensitivity_source_config,
)
from jepx_market_analytics.warehouse.config import MarketAnalysisSettings
from jepx_market_analytics.warehouse.interconnector.mapping_config import (
    InterconnectorMappingConfig,
    load_interconnector_mapping_config,
)


class PublicWarehouseOutput(ConfigSection):
    """Keep run artifacts and the working DuckDB in separate locations."""

    run_dir: ConfigPath
    warehouse_dir: ConfigPath


class PublicWarehouseConfig(ConfigSection):
    """Combine inputs cleared for publication, analysis dates and destinations."""

    build_id: Literal["public-market-v1"]
    jepx_source_config: ConfigPath
    source_config_sha256: Sha256
    price_sensitivity_source_config: ConfigPath
    price_sensitivity_source_config_sha256: Sha256
    interconnector_source_config: ConfigPath
    interconnector_source_config_sha256: Sha256
    interconnector_mapping_config: ConfigPath
    interconnector_mapping_config_sha256: Sha256
    analysis: MarketAnalysisSettings
    output: PublicWarehouseOutput


def load_public_warehouse_config(path: Path) -> PublicWarehouseConfig:
    """Validate TOML strictly and resolve all paths relative to the configuration file."""
    config_path, config = load_toml_model(path, PublicWarehouseConfig, label="public market")
    # Resolve relative paths from the configuration file independently of the working directory.
    base = config_path.parent
    for field in (
        "jepx_source_config",
        "price_sensitivity_source_config",
        "interconnector_source_config",
        "interconnector_mapping_config",
    ):
        setattr(config, field, (base / getattr(config, field)).resolve())
    config.output.run_dir = (base / config.output.run_dir).resolve()
    config.output.warehouse_dir = (base / config.output.warehouse_dir).resolve()
    return config


def _check_hash(path: Path, expected: str) -> None:
    """Check the configuration against the version pinned in analysis settings."""
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ConfigError(f"SHA-256 mismatch for source config {path.name}.")


def load_public_sources(
    config: PublicWarehouseConfig,
) -> tuple[
    JepxSourceConfig,
    PriceSensitivitySourceConfig,
    InterconnectorSourceConfig,
    InterconnectorMappingConfig,
]:
    """Verify four public configuration hashes and their analysis period coverage."""
    # Verify the version before parsing to detect same-name replacements.
    _check_hash(config.jepx_source_config, config.source_config_sha256)
    _check_hash(
        config.price_sensitivity_source_config,
        config.price_sensitivity_source_config_sha256,
    )
    _check_hash(config.interconnector_source_config, config.interconnector_source_config_sha256)
    _check_hash(config.interconnector_mapping_config, config.interconnector_mapping_config_sha256)
    market = load_jepx_source_config(config.jepx_source_config)
    sensitivity = load_price_sensitivity_source_config(config.price_sensitivity_source_config)
    interconnector = load_interconnector_source_config(config.interconnector_source_config)
    mapping = load_interconnector_mapping_config(config.interconnector_mapping_config)
    start = config.analysis.delivery_start
    end = config.analysis.delivery_end
    market_start = date(market.data.fiscal_years[0], 4, 1)
    sensitivity_start = date(sensitivity.data.fiscal_years[0], 4, 1)
    if market.data.source_end is None or start < market_start or end > market.data.source_end:
        raise ConfigError("Public market period lies outside the JEPX snapshot.")
    if (
        sensitivity.data.source_end is None
        or start < sensitivity_start
        or end > sensitivity.data.source_end
    ):
        raise ConfigError("Public market period lies outside the price-sensitivity snapshot.")
    # Interconnector coverage can be partial but must overlap the market period.
    if interconnector.data.start_date > end or interconnector.data.end_date < start:
        raise ConfigError("Interconnector source does not overlap the public market period.")
    return market, sensitivity, interconnector, mapping
