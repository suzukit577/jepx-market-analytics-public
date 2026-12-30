"""Validate the pinned DuckDB and analysis period for fundamentals EDA."""

from __future__ import annotations

from pathlib import Path
from typing import Literal, Self

from pydantic import model_validator

from jepx_market_analytics.core.config import (
    ConfigPath,
    ConfigSection,
    IsoDate,
    OutputConfig,
    Sha256,
    load_toml_model,
    verify_database_fingerprint,
)


class FundamentalsEdaConfig(ConfigSection):
    """Define how to explore market fundamentals using only public data."""

    analysis_id: Literal["fundamentals-eda-v1"]
    database: ConfigPath
    database_fingerprint: Sha256
    target_area: Literal["tokyo"]
    delivery_start: IsoDate
    delivery_end: IsoDate
    output: OutputConfig

    @model_validator(mode="after")
    def validate_period(self) -> Self:
        """Require a positive time span for comparisons of daily aggregates."""
        if self.delivery_start >= self.delivery_end:
            raise ValueError("delivery_start must precede delivery_end.")
        return self


def load_fundamentals_eda_config(
    path: Path, *, verify_database: bool = True
) -> FundamentalsEdaConfig:
    """Parse TOML strictly and validate relative paths and the pinned DuckDB version."""
    config_path, config = load_toml_model(path, FundamentalsEdaConfig, label="fundamentals EDA")

    base = config_path.parent
    config.database = (base / config.database).resolve()
    config.output.run_dir = (base / config.output.run_dir).resolve()
    if verify_database:
        verify_database_fingerprint(
            config.database, config.database_fingerprint, label="Fundamentals"
        )
    return config
